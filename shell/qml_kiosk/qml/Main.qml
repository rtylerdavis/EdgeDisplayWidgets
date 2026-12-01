import QtQuick
import QtQuick.Controls

/*
 * The dashboard window.
 *
 * A page is laid out from the same `grid.columns` / `grid.rows` the settings
 * window writes, and a widget sits at its `col`/`row` with its
 * `colspan`/`rowspan`. The tiles are placed by hand rather than by a
 * GridLayout, because GridLayout shares space by the items' own sizes and
 * knows neither `fr` ratios nor fixed column widths. The pixel offsets come
 * from grid.py through `bridge.trackSpans`.
 */
ApplicationWindow {
    id: win
    visible: true
    width: 2560
    height: 720
    color: theme ? theme["bg"] : "#0a0a0a"
    title: "Edge Dashboard"
    // Behind everything, so it has to come first.
    Wallpaper {
        anchors.fill: parent
        sources: bridge.wallpapers
        // While the pages are rebuilt there is no view, and falling back to 0
        // would fade to the first page's picture and back on every save.
        page: deck.item ? deck.item.currentIndex : deck.wanted
    }

    /*
     * No decoration: this is a display, not a window anyone moves around.
     *
     * Qt.Tool is what keeps it out of the task list and Alt+Tab, but only on
     * X11, where it becomes _NET_WM_WINDOW_TYPE_UTILITY. Wayland has no window
     * types, so there the same job needs a compositor rule, which is what
     * scripts/window-rule.sh writes.
     */
    flags: Qt.Tool | Qt.FramelessWindowHint

    readonly property var theme: bridge.theme
    /*
     * `--gap` is a theme variable, not a constant: the default is 8 pixels and
     * the clean theme raises it to 12. Reading it here keeps the page margin
     * and the space between tiles right for every theme.
     */
    readonly property int gap: theme && theme["gap"] ? parseInt(theme["gap"]) : Style.pageGap

    /*
     * The dock: one tile that stays put while the pages swipe, along the
     * edge it ran along on its own page (see grid.split_dock). The pages
     * share what it leaves, and its own page is drawn as designed.
     */
    readonly property var dock: bridge.dock
    readonly property bool docked: !!dock
    readonly property string dockEdge: docked ? dock.edge : ""
    readonly property bool dockAcross: dockEdge === "left" || dockEdge === "right"
    /** Its width (left, right) or height (top, bottom), as on its own page. */
    readonly property real dockSize: docked
        ? bridge.dockThickness(dockAcross ? width - 2 * gap : height - 2 * gap, gap) : 0
    /*
     * Locked, with the lock screen switched on (see LockScreen.qml): the
     * pages and the dock are unloaded, not just covered, so nothing of the
     * dashboard is drawn or reachable by touch until the session unlocks.
     */
    readonly property bool lockShown: bridge.lockShown
    onLockShownChanged: {
        if (lockShown) {
            deck.wanted = deck.item ? deck.item.currentIndex : deck.wanted;
            // A question asked just before the lock is not answered by it.
            ask.close(false);
        }
    }

    /**
     * From the window's edge to the pages on the dock's side: the margin,
     * the dock, and the gap after it. The pages start right there, with no
     * inset of their own on that side, so one sliding past is cut off a gap
     * away from the dock rather than flush against it.
     */
    readonly property real dockRoom: docked ? gap + dockSize + gap : 0

    /*
     * The pages are rebuilt from scratch whenever the layout changes, rather
     * than left to follow the model.
     *
     * A Repeater inside a SwipeView lays the pages out correctly once, but it
     * does not survive a model reset: after the settings window saves, the
     * new page items are no longer positioned by the view and every page ends
     * up stacked on top of the first one. Recreating the view sidesteps that,
     * and costs nothing worth counting, because it only happens on a save.
     */
    Loader {
        id: deck
        active: !win.lockShown
        anchors.fill: parent
        anchors.leftMargin: win.dockEdge === "left" ? win.dockRoom : 0
        anchors.rightMargin: win.dockEdge === "right" ? win.dockRoom : 0
        anchors.topMargin: win.dockEdge === "top" ? win.dockRoom : 0
        anchors.bottomMargin: win.dockEdge === "bottom" ? win.dockRoom : 0
        // A page sliding in or out goes under nothing: it stops at the dock.
        clip: win.docked
        sourceComponent: pagesComponent
        /** The page that was open, to return to it after the rebuild. */
        property int wanted: 0
        onLoaded: item.currentIndex = Math.max(0, Math.min(wanted, item.count - 1))
    }

    Connections {
        target: bridge
        function onPagesChanged() {
            deck.wanted = deck.item ? deck.item.currentIndex : 0;
            deck.sourceComponent = null;
            deck.sourceComponent = pagesComponent;
            // Rebuilt with the pages, so a changed option or widget arrives.
            dockTile.sourceComponent = null;
            dockTile.sourceComponent = dockComponent;
        }
    }

    Loader {
        id: dockTile
        active: win.docked && !win.lockShown
        x: win.dockEdge === "right" ? win.width - win.gap - win.dockSize : win.gap
        y: win.dockEdge === "bottom" ? win.height - win.gap - win.dockSize : win.gap
        width: win.dockAcross ? win.dockSize : win.width - 2 * win.gap
        height: win.dockAcross ? win.height - 2 * win.gap : win.dockSize
        sourceComponent: dockComponent
    }

    Component {
        id: dockComponent
        PlacedTile {
            modelData: win.dock ? win.dock.widget : ({ "id": "" })
            theme: win.theme
            confirm: ask
        }
    }

    Component {
        id: pagesComponent

        SwipeView {
            id: swipe
            anchors.fill: parent

            Repeater {
                model: bridge.pages

                Item {
                    id: pageItem
                    required property var modelData
                    required property int index
                    readonly property var page: modelData

                    /*
                     * Only pages in view are drawn. A SwipeView keeps every
                     * page visible, so each frame processed all of them and
                     * a timer on a page nobody looked at still redrew the
                     * window. Measured from the scroll position rather than
                     * the current index, so both pages stay drawn while one
                     * slides in, however the move was started. Widgets see
                     * it in their own `visible` and can stop their timers.
                     */
                    visible: Math.abs(x - swipe.contentItem.contentX) < swipe.width

                    Item {
                        id: cells
                        anchors.fill: parent
                        /*
                         * The inset sits on each page rather than on the view,
                         * so two pages keep their distance while one is being
                         * dragged in. On the view the pages would touch during
                         * a swipe and the incoming tiles look glued to the
                         * outgoing ones.
                         */
                        anchors.margins: win.gap
                        anchors.leftMargin: win.dockEdge === "left" ? 0 : win.gap
                        anchors.rightMargin: win.dockEdge === "right" ? 0 : win.gap
                        anchors.topMargin: win.dockEdge === "top" ? 0 : win.gap
                        anchors.bottomMargin: win.dockEdge === "bottom" ? 0 : win.gap

                        /*
                         * [start, size] per track. Fixed tracks keep their
                         * pixels, the rest share what is left by their `fr`:
                         * `32px 1fr 2fr` is one 32 pixel track and two that
                         * split the remainder one to two.
                         */
                        readonly property var columnSpans: bridge.trackSpans(pageItem.index, "columns", width, win.gap)
                        readonly property var rowSpans: bridge.trackSpans(pageItem.index, "rows", height, win.gap)

                        /*
                         * The extent of `count` tracks from `first` (1-based,
                         * as in the config). A position past the last track
                         * is pulled back onto it, so a tile placed outside the
                         * grid still shows up instead of vanishing off-page.
                         */
                        function extent(list, first, count) {
                            if (!list || list.length === 0)
                                return [0, 0];
                            var a = Math.max(0, Math.min(first - 1, list.length - 1));
                            var b = Math.max(a, Math.min(a + Math.max(1, count) - 1, list.length - 1));
                            return [list[a][0], list[b][0] + list[b][1] - list[a][0]];
                        }

                        Repeater {
                            model: pageItem.page.widgets

                            PlacedTile {
                                readonly property var across: cells.extent(cells.columnSpans, modelData.col, modelData.colspan)
                                readonly property var down: cells.extent(cells.rowSpans, modelData.row, modelData.rowspan)
                                theme: win.theme
                                confirm: ask
                                x: across[0]
                                y: down[0]
                                width: across[1]
                                height: down[1]
                            }
                        }
                    }
                }
            }
        }
    }

    Loader {
        anchors.fill: parent
        z: 150
        active: win.lockShown
        sourceComponent: LockScreen {
            config: bridge.lockScreen
            theme: win.theme
        }
    }

    /* One confirm dialog for the whole window, handed to any widget that
       declares a `confirm` property. */
    Confirm {
        id: ask
        anchors.fill: parent
        theme: win.theme
        z: 100
    }

    /*
     * The scanline overlay four of the themes lay over the whole page with
     * `body::after`. One thin line every three pixels, drawn once: they never
     * move, so the scene graph batches them into a single node and they cost
     * nothing per frame.
     *
     * The stylesheets blend them with `screen`, which on these dark grounds
     * is close enough to painting them normally at the same alpha.
     */
    Repeater {
        model: bridge.effects.scanline_color !== "" && bridge.effects.scanline_period >= 1
               ? Math.ceil(win.height / bridge.effects.scanline_period) : 0
        Rectangle {
            required property int index
            z: 200
            x: 0
            y: index * bridge.effects.scanline_period
            width: win.width
            height: bridge.effects.scanline_thickness
            color: bridge.effects.scanline_color
        }
    }

    PageIndicator {
        // `swipe` lives inside the component now, so the dots read the view
        // through the loader and fall back to nothing while it is rebuilding.
        count: deck.item ? deck.item.count : 0
        currentIndex: deck.item ? deck.item.currentIndex : 0
        // Under the pages, which a dock may have moved off the window's middle.
        anchors.horizontalCenter: deck.horizontalCenter
        anchors.bottom: deck.bottom
        anchors.bottomMargin: 4
    }
}
