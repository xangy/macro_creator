from unittest.mock import Mock, patch
import cv2
import numpy as np
import pytest

from bluestacks_macro.api import (
    Macro, MacroAction, MacroBuilder, MacroExecutor, MacroOptimizer,
    CoordinateHelper, ScreenAnalyzer, TemplateManager,
)


def test_builder_serialization_and_optimizer():
    macro = (MacroBuilder().create('test', 'description').tap(1, 2).wait(1).wait(2)
             .swipe(1, 2, 3, 4).find_and_tap('a.png', region=(1, 2, 3, 4))
             .find_and_tap('b.png').wait_for_image('c.png', region=(0, 0, 5, 5))
             .wait_for_image('d.png').repeat(2, lambda b: b.wait(1)).build())
    assert Macro.from_dict(macro.to_dict()).to_dict() == macro.to_dict()
    assert 'test' in repr(macro)
    assert 'tap' in repr(macro.actions[0])
    optimized = MacroOptimizer.remove_redundant_waits(macro)
    assert len(optimized.actions) == len(macro.actions) - 2
    assert optimized.actions[1].params == {'seconds': 3}
    assert len(macro.actions) == 10
    stats = MacroOptimizer.analyze_macro(macro)
    assert stats['total_wait_time'] == 5
    assert stats['action_types']['wait'] == 4
    assert stats['estimated_duration'] == pytest.approx(5.4)


def test_coordinates_and_image_analysis():
    assert CoordinateHelper.get_center((10, 20, 5, 9)) == (12, 24)
    assert CoordinateHelper.get_grid_coordinates(1, 2, 2, 2, 10, 20) == [
        (1, 2), (11, 2), (1, 22), (11, 22)]
    assert CoordinateHelper.get_grid_coordinates(0, 0, 0, 0, 1, 1) == []
    assert CoordinateHelper.scale_coordinates(100, 50, (200, 100), (400, 300)) == (200, 150)
    image = np.zeros((200, 400, 3), dtype=np.uint8)
    cv2.rectangle(image, (20, 30), (220, 100), (255, 255, 255), -1)
    assert ScreenAnalyzer.find_edges(image).any()
    boxes = ScreenAnalyzer.find_buttons(image)
    assert any(abs(x - 20) <= 1 and abs(w - 201) <= 2 for x, y, w, h in boxes)
    assert ScreenAnalyzer.get_dominant_colors(np.full((10, 10, 3), 123, np.uint8), k=1) == [(123, 123, 123)]


def test_nested_template_lifecycle(tmp_path):
    mgr = TemplateManager()
    image = np.arange(300, dtype=np.uint8).reshape(10, 10, 3)
    adb = Mock()
    adb.capture_screenshot.return_value = image
    assert mgr.capture_template(adb, 'buttons/play', (1, 2, 3, 4))
    saved = tmp_path / 'templates/buttons/play.png'
    np.testing.assert_array_equal(cv2.imread(str(saved)), image[2:6, 1:4])
    assert mgr.relative_path(saved) == 'buttons/play.png'
    assert mgr.list_templates() == ['buttons/play']
    with pytest.raises(ValueError):
        mgr.capture_template(adb, '../outside')
    with patch('tkinter.Toplevel'), patch('tkinter.Label'), patch('tkinter.Button'), patch('PIL.ImageTk.PhotoImage'):
        mgr.preview_template('buttons/play')
    assert mgr.delete_template('buttons/play')
    assert not mgr.delete_template('buttons/play')
    mgr.preview_template('missing')
    adb.capture_screenshot.return_value = None
    assert not mgr.capture_template(adb, 'missing')
    adb.capture_screenshot.return_value = image
    with patch('cv2.imwrite', return_value=False):
        assert not mgr.capture_template(adb, 'failed')


@pytest.fixture
def executor():
    return MacroExecutor(Mock())


def test_persistence(executor):
    macro = MacroBuilder().create('roundtrip').wait(0).build()
    executor.save_macro(macro)
    assert executor.list_macros() == ['roundtrip']
    assert executor.load_macro('roundtrip').to_dict() == macro.to_dict()
    assert executor.load_macro('missing') is None


@pytest.mark.parametrize('kind,params,method,args', [
    ('tap', {'x': 1, 'y': 2}, 'tap', (1, 2, 100)),
    ('swipe', dict(x1=1, y1=2, x2=3, y2=4), 'swipe', (1, 2, 3, 4, 300)),
    ('type', {'text': 'hello'}, 'type_text', ('hello',)),
])
def test_action_dispatch(executor, kind, params, method, args):
    assert executor.execute_action(MacroAction(kind, **params))
    getattr(executor.adb, method).assert_called_once_with(*args)


def test_actions_and_failure_sequences(executor):
    assert executor.execute_action(MacroAction('wait', seconds=0))
    assert not executor.execute_action(MacroAction('unknown'))
    assert not executor.execute_action(MacroAction('tap'))
    image = np.zeros((10, 10, 3), np.uint8)
    executor.adb.capture_screenshot.return_value = image
    executor.text_reader = Mock()
    for found in (True, False):
        executor.text_reader.find_text.return_value = found
        assert executor.execute_action(MacroAction('check_text', text='hello')) is found
    assert executor.execute_action(MacroAction('screenshot', filename='image.png'))
    assert (executor.macros_dir / 'image.png').is_file()
    executor.adb.capture_screenshot.return_value = None
    assert not executor.execute_action(MacroAction('check_text', text='hi'))
    assert not executor.execute_action(MacroAction('screenshot'))
    macro = Macro('fail')
    macro.actions = [MacroAction('unknown'), MacroAction('tap', x=1, y=2)]
    assert not executor.execute_macro(macro)
    executor.adb.tap.assert_not_called()
    assert executor.execute_macro(Macro('empty'))


@pytest.mark.parametrize('kind', ['find_and_tap', 'wait_for_image'])
def test_image_actions(executor, kind):
    detector = Mock()
    detector.find_image.return_value = (3, 4, .95)
    with patch('bluestacks_macro.core.executor.ImageDetector', return_value=detector):
        assert executor.execute_action(MacroAction(kind, image='nested/a.png', strictness='loose'))
    if kind == 'find_and_tap':
        executor.adb.tap.assert_called_once_with(3, 4)
    else:
        executor.adb.tap.assert_not_called()
    # Characterize current permissive behavior on image timeout/capture failure.
    assert executor.execute_action(MacroAction(kind, image='missing', timeout=0))
    executor.adb.capture_screenshot.return_value = None
    assert executor.execute_action(MacroAction(kind, image='missing'))
