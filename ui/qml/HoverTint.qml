import QtQuick

/** Brillo al pasar el ratón (y sombra al pulsar) para botones hechos con Rectangle + MouseArea en Desktop.
 *  Va dentro del MouseArea (con hoverEnabled) y copia el redondeo del botón:  MouseArea { hoverEnabled: true; …; HoverTint {} } */
Rectangle {
    readonly property var area: parent                     // el MouseArea que lo contiene
    readonly property var button: area ? area.parent : null
    anchors.fill: parent
    radius: button && button.radius !== undefined ? button.radius : 0
    color: area && area.pressed ? "#18000000" : "#14FFFFFF"
    visible: !!area && area.enabled && (area.containsMouse || area.pressed)
    Behavior on opacity { NumberAnimation { duration: 120 } }
}
