pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: win
    required property QtObject backend
    property bool kiosk: false
    readonly property color amber: "#e8a33d"
    readonly property color ink: "#f3efe6"
    readonly property color dim: "#a79f8f"

    width: 1280; height: 800
    minimumWidth: 640; minimumHeight: 480
    title: "Drum app"
    color: "#171512"
    visible: true
    visibility: kiosk ? Window.FullScreen : Window.Windowed

    function clock(ms) {
        const s = Math.max(0, Math.floor(ms / 1000))
        return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0")
    }
    function openTab(name) { box.clear(); backend.openTab(name); list.positionViewAtBeginning(); list.currentIndex = -1 }
    function randomSong() { list.forceActiveFocus(); backend.playRandom() }
    // Space and the left / right arrows belong to the open song, except while a search is being typed.
    function playerKey(event) {
        if (!backend.key || (box.activeFocus && box.text) || (event.modifiers & (Qt.ControlModifier | Qt.AltModifier))) return false
        if (event.key !== Qt.Key_Space && event.key !== Qt.Key_Left && event.key !== Qt.Key_Right) return false
        if (!event.isAutoRepeat) {
            if (event.key === Qt.Key_Space) backend.toggle()
            else backend.skip(event.key === Qt.Key_Left ? -10 : 10)
        }
        return true
    }
    function choose(key) { list.forceActiveFocus(); backend.play(key) }

    Shortcut { sequence: "Ctrl+F"; onActivated: { box.forceActiveFocus(); box.selectAll() } }
    // Esc closes the song first, then clears the search.
    Shortcut { sequence: "Escape"; onActivated: { if (win.backend.key) win.backend.close(); else { box.clear(); box.forceActiveFocus() } } }
    Shortcut { sequence: "Tab"; autoRepeat: false; onActivated: win.randomSong() }
    Shortcut { sequence: "Ctrl+Right"; autoRepeat: false; onActivated: if (win.backend.key) win.backend.next() }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {     // search
            Layout.fillWidth: true
            Layout.margins: 16
            implicitHeight: 72
            radius: 12
            color: "#24211c"
            border.width: 2
            border.color: box.activeFocus ? win.amber : "#3a362e"
            TextInput {
                id: box
                objectName: "searchBox"
                anchors { left: parent.left; right: clear.left; leftMargin: 22; rightMargin: 12; verticalCenter: parent.verticalCenter }
                color: win.ink; font.pixelSize: 30; clip: true
                selectionColor: win.amber; selectedTextColor: "#171512"
                focus: true
                Keys.onDownPressed: if (list.count) { list.currentIndex = 0; list.forceActiveFocus() }
                Keys.onPressed: event => { event.accepted = win.playerKey(event) }
                onTextChanged: { win.backend.search(text); list.positionViewAtBeginning() }
                onAccepted: if (list.count) win.choose(win.backend.songs.data(win.backend.songs.index(0, 0), Qt.UserRole + 1))
                Text { visible: !box.text; text: "Search a song, band or genre"; color: win.dim; font.pixelSize: 30 }
            }
            TapHandler { onTapped: box.forceActiveFocus() }
            Key {
                id: clear
                objectName: "clear"
                anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                implicitWidth: 56; implicitHeight: 56
                visible: box.text; icon: "clear"; ink: win.dim
                onTapped: { box.clear(); box.forceActiveFocus() }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 24; Layout.rightMargin: 24; Layout.bottomMargin: 8
            spacing: 10
            Repeater {
                model: [["all", "All songs"], ["favourites", "Favourites"], ["recent", "Recent"]]
                Key {
                    id: tab
                    required property var modelData
                    readonly property bool on: win.backend.tab === modelData[0] && !win.backend.query.trim()
                    objectName: "tab_" + modelData[0]
                    implicitWidth: 150; implicitHeight: 52
                    text: modelData[1]; textSize: 20
                    ink: on ? "#171512" : win.ink
                    color: on ? win.amber : "#2b2822"
                    onTapped: win.openTab(modelData[0])
                }
            }
            Text { objectName: "heading"; Layout.fillWidth: true; Layout.leftMargin: 10; text: win.backend.heading; color: win.dim; font.pixelSize: 20; elide: Text.ElideRight }
            Key { objectName: "random"; visible: list.count > 1; implicitWidth: 230; implicitHeight: 52; text: "Random song (Tab)"; textSize: 20; onTapped: win.randomSong() }
        }

        RowLayout {
        Layout.fillWidth: true; Layout.fillHeight: true
        spacing: 0
        ListView {
            id: list
            objectName: "songList"
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true
            model: win.backend.songs
            reuseItems: true
            keyNavigationEnabled: true
            // Arrows pick, Enter plays, and any letter starts a new search (Space is play / pause).
            Keys.onPressed: event => {
                if (win.playerKey(event)) {
                    // done
                } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                    if (currentItem) win.choose(currentItem.key)
                } else if (event.key === Qt.Key_Up && currentIndex <= 0) {
                    box.forceActiveFocus()
                } else if (event.key === Qt.Key_PageDown || event.key === Qt.Key_PageUp) {
                    const page = Math.max(1, Math.floor(height / 76) - 1)
                    currentIndex = Math.max(0, Math.min(count - 1, currentIndex + (event.key === Qt.Key_PageDown ? page : -page)))
                } else if (event.key === Qt.Key_Home || event.key === Qt.Key_End) {
                    currentIndex = event.key === Qt.Key_Home ? 0 : count - 1
                } else if (event.key === Qt.Key_Backspace) {
                    box.forceActiveFocus()
                } else if (/^[^\s\x00-\x1f\x7f]$/.test(event.text) && !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier))) {
                    box.text = event.text
                    box.forceActiveFocus()
                } else return
                event.accepted = true
            }
            delegate: Rectangle {
                id: row
                required property string key
                required property string title
                required property string artist
                required property string genre
                required property int bpm
                required property real length
                required property bool favourite
                readonly property bool current: key === win.backend.key
                width: list.width; height: 76
                color: tap.pressed ? "#2f2b24" : current ? "#26221b" : "transparent"
                Rectangle { anchors.fill: parent; visible: row.ListView.isCurrentItem && list.activeFocus; color: "transparent"; border.width: 2; border.color: win.dim; radius: 6 }
                Rectangle { visible: row.current; width: 6; height: parent.height; color: win.amber }
                MouseArea { id: tap; anchors.fill: parent; onClicked: win.choose(row.key) }
                RowLayout {
                    anchors { fill: parent; leftMargin: 24; rightMargin: 16 }
                    spacing: 16
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        Text { Layout.fillWidth: true; text: row.title; color: row.current ? win.amber : win.ink; font.pixelSize: 25; elide: Text.ElideRight; textFormat: Text.PlainText }
                        Text { Layout.fillWidth: true; text: row.artist; color: win.dim; font.pixelSize: 18; elide: Text.ElideRight; textFormat: Text.PlainText }
                    }
                    Text { visible: win.width > 900; Layout.preferredWidth: 260; text: row.genre; color: win.dim; font.pixelSize: 18; elide: Text.ElideRight; textFormat: Text.PlainText }
                    Text { Layout.preferredWidth: 90; horizontalAlignment: Text.AlignRight; text: row.bpm ? row.bpm + " BPM" : ""; color: win.dim; font.pixelSize: 18 }
                    Text { Layout.preferredWidth: 56; horizontalAlignment: Text.AlignRight; text: win.clock(row.length * 1000); color: win.dim; font.pixelSize: 18 }
                    Key { implicitWidth: 60; implicitHeight: 60; color: "transparent"; icon: "star"; ink: row.favourite ? win.amber : "#4a4438"; onTapped: win.backend.toggleFavourite(row.key) }
                }
            }
            Text {
                anchors.centerIn: parent
                visible: !list.count
                horizontalAlignment: Text.AlignHCenter
                text: win.backend.query.trim() ? "Nothing found. Try the band's name or fewer words."
                    : win.backend.tab === "favourites" ? "Tap the star next to a song to keep it here."
                    : win.backend.tab === "recent" ? "Songs you play show up here."
                    : "Copy songs here from the laptop with: drumapp sync"
                color: win.dim; font.pixelSize: 24
            }
        }
        Item {     // the scroll bar of the whole library: tap or slide along the letters
            id: letters
            objectName: "letters"
            readonly property string all: "#ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            readonly property int topRow: visible ? Math.max(0, list.indexAt(10, list.contentY + 40)) : 0
            readonly property string at: strip.pressed ? strip.letter : visible ? win.backend.letterOfRow(topRow) : ""
            visible: win.backend.tab === "all" && !win.backend.query.trim() && list.count > 30
            Layout.fillHeight: true; Layout.preferredWidth: 72
            Rectangle { anchors.fill: parent; anchors.margins: 4; radius: 10; color: strip.pressed ? "#2f2b24" : "#211e19" }
            Column {
                anchors.fill: parent
                Repeater {
                    model: letters.all.split("")
                    Text {
                        required property string modelData
                        width: letters.width; height: letters.height / letters.all.length
                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                        text: modelData
                        color: letters.at === modelData ? win.amber : win.dim
                        font.bold: letters.at === modelData
                        font.pixelSize: Math.max(9, Math.min(18, height * 0.95))
                    }
                }
            }
            MouseArea {
                id: strip
                property string letter: ""
                anchors.fill: parent
                preventStealing: true
                function jump(y) {
                    letter = letters.all[Math.max(0, Math.min(letters.all.length - 1, Math.floor(y / height * letters.all.length)))]
                    list.cancelFlick()
                    list.positionViewAtIndex(win.backend.rowOfLetter(letter), ListView.Beginning)
                }
                onPressed: mouse => jump(mouse.y)
                onPositionChanged: mouse => jump(mouse.y)
            }
        }
        }

        Rectangle {     // player
            Layout.fillWidth: true
            visible: win.backend.key !== ""
            implicitHeight: 176
            color: "#211e19"
            ColumnLayout {
                anchors { fill: parent; leftMargin: 24; rightMargin: 24; topMargin: 6; bottomMargin: 12 }
                spacing: 0
                RowLayout {
                    spacing: 16
                    Text { text: win.clock(seek.dragging ? seek.shown * win.backend.duration : win.backend.position); color: win.dim; font.pixelSize: 20; Layout.preferredWidth: 56 }
                    Bar {
                        id: seek
                        objectName: "seek"
                        Layout.fillWidth: true
                        value: win.backend.duration ? win.backend.position / win.backend.duration : 0
                        onReleased: value => win.backend.seek(value * win.backend.duration)
                    }
                    Text { text: win.clock(win.backend.duration); color: win.dim; font.pixelSize: 20; Layout.preferredWidth: 56; horizontalAlignment: Text.AlignRight }
                }
                RowLayout {
                    Layout.fillHeight: true
                    spacing: 16
                    Key { objectName: "restart"; implicitWidth: 84; implicitHeight: 84; icon: "restart"; onTapped: win.backend.restart() }
                    Key {
                        objectName: "playPause"
                        implicitWidth: 150; implicitHeight: 84
                        color: win.amber; ink: "#171512"
                        icon: win.backend.playing ? "pause" : "play"
                        onTapped: win.backend.toggle()
                    }
                    Key { objectName: "next"; implicitWidth: 84; implicitHeight: 84; icon: "next"; onTapped: win.backend.next() }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        Text { objectName: "nowPlaying"; Layout.fillWidth: true; text: win.backend.title; color: win.ink; font.pixelSize: 28; elide: Text.ElideRight; textFormat: Text.PlainText }
                        Text { Layout.fillWidth: true; text: win.backend.artist + (win.backend.bpm ? "  ·  " + win.backend.bpm + " BPM" : ""); color: win.dim; font.pixelSize: 20; elide: Text.ElideRight; textFormat: Text.PlainText }
                    }
                    Key { implicitWidth: 72; implicitHeight: 72; color: "transparent"; icon: "star"; ink: win.backend.favourite ? win.amber : "#4a4438"; onTapped: win.backend.toggleFavourite(win.backend.key) }
                    Icon { name: "volume"; ink: win.dim; Layout.preferredWidth: 30; Layout.preferredHeight: 30 }
                    Bar { objectName: "volume"; Layout.preferredWidth: win.width * 0.2; value: win.backend.volume; fill: win.dim; onMoved: value => win.backend.volume = value }
                    Key { objectName: "close"; implicitWidth: 72; implicitHeight: 72; icon: "clear"; ink: win.dim; onTapped: win.backend.close() }
                }
            }
        }

    }

    Text {     // the letter under the finger, large
        anchors.centerIn: parent
        visible: strip.pressed
        text: strip.letter; color: win.amber; font.pixelSize: 180; font.bold: true
    }

    Rectangle {
        id: toast
        property alias text: toastText.text
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 200 }
        width: Math.min(toastText.implicitWidth + 48, win.width - 48); height: toastText.implicitHeight + 28
        radius: 12; color: "#7a2e1f"; visible: hide.running
        Text { id: toastText; objectName: "toast"; anchors.centerIn: parent; width: Math.min(implicitWidth, win.width - 96); wrapMode: Text.Wrap; color: win.ink; font.pixelSize: 22; textFormat: Text.PlainText }
        Timer { id: hide; interval: 5000 }
        Connections { target: win.backend; function onMessage(text) { toast.text = text; hide.restart() } }
    }
}
