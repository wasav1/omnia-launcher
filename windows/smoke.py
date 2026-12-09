"""Comprobación en Windows: el núcleo arranca, responde con token y rechaza las instalaciones de Linux."""
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

root = Path(tempfile.mkdtemp())
for var in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "LOCALAPPDATA"):
    os.environ[var] = str(root / var)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))

from omnia import api, security, store  # noqa: E402
from omnia.games import refresh  # noqa: E402
from omnia.games.registry import default_detectors  # noqa: E402

library = store.Store()
token = security.new_token()
detectors = default_detectors(library)
server = api.Api(library, token, detectors, port=0)
server.serve()
refresh.refresh(library, detectors)


def status(path, data=None):
    request = urllib.request.Request(f"http://127.0.0.1:{server.port}{path}", data=data,
                                     headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


assert status("/health") == 200
assert status("/library") == 200
assert status("/settings") == 200
if os.name == "nt":
    assert status("/installations/start", b"{}") == 501
threading.Thread(target=server.stop, daemon=True).start()
print("Windows: correcto")
