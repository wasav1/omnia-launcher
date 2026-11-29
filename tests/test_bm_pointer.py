"""Big Mode: el puntero solo se duerme con un mando conectado; sin mando se ve siempre."""
import unittest
from pathlib import Path

QML = (Path(__file__).resolve().parents[1] / "ui/qml/OmniaLibrary.qml").read_text()


class Pointer(unittest.TestCase):
    def test_pointer_sleeps_only_with_a_controller(self):
        line = next(l for l in QML.splitlines() if "readonly property bool pointerAsleep" in l)
        self.assertIn("lib.padOn", line)
        self.assertNotIn("padSeq", line)               # «aún no llegan eventos» no es «hay mando»

    def test_shield_follows_the_sleeping_pointer(self):
        self.assertIn("enabled: lib.pointerAsleep", QML)

    def test_blank_cursor_only_while_the_pointer_sleeps(self):
        # Un MouseArea desactivado sigue imponiendo su cursorShape: la capa con el cursor vacío debe ocultarse.
        shield = QML[QML.index("id: mouseShield"):]
        shield = shield[:shield.index("onEnabledChanged")]
        self.assertIn("cursorShape: Qt.BlankCursor", shield)
        self.assertIn("visible: lib.pointerAsleep", shield)
        blanks = [l for l in QML.splitlines() if "Qt.BlankCursor" in l]
        self.assertEqual(len(blanks), 1, blanks)          # ningún otro elemento deja el cursor vacío


class StoreLogos(unittest.TestCase):
    def test_ubisoft_and_ea_logos_are_white_paths(self):
        for name in ("ubisoft", "ea"):
            svg = (Path(__file__).resolve().parents[1] / "ui/qml/images/stores" / (name + ".svg")).read_text()
            self.assertIn('fill="#FFFFFF"', svg)
            self.assertNotIn("<script", svg)
            self.assertNotIn("<text", svg)              # ya no son las iniciales provisionales


if __name__ == "__main__":
    unittest.main()
