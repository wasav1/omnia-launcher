import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("suite_uninstall", ROOT / "packaging/suite/uninstall.py")
uninstall = importlib.util.module_from_spec(spec)
spec.loader.exec_module(uninstall)


class SuiteUninstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        env = {"HOME": tmp.name, "XDG_CONFIG_HOME": f"{tmp.name}/config", "XDG_CACHE_HOME": f"{tmp.name}/cache",
               "XDG_DATA_HOME": f"{tmp.name}/data", "XDG_RUNTIME_DIR": f"{tmp.name}/run"}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)
        for path in ("config/omnia/config.json", "cache/omnia/art.bin", "data/omnia/art/a.png",
                     "data/omnia/otro/archivo", "config/dms/plugins/omnia-panel/plugin.json", "Juegos/juego.bin"):
            (self.home / path).parent.mkdir(parents=True, exist_ok=True)
            (self.home / path).write_text("{}")

    def run_level(self, level, pacman_code=0):
        def fake(argv, **_):
            code = pacman_code if "/usr/bin/pkexec" in argv else 0
            return mock.Mock(returncode=code)
        with mock.patch.object(uninstall.subprocess, "run", side_effect=fake), \
             mock.patch.object(uninstall.os, "geteuid", return_value=1000):
            return uninstall.run(level)

    def exists(self, path):
        return (self.home / path).exists()

    def test_levels_keep_what_they_promise(self):
        for level, cache, config in ((0, True, True), (1, False, True), (2, False, False)):
            with self.subTest(level=level):
                self.assertEqual(self.run_level(level), 0)
                self.assertEqual(self.exists("cache/omnia"), cache)
                self.assertEqual(self.exists("config/omnia"), config)
                self.assertFalse(self.exists("config/dms/plugins/omnia-panel"))
                self.assertTrue(self.exists("Juegos/juego.bin"))
                self.assertTrue(self.exists("data/omnia/otro/archivo"))

    def test_cancelled_authorization_changes_nothing(self):
        self.assertEqual(self.run_level(2, pacman_code=126), 126)
        for path in ("config/omnia", "cache/omnia", "config/dms/plugins/omnia-panel"):
            self.assertTrue(self.exists(path))

    def test_games_inside_a_target_stop_everything(self):
        (self.home / "config/omnia/config.json").write_text(
            json.dumps({"install_root": str(self.home / "cache/omnia/juegos")}))
        with self.assertRaises(ValueError):
            self.run_level(1)
        self.assertTrue(self.exists("cache/omnia/art.bin"))


if __name__ == "__main__":
    unittest.main()
