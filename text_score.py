"""Parse keyboard letters or numbered notation in C major."""
import math
import re
import unicodedata

from catalog import KEYS


_PITCH = {key: 48 + 12 * (i // 7) + (0, 2, 4, 5, 7, 9, 11)[i % 7]
          for i, key in enumerate(KEYS)}
_LETTER = re.compile(r"\[[^\]]*\]|\([^)]*\)|[A-Z-]")
_NUMBER = re.compile(r"\([1-7]\)|[+-][1-7]|[1-7]['.]?")
_JIANPU = re.compile(r"\[[^\]]*\]|" + _NUMBER.pattern + r"|[0-]")


def _number_key(note):
    degree = int(note.strip("()+-'.")) - 1
    if note.startswith(("+", "(")) or note.endswith("'"):
        return KEYS[14 + degree]
    if note.startswith("-") or note.endswith("."):
        return KEYS[degree]
    return KEYS[7 + degree]


def parse_text_score(text, bpm=96) -> tuple[list[dict[str, int]], list[float], str]:
    """Return playable steps, seconds per step and the detected notation.

    A sign directly before a degree marks its octave. Standalone dashes
    and rests extend the preceding step, so leading rests have no effect.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("乐谱为空，请粘贴字母谱或数字简谱。")
    if (isinstance(bpm, bool) or not isinstance(bpm, (int, float))
            or not math.isfinite(bpm) or bpm <= 0):
        raise ValueError("速度 BPM 必须是正数。")

    score = unicodedata.normalize("NFKC", text).upper().replace("’", "'").replace("′", "'")
    score = re.sub(r"^\s*1\s*=\s*C", "", score)
    numbered = bool(re.search(r"[1-7]", score))
    steps, beats = [], []
    for match in (_JIANPU if numbered else _LETTER).finditer(score):
        token = match.group()
        if token in ("-", "0"):
            if beats:
                beats[-1] += 1
            continue
        if numbered:
            keys = map(_number_key, _NUMBER.findall(token))
        else:
            keys = re.findall(r"[A-Z]", token)
        step = {key: _PITCH[key] for key in keys}
        if step:
            steps.append(step)
            beats.append(1)
    if not steps:
        raise ValueError("未识别到音符，请输入字母 A–Z 或简谱数字 1–7。")
    return steps, [n * 60 / bpm for n in beats], "jianpu" if numbered else "letter"
