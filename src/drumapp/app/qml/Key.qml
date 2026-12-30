import QtQuick

// A flat touch button: text or a drawn icon.
Rectangle {
    id: key
    property string text: ""
    property string icon: ""
    property color ink: "#f3efe6"
    property real textSize: 24
    signal tapped()
    implicitWidth: 64; implicitHeight: 64
    radius: 10
    color: area.pressed ? "#4a4438" : "#2b2822"
    Accessible.role: Accessible.Button
    Accessible.name: text || icon
    Text { anchors.centerIn: parent; visible: !key.icon; text: key.text; color: key.ink; font.pixelSize: key.textSize }
    Icon { anchors.centerIn: parent; visible: key.icon; name: key.icon; ink: key.ink; width: Math.min(parent.width, parent.height) * 0.5; height: width }
    MouseArea { id: area; anchors.fill: parent; onClicked: key.tapped() }
}
