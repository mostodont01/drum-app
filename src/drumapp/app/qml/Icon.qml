import QtQuick
import QtQuick.Shapes

// Icons drawn as paths on a 24 x 24 grid, so no icon font is needed on the tablet.
Item {
    id: icon
    property string name: ""
    property color ink: "white"
    readonly property var paths: ({
        play: "M6 3 L21 12 L6 21 Z",
        pause: "M5 3 H10 V21 H5 Z M14 3 H19 V21 H14 Z",
        restart: "M4 4 H7 V20 H4 Z M20 4 V20 L8 12 Z",
        star: "M12 2 L15 9 L22 9.6 L16.6 14.3 L18.3 21.5 L12 17.6 L5.7 21.5 L7.4 14.3 L2 9.6 L9 9 Z",
        clear: "M5 3 L12 10 L19 3 L21 5 L14 12 L21 19 L19 21 L12 14 L5 21 L3 19 L10 12 L3 5 Z",
        back: "M9 4 H22 V20 H9 L2 12 Z",
        down: "M3 8 H21 L12 18 Z",
        volume: "M3 9 H8 L14 4 V20 L8 15 H3 Z M17 8 H19 V16 H17 Z",
        random: "M4 4 H20 V20 H4 Z M7 7 V10 H10 V7 Z M14 14 V17 H17 V14 Z M10.5 10.5 V13.5 H13.5 V10.5 Z"
    })
    implicitWidth: 24; implicitHeight: 24
    Shape {
        width: 24; height: 24
        scale: icon.width / 24
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: -1
            fillColor: icon.ink
            fillRule: ShapePath.OddEvenFill
            PathSvg { path: icon.paths[icon.name] || "" }
        }
    }
}
