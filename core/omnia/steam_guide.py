"""Que Steam suelte el botón central del mando (Xbox / PS / Home) para que abra Omnia.

Steam guarda «El botón Guía enfoca Steam» por cuenta en userdata/<cuenta>/config/localconfig.vdf, como la clave de primer
nivel `Controller_CheckGuideButton` ("1" o sin la clave: Steam se trae al frente; "0": no). Steam reescribe ese archivo al
salir, así que solo se toca con Steam cerrado; el servicio lo vuelve a intentar hasta que lo consigue (también con cuentas
nuevas). El valor anterior de cada archivo se recuerda para dejarlo como estaba si el usuario apaga la opción en Omnia.
El overlay de Steam dentro de los juegos no depende de esta clave.
"""
import json
import os
import re
from pathlib import Path

KEY = "Controller_CheckGuideButton"
_LINE = re.compile(r'^(\t)"' + KEY + r'"(\t+)"([^"\n]*)"[ \t]*\n', re.M)
STEAM_PROCESSES = {"steam", "steamwebhelper"}


def enabled(cfg) -> bool:
    """«El botón central abre Omnia» (Ajustes): activado salvo que el usuario lo apague."""
    return not (isinstance(cfg, dict) and cfg.get("guide_button") is False)


def steam_roots(home) -> list:
    home = Path(home)
    found, seen = [], set()
    for rel in (".local/share/Steam", ".steam/steam", ".steam/root",
                ".var/app/com.valvesoftware.Steam/.local/share/Steam", ".var/app/com.valvesoftware.Steam/data/Steam"):
        path = home / rel
        try:
            real = path.resolve()
        except OSError:
            continue
        if real not in seen and (path / "userdata").is_dir():
            seen.add(real)
            found.append(path)
    return found


def localconfigs(home) -> list:
    out = []
    for root in steam_roots(home):
        out += sorted(p for p in (root / "userdata").glob("*/config/localconfig.vdf") if p.is_file())
    return out


def read_value(text: str):
    match = _LINE.search(text)
    return match.group(3) if match else None


def set_value(text: str, value) -> str:
    """Pone la clave en `value`; con None la quita (vuelve al valor por defecto de Steam)."""
    match = _LINE.search(text)
    if value is None:
        return text[:match.start()] + text[match.end():] if match else text
    line = '\t"%s"\t\t"%s"\n' % (KEY, value)
    if match:
        return text[:match.start()] + line + text[match.end():]
    end = text.rstrip().rfind("}")                  # cierre de «UserLocalConfigStore»
    if end < 0:
        raise ValueError("localconfig.vdf sin estructura conocida")
    return text[:end] + line + text[end:]


def steam_running(proc="/proc") -> bool:
    try:
        entries = os.listdir(proc)
    except OSError:
        return False
    for pid in entries:
        if not pid.isdigit():
            continue
        try:
            with open(os.path.join(proc, pid, "comm"), encoding="utf-8", errors="replace") as handle:
                if handle.read().strip() in STEAM_PROCESSES:
                    return True
        except OSError:
            continue
    return False


def _write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".omnia-tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        os.chmod(tmp, path.stat().st_mode & 0o777)
    except OSError:
        pass
    os.replace(tmp, path)


class SteamGuide:
    """Aplica (o deshace) el cambio en cada cuenta de Steam cuando Steam está cerrado."""

    def __init__(self, home, state_path, proc="/proc", log=lambda *a: None):
        self.home, self.state_path, self.proc, self.log = Path(home), Path(state_path), proc, log
        self._seen = {}                 # archivo -> (mtime, deseado) ya comprobado: no se relee si no cambió

    def _state(self) -> dict:
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save(self, state: dict) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_name(self.state_path.name + ".tmp")
        tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
        os.replace(tmp, self.state_path)

    def pending(self, want_off: bool) -> bool:
        """¿Falta aplicar algo (porque Steam estaba abierto)?"""
        state = self._state()
        for path in localconfigs(self.home):
            try:
                value = read_value(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if (want_off and value != "0") or (not want_off and str(path) in state):
                return True
        return False

    def sync(self, want_off: bool) -> int:
        """Devuelve cuántos archivos cambió. Con Steam abierto no toca nada (lo perdería al salir)."""
        files = localconfigs(self.home)
        todo = []
        for path in files:
            try:
                mtime = path.stat().st_mtime_ns
            except OSError:
                continue
            if self._seen.get(str(path)) != (mtime, want_off):
                todo.append((path, mtime))
        if not todo or steam_running(self.proc):
            return 0
        state, changed = self._state(), 0
        for path, mtime in todo:
            key = str(path)
            try:
                text = path.read_text(encoding="utf-8")
                current = read_value(text)
                if want_off and current != "0":
                    state.setdefault(key, current)
                    _write(path, set_value(text, "0"))
                    changed += 1
                elif not want_off and key in state:
                    previous = state.pop(key)
                    if current == "0":                  # si el usuario no la cambió en Steam, vuelve a como estaba
                        _write(path, set_value(text, previous))
                        changed += 1
                self._seen[key] = (path.stat().st_mtime_ns, want_off)
            except (OSError, ValueError, UnicodeDecodeError) as exc:
                self.log("botón central: no se pudo ajustar %s: %s" % (path, exc))
        self._save(state)
        if changed:
            self.log("botón central: Steam ya no lo usa para traerse al frente (%d cuenta(s))" % changed if want_off
                     else "botón central: devuelto a Steam (%d cuenta(s))" % changed)
        return changed
