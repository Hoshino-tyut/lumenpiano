import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

import app_web
import runtime_paths as paths


class RuntimePathsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.cwd = self.root / "working"
        self.app = self.root / "portable"
        self.roaming = self.root / "roaming"
        self.user = self.roaming / "ShiguangPiano"
        self.enterContext(patch.object(Path, "cwd", return_value=self.cwd))
        self.enterContext(patch.dict(os.environ, APPDATA=str(self.roaming)))
        self.runtime = SimpleNamespace(frozen=True, _MEIPASS=str(self.app),
                                       executable=str(self.root / "player.exe"))
        self.enterContext(patch.object(paths, "sys", self.runtime))

    def font(self, root, name):
        path = root / "soundfonts" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        return path

    def test_dev_ignores_bundle_and_executable(self):
        self.runtime.frozen = False
        source = Path(paths.__file__).resolve().parent
        self.assertEqual(paths.app_root(), source)
        self.assertEqual(paths.web_ui_dir(), source / "web_ui")

    def test_frozen_bundle(self):
        self.assertEqual(paths.app_root(), self.app)
        self.assertEqual(paths.web_ui_dir(), self.app / "web_ui")

    def test_frozen_without_meipass(self):
        del self.runtime._MEIPASS
        self.assertEqual(paths.app_root(), self.root)
        self.assertEqual(paths.web_ui_dir(), self.root / "web_ui")

    def test_directory_priority(self):
        user = self.font(self.user, "GeneralUser.sf2")
        self.assertEqual(paths.find_default_soundfont(), user)
        local = self.font(self.cwd, "GeneralUser.sf2")
        self.assertEqual(paths.find_default_soundfont(), local)
        bundled = self.font(self.app, "Piano.sf2")
        self.assertEqual(paths.find_default_soundfont(), bundled)

    def test_generaluser_and_alphabetical_order(self):
        self.font(self.app, "Z.sf2")
        first = self.font(self.app, "a.SF2")
        self.assertEqual(paths.find_default_soundfont(), first)
        self.font(self.app, "GeneralUser Z.sf2")
        preferred = self.font(self.app, "generaluser A.SF2")
        self.assertEqual(paths.find_default_soundfont(), preferred)

    def test_missing_appdata_and_non_fonts(self):
        del os.environ["APPDATA"]
        self.font(self.user, "Unused.sf2")
        self.font(self.cwd, "Piano.sf2.bak")
        self.font(self.cwd, "folder.sf2/nested.sf2")
        self.assertIsNone(paths.find_default_soundfont())


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.discover = self.enterContext(patch.object(paths, "find_default_soundfont"))
        self.factory = self.enterContext(patch.object(app_web.synth, "create_audio_engine"))
        self.factory.return_value.backend_name = "tinysoundfont"

    def state(self, **kwargs):
        bridge = app_web.WebBridge(practice=Mock(), **kwargs)
        self.addCleanup(bridge.close)
        return bridge.get_state()

    def test_main_uses_resolved_ui_and_discovered_font(self):
        view = MagicMock()
        ui = Path(__file__).resolve().parent / "custom ui"
        self.discover.return_value = Path("GeneralUser.sf2")
        with patch.dict(sys.modules, webview=view), patch.object(paths, "web_ui_dir", return_value=ui), \
                patch.object(app_web.stats, "PracticeStats"):
            app_web.main()
        self.assertEqual(view.create_window.call_args.args[1], (ui / "index.html").as_uri())
        self.factory.assert_called_once_with(soundfont_path=self.discover.return_value)
        self.factory.return_value.close.assert_called_once()

    def test_discovered_font_displayed(self):
        self.discover.return_value = Path("soundfonts/琴.sf2")
        self.assertEqual(self.state()["soundfont"], "琴.sf2")

    def test_explicit_path_wins(self):
        self.assertEqual(self.state(soundfont_path="mine.sf2")["soundfont"], "mine.sf2")
        self.discover.assert_not_called()
        self.factory.assert_called_once_with(soundfont_path="mine.sf2")

    def test_injected_audio_skips_discovery(self):
        self.state(audio=Mock(backend_name="winmm"))
        self.discover.assert_not_called()
        self.factory.assert_not_called()

    def test_missing_or_unusable_font_falls_back(self):
        self.factory.return_value.backend_name = "winmm"
        for path in (None, Path("broken.sf2")):
            with self.subTest(path=path):
                self.discover.return_value = path
                state = self.state()
                self.factory.assert_called_with(soundfont_path=path)
                self.assertEqual(state["audio_backend"], "WinMM")
                self.assertEqual(state["soundfont"], "")


if __name__ == "__main__":
    unittest.main()
