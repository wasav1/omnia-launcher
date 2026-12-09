"""Present the controller connection prompt independently of the current Omnia surface."""

import errno
try:
    import fcntl
except ImportError:      # Windows
    fcntl = None
import json
import os
import re
import shlex
import subprocess
import time

from . import paths
from .events import EventBus

OPEN_BIG_MODE = 43
DISPLAY_VARS = ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "XDG_SESSION_TYPE", "DBUS_SESSION_BUS_ADDRESS")


def is_open():
    """Each live Big Mode window holds a shared lock, released even on a crash."""
    lock = paths.runtime_dir() / "big-mode.lock"
    try:
        with lock.open("rb") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        return exc.errno in (errno.EAGAIN, errno.EACCES)
    return False


def graphical_environment():
    env = os.environ.copy()
    try:
        result = subprocess.run(["systemctl", "--user", "show-environment"],
                                capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        return env
    for line in result.stdout.splitlines():
        key, sep, value = line.partition("=")
        if sep and key in DISPLAY_VARS:
            try:
                words = shlex.split(value)
            except ValueError:
                continue
            if len(words) == 1:
                env[key] = words[0]
    return env


class ConnectionPrompt:
    def __init__(self, launcher, port, log, token_path):
        self.launcher = launcher
        self.port = port
        self.log = log
        self.token_path = token_path
        self.bus = EventBus()
        self.process = None
        self.launched_big_mode = None

    def _launch(self, mode):
        env = graphical_environment()
        if not (env.get("WAYLAND_DISPLAY") or env.get("DISPLAY")):
            return None
        env["OMNIA_PORT"] = str(self.port)
        env["OMNIA_TOKEN_FILE"] = str(self.token_path)
        try:
            return subprocess.Popen([self.launcher, mode], env=env)
        except OSError as exc:
            self.log.warning("No se pudo abrir %s: %s", mode, exc)
            return None

    def update(self, connected, new_connection, name, family):
        """Called by the controller reader after each scan, on its own thread."""
        if self.launched_big_mode is not None and self.launched_big_mode.poll() is not None:
            self.launched_big_mode = None
        if self.process is not None:
            result = self.process.poll()
            if result is not None:
                active = self.bus.pad["connected"]
                self.bus.set_pad(False)
                self.process = None
                if active and result == OPEN_BIG_MODE and connected and not is_open():
                    self.launched_big_mode = self._launch("--window")
                    return
            else:
                if not connected or is_open():
                    self.bus.set_pad(False)
                return

        if connected and new_connection and self.launched_big_mode is None and not is_open():
            self.bus.set_pad(True, name, family=family)
            self.process = self._launch("--pad-prompt")
            if self.process is None:
                self.bus.set_pad(False)

    def open_big_mode(self):
        """Abre Big Mode en su propia ventana (botón central del mando)."""
        if self.launched_big_mode is not None and self.launched_big_mode.poll() is None:
            return
        self.launched_big_mode = self._launch("--window")

    def consume(self, key):
        if self.process is None or self.process.poll() is not None or not self.bus.pad["connected"]:
            return False
        if is_open():
            self.bus.set_pad(False)
            return False
        if key in ("l", "r", "A", "B"):
            self.bus.push(key)
        return True


# --- botón central del mando (Xbox / PS / Home): abre Big Mode o lo trae al frente -------------------------------------------------
BIG_MODE_TITLE = "^Omnia Big ?Mode$"         # «Omnia BigMode» (ventana propia) y «Omnia Big Mode» (la que abre Desktop)


def _hyprctl(args, run=subprocess.run, env=None):
    try:
        result = run(["hyprctl", *args], capture_output=True, text=True, timeout=2, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def focused(run=subprocess.run, env=None):
    """¿Big Mode tiene el foco? True/False en Hyprland; None si no se puede saber (otro escritorio)."""
    out = _hyprctl(["activewindow", "-j"], run, env)
    if out is None:
        return None
    try:
        title = (json.loads(out) or {}).get("title", "")
    except ValueError:
        return None
    return bool(re.match(BIG_MODE_TITLE, title or ""))


def focus(run=subprocess.run, env=None) -> bool:
    """Trae Big Mode al frente en Hyprland: sintaxis Lua (0.55+) y, si no la entiende, la clásica."""
    if _hyprctl(["dispatch", 'hl.dsp.focus({ window = "title:%s" })' % BIG_MODE_TITLE], run, env) == "ok":
        return True
    return _hyprctl(["dispatch", "focuswindow", "title:" + BIG_MODE_TITLE], run, env) == "ok"


class GuideButton:
    """Decide qué hace el botón central: con un juego abierto no es de Omnia (el overlay de Steam sigue funcionando);
    con Big Mode cerrado lo abre; con Big Mode abierto pero detrás de otra ventana lo trae al frente; con Big Mode al
    frente sigue su función normal dentro de Big Mode (menú contextual)."""

    def __init__(self, enabled, game_running, launch, is_open=is_open, focused=focused, focus=focus, cooldown=1.5):
        self.enabled, self.game_running, self.launch = enabled, game_running, launch
        self.is_open, self.focused, self.focus = is_open, focused, focus
        self.cooldown = cooldown
        self._at = -cooldown

    def consume(self, key, now=None) -> bool:
        if key != "MODE" or not self.enabled() or self.game_running():
            return False
        if self.is_open():
            if self.focused() is not False:
                return False                    # al frente (o no se sabe): el botón sigue siendo de Big Mode
            self.focus()
            return True
        now = time.monotonic() if now is None else now
        if now - self._at >= self.cooldown:     # mientras arranca, otra pulsación no abre una segunda ventana
            self._at = now
            self.launch()
        return True
