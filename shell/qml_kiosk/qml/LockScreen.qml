import QtQuick
import "WeatherCodes.js" as Codes

/*
 * What the Edge shows while the session is locked, when the lock screen is
 * switched on: the wallpapers (a slideshow when there are several, each
 * fading into the next), darkened by `dim`, with the clock on the left and,
 * if asked, the weather on the right, its conditions as white line icons.
 *
 * Nothing here reacts to touch: the dashboard is unloaded while this shows
 * (see Main.qml), and a tap lands on the MouseArea that covers it all.
 *
 * The clock and the weather drift a few pixels every minute, so nothing sits
 * on the same pixels for a whole night. Each can sit on a dark box (`panel`)
 * that keeps it readable over the light parts of a picture.
 *
 * `config` is bridge.lockScreen: enabled, clock (system, 24h, 12h), date,
 * seconds, weather (off, now, today, hours, days), wallpapers (file URLs),
 * slideshow_minutes, dim (percent).
 */
Item {
    id: root
    property var config: ({})
    property var theme
    property var weather: null

    readonly property var images: config && config.wallpapers ? config.wallpapers : []
    readonly property string weatherMode: config && config.weather ? config.weather : "today"
    readonly property bool twelveHour: {
        var mode = config && config.clock ? config.clock : "system"
        if (mode === "12h") return true
        if (mode === "24h") return false
        return /a/i.test(Qt.locale().timeFormat(Locale.ShortFormat))
    }
    function weatherTr(key) { return bridge.tr("widget.weather." + key) }

    // Swallows every touch: nothing under the lock screen is reachable.
    MouseArea { anchors.fill: parent }

    // -- the wallpapers ------------------------------------------------------

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#0b0f17" }
            GradientStop { position: 1; color: "#1a1f2b" }
        }
    }

    property int shown: 0
    property bool frontIsA: true
    function nextImage() {
        if (images.length < 2) return
        shown = (shown + 1) % images.length
        if (frontIsA) imageB.source = images[shown]
        else imageA.source = images[shown]
    }
    Image {
        id: imageA
        anchors.fill: parent
        source: root.images.length ? root.images[0] : ""
        fillMode: Image.PreserveAspectCrop
        sourceSize: Qt.size(2560, 720)
        asynchronous: true
        opacity: root.frontIsA ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 2000 } }
        onStatusChanged: if (status === Image.Ready && !root.frontIsA && source == root.images[root.shown]) root.frontIsA = true
    }
    Image {
        id: imageB
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        sourceSize: Qt.size(2560, 720)
        asynchronous: true
        opacity: root.frontIsA ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: 2000 } }
        onStatusChanged: if (status === Image.Ready && root.frontIsA && source == root.images[root.shown]) root.frontIsA = false
    }
    Timer {
        interval: Math.max(1, config && config.slideshow_minutes ? config.slideshow_minutes : 5) * 60000
        running: root.images.length > 1
        repeat: true
        onTriggered: root.nextImage()
    }
    onImagesChanged: {
        shown = 0
        frontIsA = true
        imageA.source = images.length ? images[0] : ""
        imageB.source = ""
    }

    // Darker overall by `dim`, and darker still under the text at both ends.
    Rectangle {
        anchors.fill: parent
        color: "black"
        opacity: (config && config.dim !== undefined ? config.dim : 25) / 100
    }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.rgba(0, 0, 0, 0.45) }
            GradientStop { position: 0.4; color: Qt.rgba(0, 0, 0, 0) }
            GradientStop { position: 0.6; color: Qt.rgba(0, 0, 0, 0) }
            GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, root.weatherMode !== "off" ? 0.45 : 0) }
        }
    }

    // -- time ----------------------------------------------------------------

    property date now: new Date()
    Timer {
        interval: config && config.seconds ? 1000 : 5000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.now = new Date()
    }
    readonly property string timeText: {
        var h = now.getHours(), m = now.getMinutes()
        var hh = twelveHour ? (h % 12 === 0 ? 12 : h % 12) : (h < 10 ? "0" + h : h)
        return hh + ":" + (m < 10 ? "0" : "") + m
    }
    readonly property string dateText: {
        // The locale's long date without the year: "Monday, December 1".
        var format = Qt.locale().dateFormat(Locale.LongFormat).replace(/[,.\s]*y+[.,]?/g, "").trim()
        return now.toLocaleDateString(Qt.locale(), format)
    }

    // Burn-in care: a small step somewhere else every minute.
    property real driftX: 0
    property real driftY: 0
    Timer {
        interval: 60000
        running: true
        repeat: true
        onTriggered: {
            root.driftX = Math.round((Math.random() * 2 - 1) * 18)
            root.driftY = Math.round((Math.random() * 2 - 1) * 14)
        }
    }

    Item {
        id: stage
        anchors.fill: parent
        anchors.leftMargin: 96
        anchors.rightMargin: 96
        transform: Translate {
            x: root.driftX
            y: root.driftY
            Behavior on x { NumberAnimation { duration: 3000; easing.type: Easing.InOutQuad } }
            Behavior on y { NumberAnimation { duration: 3000; easing.type: Easing.InOutQuad } }
        }

        // The boxes under the clock and the weather (`panel`, 0: none): they
        // keep both readable where a picture is light. They drift with them.
        readonly property real panel: (root.config && root.config.panel !== undefined ? root.config.panel : 35) / 100
        Rectangle {
            visible: stage.panel > 0
            anchors.fill: clock
            anchors.leftMargin: -44
            anchors.rightMargin: -48
            anchors.topMargin: -10
            anchors.bottomMargin: -30
            radius: 32
            color: Qt.rgba(0, 0, 0, stage.panel)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.08)
        }
        Rectangle {
            visible: stage.panel > 0 && weatherBlock.visible
            anchors.fill: weatherBlock
            anchors.leftMargin: -40
            anchors.rightMargin: -40
            anchors.topMargin: -26
            anchors.bottomMargin: -26
            radius: 32
            color: Qt.rgba(0, 0, 0, stage.panel)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.08)
        }

        Column {
            id: clock
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            spacing: 4
            Row {
                spacing: 18
                Shadowed {
                    text: root.timeText
                    pixelSize: 240
                    weight: Font.Light
                }
                Column {
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 42
                    spacing: 6
                    Shadowed {
                        visible: root.twelveHour
                        text: root.now.getHours() < 12 ? Qt.locale().amText : Qt.locale().pmText
                        pixelSize: 48
                        opacity: 0.85
                    }
                    Shadowed {
                        visible: root.config && root.config.seconds === true
                        text: (root.now.getSeconds() < 10 ? "0" : "") + root.now.getSeconds()
                        pixelSize: 48
                        opacity: 0.7
                        mono: true
                    }
                }
            }
            Shadowed {
                visible: !root.config || root.config.date !== false
                text: root.dateText
                pixelSize: 46
                opacity: 0.9
                leftPadding: 8
            }
        }

        // -- weather ---------------------------------------------------------

        Column {
            id: weatherBlock
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: 12
            visible: root.weatherMode !== "off" && root.weather !== null && root.weather.available === true
            readonly property var current: root.weather && root.weather.current ? root.weather.current : ({})
            readonly property var daily: root.weather && root.weather.daily ? root.weather.daily : ({})
            readonly property var hourly: root.weather && root.weather.hourly ? root.weather.hourly : ({})
            readonly property string unit: root.weather && root.weather.units ? root.weather.units.temperature || "°" : "°"
            function t(v) { return v === undefined || v === null || isNaN(v) ? "·" : Math.round(v) + "°" }
            /** Whether an hour is in daylight, by that day's own sunrise and sunset. */
            function daylight(iso) {
                var d = daily, dates = d.time || []
                var day = String(iso).slice(0, 10)
                for (var k = 0; k < dates.length; k++) {
                    if (dates[k] !== day) continue
                    var at = Date.parse(iso)
                    return at >= Date.parse((d.sunrise || [])[k]) && at < Date.parse((d.sunset || [])[k])
                }
                var hour = new Date(Date.parse(iso)).getHours()
                return hour >= 7 && hour < 19
            }

            Shadowed {
                anchors.right: parent.right
                visible: text !== ""
                text: root.weather && root.weather.location && root.weather.location.name ? root.weather.location.name : ""
                pixelSize: 28
                opacity: 0.75
                letterSpacing: 2
                caps: true
            }
            Row {
                anchors.right: parent.right
                spacing: 22
                ShadowGlyph {
                    anchors.verticalCenter: parent.verticalCenter
                    name: Codes.icon(weatherBlock.current.weather_code, weatherBlock.current.is_day !== false)
                    size: 120
                }
                Shadowed {
                    anchors.verticalCenter: parent.verticalCenter
                    text: weatherBlock.t(weatherBlock.current.temperature)
                    pixelSize: 150
                    weight: Font.Light
                }
            }
            Shadowed {
                anchors.right: parent.right
                text: {
                    var c = weatherBlock.current
                    var words = root.weatherTr("code." + Number(c.weather_code))
                    if (root.weatherMode === "now") return words
                    var d = weatherBlock.daily
                    var hi = d.temperature_max ? d.temperature_max[0] : null
                    var lo = d.temperature_min ? d.temperature_min[0] : null
                    return words + "   ↑ " + weatherBlock.t(hi) + "  ↓ " + weatherBlock.t(lo)
                }
                pixelSize: 38
                opacity: 0.9
            }
            // The next hours, or the next days.
            Row {
                anchors.right: parent.right
                spacing: 34
                visible: root.weatherMode === "hours" || root.weatherMode === "days"
                topPadding: 10
                Repeater {
                    model: {
                        var out = []
                        if (root.weatherMode === "hours") {
                            var h = weatherBlock.hourly, times = h.time || []
                            var start = Date.now() - 30 * 60000
                            for (var i = 0; i < times.length && out.length < 6; i++) {
                                if (Date.parse(times[i]) < start) continue
                                var hour = new Date(Date.parse(times[i])).getHours()
                                out.push({
                                    "head": root.twelveHour ? ((hour % 12 === 0 ? 12 : hour % 12) + (hour < 12 ? "a" : "p")) : (hour < 10 ? "0" + hour : "" + hour),
                                    "icon": Codes.icon((h.weather_code || [])[i], weatherBlock.daylight(times[i])),
                                    "value": weatherBlock.t((h.temperature || [])[i])
                                })
                            }
                        } else if (root.weatherMode === "days") {
                            var d = weatherBlock.daily, dates = d.time || []
                            for (var j = 1; j < dates.length && out.length < 5; j++) {
                                var p = String(dates[j]).split("-")
                                var day = new Date(Number(p[0]), Number(p[1]) - 1, Number(p[2]))
                                out.push({
                                    "head": day.toLocaleDateString(Qt.locale(), "ddd"),
                                    "icon": Codes.icon((d.weather_code || [])[j], true),
                                    "value": weatherBlock.t((d.temperature_max || [])[j]) + " " + weatherBlock.t((d.temperature_min || [])[j])
                                })
                            }
                        }
                        return out
                    }
                    delegate: Column {
                        required property var modelData
                        spacing: 4
                        Shadowed { anchors.horizontalCenter: parent.horizontalCenter; text: modelData.head; pixelSize: 26; opacity: 0.75 }
                        ShadowGlyph {
                            anchors.horizontalCenter: parent.horizontalCenter
                            name: modelData.icon
                            size: 58
                        }
                        Shadowed { anchors.horizontalCenter: parent.horizontalCenter; text: modelData.value; pixelSize: 30 }
                    }
                }
            }
        }
    }

    // The weather module's frames, as the tiles get them.
    Component.onCompleted: weather = bridge.cached("weather")
    Connections {
        target: bridge
        function onModuleUpdated(module) {
            if (module === "weather") root.weather = bridge.cached("weather")
        }
    }

    /* A white line icon with the same soft dark copy behind it as the text. */
    component ShadowGlyph: Item {
        id: shadowGlyph
        property string name: ""
        property int size: 44
        implicitWidth: size
        implicitHeight: size
        Glyph {
            x: Math.max(2, shadowGlyph.size / 40)
            y: Math.max(2, shadowGlyph.size / 40)
            name: shadowGlyph.name
            tint: "black"
            size: shadowGlyph.size
            opacity: 0.45
        }
        Glyph {
            name: shadowGlyph.name
            tint: "white"
            size: shadowGlyph.size
        }
    }

    /* White text with a soft dark copy behind it, readable on any picture. */
    component Shadowed: Item {
        id: shadowed
        property alias text: front.text
        property int pixelSize: 32
        property int weight: Font.Normal
        property bool mono: false
        property bool caps: false
        property real letterSpacing: 0
        property real leftPadding: 0
        implicitWidth: front.implicitWidth + leftPadding
        implicitHeight: front.implicitHeight
        Text {
            x: shadowed.leftPadding + Math.max(2, shadowed.pixelSize / 40)
            y: Math.max(2, shadowed.pixelSize / 40)
            text: front.text
            font: front.font
            color: "black"
            opacity: 0.45
        }
        Text {
            id: front
            x: shadowed.leftPadding
            color: "white"
            font.pixelSize: shadowed.pixelSize
            font.weight: shadowed.weight
            font.family: shadowed.mono && root.theme ? root.theme["font-mono"] : (root.theme ? root.theme["font-ui"] : "sans-serif")
            font.capitalization: shadowed.caps ? Font.AllUppercase : Font.MixedCase
            font.letterSpacing: shadowed.letterSpacing
        }
    }
}
