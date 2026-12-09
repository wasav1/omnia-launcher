"""Desinstalador de Omnia Game Suite: `plan` informa, `run NIVEL` retira.

Niveles: 0 solo la aplicación · 1 también la caché · 2 todo lo de Omnia.
Solo borra rutas de una lista explícita; juegos, partidas y respaldos nunca entran en ella.
Todos los módulos se importan antes de retirar los paquetes (después ya no están en disco).
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from omnia import paths
from omnia.gamemode import Freezer
from omnia.store import load_json
from omnia.uninstall import validate_paths

PACKAGES = ("omnia-kde", "omnia-hyprland", "omnia-app", "omnia-core")


def dux_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "dms"


def targets(level):
    """Rutas de usuario que se borran en cada nivel."""
    dux = dux_dir()
    items = [dux / "plugins" / "omnia-panel"]
    if level >= 1:
        items.append(paths.cache_dir())
    if level >= 2:
        data = paths.data_dir()
        # En la carpeta de datos solo lo que Omnia crea: pueden convivir otras cosas.
        items += [data / "art", data / "package-installs.json", data / "package-install-jobs.json", paths.config_dir()]
        items += sorted((dux / "plugins-backup").glob("omnia-panel-*"))
    return [p for p in items if p.exists() or p.is_symlink()]


def check(items):
    """Se niega a borrar una carpeta que contenga juegos, partidas o respaldos."""
    config = paths.config_dir()
    validate_paths(items, config)
    cfg = load_json(config / "config.json", {})
    roots = [cfg.get("install_root"), *(cfg.get("external_roots") or []), "~/Juegos/_Partidas"]
    for root in roots:
        if not isinstance(root, str) or not root:
            continue
        root = Path(os.path.expanduser(root)).resolve()
        for item in items:
            if not item.is_symlink() and (root == item.resolve() or item.resolve() in root.parents):
                raise ValueError(f"{item} contiene juegos o partidas y se conserva.")


def size(path):
    if path.is_symlink() or not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    total = 0
    for folder, _, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(folder, name)).st_size
            except OSError:
                pass
    return total


def installed():
    return [name for name in PACKAGES
            if subprocess.run(["/usr/bin/pacman", "-Qq", name], check=False, capture_output=True).returncode == 0]


def plan():
    return {"packages": installed(), "cache": size(paths.cache_dir()), "config": size(paths.config_dir()),
            "dux": (dux_dir() / "plugins" / "omnia-panel").exists()}


def step(number):
    print(f"::omnia:: {number}", flush=True)


def run(level):
    if os.geteuid() == 0:
        raise ValueError("Abre el desinstalador desde tu sesión de usuario.")
    check(targets(level))
    packages = installed()
    # Primero los paquetes: si se cancela la autorización, no se ha modificado nada.
    step(1)
    if packages:
        code = subprocess.run(["/usr/bin/pkexec", "/usr/bin/pacman", "-R", "--noconfirm", *packages], check=False).returncode
        if code:
            return code
    step(3)
    Freezer(paths.cache_dir() / "gamemode.json").resume()
    for action in (["stop", "omnia.service"], ["disable", "omnia.service"]):
        subprocess.run(["systemctl", "--user", *action], check=False, capture_output=True, timeout=30)
    (Path.home() / ".config/systemd/user/default.target.wants/omnia.service").unlink(missing_ok=True)
    step(4)
    for item in targets(level):
        if item.is_symlink() or item.is_file():
            item.unlink()
        else:
            shutil.rmtree(item)
    if level >= 2:
        try:
            paths.data_dir().rmdir()
        except OSError:
            pass
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False, timeout=30)
    return 0


def main(argv):
    try:
        if argv == ["plan"]:
            print(json.dumps(plan()))
            return 0
        if len(argv) == 2 and argv[0] == "run" and argv[1] in ("0", "1", "2"):
            return run(int(argv[1]))
        print("uso: uninstall.py plan | run 0|1|2", file=sys.stderr)
        return 2
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(exc, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
