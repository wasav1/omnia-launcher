"""Longshot (Zelda: Ocarina of Time) instalado con su lanzador oficial.

El lanzador guarda las versiones y los perfiles en `~/.local/share/longshot`: `profiles/<id>/profile.json` dice qué versión usa
cada perfil y el juego compilado queda en `versions/<versión>/builds/<id>/longshot-game`. Se arranca con el constructor de esa
versión (`Longshot.x86_64 play`), que lo comprueba y entra al juego sin abrir el lanzador. Solo se leen archivos.
"""
import os
import re
from pathlib import Path

from ..store import load_json
from .base import Detector

SAFE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME", "")
    return (Path(base) if os.path.isabs(base) else Path.home() / ".local/share") / "longshot"


class LongshotDetector(Detector):
    name = "longshot"
    label = "Longshot"

    def __init__(self, root=None):
        self._root = Path(root) if root else None

    def detect(self) -> list:
        root = self._root or data_dir()
        out = []
        for folder in sorted(root.glob("profiles/*")):
            data = load_json(folder / "profile.json", {})
            profile = folder.name
            version = str(data.get("version") or "") if isinstance(data, dict) else ""
            if not SAFE.match(profile) or not SAFE.match(version):
                continue
            home = root / "versions" / version
            builder, game = home / "Longshot.x86_64", home / "builds" / profile / "longshot-game"
            if not (game.is_file() and builder.is_file() and os.access(builder, os.X_OK)):
                continue
            info = load_json(home / "version.json", {})
            gid = "longshot-" + profile.lower()
            title = "The Legend of Zelda: Ocarina of Time"
            port = {"id": gid + "-main", "name": "Longshot (port de Zelda: Ocarina of Time)", "chips": ["Port nativo"],
                    "launch": [str(builder), "play", "--profile", str(folder),   # ruta completa: «default» se leería como carpeta relativa
                                "--builds-dir", str(home / "builds")],
                    "cwd": str(home), "check": str(game), "proc": str(game),
                    "saves": {"glob": str(folder / "saves/save/*/slot_*"), "name": "Ranura {n}"},
                    "s": "Longshot " + str(info.get("name") or "") if isinstance(info, dict) else "Longshot"}
            entry = {"id": gid, "name": title, "sub": "PC · Port nativo", "platform": "sw2", "src": self.label, "auto": self.name,
                     "art": {"slug": gid, "sgdb": title}, "ports": [port]}
            if profile != "default":
                entry["variant"] = str(data.get("name") or profile)[:80]
            out.append(entry)
        return out
