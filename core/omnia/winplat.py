"""Prueba de Windows: lo mínimo para encontrar Steam y saber si hay un juego suyo abierto."""
import os
from pathlib import Path

WINDOWS = os.name == "nt"


def _steam_value(name: str):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\\Valve\\Steam") as key:
            return winreg.QueryValueEx(key, name)[0]
    except (ImportError, OSError):
        return None


def steam_dir():
    value = _steam_value("SteamPath")
    return Path(value) if value else None


def steam_processes() -> list:
    """Imita la línea «reaper SteamLaunch» de Linux a partir del AppId que Steam anota en el registro."""
    appid = _steam_value("RunningAppID")
    return [f"reaper SteamLaunch AppId={appid} --"] if appid else []


def file_url(path) -> str:
    """URL de un archivo local; en Windows debe ser file:///C:/... con barras normales."""
    return Path(path).as_uri() if WINDOWS else "file://" + str(path)
