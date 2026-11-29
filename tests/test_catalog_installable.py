"""El Catálogo pide al backend solo los ports con paquete instalable (installable=true)."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from omnia import online_catalog

QML = Path(__file__).resolve().parents[1] / "ui/qml"


class InstallableCatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _params(self, call, *args, **kwargs):
        with mock.patch.object(online_catalog, "_request", return_value=({"data": [], "meta": {}}, None)) as request:
            call(*args, base=self.tmp, **kwargs)
        return request.call_args.args[1]

    def test_games_sends_installable_only_when_asked(self):
        self.assertEqual(self._params(online_catalog.list_games, {"installable": "true"})["installable"], "true")
        self.assertEqual(self._params(online_catalog.list_games, {"installable": True})["installable"], "true")
        for value in ("", "false", "0", None, "si"):
            self.assertNotIn("installable", self._params(online_catalog.list_games, {"installable": value}), value)

    def test_platforms_sends_installable_only_when_asked(self):
        self.assertEqual(self._params(online_catalog.list_platforms, "true"), {"installable": "true"})
        self.assertIsNone(self._params(online_catalog.list_platforms))
        self.assertIsNone(self._params(online_catalog.list_platforms, ""))

    def test_installable_and_full_lists_use_separate_caches(self):
        self.assertNotEqual(online_catalog._cache_key("/platforms", {"installable": "true"}),
                            online_catalog._cache_key("/platforms", None))

    def test_interfaces_ask_for_installable_ports(self):
        manager = (QML / "OmniaManager.qml").read_text()
        self.assertIn('installable: catalogLinkTargetId ? "" : "true"', manager)    # para vincular una ficha hacen falta todas
        self.assertIn('installable: "true"', (QML / "OmniaBigStore.qml").read_text())
        self.assertIn('installable: "true"', (QML / "OmniaHome.qml").read_text())
        self.assertIn('"installable"', (QML / "Api.qml").read_text())


if __name__ == "__main__":
    unittest.main()
