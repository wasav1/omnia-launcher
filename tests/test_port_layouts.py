"""Ports que traen sus herramientas dentro de la carpeta (Savage Wind y TOTK Recomp)."""
import tempfile
import unittest
from pathlib import Path

from omnia import executable_identity, port_catalog, templates


def executable(file):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text('#!/bin/sh\nexit 0\n')
    file.chmod(0o755)
    return str(file)


class PortLayouts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def scan(self):
        return executable_identity.scan_folder(self.root, [self.root], [], max_files=20)

    def test_only_the_game_is_offered_despite_bundled_tools(self):
        wind = self.root / 'savagewindrecomp'
        executable(wind / 'AppRun')
        executable(wind / 'usr/bin/zig/zig')
        game = executable(wind / 'usr/bin/savagewind')
        totk = self.root / 'totk-pc-recomp'
        executable(totk / 'AppRun')
        for number in range(40):     # recorridas antes que recompToK: agotaban el límite
            executable(totk / f'python/bin/tool{number:02}')
        built = executable(totk / 'recompToK/totk')
        executable(totk / 'recompToK/totk_xlate')
        (totk / 'recompToK/totk-install.json').write_text('{}')
        result = self.scan()
        self.assertFalse(result['limited'])
        self.assertEqual([c['path'] for c in result['candidates']], [game, built])
        self.assertEqual([port_catalog.identify(p)['template'] for p in (game, built)], ['savagewind', 'totkrecomp'])

    def test_totk_built_in_any_destination_folder(self):
        built = executable(self.root / 'MiZelda/totk')
        self.assertIsNone(port_catalog.identify(built))
        (self.root / 'MiZelda/totk-install.json').write_text('{}')
        self.assertEqual(port_catalog.identify(built)['template'], 'totkrecomp')

    def test_dusklight_appimage_in_any_folder(self):
        game = executable(self.root / 'Zelda/Dusklight-v2.0.3-linux-x86_64.AppImage')
        found = port_catalog.identify(game)
        self.assertEqual((found['template'], found['platform']), ('dusklight', 'gcwii'))
        built = templates.build('dusklight', exe=game)
        self.assertEqual(built['proc'], 'dusklight')
        self.assertIn('Card *', built['saves']['files'][0])

    def test_port_without_built_game_is_scanned_normally(self):
        tool = executable(self.root / 'totk-pc-recomp/bin/ninja')
        self.assertEqual([c['path'] for c in self.scan()['candidates']], [tool])
