import time
import unittest
from unittest.mock import Mock, patch

import mido

from midi_in import KEYS, NOTES, MidiInputListener, list_input_ports, pitch_to_key


class MidiInputTests(unittest.TestCase):
    @patch("midi_in.mido.get_input_names", return_value=["Keyboard A", "Keyboard B"])
    def test_lists_input_ports(self, get_input_names):
        self.assertEqual(list_input_ports(), ["Keyboard A", "Keyboard B"])
        get_input_names.assert_called_once_with()

    @patch("midi_in.mido.get_input_names", side_effect=RuntimeError("no driver"))
    def test_port_enumeration_failure_returns_empty_list(self, _get_input_names):
        self.assertEqual(list_input_ports(), [])

    @patch("midi_in.mido.open_input")
    @patch("midi_in.mido.get_input_names", return_value=["Keyboard A", "Keyboard B"])
    def test_automatically_opens_first_port(self, get_input_names, open_input):
        port = Mock()
        open_input.return_value = port
        listener = MidiInputListener(background=False)
        self.addCleanup(listener.close)

        get_input_names.assert_called_once_with()
        open_input.assert_called_once_with("Keyboard A")
        self.assertEqual(listener.port_name, "Keyboard A")

    @patch("midi_in.mido.open_input")
    def test_nonblocking_poll_parses_note_events(self, open_input):
        port = Mock()
        port.iter_pending.return_value = [
            mido.Message("note_on", note=60, velocity=90),
            mido.Message("note_off", note=60, velocity=0),
            mido.Message("note_on", note=64, velocity=0),
            mido.Message("control_change", control=1, value=10),
        ]
        open_input.return_value = port

        listener = MidiInputListener("Keyboard A", background=False)
        self.addCleanup(listener.close)
        self.assertEqual(
            listener.poll(),
            [(pitch_to_key(60), True), (pitch_to_key(60), False),
             (pitch_to_key(64), False)],
        )
        port.iter_pending.assert_called_once_with()

    @patch("midi_in.mido.open_input")
    def test_background_listener_queues_pending_events(self, open_input):
        port = Mock()
        port.iter_pending.side_effect = [
            [mido.Message("note_on", note=60, velocity=1)],
            [],
        ]
        open_input.return_value = port

        listener = MidiInputListener("Keyboard A")
        self.addCleanup(listener.close)
        deadline = time.monotonic() + 1
        events = []
        while not events and time.monotonic() < deadline:
            events = listener.poll()
            time.sleep(0.01)
        self.assertEqual(events, [(pitch_to_key(60), True)])

    def test_pitch_mapping_folds_octaves_and_selects_nearest_white_key(self):
        self.assertEqual(len(KEYS), 26)
        self.assertEqual(len(NOTES), 26)
        self.assertEqual(pitch_to_key(48), KEYS[0])
        self.assertEqual(pitch_to_key(49), KEYS[0])
        self.assertEqual(pitch_to_key(91), KEYS[-1])
        self.assertEqual(pitch_to_key(120), pitch_to_key(84))
        self.assertEqual(pitch_to_key(0), KEYS[0])
        self.assertEqual(pitch_to_key(51, keys="ab", notes=[50, 62]), "a")

    @patch("midi_in.mido.open_input")
    def test_close_closes_port_and_is_safe_without_port(self, open_input):
        port = Mock()
        open_input.return_value = port
        listener = MidiInputListener("Keyboard A", background=False)
        listener.close()
        listener.close()
        port.close.assert_called_once_with()
        self.assertIsNone(listener.port)

        open_input.reset_mock()
        with patch("midi_in.mido.get_input_names", return_value=[]):
            no_device = MidiInputListener()
        no_device.close()
        open_input.assert_not_called()


if __name__ == "__main__":
    unittest.main()
