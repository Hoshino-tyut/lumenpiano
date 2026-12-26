"""MusicXML (.musicxml / .xml / .mxl) scores to melodies.

Produces the same ``[(part_name, Melody)]`` structure as
``midi_import.load_tracks``. Time is normalised to 480 ticks per quarter note,
matching the conventional MIDI timeline used by the rest of the app.
"""
from fractions import Fraction
from io import BytesIO
from math import isfinite
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from midi_import import Melody

TICKS_PER_QUARTER = 480
STEP_SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
ZIP_MAGIC = b"PK\x03\x04"


def _local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _child(elem, name):
    for item in elem:
        if _local(item.tag) == name:
            return item
    return None


def _children(elem, name):
    return [item for item in elem if _local(item.tag) == name]


def _duration(elem):
    node = _child(elem, "duration")
    if node is None or node.text is None:
        return None
    try:
        value = int(node.text.strip())
    except ValueError as exc:
        raise ValueError("MusicXML 文件损坏：duration 不是整数。") from exc
    if value < 0:
        raise ValueError("MusicXML 文件损坏：duration 不能为负数。")
    return value


def _tick(quarters):
    return int(quarters * TICKS_PER_QUARTER + Fraction(1, 2))


def _read_plain_xml(data):
    return data


def _read_mxl(data):
    try:
        archive = zipfile.ZipFile(BytesIO(data))
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("压缩 MusicXML（.mxl）文件损坏或无法读取。") from exc
    with archive:
        names = archive.namelist()
        lookup = {name.lstrip("/"): name for name in names}
        lower = {key.lower(): name for key, name in lookup.items()}
        main_name = None
        container_name = lookup.get("META-INF/container.xml") or lower.get(
            "meta-inf/container.xml"
        )
        if container_name is not None:
            try:
                container = ET.fromstring(archive.read(container_name))
            except (ET.ParseError, KeyError, OSError, zipfile.BadZipFile) as exc:
                raise ValueError("压缩 MusicXML 的 container.xml 损坏。") from exc
            if _local(container.tag) != "container":
                raise ValueError("压缩 MusicXML 的 container.xml 格式无效。")
            candidates = []
            for rootfile in container.iter():
                if _local(rootfile.tag) != "rootfile":
                    continue
                full_path = (rootfile.get("full-path") or "").strip()
                if not full_path:
                    continue
                media = (rootfile.get("media-type") or "").strip().lower()
                candidates.append((media != "application/vnd.recordare.musicxml+xml", full_path))
            candidates.sort(key=lambda pair: pair[0])
            for _, full_path in candidates:
                key = full_path.lstrip("/")
                main_name = lookup.get(key) or lower.get(key.lower())
                if main_name is not None:
                    break
            if main_name is None:
                raise ValueError("压缩包内未找到 container.xml 指定的乐谱主文件。")
        else:
            for name in names:
                lower_name = name.lower()
                if lower_name.startswith("meta-inf/"):
                    continue
                if lower_name.endswith((".musicxml", ".xml")):
                    main_name = name
                    break
            if main_name is None:
                raise ValueError("压缩包内未找到 MusicXML 乐谱文件。")
        try:
            return archive.read(main_name)
        except (KeyError, OSError, zipfile.BadZipFile) as exc:
            raise ValueError("压缩包内的乐谱文件损坏或无法读取。") from exc


def _parse_xml(data):
    if not data.strip():
        raise ValueError("MusicXML 文件为空。")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError("MusicXML 文件损坏或不是有效的 XML。") from exc
    tag = _local(root.tag)
    if tag == "score-timewise":
        raise ValueError("暂不支持 score-timewise 格式的 MusicXML，请导出为 score-partwise。")
    if tag != "score-partwise":
        raise ValueError("不是 MusicXML 乐谱文件（缺少 score-partwise 根节点）。")
    return root


def _part_names(root):
    names = {}
    for part_list in _children(root, "part-list"):
        for score_part in _children(part_list, "score-part"):
            part_id = score_part.get("id") or ""
            node = _child(score_part, "part-name")
            text = " ".join((node.text or "").split()) if node is not None else ""
            names[part_id] = text[:48]
    return names


def _parse_part(part):
    line = {}
    tempo_map = {}
    divisions = 1
    cursor = Fraction(0)
    last_start = Fraction(0)
    for measure in _children(part, "measure"):
        for item in measure:
            name = _local(item.tag)
            if name == "attributes":
                node = _child(item, "divisions")
                if node is not None and node.text and node.text.strip():
                    try:
                        value = int(node.text.strip())
                    except ValueError as exc:
                        raise ValueError("MusicXML 文件损坏：divisions 不是整数。") from exc
                    if value <= 0:
                        raise ValueError("MusicXML 文件损坏：divisions 必须大于 0。")
                    divisions = value
            elif name in ("sound", "direction"):
                sounds = [item] if name == "sound" else _children(item, "sound")
                for sound in sounds:
                    try:
                        bpm = float(sound.get("tempo", "0"))
                    except ValueError:
                        continue
                    if bpm > 0 and isfinite(bpm):
                        tempo = 60_000_000 / bpm
                        if isfinite(tempo) and round(tempo) > 0:
                            tempo_map[_tick(cursor)] = round(tempo)
            elif name == "backup":
                value = _duration(item) or 0
                cursor = max(Fraction(0), cursor - Fraction(value, divisions))
            elif name == "forward":
                value = _duration(item) or 0
                cursor += Fraction(value, divisions)
            elif name == "note":
                if _child(item, "grace") is not None:
                    continue
                value = _duration(item)
                duration = Fraction(value, divisions) if value is not None else Fraction(0)
                is_chord = _child(item, "chord") is not None
                if is_chord:
                    start = last_start
                else:
                    start = cursor
                    cursor += duration
                last_start = start
                if _child(item, "rest") is not None:
                    continue
                pitch = _child(item, "pitch")
                if pitch is None:
                    continue
                step_node = _child(pitch, "step")
                octave_node = _child(pitch, "octave")
                if step_node is None or octave_node is None:
                    raise ValueError("MusicXML 文件损坏：音高缺少 step 或 octave。")
                step = (step_node.text or "").strip().upper()
                if step not in STEP_SEMITONES:
                    raise ValueError("MusicXML 文件损坏：无效的音名 step。")
                try:
                    octave = int((octave_node.text or "").strip())
                except ValueError as exc:
                    raise ValueError("MusicXML 文件损坏：octave 不是整数。") from exc
                alter = 0
                alter_node = _child(pitch, "alter")
                if alter_node is not None and alter_node.text and alter_node.text.strip():
                    try:
                        alter = int(round(float(alter_node.text.strip())))
                    except ValueError as exc:
                        raise ValueError("MusicXML 文件损坏：alter 不是数字。") from exc
                midi = max(0, min(127, (octave + 1) * 12 + STEP_SEMITONES[step] + alter))
                line.setdefault(_tick(start), set()).add(midi)
    if not line:
        return None
    return Melody(line, synchronous=True, ticks_per_beat=TICKS_PER_QUARTER,
                  tempo_map=tempo_map)


def load_musicxml_tracks(path):
    """Load a MusicXML score and return ``[(part_name, Melody)]``.

    Supports plain ``.musicxml`` / ``.xml`` files and compressed ``.mxl``
    archives (locating the main score via ``META-INF/container.xml``).
    Empty parts and rests are skipped; chords are merged onto one tick.
    Raises ``ValueError`` for empty, corrupt or non-MusicXML input.
    """
    source = Path(path)
    try:
        data = source.read_bytes()
    except OSError as exc:
        raise ValueError("无法读取 MusicXML 文件。") from exc
    if not data.strip():
        raise ValueError("MusicXML 文件为空。")
    if source.suffix.lower() == ".mxl" or data.startswith(ZIP_MAGIC):
        xml_data = _read_mxl(data)
    else:
        xml_data = _read_plain_xml(data)
    root = _parse_xml(xml_data)
    names = _part_names(root)
    result = []
    for index, part in enumerate(_children(root, "part"), 1):
        melody = _parse_part(part)
        if melody is None:
            continue
        part_id = part.get("id") or ""
        name = names.get(part_id) or f"声部 {index}"
        result.append((name, melody))
    if not result:
        raise ValueError("乐谱中没有可跟弹的音符。")
    return result
