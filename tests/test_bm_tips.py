"""Consejos de Big Mode tras la bienvenida: cuatro tarjetas, avanzan con cualquier botón y al final quedan vistas."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

QML = Path(__file__).resolve().parents[1] / "ui/qml"
CHECKS_OK = 51


@unittest.skipUnless(shutil.which("qml6"), "Requiere qml6")
class TipsQml(unittest.TestCase):
    def run_qml(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for f in QML.iterdir():
                if f.suffix in (".qml", ".js"):
                    shutil.copyfile(f, root / f.name)
            shutil.copytree(QML / "images", root / "images")
            (root / "test.qml").write_text('''import QtQuick
import QtQuick.Window
Window {
    visible: true; width: 1920; height: 1080
    Item {
        id: host
        anchors.fill: parent
        property real s: 1
        property string uiFont: "Hanken Grotesk"
        property color ink: "#EEF4FB"
        property color ink2: "#A9BDD3"
        property color ring: "#5b9be0"
        property bool focused: false
        property var played: []
        property var sfx: QtObject { function play(name) { host.played = host.played.concat([name]) } }
        property var api: QtObject {
            property bool padOn: true
            property string padFamily: "ps"
            property var guideButton: ({ enabled: true })
            property bool tipsSeen: false
            property int saves: 0
            function setTipsSeen(seen) { tipsSeen = seen; saves++ }
        }
        function lastFocus() { focused = true }
    }
    OmniaTips { id: tips; anchors.fill: parent; host: host }
    function fail(msg) { console.error(msg); Qt.exit(1) }
    function find(item, name) {
        if (item.objectName === name) return item
        for (let i = 0; i < item.children.length; i++) { const r = find(item.children[i], name); if (r) return r }
        return null
    }
    Component.onCompleted: {
BODY
        Qt.exit(CHECKS_OK)
    }
}
'''.replace("BODY", body).replace("CHECKS_OK", str(CHECKS_OK)))
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_FORCE_STDERR_LOGGING="1", MANGOHUD="0", DISABLE_MANGOHUD="1")
            return subprocess.run(["qml6", str(root / "test.qml")], check=False, env=env, capture_output=True, text=True, timeout=30)

    def test_four_cards_then_seen_and_focus_back(self):
        result = self.run_qml('''
        if (tips.active) return fail("tips must not show by themselves")
        tips.start()
        if (!tips.active || tips.index !== 0) return fail("start() shows the first card")
        if (tips.cards.length !== 4) return fail("four cards, got " + tips.cards.length)
        if (find(tips, "tipsTitle").text !== "Te damos la bienvenida a Big Mode") return fail("title " + find(tips, "tipsTitle").text)
        tips.next()
        if (tips.card.rows[0].pad[0] !== "START") return fail("card 2 is the Quick menu (Start)")
        tips.next()
        const pads = tips.card.rows.map(r => r.pad.join("+")).join(",")
        if (pads !== "SELECT,LB+RB,X,B") return fail("card 3 buttons " + pads)
        tips.next()
        if (tips.card.rows.length !== 1 || tips.card.rows[0].pad[0] !== "MODE") return fail("card 4 mentions the center button")
        if (host.api.saves !== 0) return fail("not marked as seen before the end")
        tips.next()
        if (tips.active) return fail("the last card closes the tips")
        if (!host.api.tipsSeen || host.api.saves !== 1 || !host.focused) return fail("closing marks them seen and gives focus back")
        if (host.played.join(",") !== "move,move,move,confirm") return fail("sounds " + host.played.join(","))
        tips.start(); tips.next(); tips.next(); tips.next(); tips.next()
        if (host.api.saves !== 1) return fail("replaying from Settings does not save again")''')
        self.assertEqual(result.returncode, CHECKS_OK, result.stdout + result.stderr)

    def test_without_controller_or_guide_button(self):
        result = self.run_qml('''
        host.api.padOn = false
        tips.start(); tips.next(); tips.next(); tips.next()
        if (tips.card.rows.length !== 0) return fail("no center-button row without a controller")
        host.api.padOn = true
        host.api.guideButton = { enabled: false }
        if (tips.card.rows.length !== 0) return fail("no center-button row when the setting is off")''')
        self.assertEqual(result.returncode, CHECKS_OK, result.stdout + result.stderr)

    def test_library_shows_tips_after_the_welcome_only_once(self):
        source = (QML / "OmniaLibrary.qml").read_text()
        self.assertIn("OmniaTips { id: tips", source)
        self.assertIn("function onActiveChanged() { if (!intro.active) lib.maybeTips() }", source)
        self.assertIn('api.tipsSeen || api.arg("--game", "") || api.arg("--downloads", "")', source)
        self.assertIn("if (tips.active) { tips.next(); return }", source)
        self.assertIn('case "tipsplay"', (QML / "OmniaBigSettings.qml").read_text())


if __name__ == "__main__":
    unittest.main()
