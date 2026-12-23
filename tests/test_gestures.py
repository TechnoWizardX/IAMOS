import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.modules.gesture import gestures
from src.modules.gesture.gestures import (
    GestureProcessor,
    GestureState,
    GestureUtils,
    HandData,
)


def make_processor():
    """Создаёт GestureProcessor без инициализации MediaPipe и звука."""
    processor = object.__new__(GestureProcessor)
    processor.state = GestureState()
    processor.thread = None
    processor.STABILITY_BUFFER_SIZE = 5
    processor.STABILITY_THRESHOLD = 0.6
    processor._last_effect_time = 0.0
    processor._effect_interval = 0.05
    processor._effect_min_delta = 2
    processor._last_applied_brightness = None
    processor._last_applied_sound = None
    processor._brightness_enabled = True
    processor._sound_enabled = True
    processor._brightness_failures = 0
    processor._sound_failures = 0
    processor._max_effect_failures = 5
    return processor


def hand_with(fs, label="Right", landmarks=None):
    return {label: HandData(landmarks or [], label, fs, label)}


def scaled_landmarks(scale=1.0):
    points = [SimpleNamespace(x=0.0, y=0.0, z=0.0) for _ in range(21)]
    # wrist и MCP среднего задают масштаб ладони
    points[0] = SimpleNamespace(x=0.0, y=0.0, z=0.0)
    points[9] = SimpleNamespace(x=0.1 * scale, y=0.0, z=0.0)
    # большой и указательный сомкнуты
    points[4] = SimpleNamespace(x=0.1 * scale, y=0.1 * scale, z=0.0)
    points[8] = SimpleNamespace(x=0.1 * scale, y=0.12 * scale, z=0.0)
    # три прямых пальца (угол в PIP ~180°)
    for mcp, pip, dip in ((9, 10, 11), (13, 14, 15), (17, 18, 19)):
        points[mcp] = SimpleNamespace(x=0.1 * scale, y=0.0, z=0.0)
        points[pip] = SimpleNamespace(x=0.1 * scale, y=0.1 * scale, z=0.0)
        points[dip] = SimpleNamespace(x=0.1 * scale, y=0.2 * scale, z=0.0)
    return points


class GestureMatcherTests(unittest.TestCase):
    def test_open_hand_allows_four_of_five_fingers(self):
        self.assertTrue(GestureUtils.match_gesture(
            [False, True, True, True, True], [True, True, True, True, True]
        ))

    def test_circle_gesture_is_scale_invariant(self):
        self.assertTrue(GestureUtils.is_circle_gesture(scaled_landmarks(1.0), 0.3))
        self.assertTrue(GestureUtils.is_circle_gesture(scaled_landmarks(0.5), 0.3))
        self.assertTrue(GestureUtils.is_circle_gesture(scaled_landmarks(2.0), 0.3))

    def test_circle_gesture_rejects_far_fingertips_regardless_of_scale(self):
        landmarks = scaled_landmarks(1.0)
        landmarks[4] = SimpleNamespace(x=0.2, y=0.2, z=0.0)
        self.assertFalse(GestureUtils.is_circle_gesture(landmarks, 0.3))


class StabilizationTests(unittest.TestCase):
    def test_buffers_are_independent_per_hand(self):
        processor = make_processor()
        left = processor._stabilize_finger_states(
            [True, False, False, False, False], "Left"
        )
        right = processor._stabilize_finger_states(
            [False, True, False, False, False], "Right"
        )

        self.assertEqual(left, [True, False, False, False, False])
        self.assertEqual(right, [False, True, False, False, False])
        self.assertIn("Left", processor.state.finger_state_buffer)
        self.assertIn("Right", processor.state.finger_state_buffer)

        # Второй кадр левой руки не должен смешиваться с правой
        left_again = processor._stabilize_finger_states(
            [False, False, False, False, False], "Left"
        )
        self.assertEqual(left_again, [False, False, False, False, False])
        self.assertEqual(
            processor.state.stable_finger_states["Right"],
            [False, True, False, False, False],
        )


class GestureLogicTests(unittest.TestCase):
    def test_one_finger_requires_hold_and_activates_brightness_mode(self):
        processor = make_processor()
        fs = [False, True, False, False, False]

        gesture, _ = processor._process_gesture_logic(hand_with(fs))
        self.assertEqual(gesture, "1 палец")
        self.assertEqual(processor.state.pending_mode, "brightness")
        self.assertIsNone(processor.state.current_mode)

        # Имитируем истечение времени удержания
        processor.state.hold_started_at -= 10.0
        gesture, action = processor._process_gesture_logic(hand_with(fs))

        self.assertEqual(processor.state.current_mode, "brightness")
        self.assertIsNone(processor.state.pending_mode)
        self.assertEqual(gesture, "1 палец")
        self.assertEqual(action, "Активировано!")

    def test_three_fingers_activates_sound_mode(self):
        processor = make_processor()
        fs = [False, True, True, True, False]

        processor._process_gesture_logic(hand_with(fs))
        self.assertEqual(processor.state.pending_mode, "sound")

        processor.state.hold_started_at -= 10.0
        processor._process_gesture_logic(hand_with(fs))
        self.assertEqual(processor.state.current_mode, "sound")

    def test_open_hand_cancels_pending_mode(self):
        processor = make_processor()
        processor._process_gesture_logic(
            hand_with([False, True, False, False, False])
        )
        self.assertEqual(processor.state.pending_mode, "brightness")

        gesture, _ = processor._process_gesture_logic(
            hand_with([True, True, True, True, True])
        )
        self.assertIsNone(processor.state.pending_mode)
        self.assertEqual(gesture, "Ладонь")

    def test_pending_mode_times_out_when_gesture_lost(self):
        processor = make_processor()
        processor._process_gesture_logic(
            hand_with([False, True, False, False, False])
        )
        # Первый кадр без целевого жеста запускает таймаут
        processor._process_gesture_logic(hand_with([False, False, False, False, False]))
        self.assertEqual(processor.state.pending_mode, "brightness")

        # Имитируем истечение таймаута
        processor.state.pending_mismatch_at -= 10.0
        processor._process_gesture_logic(hand_with([False, False, False, False, False]))
        self.assertIsNone(processor.state.pending_mode)

    def test_pending_mode_times_out_when_hands_disappear(self):
        processor = make_processor()
        processor._process_gesture_logic(
            hand_with([False, True, False, False, False])
        )
        processor._process_gesture_logic({})
        self.assertEqual(processor.state.pending_mode, "brightness")

        processor.state.pending_mismatch_at -= 10.0
        processor._process_gesture_logic({})
        self.assertIsNone(processor.state.pending_mode)

    def test_two_fingers_exits_active_mode(self):
        processor = make_processor()
        processor.state.current_mode = "sound"
        processor.state.cooldown_until = 0.0

        gesture, _ = processor._process_gesture_logic(
            hand_with([False, True, True, False, False])
        )
        self.assertEqual(gesture, "2 пальца")
        self.assertIsNone(processor.state.current_mode)

    def test_action_and_object_hold_executes_command(self):
        processor = make_processor()
        processor.state.action_mode = True
        processor.state.selected_action = "открой"
        processor.state.cooldown_until = 0.0
        fs = [False, True, False, False, False]

        gesture, action = processor._process_gesture_logic(hand_with(fs))
        self.assertEqual(gesture, "1 палец вверх")
        self.assertIn("Удерживайте", action)
        self.assertTrue(processor.state.object_hold_active)

        processor.state.object_hold_started_at -= 10.0
        gesture, action = processor._process_gesture_logic(hand_with(fs))
        self.assertEqual(gesture, "Открой браузер")
        self.assertEqual(action, "Выполнено!")
        self.assertFalse(processor.state.action_mode)

    def test_two_fingers_selects_explorer_in_action_mode(self):
        processor = make_processor()
        processor.state.action_mode = True
        processor.state.selected_action = "открой"
        fs = [False, True, True, False, False]

        gesture, action = processor._process_gesture_logic(hand_with(fs))
        self.assertEqual(gesture, "2 пальца (указательный+средний)")
        self.assertEqual(processor.state.object_hold_key, "two_fingers_explorer")
        self.assertTrue(processor.state.action_mode)

        processor.state.object_hold_started_at -= 10.0
        gesture, action = processor._process_gesture_logic(hand_with(fs))
        self.assertEqual(gesture, "Открой проводник")
        self.assertFalse(processor.state.action_mode)

    def test_open_hand_exits_action_mode(self):
        processor = make_processor()
        processor.state.action_mode = True
        processor.state.selected_action = "открой"

        gesture, action = processor._process_gesture_logic(
            hand_with([True, True, True, True, True])
        )
        self.assertEqual(gesture, "Ладонь")
        self.assertFalse(processor.state.action_mode)

    def test_command_can_repeat_after_cooldown(self):
        processor = make_processor()
        thread = Mock()
        processor.thread = thread

        for _ in range(2):
            processor.state.action_mode = True
            processor.state.selected_action = "открой"
            processor.state.cooldown_until = 0.0
            fs = [False, True, False, False, False]
            processor._process_gesture_logic(hand_with(fs))
            processor.state.object_hold_started_at -= 10.0
            processor._process_gesture_logic(hand_with(fs))

        self.assertEqual(thread.command_ready.emit.call_count, 2)
        self.assertEqual(thread.command_ready.emit.call_args_list[0].args[0], "Открой браузер")

    def test_hold_seconds_supports_legacy_hold_frames(self):
        processor = make_processor()
        self.assertAlmostEqual(processor._hold_seconds({"hold_frames": 45}), 1.5)
        self.assertAlmostEqual(processor._hold_seconds({"hold_seconds": 2.0}), 2.0)
        self.assertAlmostEqual(processor._hold_seconds({}, 1.2), 1.2)


class EffectThrottlingTests(unittest.TestCase):
    def test_brightness_is_throttled_and_has_dead_zone(self):
        processor = make_processor()
        sbc_mock = Mock()
        with patch.object(gestures, "sbc", sbc_mock, create=True):
            processor._apply_brightness(50)
            processor._apply_brightness(50)  # без изменений
            processor._apply_brightness(51)  # меньше дед-зоны (2%)
            self.assertEqual(sbc_mock.set_brightness.call_count, 1)

            processor._apply_brightness(55)
            self.assertEqual(sbc_mock.set_brightness.call_count, 2)

    def test_brightness_disabled_after_repeated_failures(self):
        processor = make_processor()
        sbc_mock = Mock()
        sbc_mock.set_brightness.side_effect = RuntimeError("fail")
        with patch.object(gestures, "sbc", sbc_mock, create=True):
            for value in (10, 20, 30, 40, 50):
                processor._apply_brightness(value)

        self.assertFalse(processor._brightness_enabled)


if __name__ == "__main__":
    unittest.main()
