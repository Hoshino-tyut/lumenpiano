"""分级曲库。独立于练习界面，暂不接入 piano.py。

键位约定与 piano.py 相同。简单模式只用中排，困难模式用三排白键。
字母 E 是音名 G5，不是音名 E。音名 E4 在键 D 上，音名 E5 在键 Q 上。

    HOME  A  S  D  F  G  H  J  K  L
    音名  C4 D4 E4 F4 G4 A4 B4 C5 D5

    下排  Z  X  C  V  B  N  M     → C3 D3 E3 F3 G3 A3 B3
    上排  Q  W  E  R  T  Y  U  I  O  P
    音名  E5 F5 G5 A5 B5 C6 D6 E6 F6 G6

notes 不含空白时，每个字符是一颗按顺序弹的单音。
notes 含空白时，空白把曲目分成若干步，每步里的键同时按下。
带升号的片段要么整段移到白键上、音程不变，要么按 midi_import.map_keys
的等距规则折到较低的白键；后一种会在该曲目旁注明。
"""

HOME = "ASDFGHJKL"
KEYS = "ZXCVBNM" + HOME + "QWERTYUIOP"

LEVELS = (
    ("beginner", "入门"),
    ("intermediate", "进阶"),
    ("classic", "经典"),
)
FIELDS = ("id", "title", "level", "mode", "bpm", "notes")
BPM_MIN = 40
BPM_MAX = 200

_LABEL_BY_ID = dict(LEVELS)
_ID_BY_LABEL = {label: key for key, label in LEVELS}


def _entry(song_id, title, level, mode, bpm, notes):
    return {
        "id": song_id,
        "title": title,
        "level": level,
        "mode": mode,
        "bpm": bpm,
        "notes": notes,
    }


# 入门曲保持在九键内，只有《生日快乐》的高音用到上排。
# 进阶保留完整乐句。《送别》句尾的导音在 B3，《平安夜》句尾用到 E5、F5。
# 经典曲里，《小步舞曲》与《卡农》是整段移调后的原旋律；《致爱丽丝》保留
# 开篇音高，只把 D♯5、G♯4 折到较低的白键。
CATALOG = (
    _entry("twinkle", "小星星", "入门", "simple", 96,
           "AAGGHHGFFDDSSAGGFFDDSGGFFDDSAAGGHHGFFDDSSA"),
    _entry("ode", "欢乐颂", "入门", "simple", 80,
           "DDFGGFDSAASDDSSDDFGGFDSAASDSAA"),
    _entry("tigers", "两只老虎", "入门", "simple", 108,
           "ASDAASDADFGDFGGHGFDAGHGFDAAGAAGA"),
    _entry("mary", "玛丽有只小羊羔", "入门", "simple", 108,
           "DSASDDDSSSDGGDSASDDDDSSDSA"),
    _entry("london", "伦敦桥", "入门", "simple", 96,
           "GHGFDFGSDFDFGGHGFDFGSGDA"),
    _entry("birthday", "生日快乐", "入门", "hard", 96,
           "GGHGKJGGHGLKGGEQKJHWWQKLK"),
    _entry("jasmine", "茉莉花", "进阶", "simple", 72,
           "DDGHKKHGGHGDDGHKKHGGHGGGGDGHHGDSDGDSAASA"),
    # 西蒙与加芬克尔的旋律，从 E 多利亚下调大二度到 D 多利亚。
    _entry("scarborough", "斯卡布罗集市", "进阶", "simple", 72,
           "SSHHDFDSHKLKHJGHLLLKHHGFDSHGFDSAS"),
    _entry("farewell", "送别", "进阶", "hard", 72,
           "GDGKHKGGASDSAS"
           "GDGKJHKGGSDFMA"
           "HKKJHJKHJKHHGDAS"
           "GDGKJHKGGSDFMA"),
    _entry("silent-night", "平安夜", "进阶", "hard", 72,
           "GHGDGHGDLLJKKGHHKJHGHGDHHKJHGHGDLLWLJKQKGDGFSA"),
    # 佩措尔德《G 大调小步舞曲》前半第一段，下移纯五度到 C 大调。
    _entry("minuet", "小步舞曲 · 主题", "经典", "hard", 108,
           "GASDFGAHFGHJKFGFDSDFDSAMASDADS"),
    # 帕赫贝尔《D 大调卡农》的旋律，下移大二度到 C 大调。
    _entry("canon", "卡农 · 旋律片段", "经典", "hard", 72,
           "QLKJHGHJKJHGFDFSKQEWQKQL"),
    # 同一首卡农的和弦进行：C G Am Em F C F G，根音位置。
    _entry("canon-chords", "卡农 · 和弦进行", "经典", "hard", 72,
           "ADG GJL HKQ DGJ FHK ADG FHK GJL"),
    # 开篇原谱是 E5 D♯5 E5 D♯5 … 与 G♯4。等距时取较低白键：D♯5→D5，G♯4→G4。
    _entry("elise", "致爱丽丝 · 开篇", "经典", "hard", 108,
           "QLQLQJLKHADHJDGJKQLQLQJLKHADHJDKJH"),
)

# 各内置曲目每一步的真实拍长（单位：四分音符拍），长度与对应 notes 步数严格一致。
BEATS = {
    "twinkle": (
        1,1,1,1,1,1,2, 1,1,1,1,1,1,2,
        1,1,1,1,1,1,2, 1,1,1,1,1,1,2,
        1,1,1,1,1,1,2, 1,1,1,1,1,1,2,
    ),
    "ode": (
        1,1,1,1,1,1,1,1, 1,1,1,1,1.5,0.5,2,
        1,1,1,1,1,1,1,1, 1,1,1,1,1.5,0.5,2,
    ),
    "tigers": (
        1,1,1,1, 1,1,1,1, 1,1,2, 1,1,2,
        0.5,0.5,0.5,0.5,1,1, 0.5,0.5,0.5,0.5,1,1,
        1,1,2, 1,1,2,
    ),
    "mary": (
        1.5,0.5,1,1, 1,1,2, 1,1,2, 1,1,2,
        1.5,0.5,1,1, 1,1,1,1, 1,1,1,1, 2,
    ),
    "london": (
        1.5,0.5,1,1, 1,1,2, 1,1,2, 1,1,2,
        1.5,0.5,1,1, 1,1,2, 2,2,1,3,
    ),
    "birthday": (
        0.75,0.25,1,1,1,2,
        0.75,0.25,1,1,1,2,
        0.75,0.25,1,1,1,1,2,
        0.75,0.25,1,1,1,2,
    ),
    "jasmine": (
        1,0.5,0.5,0.5,0.5,0.5,0.5,1,0.5,0.5,2,
        1,0.5,0.5,0.5,0.5,0.5,0.5,1,0.5,0.5,2,
        1,1,1,0.5,0.5,1,0.5,0.5,1,0.5,0.5,0.5,0.5,1,0.5,0.5,1,2,
    ),
    "scarborough": (
        2,1,1.5,0.5,1,1,1,2,
        1,1,1,1,1,1,1,2,
        2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,2,
    ),
    "farewell": (
        1,0.5,0.5,2, 1,1,2, 0.5,0.5,1,1, 0.5,0.5,2,
        1,0.5,0.5,1.5,0.5, 1,1,2, 0.5,0.5,1,1.5,0.5,2,
        1,1,2, 0.5,0.5,0.5,0.5,2, 0.5,0.5,0.5,0.5,0.5,0.5,0.5,2,
        1,0.5,0.5,1.5,0.5, 1,1,2, 0.5,0.5,1,1.5,0.5,2,
    ),
    "silent-night": (
        1.5,0.5,1,3, 1.5,0.5,1,3, 2,1,3, 2,1,3,
        2,1,1.5,0.5,1,1.5,0.5,1,3,
        2,1,1.5,0.5,1,1.5,0.5,1,3,
        2,1,1.5,0.5,1,2,1,2,0.5,0.5,1,1,1,3,
    ),
    "minuet": (
        1,0.5,0.5,0.5,0.5, 1,1,1, 1,0.5,0.5,0.5,0.5, 1,1,1,
        1,0.5,0.5,0.5,0.5, 1,0.5,0.5,0.5,0.5, 1,1,1,2,
    ),
    "canon": (
        2,2,2,2, 2,2,2,2,
        0.5,0.5,0.5,0.5, 0.5,0.5,0.5,0.5,
        0.5,0.5,0.5,0.5, 0.5,0.5,0.5,1.5,
    ),
    "canon-chords": (2,2,2,2, 2,2,2,2),
    "elise": (
        0.5,0.5,0.5,0.5,0.5,0.5,0.5,0.5,1.5,
        0.5,0.5,0.5,1.5, 0.5,0.5,0.5,1.5,
        0.5,0.5,0.5,0.5,0.5,0.5,0.5,0.5,1.5,
        0.5,0.5,0.5,1.5, 0.5,0.5,0.5,2,
    ),
}


def song_delays(song):
    """返回曲目每一步的真实秒数间隔（基于 BEATS 与 BPM）。"""
    steps = _steps(song["notes"])
    beat_sec = 60.0 / max(1, song.get("bpm", 80))
    beats = BEATS.get(song.get("id"))
    if beats and len(beats) == len(steps):
        return [b * beat_sec for b in beats]
    return [beat_sec] * len(steps)


def list_levels():
    """按教学顺序返回难度。每项含 id 与中文 label。"""
    return [{"id": key, "label": label} for key, label in LEVELS]


def _label(level):
    if level in _LABEL_BY_ID:
        return _LABEL_BY_ID[level]
    if level in _ID_BY_LABEL:
        return level
    raise ValueError(f"未知难度：{level}")


def songs_by_level(level=None):
    """返回曲目副本。level 可省略，也可传难度 id 或中文标签。"""
    if level is None:
        rows = CATALOG
    else:
        label = _label(level)
        rows = [song for song in CATALOG if song["level"] == label]
    return [{field: song[field] for field in FIELDS} for song in rows]


def _steps(notes):
    if any(ch.isspace() for ch in notes):
        return notes.split(" ")
    return list(notes)


def _song_errors(song, index, seen):
    where = f"第 {index + 1} 首"
    if not isinstance(song, dict):
        return [f"{where}不是曲目条目"]
    title = song.get("title")
    if isinstance(title, str) and title.strip():
        where = title
    errors = []
    for field in FIELDS:
        if field not in song:
            errors.append(f"{where}缺少 {field}")
    if errors:
        return errors
    song_id = song["id"]
    if not isinstance(song_id, str) or not song_id.strip():
        errors.append(f"{where}的 id 为空")
    elif song_id in seen:
        errors.append(f"{where}的 id 重复：{song_id}")
    else:
        seen.add(song_id)
    if not isinstance(song["title"], str) or not song["title"].strip():
        errors.append(f"{where}的曲名为空")
    if song["level"] not in _ID_BY_LABEL:
        errors.append(f"{where}的难度无法识别")
    mode = song["mode"]
    if mode not in ("simple", "hard"):
        errors.append(f"{where}的模式必须是 simple 或 hard")
        allowed = set()
    else:
        allowed = set(HOME if mode == "simple" else KEYS)
    bpm = song["bpm"]
    if type(bpm) is not int or not BPM_MIN <= bpm <= BPM_MAX:
        errors.append(f"{where}的 BPM 应在 {BPM_MIN} 到 {BPM_MAX} 之间")
    notes = song["notes"]
    if not isinstance(notes, str) or not notes.strip():
        errors.append(f"{where}没有音符")
        return errors
    for step in _steps(notes):
        if not step:
            errors.append(f"{where}含有空的和弦")
            continue
        bad = [ch for ch in step if ch not in allowed]
        if bad:
            errors.append(f"{where}含有当前模式不能弹的键：{''.join(bad)}")
        elif len(step) != len(set(step)):
            errors.append(f"{where}的和弦重复按了同一个键：{step}")
    return errors


def validate_catalog(songs=None):
    """校验曲目。通过时返回 True，否则抛出 ValueError。

    不传 songs 时校验内置曲库，并要求至少 10 首、每个难度至少 3 首。
    """
    builtin = songs is None
    rows = CATALOG if builtin else songs
    if isinstance(rows, (str, bytes)) or not hasattr(rows, "__iter__"):
        raise ValueError("曲目列表必须是序列")
    errors = []
    seen = set()
    counts = {label: 0 for _, label in LEVELS} if builtin else None
    for index, song in enumerate(rows):
        errors.extend(_song_errors(song, index, seen))
        if counts is not None and isinstance(song, dict) and song.get("level") in counts:
            counts[song["level"]] += 1
    if builtin:
        if len(seen) < 10:
            errors.append("内置曲目少于 10 首")
        for _, label in LEVELS:
            if counts[label] < 3:
                errors.append(f"{label}曲目少于 3 首")
    if errors:
        raise ValueError("；".join(errors))
    return True
