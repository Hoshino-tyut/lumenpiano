"""Finger-number suggestions for LumenPiano's white-key keyboard."""

from collections.abc import Iterable
import re

from hand_colors import LEFT_KEYS, RIGHT_KEYS

KEYS = "ZXCVBNMASDFGHJKLQWERTYUIOP"


def _hand_name(hand):
    if not isinstance(hand, str) or hand.lower() not in ("left", "right"):
        raise ValueError("hand must be 'left' or 'right'")
    return hand.lower()


def _position(value):
    """Resolve a piano key index, key letter, MIDI pitch, or note name."""
    if isinstance(value, bool):
        raise ValueError(f"invalid pitch or key index: {value!r}")
    if isinstance(value, int):
        if 0 <= value < len(KEYS):
            return value
        octave, semitone = divmod(value, 12)
        midi_letters = {
            0: ("C", 0), 1: ("C", 0.5), 2: ("D", 0),
            3: ("D", 0.5), 4: ("E", 0), 5: ("F", 0),
            6: ("F", 0.5), 7: ("G", 0), 8: ("G", 0.5),
            9: ("A", 0), 10: ("A", 0.5), 11: ("B", 0),
        }
        letter, accidental = midi_letters[semitone]
        return (octave - 1) * 7 + "CDEFGAB".index(letter) + accidental
    if not isinstance(value, str):
        raise ValueError(f"invalid pitch or key index: {value!r}")

    key = value.upper()
    if len(key) == 1 and key in KEYS:
        return KEYS.index(key)
    if value.isdecimal():
        return int(value)

    match = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d+)", value.strip())
    if match:
        letter, accidental, octave = match.groups()
        return int(octave) * 7 + "CDEFGAB".index(letter.upper()) + {
            "#": 0.5, "b": -0.5, "": 0
        }[accidental]
    raise ValueError(f"invalid pitch or key index: {value!r}")


def _finger_direction(hand, pitch_direction):
    return pitch_direction if hand == "right" else -pitch_direction


def assign_hand_fingering(indices, hand="right"):
    """Assign 1–5 fingers to a one-hand sequence of key indices or pitches."""
    hand = _hand_name(hand)
    positions = [_position(value) for value in indices]
    if not positions:
        return []

    direction = next(
        (1 if later > earlier else -1
         for earlier, later in zip(positions, positions[1:])
         if later != earlier),
        1 if hand == "right" else -1,
    )
    fingers = [1 if _finger_direction(hand, direction) > 0 else 5]

    for previous, current in zip(positions, positions[1:]):
        delta = current - previous
        if delta == 0:
            fingers.append(fingers[-1])
            continue

        finger_direction = _finger_direction(hand, 1 if delta > 0 else -1)
        steps = max(1, min(round(abs(delta)), 4))
        candidate = fingers[-1] + finger_direction * steps
        if candidate > 5:
            candidate = 1 + (candidate - 6) % 5
        elif candidate < 1:
            candidate = 5 - (1 - candidate - 1) % 5
        fingers.append(candidate)

    return fingers


def assign_chord_fingering(indices, hand="right"):
    """Assign distinct, spread-out fingers to up to five chord tones."""
    hand = _hand_name(hand)
    positions = [_position(value) for value in indices]
    if len(positions) > 5:
        raise ValueError("a hand cannot assign distinct fingers to more than five notes")
    if not positions:
        return []
    if len(set(positions)) != len(positions):
        raise ValueError("chord pitches must be distinct")
    if positions != sorted(positions):
        raise ValueError("chord pitches must be sorted from low to high")

    count = len(positions)
    ascending = [1 + (4 * i + (count - 1) // 2) // (count - 1)
                 for i in range(count)] if count > 1 else [1]
    return ascending if hand == "right" else ascending[::-1]


def format_fingering(step_keys, keys=KEYS):
    """Return ``{keyboard_key: finger}`` for the notes in a simultaneous step."""
    key_order = tuple(keys)
    key_to_index = {key: i for i, key in enumerate(key_order)}

    if isinstance(step_keys, str):
        selected = list(step_keys.replace(" ", "").upper())
    elif isinstance(step_keys, Iterable):
        selected = list(step_keys)
    else:
        raise TypeError("step_keys must be a string or iterable of keys")

    normalized = []
    for key in selected:
        if isinstance(key, int) and not isinstance(key, bool):
            if key < 0 or key >= len(key_order):
                raise ValueError(f"key index out of range: {key}")
            normalized.append(key_order[key])
        elif isinstance(key, str) and len(key) == 1 and key.upper() in key_to_index:
            normalized.append(key.upper())
        else:
            raise ValueError(f"unknown keyboard key: {key!r}")

    result = {}
    for hand, zone in (("left", LEFT_KEYS), ("right", RIGHT_KEYS)):
        hand_keys = sorted(
            {key for key in normalized if key in zone},
            key=key_to_index.__getitem__,
        )
        if hand_keys:
            fingers = assign_chord_fingering(
                [key_to_index[key] for key in hand_keys], hand=hand
            )
            result.update(zip(hand_keys, fingers))
    return result
