import QtQuick

// A slider with a large touch area. Emits moved() while dragging and released() at the end.
Item {
    id: bar
    property real value: 0          // 0..1, set from outside
    property color fill: "#e8a33d"
    readonly property bool dragging: area.pressed
    readonly property real shown: dragging ? area.at : Math.max(0, Math.min(1, value))
    signal moved(real value)
    signal released(real value)
    implicitHeight: 56
    Rectangle {
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width; height: 10; radius: 5; color: "#3a362e"
        Rectangle { width: parent.width * bar.shown; height: parent.height; radius: 5; color: bar.fill }
    }
    Rectangle {
        width: 28; height: 28; radius: 14; color: "#f3efe6"
        anchors.verticalCenter: parent.verticalCenter
        x: (bar.width - width) * bar.shown
    }
    MouseArea {
        id: area
        property real at: 0
        anchors.fill: parent
        preventStealing: true
        function track(x) { at = Math.max(0, Math.min(1, x / width)); bar.moved(at) }
        onPressed: mouse => track(mouse.x)
        onPositionChanged: mouse => track(mouse.x)
        onReleased: bar.released(at)
    }
}
