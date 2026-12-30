import QtQuick
import QtQuick.Layouts

// A small on-screen keyboard. Search ignores accents, so plain letters are enough.
Rectangle {
    id: board
    signal typed(string text)
    signal erased()
    signal hidden()
    color: "#1f1d19"
    implicitHeight: 4 * 68 + 5 * 8
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 8; spacing: 8
        Repeater {
            model: ["1234567890", "qwertzuiop", "asdfghjkl", "yxcvbnm"]
            RowLayout {
                id: line
                required property string modelData
                required property int index
                Layout.fillWidth: true; Layout.fillHeight: true
                spacing: 8
                Repeater {
                    model: line.modelData.split("")
                    Key {
                        required property string modelData
                        objectName: "key_" + modelData
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1
                        text: modelData.toUpperCase()
                        onTapped: board.typed(modelData)
                    }
                }
                Key {
                    objectName: "key_erase"
                    visible: line.index === 2
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1
                    icon: "back"; onTapped: board.erased()
                }
                Key {
                    objectName: "key_space"
                    visible: line.index === 3
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 2
                    text: "space"; textSize: 20; onTapped: board.typed(" ")
                }
                Key {
                    objectName: "key_hide"
                    visible: line.index === 3
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1
                    icon: "down"; onTapped: board.hidden()
                }
            }
        }
    }
}
