"""Exclusión reversible de ports de carpetas retiradas, sin borrar archivos ni historial."""
import os


def _real(path):
    return os.path.realpath(os.path.expanduser(path))


def _within(path, root):
    return path == root or path.startswith(root.rstrip('/') + '/')


def update_excluded(old, roots):
    active = {_real(p) for p in roots}
    excluded = {_real(p) for p in old.get('excluded_external_roots', [])}
    excluded.update(_real(p) for p in old.get('external_roots', []) if _real(p) not in active)
    return sorted(excluded - active)


def port_visible(game, port, config):
    # Steam/Heroic/Lutris administran sus bibliotecas independientemente de las carpetas externas.
    if game.get('auto'):
        return True
    if port.get('user_added'):      # añadido a mano después de retirar su carpeta: se muestra solo ese juego
        return True
    location = port.get('check') or port.get('cwd')
    if not location or not os.path.isabs(os.path.expanduser(location)):
        return True
    location = _real(location)
    active = [len(_real(p)) for p in config.get('external_roots', []) if _within(location, _real(p))]
    excluded = [len(_real(p)) for p in config.get('excluded_external_roots', []) if _within(location, _real(p))]
    return not excluded or max(active, default=-1) >= max(excluded)


def reveal(store, game_id, config):
    """El usuario vuelve a añadir un juego de una carpeta retirada: se muestra sin reactivar la carpeta."""
    with store.lock:
        games = store.games()
        hidden = [port for game in games if game.get('id') == game_id
                  for port in game.get('ports', []) if not port_visible(game, port, config)]
        for port in hidden:
            port['user_added'] = True
        if hidden:
            store.set_games(games)
    return bool(hidden)


def forget_reveals(store, root):
    """Al retirar una carpeta, sus juegos añadidos a mano vuelven a ocultarse con ella."""
    root = _real(root)
    with store.lock:
        games = store.games()
        marked = [port for game in games for port in game.get('ports', [])
                  if port.get('user_added') and _within(_real(port.get('check') or port.get('cwd')), root)]
        for port in marked:
            del port['user_added']
        if marked:
            store.set_games(games)
