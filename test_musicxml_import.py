import os
import tempfile
import unittest
import zipfile

from musicxml_import import load_musicxml_tracks


MINIMAL_SCORE = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="4.0">
  <part-list>
    <score-part id="P1"><part-name>右手</part-name></score-part>
  </part-list>
  <part id="P1">
    <measure number="1">
      <attributes><divisions>1</divisions></attributes>
      <note><rest/><duration>1</duration></note>
      <note>
        <pitch><step>C</step><octave>4</octave></pitch>
        <duration>1</duration>
      </note>
      <note>
        <pitch><step>C</step><octave>4</octave></pitch>
        <duration>1</duration>
      </note>
      <note>
        <chord/>
        <pitch><step>E</step><octave>4</octave></pitch>
        <duration>1</duration>
      </note>
      <note>
        <chord/>
        <pitch><step>G</step><octave>4</octave></pitch>
        <duration>1</duration>
      </note>
      <note>
        <pitch><step>F</step><alter>1</alter><octave>4</octave></pitch>
        <duration>1</duration>
      </note>
      <note>
        <pitch><step>B</step><alter>-1</alter><octave>4</octave></pitch>
        <duration>1</duration>
      </note>
    </measure>
  </part>
</score-partwise>
"""

CONTAINER_XML = """<?xml version="1.0" encoding="UTF-8"?>
<container>
  <rootfiles>
    <rootfile full-path="scores/score.musicxml"
              media-type="application/vnd.recordare.musicxml+xml"/>
  </rootfiles>
</container>
"""


class MusicXmlImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.count = 0

    def save(self, text, suffix=".musicxml"):
        self.count += 1
        path = os.path.join(self.tmp.name, "case_{}{}".format(self.count, suffix))
        with open(path, "w", encoding="utf-8") as stream:
            stream.write(text)
        return path

    def save_mxl(self, xml_text=MINIMAL_SCORE, suffix=".mxl"):
        self.count += 1
        path = os.path.join(self.tmp.name, "case_{}{}".format(self.count, suffix))
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("META-INF/container.xml", CONTAINER_XML)
            archive.writestr("scores/score.musicxml", xml_text)
        return path

    def assert_minimal_score(self, tracks):
        self.assertEqual(len(tracks), 1)
        name, melody = tracks[0]
        self.assertEqual(name, "右手")
        self.assertEqual(melody.ticks, [480, 960, 1440, 1920])
        self.assertEqual(melody.groups, [(60,), (60, 64, 67), (66,), (70,)])
        self.assertEqual(list(melody), [60, 67, 66, 70])
        self.assertTrue(melody.synchronous)

    def test_plain_musicxml_notes_alter_chord_rest(self):
        self.assert_minimal_score(load_musicxml_tracks(self.save(MINIMAL_SCORE)))

    def test_plain_xml_extension(self):
        path = self.save(MINIMAL_SCORE, suffix=".xml")
        self.assert_minimal_score(load_musicxml_tracks(path))

    def test_mxl_archive_uses_container_rootfile(self):
        self.assert_minimal_score(load_musicxml_tracks(self.save_mxl()))

    def test_multiple_parts_and_fallback_part_name(self):
        score = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="4.0">
  <part-list>
    <score-part id="P1"><part-name>右手</part-name></score-part>
    <score-part id="P2"><part-name></part-name></score-part>
  </part-list>
  <part id="P1">
    <measure number="1">
      <attributes><divisions>2</divisions></attributes>
      <note><pitch><step>D</step><octave>4</octave></pitch><duration>2</duration></note>
    </measure>
  </part>
  <part id="P2">
    <measure number="1">
      <attributes><divisions>1</divisions></attributes>
      <note><rest/><duration>1</duration></note>
      <note><pitch><step>A</step><octave>4</octave></pitch><duration>1</duration></note>
    </measure>
  </part>
</score-partwise>
"""
        tracks = load_musicxml_tracks(self.save(score))
        self.assertEqual([name for name, _ in tracks], ["右手", "声部 2"])
        self.assertEqual(tracks[0][1].ticks, [0])
        self.assertEqual(tracks[0][1].groups, [(62,)])
        self.assertEqual(tracks[1][1].ticks, [480])
        self.assertEqual(tracks[1][1].groups, [(69,)])

    def test_empty_score_raises_value_error(self):
        empty = """<?xml version="1.0"?>
<score-partwise version="4.0"><part-list/></score-partwise>
"""
        with self.assertRaises(ValueError):
            load_musicxml_tracks(self.save(empty))

    def test_score_with_only_rests_raises_value_error(self):
        rests = """<?xml version="1.0"?>
<score-partwise version="4.0">
  <part-list><score-part id="P1"><part-name>Silent</part-name></score-part></part-list>
  <part id="P1">
    <measure number="1">
      <attributes><divisions>1</divisions></attributes>
      <note><rest/><duration>4</duration></note>
    </measure>
  </part>
</score-partwise>
"""
        with self.assertRaises(ValueError):
            load_musicxml_tracks(self.save(rests))

    def test_empty_file_raises_value_error(self):
        with self.assertRaises(ValueError):
            load_musicxml_tracks(self.save(""))

    def test_corrupt_xml_raises_value_error(self):
        with self.assertRaises(ValueError):
            load_musicxml_tracks(self.save("<score-partwise><part-list>"))

    def test_non_musicxml_raises_value_error(self):
        with self.assertRaises(ValueError):
            load_musicxml_tracks(self.save("<html><body>not music</body></html>"))

    def test_corrupt_mxl_raises_value_error(self):
        self.count += 1
        path = os.path.join(self.tmp.name, "broken_{}.mxl".format(self.count))
        with open(path, "wb") as stream:
            stream.write(b"PK\x03\x04not a real archive")
        with self.assertRaises(ValueError):
            load_musicxml_tracks(path)

    def test_mxl_missing_rootfile_raises_value_error(self):
        self.count += 1
        path = os.path.join(self.tmp.name, "missing_{}.mxl".format(self.count))
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("META-INF/container.xml", CONTAINER_XML)
        with self.assertRaises(ValueError):
            load_musicxml_tracks(path)


if __name__ == "__main__":
    unittest.main()
