pragma ComponentBehavior: Bound

import QtQuick

/**
 * Consejos de Big Mode: cuatro tarjetas que salen después de la bienvenida la primera vez (`tips_seen` en config.json)
 * o desde Ajustes → General → «Ver los consejos otra vez». Cada tarjeta dibuja los botones del mando conectado
 * (o las teclas, sin mando). Cualquier botón, tecla o clic pasa a la siguiente; la última las cierra y las da por vistas.
 */
Item {
    id: tips
    required property var host
    readonly property var api: tips.host.api
    readonly property real s: tips.host.s
    property bool active: false
    property int index: 0
    readonly property bool padOn: !!tips.api.padOn
    readonly property string family: tips.api.padFamily || "xbox"
    readonly property bool guideOn: !tips.api.guideButton || tips.api.guideButton.enabled !== false

    // Cada fila: teclas del mando (lógicas del núcleo), tecla del teclado equivalente y texto.
    readonly property var cards: [
        { title: qsTr("Te damos la bienvenida a Big Mode"),
          body: qsTr("Antes de jugar, mira estos consejos rápidos para moverte por Omnia."), rows: [] },
        { title: qsTr("Menú rápido"),
          body: qsTr("Volumen, rendimiento, ajustes, ir al escritorio, suspender y apagar, desde cualquier pantalla."),
          rows: [{ pad: ["START"], key: "Ctrl M", text: qsTr("Abre y cierra el Menú rápido") }] },
        { title: qsTr("Moverte por Omnia"),
          body: qsTr("Con estos botones llegas a todo lo demás."),
          rows: [{ pad: ["SELECT"], key: "↑", text: qsTr("Barra superior: Inicio, Biblioteca, Catálogo y Descargas") },
                 { pad: ["LB", "RB"], key: "Tab", text: qsTr("Cambia el filtro de la Biblioteca") },
                 { pad: ["X"], key: "M", text: qsTr("Opciones del juego elegido") },
                 { pad: ["B"], key: "Esc", text: qsTr("Vuelve atrás") }] },
        { title: qsTr("¡Que te diviertas!"),
          body: qsTr("Para volver al escritorio, abre el Menú rápido y elige «Ir al escritorio»."),
          rows: tips.guideOn && tips.padOn ? [{ pad: ["MODE"], key: "", text: qsTr("El botón central del mando te trae de vuelta a Big Mode") }] : [] }
    ]
    readonly property var card: cards[Math.max(0, Math.min(cards.length - 1, index))]

    visible: active
    z: 199                       // bajo la bienvenida (200) y sobre todo Big Mode

    function start() {
        tips.index = 0
        tips.active = true
        tips.opacity = 0
        fadeIn.restart()
    }
    function next() {
        if (!tips.active) return
        if (tips.index < tips.cards.length - 1) {
            tips.index++
            tips.host.sfx.play("move")
            swap.restart()
        } else tips.finish()
    }
    function finish() {
        tips.active = false
        tips.host.sfx.play("confirm")
        if (!tips.api.tipsSeen) tips.api.setTipsSeen(true)
        tips.host.lastFocus()
    }

    NumberAnimation { id: fadeIn; target: tips; property: "opacity"; from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic }
    SequentialAnimation {
        id: swap
        NumberAnimation { target: content; property: "opacity"; from: 0; to: 1; duration: 260; easing.type: Easing.OutCubic }
    }

    // Big Mode atenuado detrás de la tarjeta
    Rectangle { anchors.fill: parent; color: Qt.rgba(0.015, 0.025, 0.045, 0.93) }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onClicked: tips.next(); onWheel: wheel => wheel.accepted = true }

    Rectangle {
        id: panel
        anchors.centerIn: parent
        width: Math.min(parent.width - tips.s * 120, tips.s * 1100)
        height: content.implicitHeight + tips.s * 112
        radius: tips.s * 28
        color: Qt.rgba(0.07, 0.11, 0.17, 0.97)
        border.color: Qt.rgba(1, 1, 1, 0.16)
        Rectangle {          // brillo superior del cristal
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
            height: parent.height * 0.45
            radius: parent.radius
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.07) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
            }
        }

        Column {
            id: content
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: tips.s * 56 }
            spacing: tips.s * 18

            Text {
                objectName: "tipsTitle"
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: tips.card.title
                color: tips.host.ink
                font.family: tips.host.uiFont
                font.pixelSize: tips.s * 52
                font.weight: Font.Bold
                wrapMode: Text.WordWrap
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: tips.card.body
                color: tips.host.ink2
                font.family: tips.host.uiFont
                font.pixelSize: tips.s * 26
                lineHeight: 1.15
                wrapMode: Text.WordWrap
            }
            Item { width: 1; height: tips.card.rows.length ? tips.s * 6 : 0 }
            Column {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: tips.s * 16
                visible: tips.card.rows.length > 0
                Repeater {
                    model: tips.card.rows
                    delegate: OmniaControlHint {
                        required property var modelData
                        uiScale: tips.s * 1.4
                        uiFont: tips.host.uiFont
                        ink: tips.host.ink
                        muted: tips.host.ink2
                        roundButton: tips.padOn
                        padFamily: tips.family
                        padKeys: tips.padOn ? modelData.pad : []
                        glyph: modelData.key
                        label: modelData.text
                    }
                }
            }
            Item { width: 1; height: tips.s * 14 }
            Row {               // en qué tarjeta vas
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: tips.s * 10
                Repeater {
                    model: tips.cards.length
                    delegate: Rectangle {
                        required property int index
                        width: index === tips.index ? tips.s * 30 : tips.s * 10
                        height: tips.s * 10
                        radius: height / 2
                        color: index === tips.index ? tips.host.ring : Qt.rgba(1, 1, 1, 0.25)
                        Behavior on width { NumberAnimation { duration: 200 } }
                    }
                }
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: tips.index < tips.cards.length - 1
                      ? (tips.padOn ? qsTr("Pulsa cualquier botón para continuar") : qsTr("Pulsa cualquier tecla o haz clic para continuar"))
                      : (tips.padOn ? qsTr("Pulsa cualquier botón para empezar") : qsTr("Pulsa cualquier tecla o haz clic para empezar"))
                color: tips.host.ring
                font.family: tips.host.uiFont
                font.pixelSize: tips.s * 24
                font.weight: Font.DemiBold
            }
        }
    }
}
