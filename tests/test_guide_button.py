"""Botón central del mando: abre Big Mode o lo trae al frente, y Steam deja de usarlo (solo con Steam cerrado)."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from omnia import big_mode, steam_guide

VDF = '"UserLocalConfigStore"\n{\n\t"Broadcast"\n\t{\n\t\t"1"\t\t"x"\n\t}\n\t"ControllerTypesUsed"\t\t"controller_xboxone,"\n%s}\n'


class GuideButtonTest(unittest.TestCase):
    def make(self, enabled=True, game=False, open_=False, focused=True):
        self.calls = []
        return big_mode.GuideButton(enabled=lambda: enabled, game_running=lambda: game,
                                    launch=lambda: self.calls.append("launch"),
                                    is_open=lambda: open_, focused=lambda: focused,
                                    focus=lambda: self.calls.append("focus") or True)

    def test_closed_opens_big_mode_once(self):
        g = self.make()
        self.assertTrue(g.consume("MODE", now=10.0))
        self.assertTrue(g.consume("MODE", now=10.5))          # mientras arranca no abre otra ventana
        self.assertTrue(g.consume("MODE", now=12.0))
        self.assertEqual(self.calls, ["launch", "launch"])

    def test_only_the_central_button(self):
        g = self.make()
        for key in ("A", "B", "START", "SELECT", "l"):
            self.assertFalse(g.consume(key, now=1.0))
        self.assertEqual(self.calls, [])

    def test_game_open_leaves_it_to_the_game(self):
        g = self.make(game=True)
        self.assertFalse(g.consume("MODE", now=1.0))
        self.assertEqual(self.calls, [])

    def test_disabled(self):
        self.assertFalse(self.make(enabled=False).consume("MODE", now=1.0))
        self.assertEqual(self.calls, [])

    def test_open_in_front_keeps_its_function(self):
        self.assertFalse(self.make(open_=True, focused=True).consume("MODE", now=1.0))
        self.assertFalse(self.make(open_=True, focused=None).consume("MODE", now=1.0))
        self.assertEqual(self.calls, [])

    def test_open_behind_is_brought_to_front(self):
        g = self.make(open_=True, focused=False)
        self.assertTrue(g.consume("MODE", now=1.0))
        self.assertEqual(self.calls, ["focus"])

    def test_hyprland_focus_and_title(self):
        seen = []

        def run(args, **kw):
            seen.append(args)
            out = '{"title": "Omnia BigMode"}' if args[1] == "activewindow" else "ok"
            return subprocess.CompletedProcess(args, 0, out, "")
        self.assertTrue(big_mode.focused(run))
        self.assertTrue(big_mode.focus(run))
        self.assertIn("hl.dsp.focus", seen[-1][2])

        def old_hypr(args, **kw):
            if args[1] == "dispatch" and args[2].startswith("hl."):
                return subprocess.CompletedProcess(args, 0, "error: lua", "")
            return subprocess.CompletedProcess(args, 0, "ok" if args[1] == "dispatch" else '{"title": "Dolphin"}', "")
        self.assertTrue(big_mode.focus(old_hypr))
        self.assertFalse(big_mode.focused(old_hypr))

        def no_hypr(args, **kw):
            raise FileNotFoundError
        self.assertIsNone(big_mode.focused(no_hypr))
        self.assertFalse(big_mode.focus(no_hypr))


class SteamGuideTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.proc = self.home / "proc"
        self.proc.mkdir()
        self.vdf = self.home / ".local/share/Steam/userdata/123/config/localconfig.vdf"
        self.vdf.parent.mkdir(parents=True)
        (self.home / ".steam").mkdir()
        (self.home / ".steam/steam").symlink_to(self.home / ".local/share/Steam")      # mismo Steam: no se cuenta dos veces
        self.guide = steam_guide.SteamGuide(self.home, self.home / "state/steam-guide.json", proc=str(self.proc))

    def tearDown(self):
        self.tmp.cleanup()

    def steam(self, running):
        pid = self.proc / "4242"
        if running:
            pid.mkdir(exist_ok=True)
            (pid / "comm").write_text("steam\n")
        elif pid.exists():
            (pid / "comm").unlink()
            pid.rmdir()

    def test_text_edits(self):
        absent = VDF % ""
        self.assertIsNone(steam_guide.read_value(absent))
        added = steam_guide.set_value(absent, "0")
        self.assertEqual(steam_guide.read_value(added), "0")
        self.assertTrue(added.endswith('\t"Controller_CheckGuideButton"\t\t"0"\n}\n'))
        self.assertEqual(steam_guide.set_value(added, None), absent)
        on = VDF % '\t"Controller_CheckGuideButton"\t\t"1"\n'
        self.assertEqual(steam_guide.set_value(on, "0"), VDF % '\t"Controller_CheckGuideButton"\t\t"0"\n')

    def test_waits_for_steam_to_close_then_restores(self):
        self.vdf.write_text(VDF % '\t"Controller_CheckGuideButton"\t\t"1"\n')
        self.assertEqual(len(steam_guide.localconfigs(self.home)), 1)
        self.steam(True)
        self.assertEqual(self.guide.sync(True), 0)
        self.assertTrue(self.guide.pending(True))
        self.steam(False)
        self.assertEqual(self.guide.sync(True), 1)
        self.assertEqual(steam_guide.read_value(self.vdf.read_text()), "0")
        self.assertFalse(self.guide.pending(True))
        self.assertEqual(self.guide.sync(True), 0)                 # ya hecho: no vuelve a escribir
        self.assertEqual(json.loads((self.home / "state/steam-guide.json").read_text()), {str(self.vdf): "1"})
        self.assertEqual(self.guide.sync(False), 1)                # se apagó en Omnia: vuelve a como estaba
        self.assertEqual(steam_guide.read_value(self.vdf.read_text()), "1")
        self.assertFalse(self.guide.pending(False))

    def test_already_off_is_left_alone(self):
        text = VDF % '\t"Controller_CheckGuideButton"\t\t"0"\n'
        self.vdf.write_text(text)
        self.assertEqual(self.guide.sync(True), 0)
        self.assertEqual(self.guide.sync(False), 0)
        self.assertEqual(self.vdf.read_text(), text)

    def test_absent_key_is_added_and_removed(self):
        self.vdf.write_text(VDF % "")
        self.assertEqual(self.guide.sync(True), 1)
        self.assertEqual(steam_guide.read_value(self.vdf.read_text()), "0")
        self.assertEqual(self.guide.sync(False), 1)
        self.assertEqual(self.vdf.read_text(), VDF % "")

    def test_enabled_default(self):
        self.assertTrue(steam_guide.enabled({}))
        self.assertTrue(steam_guide.enabled(None))
        self.assertFalse(steam_guide.enabled({"guide_button": False}))


if __name__ == "__main__":
    unittest.main()
