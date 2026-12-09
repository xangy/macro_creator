import threading
import unittest
from unittest.mock import Mock, patch

from bluestacks_macro.core.executor import MacroExecutor
from bluestacks_macro.core.macro import Macro, MacroAction
from bluestacks_macro.gui.main import MacroCreatorGUI


class ExecutionCancellationTests(unittest.TestCase):
    def test_stop_interrupts_wait_and_skips_future_actions_in_both_modes(self):
        for loop in (False, True):
            with self.subTest(loop=loop):
                executor = MacroExecutor(Mock())
                macro = Macro('cancellation')
                macro.add_action(MacroAction('wait', seconds=60))
                macro.add_action(MacroAction('tap', x=1, y=2))
                entered = threading.Event()
                original = executor.execute_action

                def execute(action):
                    entered.set()
                    return original(action)

                executor.execute_action = execute
                result = []
                thread = threading.Thread(
                    target=lambda: result.append(executor.execute_macro(macro, loop=loop)),
                    daemon=True,
                )
                thread.start()
                try:
                    self.assertTrue(entered.wait(2))
                    executor.stop_execution()
                    thread.join(1)
                    self.assertFalse(thread.is_alive())
                    self.assertEqual(result, [False])
                    executor.adb.tap.assert_not_called()
                finally:
                    executor.stop_execution()
                    thread.join(1)

    def test_stop_during_image_detection_prevents_tap(self):
        executor = MacroExecutor(Mock())
        detector = Mock()
        detector.find_image.side_effect = lambda *args: (
            executor.stop_execution() or (10, 20, 0.99)
        )
        with patch('bluestacks_macro.core.executor.ImageDetector', return_value=detector):
            result = executor.execute_action(
                MacroAction('find_and_tap', image='buttons/play.png')
            )
        self.assertFalse(result)
        executor.adb.tap.assert_not_called()

    def test_stop_before_worker_starts_is_preserved_and_next_run_can_start(self):
        executor = MacroExecutor(Mock())
        macro = Macro('cancellation')
        macro.add_action(MacroAction('tap', x=1, y=2))
        stop = threading.Event()
        stop.set()
        self.assertFalse(executor.execute_macro(macro, stop_event=stop))
        executor.adb.tap.assert_not_called()
        self.assertTrue(executor.execute_macro(macro))
        executor.adb.tap.assert_called_once()

    def test_gui_stop_signals_worker_without_allowing_overlapping_run(self):
        gui = Mock(is_executing=True, execution_stop_event=threading.Event())
        MacroCreatorGUI.stop_execution(gui)
        self.assertTrue(gui.execution_stop_event.is_set())
        self.assertTrue(gui.is_executing)
        MacroCreatorGUI.execute_macro(gui)
        gui.executor.execute_macro.assert_not_called()


if __name__ == '__main__':
    unittest.main()
