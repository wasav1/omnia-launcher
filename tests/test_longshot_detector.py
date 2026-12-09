"""Instalación del lanzador de Longshot: una entrada por perfil con su juego compilado."""
import json
import tempfile
import unittest
from pathlib import Path

from omnia.games.longshot import LongshotDetector


class LongshotInstall(unittest.TestCase):
    def test_profile_with_built_game(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        detector = LongshotDetector(root)
        self.assertEqual(detector.detect(), [])
        (root / "profiles/default").mkdir(parents=True)
        (root / "profiles/default/profile.json").write_text(json.dumps({"version": "abc123"}))
        home = root / "versions/abc123"
        (home / "builds/default").mkdir(parents=True)
        (home / "Longshot.x86_64").write_text("#!/bin/sh\n")
        (home / "Longshot.x86_64").chmod(0o755)
        self.assertEqual(detector.detect(), [])                     # sin compilar todavía
        (home / "builds/default/longshot-game").write_text("x")
        [game] = detector.detect()
        port = game["ports"][0]
        self.assertEqual((game["id"], game["platform"], game["auto"]), ("longshot-default", "sw2", "longshot"))
        self.assertEqual(port["launch"][1:4], ["play", "--profile", str(root / "profiles/default")])
        self.assertTrue(port["saves"]["glob"].endswith("profiles/default/saves/save/*/slot_*"))
