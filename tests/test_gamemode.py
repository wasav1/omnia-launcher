import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from omnia import gamemode
from omnia.gamemode import Freezer, GameMode, proc_info, settings


def espera(cond, t=3.0):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


class Procesos(unittest.TestCase):
    """Procesos reales con nombres de clientes de descargas."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.procs = []
        self.addCleanup(self.limpia)
        self.fz = Freezer(self.tmp / "gm.json")

    def limpia(self):
        for p in self.procs:
            with contextlib.suppress(ProcessLookupError):
                p.send_signal(signal.SIGCONT)
                p.kill()
            p.wait(3)

    def lanza(self, nombre):
        # Una copia renombrada de sleep falla si coreutils usa un binario multicall.
        program = """
import ctypes
import sys
import time

libc = ctypes.CDLL(None, use_errno=True)
if libc.prctl(15, ctypes.c_char_p(sys.argv[1].encode()), 0, 0, 0) != 0:  # PR_SET_NAME
    raise OSError(ctypes.get_errno(), "PR_SET_NAME")
time.sleep(300)
"""
        p = subprocess.Popen([sys.executable, "-c", program, nombre])
        self.procs.append(p)
        self.assertTrue(espera(lambda: (proc_info(p.pid) or ("",))[0] == nombre[:15]))
        return p

    def estado(self, p):
        return proc_info(p.pid)[1]

    def test_congela_por_nombre_exacto_y_reanuda(self):
        a, otro = self.lanza("omn-dl"), self.lanza("omn-dl-no")
        frozen = self.fz.freeze(["omn-dl"])
        self.assertEqual([pid for pid, _ in frozen], [a.pid])
        self.assertTrue(espera(lambda: self.estado(a) == "T"))
        self.assertNotEqual(self.estado(otro), "T")                       # nombre parecido: no se toca
        self.assertEqual(self.fz.resume(), 1)
        self.assertTrue(espera(lambda: self.estado(a) != "T"))
        self.assertFalse(self.fz.state_file.exists())

    def test_no_toca_lo_que_ya_estaba_detenido(self):
        a = self.lanza("omn-qb")
        os.kill(a.pid, signal.SIGSTOP)
        self.assertTrue(espera(lambda: self.estado(a) == "T"))
        self.assertEqual(self.fz.freeze(["omn-qb"]), [])             # lo paró el usuario: no es nuestro
        self.assertEqual(self.fz.resume(), 0)
        self.assertEqual(self.estado(a), "T")

    def test_recupera_tras_una_caida(self):
        a = self.lanza("omn-dl")
        self.fz.freeze(["omn-dl"])
        self.assertTrue(espera(lambda: self.estado(a) == "T"))
        nuevo = Freezer(self.fz.state_file)                               # otro arranque del servicio, mismo archivo
        self.assertEqual(nuevo.resume(), 1)
        self.assertTrue(espera(lambda: self.estado(a) != "T"))

    def test_pid_reutilizado_no_se_reanuda(self):
        a = self.lanza("omn-dl")
        self.fz.freeze(["omn-dl"])
        estado = json.loads(self.fz.state_file.read_text())
        estado["frozen"][0][1] += 12345                                   # otra «hora de arranque»: otro proceso con ese pid
        self.fz.state_file.write_text(json.dumps(estado))
        os.kill(a.pid, signal.SIGSTOP)
        self.assertTrue(espera(lambda: self.estado(a) == "T"))
        self.assertEqual(self.fz.resume(), 0)
        self.assertEqual(self.estado(a), "T")                             # no se envió SIGCONT

    def test_sin_nombres_no_hace_nada(self):
        self.assertEqual(self.fz.freeze([]), [])
        self.assertFalse(self.fz.state_file.exists())

    def test_proc_info_con_nombres_raros(self):
        d = self.tmp / "proc" / "42"
        d.mkdir(parents=True)
        (d / "stat").write_text("42 (mi (app) raro) S 1 1 1 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 777 0 0 0\n")
        self.assertEqual(proc_info(42, str(self.tmp / "proc")), ("mi (app) raro", "S", 777))


class FakeFreezer:
    def __init__(self, n=2):
        self.n, self.calls = n, []
        self.state_file = Path("/nada")

    def freeze(self, names, extra=None):
        self.calls.append(("freeze", list(names)))
        return [(i, i) for i in range(self.n)]

    def resume(self):
        self.calls.append(("resume",))
        return self.n


class FakePower:
    def __init__(self, ok=True):
        self.ok, self.calls = ok, []

    def hold(self, profile):
        self.calls.append(("hold", profile))
        return self.ok

    def release(self):
        self.calls.append(("release",))


class Maquina(unittest.TestCase):
    def make(self, cfg=None, **kw):
        self.fz, self.pw = FakeFreezer(**kw), FakePower()
        return GameMode(cfg or {}, self.fz, self.pw, say=lambda *a: None)

    def test_entra_tras_dos_sondeos_y_sale_tras_tres(self):
        m = self.make()
        self.assertFalse(m.update(["Juego"]))                              # un solo sondeo: puede ser un lanzador
        self.assertTrue(m.update(["Juego"]))
        self.assertTrue(m.active)
        self.assertEqual(self.pw.calls, [("hold", "performance")])
        self.assertFalse(m.update([]))
        self.assertFalse(m.update([]))
        self.assertTrue(m.active)                                          # aún no: el juego pudo reiniciarse
        self.assertTrue(m.update([]))
        self.assertFalse(m.active)
        self.assertEqual(self.pw.calls[-1], ("release",))
        self.assertIn(("resume",), self.fz.calls)

    def test_un_reinicio_breve_del_juego_no_apaga_el_modo(self):
        m = self.make()
        m.update(["J"]); m.update(["J"])
        m.update([]); m.update([])
        m.update(["J"])                                                    # volvió antes del tercer sondeo
        m.update([]); m.update([])
        self.assertTrue(m.active)

    def test_desactivado_por_configuracion(self):
        m = self.make({"game_mode": {"enabled": False}})
        for _ in range(5):
            m.update(["J"])
        self.assertFalse(m.active)
        self.assertEqual((self.fz.calls, self.pw.calls), ([], []))

    def test_lista_y_perfil_configurables(self):
        m = self.make({"game_mode": {"freeze": ["miapp"], "profile": "power-saver"}})
        m.update(["J"]); m.update(["J"])
        self.assertEqual(self.fz.calls[0], ("freeze", ["miapp"]))
        self.assertEqual(self.pw.calls[0], ("hold", "power-saver"))
        self.assertEqual(settings({"game_mode": {"profile": "balanced"}})["profile"], "performance")   # no se puede retener

    def test_sin_cambios_de_perfil(self):
        m = self.make({"game_mode": {"profile": ""}})
        m.update(["J"]); m.update(["J"])
        self.assertTrue(m.active)
        self.assertEqual(self.pw.calls, [])

    def test_ajustes_nuevos_con_un_juego_abierto(self):
        m = self.make()
        m.update(["J"]); m.update(["J"])
        m.configure({"game_mode": {"profile": "power-saver"}})                 # cambia el perfil al momento
        self.assertEqual(self.pw.calls[-2:], [("release",), ("hold", "power-saver")])
        m.configure({"game_mode": {"enabled": False}})                         # apagado: sale del modo juego
        self.assertFalse(m.active)

    def test_sin_perfil_disponible_sigue_congelando(self):
        m = self.make()
        self.pw.ok = False
        m.update(["J"]); m.update(["J"])
        self.assertTrue(m.active)
        self.assertEqual(m.status()["profile"], "")                        # no miente: no se retuvo ningún perfil
        self.assertEqual(m.status()["frozen"], 2)

    def test_shutdown_suelta_todo(self):
        m = self.make()
        m.update(["J"]); m.update(["J"])
        m.shutdown()
        self.assertFalse(m.active)
        self.assertEqual(self.pw.calls[-1], ("release",))

    def test_fallo_al_congelar_reanuda_y_sigue(self):
        m = self.make()
        def roto(names, extra=None):
            raise RuntimeError("boom")
        m.freezer.freeze = roto
        m.update(["J"]); m.update(["J"])
        self.assertIn(("resume",), self.fz.calls)                          # lo parcial se deshace
        self.assertEqual(self.pw.calls[0], ("hold", "performance"))

    def test_configuracion_invalida_cae_a_los_valores_por_defecto(self):
        s = settings({"game_mode": {"freeze": "no-es-una-lista", "profile": "x", "otra": 1}})
        self.assertEqual(s["freeze"], gamemode.DEFAULTS["freeze"])
        self.assertNotIn("otra", s)


class ConApi(unittest.TestCase):
    def test_ajuste_del_modo_juego_y_gamemode_de_feral(self):
        from unittest import mock
        from omnia.api import Api, ApiError
        from omnia.store import Store
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        api = Api(Store(tmp / "cfg"), "t", [], scan_fn=lambda: [])
        self.addCleanup(api.httpd.server_close)
        seen = []
        api.gamemode = type("G", (), {"configure": lambda _self, cfg: seen.append(cfg["game_mode"])})()
        out = api.settings_game_mode({"_body": {"profile": "power-saver", "feral": True}})
        self.assertEqual(out["game_mode"]["profile"], "power-saver")
        self.assertEqual(seen[-1]["profile"], "power-saver")
        self.assertEqual(api.settings({})["game_mode"]["profile"], "power-saver")
        with mock.patch("shutil.which", return_value="/usr/bin/gamemoderun"):
            self.assertEqual(api._gamemode_env(), {"OMNIA_GAMEMODE": "1"})
            api.settings_game_mode({"_body": {"feral": False}})
            self.assertEqual(api._gamemode_env(), {})
        for bad in ({"profile": "balanced"}, {"enabled": "si"}, {}):
            with self.assertRaises(ApiError):
                api.settings_game_mode({"_body": bad})

    def test_el_lanzador_envuelve_con_gamemoderun(self):
        from unittest import mock
        from omnia import launcher
        with mock.patch("shutil.which", side_effect=lambda n: "/usr/bin/" + n if n == "gamemoderun" else None), \
                mock.patch.object(launcher, "graphical_environment", side_effect=lambda: dict(os.environ)), \
                mock.patch("subprocess.Popen") as popen:
            launcher.launch({"launch": ["/juegos/juego"]}, "g", env={"OMNIA_GAMEMODE": "1"})
        argv = popen.call_args.args[0]
        self.assertEqual(argv[:2], ["gamemoderun", "/juegos/juego"])
        self.assertNotIn("OMNIA_GAMEMODE", popen.call_args.kwargs["env"])

    def test_running_games_ignora_la_nube(self):
        from omnia.api import Api
        from omnia.store import Store
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        st = Store(tmp / "cfg")
        port = lambda n: {"id": n, "name": "x", "launch": ["x"], "check": str(tmp), "proc": n}
        st.set_games([{"id": "local", "name": "Local", "ports": [port("local.exe")]},
                      {"id": "nube", "name": "Nube", "cloud": True, "ports": [port("geforcenow")]},
                      {"id": "parado", "name": "Parado", "ports": [port("parado.exe")]}])
        api = Api(st, "t", [], scan_fn=lambda: ["wine /x/local.exe", "geforcenow --run"])
        self.addCleanup(api.httpd.server_close)
        self.assertEqual(api.running_games(), ["Local"])


if __name__ == "__main__":
    unittest.main()
