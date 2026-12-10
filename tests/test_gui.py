from contextlib import ExitStack
import json
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch
import numpy as np
import pytest

from macro_creator.core.macro import Macro, MacroAction
from macro_creator.gui.main import MacroCreatorGUI, CollapsibleFrame
from macro_creator.gui.dialogs import CoordinatePicker, RegionPicker, SwipePicker


@pytest.fixture
def gui():
    with ExitStack() as stack:
        for name in ('Frame', 'Label', 'Button', 'Entry', 'Combobox', 'Scrollbar', 'Checkbutton', 'Notebook', 'Style'):
            stack.enter_context(patch('macro_creator.gui.main.ttk.' + name, side_effect=lambda *a, **k: MagicMock()))
        for name in ('Listbox', 'Text', 'Toplevel', 'Canvas', 'BooleanVar', 'PhotoImage'):
            stack.enter_context(patch('macro_creator.gui.main.tk.' + name, side_effect=lambda *a, **k: MagicMock()))
        stack.enter_context(patch('macro_creator.gui.main.CollapsibleFrame', side_effect=lambda *a, **k: MagicMock()))
        stack.enter_context(patch('macro_creator.gui.main.messagebox'))
        stack.enter_context(patch('macro_creator.gui.main.ADBConnector.list_devices', return_value=[]))
        stack.enter_context(patch('macro_creator.gui.main.scrolledtext.ScrolledText', side_effect=lambda *a, **k: MagicMock()))
        app = MacroCreatorGUI(MagicMock())
        app.notebook.select.return_value = str(app.tab_frame)
        app.adb = Mock(connected=True)
        app.adb.capture_screenshot.return_value = np.zeros((20, 30, 3), np.uint8)
        yield app


def fields(gui, values):
    gui.param_widgets = {name: Mock() for name in values}
    for name, value in values.items():
        gui.param_widgets[name].get.return_value = str(value)


@pytest.mark.parametrize('kind,values', [
    ('tap', {'x': '1', 'y': '2', 'duration': ''}),
    ('swipe', dict(x1=1, y1=2, x2=3, y2=4, duration=300)),
    ('wait', {'seconds': '.5'}), ('random_wait', dict(min_seconds=1, max_seconds=3)),
    ('type', {'text': 'hello'}),
    ('find_and_tap', dict(image='nested/play.png', timeout=3, region_x=1, region_y=2, region_w=3, region_h=4)),
    ('wait_for_image', dict(image='a.png', timeout='', region_x='')),
    ('check_text', {'text': 'victory'}), ('screenshot', {'filename': 'capture.png'}),
])
def test_editor_creates_each_supported_action(gui, kind, values):
    gui.action_type.get.return_value = kind
    gui.on_action_type_change(None)
    assert gui.param_widgets
    fields(gui, values)
    gui.new_macro()
    gui.add_action()
    action = gui.current_macro.actions[0]
    assert action.action_type == kind
    if 'image' in values:
        assert action.params['image'] == values['image']
    if 'region_w' in values:
        assert action.params['region'] == (1, 2, 3, 4)
    assert kind in gui.format_action(action)


@pytest.mark.parametrize('values', [{'x': ''}, {'x': 'bad'}, {'seconds': 'bad'}])
def test_invalid_editor_fields_do_not_add_actions(gui, values):
    gui.new_macro()
    fields(gui, values)
    gui.add_action()
    assert gui.current_macro.actions == []


def test_macro_management_and_reordering(gui, tmp_path):
    gui.save_macro()
    gui.executor = Mock()
    gui.executor.list_macros.return_value = ['saved']
    gui.new_macro()
    gui.macro_name_entry.get.return_value = 'saved'
    gui.macro_desc_text.get.return_value = ' description '
    gui.save_macro()
    gui.executor.save_macro.assert_called_once_with(gui.current_macro)
    assert gui.current_macro.description == 'description'
    gui.current_macro.actions = [MacroAction('wait', seconds=1), MacroAction('tap', x=1, y=2)]
    gui.actions_listbox.curselection.return_value = (1,)
    gui.move_action_up()
    assert gui.current_macro.actions[0].action_type == 'tap'
    gui.actions_listbox.curselection.return_value = (0,)
    gui.move_action_down()
    assert gui.current_macro.actions[1].action_type == 'tap'
    gui.delete_action()
    assert len(gui.current_macro.actions) == 1
    gui.executor.load_macro.return_value = gui.current_macro
    gui.macro_listbox.curselection.return_value = (0,)
    gui.macro_listbox.get.return_value = 'saved'
    gui.load_macro()
    gui.refresh_actions_list()
    assert gui.actions_listbox.insert.called
    (tmp_path / 'macros').mkdir(exist_ok=True)
    saved = tmp_path / 'macros/saved.json'
    saved.write_text('{}')
    gui.delete_macro()
    assert not saved.exists()
    gui.clear_actions()
    assert not gui.current_macro.actions
    gui.on_macro_select(None)
    gui.on_action_select(None)
    for method in (gui.load_macro, gui.delete_macro):
        gui.macro_listbox.curselection.return_value = ()
        method()
    gui.actions_listbox.curselection.return_value = ()
    for method in (gui.move_action_up, gui.move_action_down, gui.delete_action):
        method()
    gui.executor = None
    gui.refresh_macro_list()
    gui.save_macro()
    gui.macro_listbox.curselection.return_value = (0,)
    gui.load_macro()
    gui.current_macro = None
    gui.add_action()


def test_connection_screenshots_and_log(gui):
    with patch('macro_creator.gui.main.ADBConnector') as connector:
        connector.return_value.connect.return_value = False
        gui.connect_device()
        connector.return_value.connect.return_value = True
        with patch('macro_creator.gui.main.MacroExecutor') as executor:
            executor.return_value.list_macros.return_value = []
            gui.connect_device()
            assert gui.executor is executor.return_value
    gui.adb = Mock(connected=True)
    gui.adb.capture_screenshot.return_value = np.zeros((5, 5, 3), np.uint8)
    gui.test_screenshot()
    gui.adb.capture_screenshot.return_value = None
    gui.test_screenshot()
    gui.adb.connected = False
    gui.test_screenshot()
    with patch('macro_creator.gui.main.ADBConnector.list_devices', return_value=['device']):
        gui.device_combo.get.return_value = ''
        gui.refresh_devices()
        gui.device_combo.set.assert_called_with('device')
    gui.root.after.side_effect = lambda delay, callback: callback()
    gui.log('hello')
    gui.console.insert.assert_called_with('end', 'hello\n')
    gui.root.after.side_effect = RuntimeError('closed')
    gui.log('fallback')
    gui.clear_console()
    gui.console.delete.assert_called_with(1.0, 'end')


def test_capture_and_browse_nested_templates(gui, tmp_path):
    target = tmp_path / 'templates/buttons/play.png'
    with patch('macro_creator.gui.main.RegionPicker', side_effect=lambda root, image, cb: cb(1, 2, 3, 4)), patch('macro_creator.gui.main.filedialog.asksaveasfilename', return_value=str(target)):
        gui.capture_template()
    assert target.is_file()
    fields(gui, {'image': ''})
    with patch('macro_creator.gui.main.filedialog.askopenfilename', return_value=str(target)):
        gui.browse_image('image')
    gui.param_widgets['image'].insert.assert_called_with(0, 'buttons/play.png')
    with patch('macro_creator.gui.main.filedialog.askopenfilename', return_value=str(tmp_path / 'outside.png')):
        gui.browse_image('image')
    gui.template_listbox.curselection.return_value = (0,)
    gui.template_listbox.get.return_value = 'buttons/play'
    with patch.object(gui.template_mgr, 'preview_template') as preview:
        gui.preview_template()
        preview.assert_called_once_with('buttons/play')
    gui.delete_template()
    assert not target.exists()
    gui.template_listbox.curselection.return_value = ()
    gui.preview_template()
    gui.delete_template()


@pytest.mark.parametrize('filename', ['', 'outside.png', 'templates/a.jpg'])
def test_capture_invalid_or_cancelled(gui, filename):
    with patch('macro_creator.gui.main.RegionPicker', side_effect=lambda root, image, cb: cb(0, 0, 3, 4)), patch('macro_creator.gui.main.filedialog.asksaveasfilename', return_value=filename):
        gui.capture_template()
    assert gui.template_mgr.list_templates() == []


def test_coordinate_picking_and_missing_screenshots(gui):
    for names, picker, coords in [(['x', 'y'], 'CoordinatePicker', (3, 4)),
                                  (['region_x', 'region_y', 'region_w', 'region_h'], 'RegionPicker', (1, 2, 3, 4))]:
        fields(gui, dict.fromkeys(names, ''))
        with patch('macro_creator.gui.main.' + picker, side_effect=lambda root, image, cb: cb(*coords)):
            gui.capture_coordinates()
        for name, value in zip(names, coords):
            gui.param_widgets[name].insert.assert_called_with(0, str(value))
    gui.on_coordinates_selected(1)
    gui.adb.capture_screenshot.return_value = None
    gui.capture_coordinates()
    gui.capture_template()
    gui.adb.connected = False
    gui.capture_coordinates()
    gui.capture_template()


@pytest.mark.parametrize('loop', [False, True])
def test_execution_controls_and_worker(gui, loop):
    start = gui.execute_macro_loop if loop else gui.execute_macro
    start()  # empty macro
    gui.new_macro()
    gui.current_macro.add_action(MacroAction('wait', seconds=0))
    gui.adb.connected = False
    start()
    gui.adb.connected = True
    gui.executor = Mock()
    with patch('macro_creator.gui.main.threading.Thread') as thread:
        start()
        thread.return_value.start.assert_called_once()
        start()  # already active
        assert thread.call_count == 1
    gui.stop_execution()
    gui._execute_macro_thread(loop)
    assert not gui.is_executing
    for success in (True, False):
        gui.execution_stop_event = threading.Event()
        def execute(*args, **kwargs):
            print('executor output')
            return success
        gui.executor.execute_macro.side_effect = execute
        gui._execute_macro_thread(loop)
        assert not gui.is_executing
    gui.executor.execute_macro.side_effect = RuntimeError('failed')
    gui._execute_macro_thread(loop)
    assert not gui.is_executing


@pytest.mark.parametrize('shape', [(10, 20, 3), (900, 1600, 3)])
def test_dialog_coordinates_and_region_selection(gui, shape):
    with patch('PIL.ImageTk.PhotoImage'):
        callback = Mock()
        point = CoordinatePicker(gui.root, np.zeros(shape, np.uint8), callback)
        point.on_click(SimpleNamespace(x=10, y=20))
        callback.assert_called_once_with(int(10 * point.scale), int(20 * point.scale))
        region = RegionPicker(gui.root, np.zeros(shape, np.uint8), callback)
        region.on_move(SimpleNamespace(x=0, y=0))
        region.on_release(SimpleNamespace(x=0, y=0))
        region.on_button_press(SimpleNamespace(x=30, y=40))
        region.on_move(SimpleNamespace(x=10, y=20))
        region.on_move(SimpleNamespace(x=10, y=20))
        region.on_release(SimpleNamespace(x=10, y=20))
        expected = tuple(int(v * region.scale) for v in (10, 20, 20, 20))
        assert region.current_coords == expected
        region.on_confirm()
        callback.assert_called_with(*expected)
        region.on_cancel()
        assert region.current_coords is None
        region.on_confirm()


def test_collapsible_frame(gui):
    frame = Mock(is_expanded=True)
    CollapsibleFrame.toggle(frame)
    assert not frame.is_expanded
    frame.content.pack_forget.assert_called_once()
    CollapsibleFrame.toggle(frame)
    assert frame.is_expanded
    frame.content.pack.assert_called_once()


def test_gui_entry_point():
    from macro_creator import __main__
    with patch.object(__main__.tk, 'Tk') as root, patch.object(__main__, 'MacroCreatorGUI') as gui:
        __main__.main()
        gui.assert_called_once_with(root.return_value)
        root.return_value.mainloop.assert_called_once()


def test_collapsible_frame_constructor(gui):
    # Replace only the native Tk initialization; exercise the frame's own setup.
    with patch.object(CollapsibleFrame.__mro__[1], '__init__', return_value=None):
        frame = CollapsibleFrame(gui.root, title='Templates')
        assert frame.title == 'Templates'
        assert frame.is_expanded
        frame.content.pack.assert_called_once()


def test_module_and_compatibility_entrypoints(monkeypatch):
    import runpy
    from pathlib import Path
    monkeypatch.delitem(__import__('sys').modules, 'macro_creator.__main__', raising=False)
    with patch('tkinter.Tk'), patch('macro_creator.gui.MacroCreatorGUI') as gui:
        runpy.run_module('macro_creator.__main__', run_name='__main__')
        gui.assert_called_once()
    with patch('macro_creator.exporter.main', return_value=0) as export:
        with pytest.raises(SystemExit) as error:
            runpy.run_path(str(Path(__file__).resolve().parents[1] / 'export_macro.py'), run_name='__main__')
        assert error.value.code == 0
        export.assert_called_once()


@pytest.mark.parametrize('kind', ['find_and_tap', 'wait_for_image'])
def test_image_action_detection_controls(gui, kind):
    gui.action_type.get.return_value = kind
    with patch('macro_creator.gui.main.ttk.Combobox') as combo:
        gui.on_action_type_change(None)
    combo.assert_called_once_with(gui.param_frame, width=30, state='readonly',
                                  values=('strict', 'normal', 'loose'))
    combo.return_value.set.assert_called_once_with('strict')
    assert gui.param_widgets['strictness'] is combo.return_value
    gui.param_widgets['threshold'].insert.assert_called_once_with(0, '')


@pytest.mark.parametrize('kind', ['find_and_tap', 'wait_for_image'])
@pytest.mark.parametrize('strictness', ['strict', 'normal', 'loose'])
@pytest.mark.parametrize('threshold', ['', '  ', '0', '0.72', '1'])
def test_image_action_detection_parameters(gui, kind, strictness, threshold, tmp_path):
    gui.new_macro()
    gui.action_type.get.return_value = kind
    fields(gui, dict(image='play.png', timeout=10, strictness=strictness,
                     threshold=threshold))
    gui.add_action()
    action = gui.current_macro.actions[0]
    assert action.params['strictness'] == strictness
    if threshold.strip():
        assert action.params['threshold'] == float(threshold)
        assert isinstance(action.params['threshold'], float)
    else:
        assert 'threshold' not in action.params
    path = tmp_path / 'detection.json'
    path.write_text(json.dumps(gui.current_macro.to_dict()))
    assert Macro.from_dict(json.loads(path.read_text())).actions[0].params == action.params


@pytest.mark.parametrize('kind', ['find_and_tap', 'wait_for_image'])
@pytest.mark.parametrize('threshold', ['bad', '-0.1', '1.1', 'nan', 'inf', '-inf'])
def test_invalid_image_threshold_does_not_add_action(gui, kind, threshold):
    gui.new_macro()
    gui.action_type.get.return_value = kind
    fields(gui, dict(image='play.png', strictness='strict', threshold=threshold))
    with patch('macro_creator.gui.main.messagebox.showwarning') as warning:
        gui.add_action()
    assert not gui.current_macro.actions
    warning.assert_called_once_with('Invalid Value', 'Threshold must be a number between 0 and 1')


@pytest.mark.parametrize('shape', [(100, 200, 3), (900, 1600, 3)])
def test_swipe_picker_preserves_point_order_and_scale(gui, shape):
    callback = Mock()
    with patch('PIL.ImageTk.PhotoImage'):
        picker = SwipePicker(gui.root, np.zeros(shape, np.uint8), callback)
    picker.on_confirm()
    picker.on_click(SimpleNamespace(x=80, y=60))
    picker.on_confirm()
    callback.assert_not_called()
    picker.window.destroy.assert_not_called()
    picker.instructions.config.assert_called_with(text='Click the swipe end point')
    picker.on_click(SimpleNamespace(x=10, y=20))
    callback.assert_not_called()
    picker.window.destroy.assert_not_called()
    picker.confirm_btn.config.assert_called_with(state="normal")
    picker.on_confirm()
    callback.assert_called_once_with(*(int(v * picker.scale) for v in (80, 60, 10, 20)))
    picker.window.destroy.assert_called_once()


def test_capture_swipe_coordinates(gui):
    fields(gui, dict(x1='', y1='', x2='', y2='', duration=300))
    with patch('macro_creator.gui.main.SwipePicker',
               side_effect=lambda root, image, cb: cb(80, 60, 10, 20)) as picker:
        gui.capture_coordinates()
    picker.assert_called_once()
    for name, value in zip(('x1', 'y1', 'x2', 'y2'), (80, 60, 10, 20)):
        gui.param_widgets[name].delete.assert_called_once_with(0, 'end')
        gui.param_widgets[name].insert.assert_called_once_with(0, str(value))
    gui.param_widgets['duration'].insert.assert_not_called()
    # Closing a picker before the second click must leave the fields untouched.
    fields(gui, dict(x1=1, y1=2, x2=3, y2=4))
    with patch('macro_creator.gui.main.SwipePicker'):
        gui.capture_coordinates()
    for widget in gui.param_widgets.values():
        widget.delete.assert_not_called()
        widget.insert.assert_not_called()


def test_swipe_reselection_requires_two_new_points(gui):
    callback = Mock()
    with patch('PIL.ImageTk.PhotoImage'):
        picker = SwipePicker(gui.root, np.zeros((100, 200, 3), np.uint8), callback)
    for x, y in [(80, 60), (10, 20), (30, 40)]:
        picker.on_click(SimpleNamespace(x=x, y=y))
    picker.confirm_btn.config.assert_called_with(state='disabled')
    picker.on_confirm()
    callback.assert_not_called()
    picker.on_click(SimpleNamespace(x=50, y=60))
    picker.on_confirm()
    callback.assert_called_once_with(30, 40, 50, 60)


def test_swipe_cancel_does_not_apply_selection(gui):
    callback = Mock()
    with patch('PIL.ImageTk.PhotoImage'):
        picker = SwipePicker(gui.root, np.zeros((100, 200, 3), np.uint8), callback)
    picker.on_click(SimpleNamespace(x=80, y=60))
    picker.on_click(SimpleNamespace(x=10, y=20))
    picker.window.destroy()
    callback.assert_not_called()


@pytest.mark.parametrize('setup', ['setup_macro_frame', 'setup_template_frame',
                                    'setup_actions_frame', 'setup_editor_frame'])
def test_column_sections_use_natural_height_and_consistent_spacing(gui, setup):
    with patch('macro_creator.gui.main.CollapsibleFrame') as frame:
        getattr(gui, setup)(Mock())
    frame.return_value.pack.assert_called_once_with(fill='x')
    frame.return_value.grid.assert_not_called()


def test_layout_leaves_extra_height_below_sections(gui):
    with patch('macro_creator.gui.main.ttk.Frame') as frame:
        gui.setup_ui()
    main = frame.return_value
    main.rowconfigure.assert_called_once_with(5, weight=1)


def test_scroll_page_tracks_collapse_and_viewport_size(gui):
    gui.page_canvas.bbox.return_value = (0, 0, 900, 1500)
    gui.update_page_scroll_region()
    gui.page_canvas.configure.assert_called_with(scrollregion=(0, 0, 900, 1500))
    gui.page_canvas.bbox.return_value = (0, 0, 900, 300)
    gui.update_page_scroll_region()
    gui.page_canvas.configure.assert_called_with(scrollregion=(0, 0, 900, 300))
    gui.page_content.winfo_reqwidth.return_value = 900
    gui.resize_page(SimpleNamespace(width=600))
    gui.page_canvas.itemconfigure.assert_called_with(gui.page_window, width=900)
    gui.resize_page(SimpleNamespace(width=1200))
    gui.page_canvas.itemconfigure.assert_called_with(gui.page_window, width=1200)


@pytest.mark.parametrize('system,delta,num,units', [
    ('aqua', 3, None, -3), ('aqua', -2, None, 2),
    ('win32', 120, None, -1), ('win32', -240, None, 2),
    ('win32', 30, None, -1), ('win32', -30, None, 1),
    ('x11', 0, 4, -1), ('x11', 0, 5, 1),
])
@pytest.mark.parametrize('shift', [False, True])
def test_page_wheel_scrolling(gui, system, delta, num, units, shift):
    widget = Mock()
    widget.winfo_toplevel.return_value = gui.root
    widget.winfo_class.return_value = 'TFrame'
    gui.root.tk.call.return_value = system
    result = gui.scroll_page(SimpleNamespace(widget=widget, delta=delta, num=num,
                                            state=int(shift)))
    assert result == 'break'
    target = gui.page_canvas.xview_scroll if shift else gui.page_canvas.yview_scroll
    target.assert_called_once_with(units, 'units')


@pytest.mark.parametrize('kind', ['Listbox', 'Text', 'Treeview', 'TCombobox',
                                  'Spinbox', 'TSpinbox', 'Scrollbar', 'TScrollbar', 'Canvas'])
def test_page_wheel_preserves_nested_scrolling(gui, kind):
    widget = Mock()
    widget.winfo_toplevel.return_value = gui.root
    widget.winfo_class.return_value = kind
    assert gui.scroll_page(SimpleNamespace(widget=widget)) is None
    gui.page_canvas.yview_scroll.assert_not_called()


def test_page_wheel_ignores_dialogs_and_zero_delta(gui):
    widget = Mock()
    gui.scroll_page(SimpleNamespace(widget=widget))
    widget.winfo_toplevel.return_value = gui.root
    widget.winfo_class.return_value = 'TLabel'
    gui.scroll_page(SimpleNamespace(widget=widget, delta=0))
    gui.page_canvas.yview_scroll.assert_not_called()



def test_device_tabs_keep_independent_editors_and_connections(gui):
    other = gui.add_device_tab()
    assert gui.sessions == [gui, other]
    assert other.tab_host is gui
    assert other.tab_frame is not gui.tab_frame
    assert other.adb is not gui.adb
    gui.new_macro()
    other.new_macro()
    gui.current_macro.add_action(MacroAction('wait', seconds=1))
    assert other.current_macro.actions == []
    for app, device in [(gui, 'device-one'), (other, 'device-two')]:
        app.device_combo.get.return_value = device
        with patch('macro_creator.gui.main.ADBConnector') as adb, patch(
            'macro_creator.gui.main.MacroExecutor'
        ) as executor:
            adb.return_value.connect.return_value = True
            executor.return_value.list_macros.return_value = []
            app.connect_device()
            adb.assert_called_once_with(device)
            executor.assert_called_once_with(adb.return_value)
    assert gui.executor is not other.executor
    gui.notebook.tab.assert_any_call(gui.tab_frame, text='device-one')
    gui.notebook.tab.assert_any_call(other.tab_frame, text='device-two')


def test_two_device_tabs_run_and_stop_independently(gui):
    other = gui.add_device_tab()
    started = [threading.Event(), threading.Event()]
    release = threading.Event()
    threads = []
    for index, app in enumerate((gui, other)):
        app.new_macro()
        app.current_macro.add_action(MacroAction('wait', seconds=index))
        app.executor = Mock()
        app.log = Mock()
        app.is_executing = True
        app.execution_stop_event = threading.Event()
        def execute(macro, loop, stop_event, index=index, app=app):
            assert macro is app.current_macro
            assert stop_event is app.execution_stop_event
            print(f'device {index} output')
            started[index].set()
            assert release.wait(5)
            return True
        app.executor.execute_macro.side_effect = execute
        thread = threading.Thread(target=app._execute_macro_thread, args=(False,))
        threads.append(thread)
        thread.start()
    try:
        assert all(event.wait(5) for event in started)
        gui.stop_execution()
        assert gui.execution_stop_event.is_set()
        assert not other.execution_stop_event.is_set()
    finally:
        release.set()
        for thread in threads:
            thread.join(5)
    for index, app in enumerate((gui, other)):
        assert not app.is_executing
        app.log.assert_any_call(f'device {index} output\n')
        assert not any(f'device {1-index} output' in str(call) for call in app.log.call_args_list)


def test_inactive_tabs_ignore_wheel_events(gui):
    gui.notebook.select.return_value = 'another-tab'
    assert gui.scroll_page(SimpleNamespace()) is None
    gui.page_canvas.yview_scroll.assert_not_called()


def test_running_tab_cannot_replace_connection(gui):
    gui.is_executing = True
    with patch('macro_creator.gui.main.ADBConnector') as connector:
        gui.connect_device()
    connector.assert_not_called()


def test_execution_output_routes_unrelated_writes_to_original_stream():
    from io import StringIO
    from macro_creator.gui.main import capture_execution_output
    import sys
    original = StringIO()
    with patch.object(sys, 'stdout', original):
        with capture_execution_output() as captured:
            thread = threading.Thread(target=lambda: print('outside executor'))
            thread.start()
            thread.join(5)
            print('inside executor')
            sys.stdout.flush()
            assert sys.stdout.encoding == original.encoding
        assert sys.stdout is original
    assert original.getvalue() == 'outside executor\n'
    assert captured.getvalue() == 'inside executor\n'



def test_closing_running_tab_stops_only_that_session_and_unbinds(gui):
    other = gui.add_device_tab()
    for app in (gui, other):
        app.is_executing = True
        app.execution_stop_event = threading.Event()
    bindings = list(other.wheel_bindings)
    other.close_tab()
    assert other.closed
    assert other.execution_stop_event.is_set()
    assert not gui.execution_stop_event.is_set()
    assert gui.sessions == [gui]
    gui.notebook.forget.assert_called_once_with(other.tab_frame)
    other.tab_frame.destroy.assert_called_once()
    for sequence, binding_id in bindings:
        gui.root.unbind.assert_any_call(sequence, binding_id)
    other.close_tab()
    gui.notebook.forget.assert_called_once()
    other.console.insert.reset_mock()
    other.log('late worker output')
    other.console.insert.assert_not_called()


def test_close_last_tab_creates_fresh_session(gui):
    gui.close_tab()
    assert len(gui.sessions) == 1
    fresh = gui.sessions[0]
    assert fresh is not gui
    assert fresh.tab_host is gui
    assert fresh.current_macro is None
    assert not fresh.closed
    assert not fresh.is_executing


def test_tab_close_icon_and_middle_click_target_clicked_tab(gui):
    other = gui.add_device_tab()
    event = SimpleNamespace(x=100, y=10)
    gui.notebook.identify.return_value = 'label'
    assert gui.on_tab_click(event) is None
    assert len(gui.sessions) == 2
    gui.notebook.index.return_value = 1
    gui.notebook.identify.return_value = 'DeviceTab.close'
    assert gui.on_tab_click(event) == 'break'
    assert gui.sessions == [gui]
    gui.notebook.index.return_value = 0
    assert gui.on_tab_middle_click(event) == 'break'
    assert gui.closed


def test_middle_click_outside_tabs_is_ignored(gui):
    import tkinter as tk
    gui.notebook.index.side_effect = tk.TclError('no tab')
    assert gui.on_tab_middle_click(SimpleNamespace(x=100, y=10)) is None
    assert gui.sessions == [gui]


def test_pending_log_is_ignored_after_close(gui):
    gui.log('queued')
    callback = gui.root.after.call_args.args[1]
    gui.close_tab()
    gui.console.insert.reset_mock()
    callback()
    gui.console.insert.assert_not_called()



def test_new_tab_filters_connected_devices_and_close_releases_device(gui):
    gui.adb = Mock(connected=True, device_id='device-one')
    gui.device_candidates = ['device-one', 'device-two']
    with patch('macro_creator.gui.main.ADBConnector.list_devices') as discover:
        other = gui.add_device_tab()
    discover.assert_not_called()
    assert other.device_combo.__setitem__.call_args.args == ('values', ['device-two'])
    other.device_combo.set.assert_called_with('device-two')
    gui.close_tab()
    gui.adb.disconnect.assert_called_once()
    assert other.device_combo.__setitem__.call_args.args == ('values', ['device-one', 'device-two'])


def test_all_devices_reserved_leaves_no_fallback_selection(gui):
    gui.adb = Mock(connected=True, device_id='127.0.0.1:5555')
    gui.device_candidates = ['127.0.0.1:5555']
    other = gui.add_device_tab()
    assert other.device_combo.__setitem__.call_args.args == ('values', [])
    other.device_combo.set.assert_called_with('')


def test_stale_selection_cannot_connect_to_another_tabs_device(gui):
    gui.adb = Mock(connected=True, device_id='device-one')
    other = gui.add_device_tab()
    other.device_combo.get.return_value = 'device-one'
    with patch('macro_creator.gui.main.ADBConnector') as connector:
        other.connect_device()
    connector.assert_not_called()
    assert other.executor is None


def test_connect_without_available_device_is_rejected(gui):
    gui.device_combo.get.return_value = ''
    with patch('macro_creator.gui.main.ADBConnector') as connector:
        gui.connect_device()
    connector.assert_not_called()


def test_reconnecting_same_device_keeps_existing_connection(gui):
    gui.adb = Mock(connected=True, device_id='device-one')
    gui.device_combo.get.return_value = 'device-one'
    with patch('macro_creator.gui.main.ADBConnector') as connector:
        gui.connect_device()
    connector.assert_not_called()
    gui.adb.disconnect.assert_not_called()


def test_close_last_connected_tab_disconnects_without_rediscovery(gui):
    gui.adb = Mock(connected=True, device_id='device-one')
    with patch('macro_creator.gui.main.ADBConnector.list_devices') as discover:
        gui.close_tab()
    gui.adb.disconnect.assert_called_once()
    discover.assert_not_called()
    assert len(gui.sessions) == 1


def test_successful_connection_updates_other_tabs_choices(gui):
    gui.adb.connected = False
    gui.device_candidates = ['device-one', 'device-two']
    other = gui.add_device_tab()
    gui.device_combo.get.return_value = 'device-one'
    with patch('macro_creator.gui.main.ADBConnector') as connector, patch(
        'macro_creator.gui.main.MacroExecutor'
    ) as executor:
        connector.return_value.connected = True
        connector.return_value.device_id = 'device-one'
        connector.return_value.connect.return_value = True
        executor.return_value.list_macros.return_value = []
        gui.connect_device()
    assert other.device_combo.__setitem__.call_args.args == ('values', ['device-two'])



def test_connection_button_reflects_success_and_failure(gui):
    gui.adb.connected = False
    gui.device_combo.get.return_value = 'device-one'
    with patch('macro_creator.gui.main.ADBConnector') as connector, patch(
        'macro_creator.gui.main.MacroExecutor'
    ) as executor:
        executor.return_value.list_macros.return_value = []
        connector.return_value.connect.return_value = True
        gui.toggle_connection()
        gui.connect_btn.config.assert_called_with(text='Disconnect')
        gui.adb.connected = False
        connector.return_value.connect.return_value = False
        gui.toggle_connection()
        gui.connect_btn.config.assert_called_with(text='Connect')


def test_disconnect_button_stops_execution_and_releases_device(gui):
    gui.adb = Mock(connected=True, device_id='device-one')
    gui.device_candidates = ['device-one', 'device-two']
    other = gui.add_device_tab()
    gui.is_executing = True
    gui.execution_stop_event = threading.Event()
    gui.executor = Mock()
    gui.adb.disconnect.side_effect = lambda: setattr(gui.adb, 'connected', False)
    gui.toggle_connection()
    gui.adb.disconnect.assert_called_once()
    assert gui.execution_stop_event.is_set()
    assert gui.executor is None
    gui.connect_btn.config.assert_called_with(text='Connect')
    gui.status_label.config.assert_called_with(text='Disconnected', foreground='gray')
    assert other.device_combo.__setitem__.call_args.args == ('values', ['device-one', 'device-two'])


def test_disconnect_already_disconnected_is_safe(gui):
    gui.adb.connected = False
    gui.disconnect_device()
    gui.adb.disconnect.assert_not_called()
    gui.connect_btn.config.assert_called_with(text='Connect')


def test_failed_disconnection_preserves_button_and_executor(gui):
    gui.executor = Mock()
    executor = gui.executor
    gui.disconnect_device()
    gui.connect_btn.config.assert_called_with(text='Disconnect')
    assert gui.executor is executor
    gui.status_label.config.assert_not_called()


def test_import_data_refreshes_tabs_and_reports_conflicts(gui):
    with patch('macro_creator.gui.main.filedialog.askdirectory', return_value='selected'), patch(
        'macro_creator.gui.main.import_existing_data', return_value=(3, 1)
    ) as importer, patch('macro_creator.gui.main.messagebox.showinfo') as message:
        gui.import_data()
    importer.assert_called_once_with('selected')
    assert 'Imported 3 files' in message.call_args.args[1]
    with patch('macro_creator.gui.main.filedialog.askdirectory', return_value=''):
        gui.import_data()
    with patch('macro_creator.gui.main.filedialog.askdirectory', return_value='selected'), patch(
        'macro_creator.gui.main.import_existing_data', side_effect=OSError('unreadable')
    ), patch('macro_creator.gui.main.messagebox.showerror') as error:
        gui.import_data()
    error.assert_called_once_with('Import Failed', 'unreadable')


def test_open_data_folder_uses_finder(gui):
    with patch('macro_creator.gui.main.subprocess.Popen') as open_folder:
        gui.open_data_folder()
    assert open_folder.call_args.args[0] == ['open', str(__import__('pathlib').Path.cwd())]


def test_quitting_stops_all_tabs_and_disconnects(gui):
    other = gui.add_device_tab()
    for session in (gui, other):
        session.adb = Mock(connected=True)
        session.is_executing = True
        session.execution_stop_event = threading.Event()
    gui.quit_app()
    assert all(session.execution_stop_event.is_set() for session in (gui, other))
    gui.root.destroy.assert_not_called()
    gui._finish_quit(0)
    for session in (gui, other):
        session.adb.disconnect.assert_called_once()
        assert session.closed
    gui.root.destroy.assert_called_once()


def test_retry_editor_adds_sequence_and_rejects_invalid_count(gui):
    gui.action_type.get.return_value = 'find_and_tap'
    gui.on_action_type_change(None)
    gui.current_macro = Macro('retry')
    fields(gui, dict(image='a.png', retry_count='2'))
    gui.retry_actions = [MacroAction('tap', x=1, y=2).to_dict()]
    gui.add_action()
    assert gui.current_macro.actions[0].params['retry_actions'] == gui.retry_actions
    fields(gui, dict(image='a.png', retry_count='-1'))
    gui.add_action()
    assert len(gui.current_macro.actions) == 1
    with patch('macro_creator.gui.main.RetryActionsEditor') as editor:
        gui.edit_retry_actions()
        editor.call_args.args[2]([])
    assert gui.retry_actions == []


def test_retry_window_reuses_editor_and_saves_or_cancels(gui):
    from macro_creator.gui.main import RetryActionsEditor
    callbacks = {}
    def button(*args, **kwargs):
        callbacks[kwargs['text']] = kwargs.get('command')
        return MagicMock()
    original = [MacroAction('wait', seconds=0).to_dict()]
    saved = Mock()
    with patch('macro_creator.gui.main.ttk.Button', side_effect=button):
        editor = RetryActionsEditor(gui, original, saved)
        assert editor.current_macro.actions[0].to_dict() == original[0]
        editor.current_macro.actions.append(MacroAction('tap', x=2, y=3))
        callbacks['Save Retry Actions']()
        assert len(saved.call_args.args[0]) == 2
        callbacks['Cancel']()
    assert len(original) == 1
