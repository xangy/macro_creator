from unittest.mock import Mock

import pytest

from macro_creator.core.executor import MacroExecutor
from macro_creator.core.macro import Macro, MacroAction, validate_retry_settings
from macro_creator.tools.macro_builder import MacroBuilder


def recovery_action(**params):
    return MacroAction('find_and_tap', image='target.png', retry_count=2,
                       retry_actions=[MacroAction('tap', x=1, y=2).to_dict()], **params)


def test_retries_run_in_order_then_stop_on_success():
    executor = MacroExecutor(Mock())
    events = []
    def search(*args, **kwargs):
        events.append('search')
        return events.count('search') == 3
    executor._find_image_with_timeout = Mock(side_effect=search)
    executor.adb.tap.side_effect = lambda *args: events.append('tap')
    assert executor.execute_action(recovery_action())
    assert events == ['search', 'tap', 'search', 'tap', 'search']
    assert executor._find_image_with_timeout.call_args.kwargs['failure_is_success'] is False


@pytest.mark.parametrize('results,taps,success', [([True], 0, True), ([False]*3, 2, False)])
def test_success_and_exhaustion(results, taps, success):
    executor = MacroExecutor(Mock())
    executor._find_image_with_timeout = Mock(side_effect=results)
    assert executor.execute_action(recovery_action()) is success
    assert executor.adb.tap.call_count == taps


def test_real_timeout_and_capture_failure_trigger_recovery():
    executor = MacroExecutor(Mock())
    assert not executor.execute_action(recovery_action(timeout=0))
    assert executor.adb.tap.call_count == 2
    executor.adb.capture_screenshot.return_value = None
    assert not executor.execute_action(recovery_action())
    assert executor.adb.tap.call_count == 4


def test_nested_retry_actions_and_persistence():
    nested = recovery_action(timeout=0)
    macro = (MacroBuilder().create('retry').find_and_tap(
        'target.png', retry_count=1,
        retry_actions=[nested, MacroAction('wait', seconds=0).to_dict()]).build())
    assert Macro.from_dict(macro.to_dict()).to_dict() == macro.to_dict()
    executor = MacroExecutor(Mock())
    executor._find_image_with_timeout = Mock(side_effect=[False, False, True, True])
    assert executor.execute_macro(macro)
    executor.adb.tap.assert_called_once_with(1, 2, 100)
    executor.save_macro(macro)
    assert executor.load_macro('retry').to_dict() == macro.to_dict()


def test_failed_recovery_aborts_and_empty_sequence_retries():
    executor = MacroExecutor(Mock())
    executor.adb.tap.side_effect = RuntimeError('failed')
    executor._find_image_with_timeout = Mock(return_value=False)
    assert not executor.execute_action(recovery_action())
    assert executor._find_image_with_timeout.call_count == 1
    executor._find_image_with_timeout.reset_mock(side_effect=True)
    executor._find_image_with_timeout.side_effect = [False, True]
    assert executor.execute_action(MacroAction('find_and_tap', image='a', retry_count=1))


def test_stop_during_search_or_recovery_prevents_retry():
    for during_recovery in (False, True):
        executor = MacroExecutor(Mock())
        def search(*args, **kwargs):
            if not during_recovery:
                executor.stop_execution()
            return False
        executor._find_image_with_timeout = Mock(side_effect=search)
        executor.adb.tap.side_effect = lambda *args: executor.stop_execution()
        assert not executor.execute_action(recovery_action())
        assert executor._find_image_with_timeout.call_count == 1
        assert executor.adb.tap.call_count == int(during_recovery)


@pytest.mark.parametrize('count,actions', [(-1, []), (True, []), (1.5, []), ('2', []),
    (1, {}), (1, [None]), (1, [{'type': 'bad', 'params': {}}]),
    (1, [{'type': 'tap', 'params': []}]),
    (1, [{'type': 'find_and_tap', 'params': {'retry_count': -1}}])])
def test_invalid_settings(count, actions):
    with pytest.raises(ValueError):
        validate_retry_settings(count, actions)
    executor = MacroExecutor(Mock())
    executor._find_image_with_timeout = Mock()
    assert not executor.execute_action(MacroAction('find_and_tap', image='a', retry_count=count, retry_actions=actions))
    executor._find_image_with_timeout.assert_not_called()
