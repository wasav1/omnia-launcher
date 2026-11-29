pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Shapes
import QtQuick.Effects
import QtMultimedia
import Qt5Compat.GraphicalEffects as GE

/**
 * Bienvenida de Big Mode «Cometa en espiral» (K2, elegida por el dueño, ~9,8 s):
 * sobre el fondo de Big Mode (Constellation, los puntos que se mueven y se enlazan), una estrella entra girando en espiral
 * hasta el inicio del logo y lo dibuja como un cometa, con estela y chispas; mientras se dibuja el trazo brilla y al terminar
 * el brillo se apaga y queda limpio. Una onda sale del aro de Omnia, cae el punto, aparecen «Omnia» y el saludo con datos
 * reales; al final el logo viaja en arco a su sitio en la barra superior, la barra se despliega y la escena se funde.
 * La música (sounds/omnia/welcome.wav, tools/sound/generate_welcome_comet.py) va sincronizada con estos tiempos; el fondo
 * «respira» con una envolvente calculada de la misma partitura. Se salta con cualquier tecla, botón del mando o clic.
 * Todo se calcula a partir del tiempo `tt`, así que es determinista.
 */
Item {
    id: intro
    required property var host
    readonly property var api: intro.host.api
    property bool active: false
    property bool closing: false
    property real tt: 0
    readonly property real total: 9.8
    readonly property real u: Math.max(0.4, Math.min(width, height) / 1080)
    readonly property real cx: width / 2
    readonly property real cy: height * 0.40
    readonly property real logoSize: 300 * u
    readonly property real f: logoSize / 220                     // escala respecto del prototipo (logo de 220 px)
    // Longitud del trazo (unidades del viewBox) entre su grosor (8): el patrón de guiones de Qt se mide en grosores.
    readonly property real strokeUnits: 37.56
    // Tiempos (s). El cometa gira de 0,2 a 1,6, dibuja de 1,6 a 3,6 y el brillo se apaga hasta 4,2.
    readonly property real draw0: 1.6
    readonly property real draw1: 3.6
    readonly property real drawK: easeInOutSine(span(tt, draw0, draw1))
    readonly property real glowK: 1 - easeInOutSine(span(tt, draw1, draw1 + 0.6))
    // 121 puntos equidistantes del trazo (tools/logo-path-points.py): la cabeza del cometa va justo en la punta del trazo.
    readonly property var pathPts: [44.00,87.00,42.98,84.71,42.13,82.36,41.44,79.95,40.92,77.50,40.58,75.02,40.40,72.53,40.40,70.02,40.57,67.53,40.92,65.05,41.44,62.60,42.12,60.19,42.98,57.84,43.99,55.55,45.16,53.33,46.48,51.21,47.95,49.18,49.55,47.26,51.29,45.45,53.14,43.77,55.11,42.22,57.18,40.81,59.34,39.55,61.58,38.44,63.90,37.50,66.28,36.71,68.70,36.09,71.17,35.64,73.66,35.37,76.16,35.26,78.66,35.34,81.15,35.58,83.62,36.00,86.05,36.59,88.44,37.34,90.77,38.26,93.03,39.34,95.20,40.58,97.29,41.96,99.28,43.48,101.18,44.90,103.35,43.65,105.53,42.41,107.70,41.17,109.88,39.93,112.05,38.69,114.22,37.44,114.94,38.61,114.84,41.11,114.75,43.61,114.65,46.12,114.55,48.62,114.46,51.12,114.36,53.62,114.26,56.12,114.17,58.63,114.07,61.13,113.41,62.79,111.05,61.94,108.70,61.09,106.34,60.24,103.98,59.39,101.63,58.55,99.27,57.70,96.92,56.85,94.56,56.00,92.20,55.15,89.85,54.31,90.49,53.40,92.81,52.47,95.14,51.54,97.46,50.62,98.37,49.43,96.43,47.85,94.36,46.44,92.18,45.21,89.90,44.18,87.54,43.35,85.12,42.73,82.65,42.31,80.15,42.12,77.65,42.13,75.16,42.37,72.69,42.81,70.28,43.47,67.93,44.34,65.66,45.40,63.50,46.65,61.45,48.09,59.53,49.70,57.76,51.47,56.14,53.38,54.70,55.42,53.44,57.59,52.37,59.85,51.50,62.20,50.84,64.61,50.38,67.07,50.14,69.56,50.12,72.07,50.31,74.56,50.72,77.03,51.33,79.46,52.16,81.82,53.18,84.10,54.40,86.29,55.80,88.37,57.38,90.31,59.12,92.11,61.00,93.76,63.03,95.23,65.17,96.53,67.41,97.64,69.74,98.55,72.15,99.25,74.60,99.74,77.09,100.03,79.59,100.09,82.09,99.94,84.56,99.58,87.00,99.00]
    // energía de la música (graves, brillos) calculada de la partitura: hace respirar el fondo
    readonly property var energy: {
        const t = intro.tt
        let low = 0.22 + 0.3 * span(t, 0, 3) * (1 - span(t, 6.7, 7.7)) + 0.28 * span(t, 7.9, 8.7), high = 0.1
        for (const ev of [[3.65, 1], [3.9, 0.5], [4.7, 0.45], [5.3, 0.3], [8.0, 0.8]]) {
            const d = t - ev[0]
            if (d >= 0) { low += ev[1] * 0.55 * Math.exp(-d * 1.8); high += ev[1] * Math.exp(-d * 2.6) }
        }
        for (let i = 0; i < 9; i++) { const d = t - (1.65 + i * 0.24); if (d >= 0) high += 0.3 * Math.exp(-d * 4) }
        return [Math.min(1.4, low), Math.min(1.4, high)]
    }

    // ---- destino del logo: el logo de la barra superior de Big Mode (y la barra entera, para desplegarla)
    property rect targetLogo: Qt.rect(48 * u, 22 * u + 5 * u, 44 * u, 44 * u)
    property rect targetBar: Qt.rect(30 * u, 12 * u, width - 58 * u, 74 * u)
    function measureTargets() {
        const head = intro.host.headerBar
        if (!head || head.width <= 0) return
        const s = intro.host.s
        const logo = head.mapToItem(intro, 0, (head.height - 44 * s) / 2)
        intro.targetLogo = Qt.rect(logo.x, logo.y, 44 * s, 44 * s)
        const bar = head.mapToItem(intro, -18 * s, -10 * s)
        intro.targetBar = Qt.rect(bar.x, bar.y, head.width + 30 * s, head.height + 20 * s)
    }

    visible: active
    opacity: 1
    z: 200

    function clamp01(p) { return Math.max(0, Math.min(1, p)) }
    function span(t, a, b) { return clamp01((t - a) / (b - a)) }
    function ease(p) { p = clamp01(p); return 1 - Math.pow(1 - p, 3) }
    function easeInOut(p) { p = clamp01(p); return p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2 }
    function easeInOutSine(p) { p = clamp01(p); return -(Math.cos(Math.PI * p) - 1) / 2 }
    function easeOutBack(p) { p = clamp01(p); const c1 = 1.5, c3 = c1 + 1; return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2) }
    function lerp(a, b, p) { return a + (b - a) * p }
    function rnd(i, k) { const x = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453; return x - Math.floor(x) }
    // punto del trazo (0–1) en coordenadas de la escena, con el logo en el centro
    function pathAt(s) {
        const n = intro.pathPts.length / 2 - 1, p = clamp01(s) * n, i = Math.min(n - 1, Math.floor(p)), k = p - i
        const x = lerp(intro.pathPts[2 * i], intro.pathPts[2 * i + 2], k), y = lerp(intro.pathPts[2 * i + 1], intro.pathPts[2 * i + 3], k)
        return Qt.point(intro.cx + (x - 77) * intro.logoSize / 104, intro.cy + (y - 72) * intro.logoSize / 104)
    }
    // posición del cometa en el tiempo t: espiral que se cierra hasta el inicio del trazo, y luego la punta del trazo
    function cometAt(t) {
        if (t < intro.draw0) {
            const k = easeInOutSine(span(t, 0.2, intro.draw0)), s = pathAt(0)
            const a0 = Math.atan2(s.y - intro.cy, s.x - intro.cx), a = a0 - (1 - k) * 1.6 * 2 * Math.PI
            const r = lerp(380 * intro.f, Math.hypot(s.x - intro.cx, s.y - intro.cy), ease(k))
            return Qt.point(intro.cx + Math.cos(a) * r, intro.cy + Math.sin(a) * r * lerp(0.72, 1, ease(k)))   // la elipse se vuelve círculo al llegar
        }
        return pathAt(easeInOutSine(span(t, intro.draw0, intro.draw1)))
    }

    function start() {
        if (intro.active) return
        intro.measureTargets()
        intro.tt = 0
        intro.closing = false
        intro.opacity = 1
        intro.active = true
        welcome.volume = intro.api.uiSoundVolume / 100
        clock.restart()
        if (intro.api.uiSounds && intro.api.uiSoundVolume > 0) welcome.play()
        intro.forceActiveFocus()
    }
    function skip() { if (intro.active && !intro.closing) intro.beginExit() }
    function beginExit() { intro.closing = true; fadeOut.restart(); fadeAudio.restart() }
    function finish() { intro.active = false; clock.stop(); welcome.stop(); intro.closing = false; intro.opacity = 1; intro.host.lastFocus() }
    onTtChanged: {
        if (intro.tt > 6.3 && intro.tt < 6.4) intro.measureTargets()      // por si la ventana cambió de tamaño
        if (intro.tt >= intro.total && !intro.closing) intro.finish()
    }

    NumberAnimation { id: clock; target: intro; property: "tt"; from: 0; to: intro.total + 0.1; duration: (intro.total + 0.1) * 1000 }
    NumberAnimation { id: fadeOut; target: intro; property: "opacity"; to: 0; duration: 450; easing.type: Easing.InOutQuad
        onFinished: intro.finish() }
    NumberAnimation { id: fadeAudio; target: welcome; property: "volume"; to: 0; duration: 400 }
    // SoundEffect y no MediaPlayer: el reproductor de vídeo (FFmpeg) abre un dispositivo Vulkan y con la capa global de MangoHud tumbaba Big Mode.
    SoundEffect { id: welcome; source: Qt.resolvedUrl("sounds/omnia/welcome.wav") }

    Keys.onPressed: function(e) { intro.skip(); e.accepted = true }
    MouseArea { anchors.fill: parent; onClicked: intro.skip() }

    // ---- escena: fondo de Big Mode, onda, cometa, barra y textos. Se funde al final para dejar ver la barra real y el Inicio.
    Item {
        id: scene
        anchors.fill: parent
        opacity: 1 - intro.ease((intro.tt - 8.6) / 0.9)

        Rectangle { anchors.fill: parent; color: "#070B12" }
        GE.RadialGradient {        // luz azul abajo a la izquierda (respira con los graves)
            x: -240 * intro.u; y: intro.height * 0.48
            width: 1040 * intro.u * (1 + intro.energy[0] * 0.15); height: width
            opacity: 0.75 + intro.energy[0] * 0.35
            gradient: Gradient { GradientStop { position: 0.0; color: "#731C4E8A" } GradientStop { position: 0.5; color: "#00070B12" } }
        }
        GE.RadialGradient {        // luz violeta arriba a la derecha
            x: intro.width - 840 * intro.u; y: -360 * intro.u
            width: 1120 * intro.u * (1 + intro.energy[0] * 0.12); height: width
            opacity: 0.75 + intro.energy[0] * 0.3
            gradient: Gradient { GradientStop { position: 0.0; color: "#596779DA" } GradientStop { position: 0.5; color: "#00070B12" } }
        }
        Constellation {             // el mismo fondo de Big Mode: puntos que se desplazan y se enlazan
            anchors.fill: parent
            running: intro.active
            tint: "#336599"
            intensity: 0.75 + intro.energy[0] * 0.5
        }

        // la barra superior se despliega desde el logo hacia la derecha, con un reflejo que la cruza una vez
        Rectangle {
            id: bar
            readonly property real p: intro.easeInOut((intro.tt - 7.9) / 1.05)
            x: intro.targetBar.x; y: intro.targetBar.y
            height: intro.targetBar.height
            width: intro.lerp(intro.targetLogo.x + intro.targetLogo.width + 14 * intro.u - intro.targetBar.x, intro.targetBar.width, p)
            visible: intro.tt > 7.8
            opacity: intro.ease((intro.tt - 7.8) / 0.3)
            radius: 26 * intro.host.s
            color: "#14FFFFFF"; border.width: 1; border.color: "#29FFFFFF"
            clip: true
            Rectangle {
                readonly property real p: intro.span(intro.tt, 8.6, 9.5)
                visible: p > 0 && p < 1
                width: 260 * intro.u; height: parent.height
                x: p * (parent.width + width) - width
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#00FFFFFF" }
                    GradientStop { position: 0.5; color: "#1AFFFFFF" }
                    GradientStop { position: 1; color: "#00FFFFFF" }
                }
            }
        }

        // dos ondas salen del aro de Omnia (no del punto): empiezan del tamaño del aro y se expanden
        Repeater {
            model: [3.65, 3.95]
            delegate: Item {
                id: wave
                required property real modelData
                readonly property real d: intro.tt - modelData
                readonly property real k: intro.ease(d / 2.2)
                readonly property real r: 36 * intro.logoSize / 104 + k * 560 * intro.f * (1 + intro.energy[0] * 0.15)
                visible: d > 0 && d < 2.2 && intro.tt < 7.1
                x: intro.cx - r; y: intro.cy - r; width: 2 * r; height: 2 * r
                opacity: 0.75 * (1 - k)
                Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: 26 * intro.u * (1 - wave.k) + 6 * intro.u; border.color: "#2678DFEF" }
                Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: Math.max(1.5, 3 * intro.u); border.color: "#AAF0FF" }
            }
        }

        // «Omnia» y el saludo con datos reales: entran desenfocados
        Text {
            id: word
            x: 0; width: intro.width; horizontalAlignment: Text.AlignHCenter
            y: intro.cy + intro.logoSize / 2 + 34 * intro.u
            readonly property real pin: intro.ease((intro.tt - 4.7) / 0.7)
            readonly property real pout: intro.ease((intro.tt - 6.7) / 0.5)
            text: "Omnia"
            color: intro.host.ink; font.family: intro.host.uiFont; font.pixelSize: 84 * intro.u; font.weight: Font.Bold
            font.letterSpacing: (0.3 - 0.27 * pin) * 84 * intro.u
            opacity: pin * (1 - pout)
            transform: Translate { y: (1 - word.pin) * 20 * intro.u - word.pout * 12 * intro.u }
            layer.enabled: word.pin > 0 && word.pin < 1
            layer.effect: MultiEffect { blurEnabled: true; blurMax: 32; blur: 1 - word.pin }
        }
        Column {
            id: hello
            x: 0; width: intro.width
            y: intro.cy + intro.logoSize / 2 + 150 * intro.u
            spacing: 8 * intro.u
            readonly property real pin: intro.ease((intro.tt - 5.3) / 0.6)
            readonly property real pout: intro.ease((intro.tt - 6.6) / 0.45)
            opacity: pin * (1 - pout)
            transform: Translate { y: (1 - hello.pin) * 12 * intro.u }
            layer.enabled: hello.pin > 0 && hello.pin < 1
            layer.effect: MultiEffect { blurEnabled: true; blurMax: 24; blur: 1 - hello.pin }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter
                text: intro.api.userName ? qsTr("Bienvenido de nuevo, %1").arg(intro.api.userName) : qsTr("Bienvenido de nuevo")
                color: "#C9D6E4"; font.family: intro.host.uiFont; font.pixelSize: 32 * intro.u; font.weight: Font.DemiBold
            }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter
                readonly property var games: (intro.api.games || []).filter(function(g) { return !g.hidden })
                readonly property int updates: games.filter(function(g) { return !!g.updateAvailable }).length
                readonly property var fam: ({ xbox: "Xbox", ps: "PlayStation", "switch": "Switch", deck: "Steam Deck" })
                // plurales explícitos: «%n juego(s)» solo se resolvía en inglés y en español salía «11 juego(s)»
                text: [games.length === 1 ? qsTr("1 juego") : qsTr("%1 juegos").arg(games.length),
                       updates === 1 ? qsTr("1 actualización") : updates > 1 ? qsTr("%1 actualizaciones").arg(updates) : "",
                       intro.api.padOn ? ((fam[intro.api.padFamily] || qsTr("Mando")) + (intro.api.padBattery && intro.api.padBattery.level !== undefined ? " " + qsTr("al %1 %").arg(intro.api.padBattery.level) : "")) : ""]
                      .filter(function(x) { return x }).join("  ·  ")
                color: "#A9BDD3"; font.family: intro.host.uiFont; font.pixelSize: 22 * intro.u
            }
        }
    }

    // ---- logo: se dibuja en el centro y viaja en arco hasta el logo de la barra (encima de todo, llega exacto a su sitio)
    Item {
        id: logo
        objectName: "introLogo"
        readonly property real travel: intro.easeInOut((intro.tt - 7.0) / 1.05)
        readonly property real size: intro.lerp(intro.logoSize, intro.targetLogo.width, travel) * (1 + 0.06 * Math.sin(travel * Math.PI))
        // centro en una curva (Bézier cuadrática) en lugar de en línea recta: el viaje se ve más natural
        readonly property real fromX: intro.cx
        readonly property real fromY: intro.cy
        readonly property real toX: intro.targetLogo.x + intro.targetLogo.width / 2
        readonly property real toY: intro.targetLogo.y + intro.targetLogo.height / 2
        readonly property real ctrlX: intro.lerp(fromX, toX, 0.35)
        readonly property real ctrlY: toY - 6 * intro.u
        readonly property real centerX: (1 - travel) * (1 - travel) * fromX + 2 * (1 - travel) * travel * ctrlX + travel * travel * toX
        readonly property real centerY: (1 - travel) * (1 - travel) * fromY + 2 * (1 - travel) * travel * ctrlY + travel * travel * toY
        width: size; height: size
        x: centerX - size / 2
        y: centerY - size / 2
        opacity: 1 - intro.ease((intro.tt - 9.3) / 0.4)
        // El dibujo va en coordenadas del SVG original (viewBox 25 20 104 104) y se escala al tamaño actual.
        Item {
            width: 104; height: 104
            transform: Scale { xScale: logo.size / 104; yScale: logo.size / 104 }
            // brillo del trazo mientras se dibuja: una copia ancha y desenfocada que se apaga al terminar
            Item {
                x: -25; y: -20
                width: 154; height: 144
                opacity: intro.glowK * (0.8 + intro.energy[0] * 0.4)
                visible: opacity > 0.01 && intro.tt > intro.draw0
                layer.enabled: visible
                layer.effect: MultiEffect { blurEnabled: true; blurMax: 32; blur: 0.7 }
                Shape {
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        fillColor: "transparent"
                        strokeColor: "#9978DFEF"
                        strokeWidth: 20
                        capStyle: ShapePath.RoundCap
                        joinStyle: ShapePath.RoundJoin
                        strokeStyle: ShapePath.DashLine
                        dashPattern: [intro.strokeUnits * 8 / 20 + 1, intro.strokeUnits * 8 / 20 + 1]
                        dashOffset: (intro.strokeUnits * 8 / 20 + 1) * (1 - intro.drawK)
                        PathSvg { path: "M44 87a36 36 0 0 1 57-42l14-8-1 26-25-9 10-4a29 29 0 1 0-12 49" }
                    }
                }
            }
            Shape {
                x: -25; y: -20
                width: 154; height: 144
                preferredRendererType: Shape.CurveRenderer
                ShapePath {         // pista del aro
                    fillColor: "transparent"
                    strokeColor: Qt.rgba(30 / 255, 52 / 255, 72 / 255, intro.ease((intro.tt - intro.draw0) / 1.4))
                    strokeWidth: 13
                    PathAngleArc { centerX: 77; centerY: 72; radiusX: 36; radiusY: 36; startAngle: 0; sweepAngle: 360 }
                }
                ShapePath {         // aro con flecha que dibuja el cometa
                    fillColor: "transparent"
                    strokeWidth: 8
                    capStyle: ShapePath.RoundCap
                    joinStyle: ShapePath.RoundJoin
                    strokeStyle: ShapePath.DashLine
                    dashPattern: [intro.strokeUnits + 1, intro.strokeUnits + 1]
                    dashOffset: (intro.strokeUnits + 1) * (1 - intro.drawK)
                    strokeGradient: LinearGradient {
                        x1: 41; y1: 108; x2: 113; y2: 36
                        GradientStop { position: 0; color: "#6779DA" }
                        GradientStop { position: 1; color: "#78DFEF" }
                    }
                    PathSvg { path: "M44 87a36 36 0 0 1 57-42l14-8-1 26-25-9 10-4a29 29 0 1 0-12 49" }
                }
            }
            Rectangle {             // el punto cae con un rebote suave, sin brillo
                width: 8; height: 8; radius: 4
                x: 102 - 25 - 4; y: 96 - 20 - 4
                color: "#80DDEA"
                scale: intro.tt < 3.9 ? 0 : intro.easeOutBack(intro.span(intro.tt, 3.9, 4.25))
                visible: intro.tt >= 3.9
            }
        }
    }

    // ---- el cometa: estela, chispas y cabeza (encima del trazo)
    Item {
        id: comet
        objectName: "introComet"
        anchors.fill: parent
        visible: intro.tt > 0.2 && intro.tt < intro.draw1 + 0.95
        Repeater {          // estela: la posición del cometa en los instantes anteriores
            model: 26
            delegate: GE.RadialGradient {
                required property int index
                readonly property real lag: (index + 1) * 0.014
                readonly property point p: intro.cometAt(intro.tt - lag)
                readonly property real sz: (16 - index * 0.45) * 2.2 * intro.f
                visible: intro.tt - lag > 0.2 && intro.tt < intro.draw1
                x: p.x - sz / 2; y: p.y - sz / 2; width: sz; height: sz
                opacity: 0.42 - index * 0.015
                gradient: Gradient {
                    GradientStop { position: 0; color: "#E6F7FF" }
                    GradientStop { position: 0.2; color: "#8878DFEF" }
                    GradientStop { position: 0.5; color: "#0078DFEF" }
                }
            }
        }
        Repeater {          // chispas que se desprenden de la punta mientras dibuja (deterministas: dependen solo del tiempo)
            model: 70
            delegate: Rectangle {
                id: spark
                required property int index
                readonly property real born: intro.draw0 + index * 0.029
                readonly property real d: intro.tt - born
                readonly property point from: intro.pathAt(intro.easeInOutSine(intro.span(born, intro.draw0, intro.draw1)))
                readonly property real ang: intro.rnd(index, 1) * 2 * Math.PI
                readonly property real v: (18 + intro.rnd(index, 2) * 40) * 2 * intro.f
                readonly property real life: clamp01(1 - d / 0.9)
                function clamp01(p) { return Math.max(0, Math.min(1, p)) }
                visible: d > 0 && d < 0.9
                width: Math.max(1, 6 * intro.f * life); height: width; radius: width / 2
                x: from.x + Math.cos(ang) * v * d - width / 2
                y: from.y + Math.sin(ang) * v * d + d * d * 40 * intro.f - height / 2
                color: "#DFF8FF"
                opacity: life * 0.9
            }
        }
        GE.RadialGradient {         // cabeza: halo y núcleo
            readonly property point p: intro.cometAt(intro.tt)
            readonly property real sz: (180 + intro.energy[1] * 50) * intro.f
            visible: intro.tt < intro.draw1
            x: p.x - sz / 2; y: p.y - sz / 2; width: sz; height: sz
            gradient: Gradient {
                GradientStop { position: 0; color: "#FFFFFFFF" }
                GradientStop { position: 0.06; color: "#E6DCF5FF" }
                GradientStop { position: 0.16; color: "#7078DFEF" }
                GradientStop { position: 0.5; color: "#006779DA" }
            }
        }
    }
}
