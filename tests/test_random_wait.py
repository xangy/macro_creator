import json
import unittest
from unittest.mock import Mock, patch

from bluestacks_macro.core.executor import MacroExecutor
from bluestacks_macro.core.macro import Macro, MacroAction
from bluestacks_macro.gui.main import MacroCreatorGUI
from bluestacks_macro.tools.macro_builder import MacroBuilder


class RandomWaitTests(unittest.TestCase):
    def test_samples_range_on_every_execution_and_waits(self):
        executor = MacroExecutor(Mock())
        executor._stop_event = Mock()
        executor._stop_event.is_set.return_value = False
        executor._stop_event.wait.return_value = False
        action = MacroAction('random_wait', min_seconds=1.5, max_seconds=4)
        with patch('bluestacks_macro.core.executor.random.uniform', side_effect=[2, 3]) as sample:
            self.assertTrue(executor.execute_action(action))
            self.assertTrue(executor.execute_action(action))
        self.assertEqual(sample.call_count, 2)
        sample.assert_called_with(1.5, 4)
        self.assertEqual([c.args[0] for c in executor._stop_event.wait.call_args_list], [2, 3])

    def test_invalid_ranges_are_rejected_by_executor_and_editor(self):
        for minimum, maximum in ((-1, 2), (4, 1), ('nan', 2), (1, 'inf')):
            with self.subTest(minimum=minimum, maximum=maximum):
                executor = MacroExecutor(Mock())
                self.assertFalse(executor.execute_action(MacroAction(
                    'random_wait', min_seconds=minimum, max_seconds=maximum
                )))
                gui = Mock(current_macro=Macro('test'))
                gui.action_type.get.return_value = 'random_wait'
                gui.param_widgets = {
                    'min_seconds': Mock(), 'max_seconds': Mock()
                }
                gui.param_widgets['min_seconds'].get.return_value = str(minimum)
                gui.param_widgets['max_seconds'].get.return_value = str(maximum)
                with patch('bluestacks_macro.gui.main.messagebox.showwarning') as warning:
                    MacroCreatorGUI.add_action(gui)
                warning.assert_called_once()
                self.assertEqual(gui.current_macro.actions, [])

    def test_builder_and_json_preserve_bounds_including_equal_bounds(self):
        macro = MacroBuilder().create('random').random_wait(1.5, 4).random_wait(0, 0).build()
        restored = Macro.from_dict(json.loads(json.dumps(macro.to_dict())))
        self.assertEqual(restored.actions[0].params, {'min_seconds': 1.5, 'max_seconds': 4})
        self.assertTrue(MacroExecutor(Mock()).execute_action(restored.actions[1]))

    def test_stop_interrupts_random_wait_and_skips_next_action(self):
        executor = MacroExecutor(Mock())
        macro = MacroBuilder().create('random').random_wait(30, 60).tap(1, 2).build()

        def cancel_wait(seconds):
            executor.stop_execution()
            return True

        with patch('threading.Event.wait', side_effect=cancel_wait):
            self.assertFalse(executor.execute_macro(macro))
        executor.adb.tap.assert_not_called()


if __name__ == '__main__':
    unittest.main()
