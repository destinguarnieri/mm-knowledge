# Backtest chart panels

Status: in progress

## Panel size presets — 2026-11-25

The Panels menu in `TradingViewChart.tsx` offers Normal (default) at 160 CSS pixels per lower pane and Compact at 80. `frontend/src/config/backtestPaneSizing.ts` owns these heights. Every lower pane is equal, including position, signals, performance, and optional volume/trade-count panes. Browser localStorage `btPaneSize:v1` persists the selection; unavailable or invalid storage falls back to Normal.

The original proportional sizing and subsequent fit-to-viewport cap are superseded: the cap could collapse both presets to the same size. Destin's screenshot had eight lower panels; the first browser test loaded a separate selection with twelve. The corrected behavior maintains exact 160/80px heights. When panes exceed the available height, the price pane stays pinned and lower panes scroll underneath. Vertical wheel gestures over lower panes scroll that section; main-chart wheel behavior and control-wheel zoom remain with the chart. Price uses remaining space when panes fit, otherwise reserves up to 320px (capped at half the viewport). The shared chart supplies the same control to Position Replay.

Sizing runs after pane creation, preset changes, and viewport resize; data updates preserve manual pane resizing. Switching presets uses the existing chart and preserves its time range. Price overlays remain pinned; drawing coordinates use the viewport, and an observer keeps overlay height aligned with manual price-pane resizing.

Verification: in-app browser measurements with the eight panels from Destin's screenshot showed all eight at 160px in Normal and 80px in Compact. Lower-panel wheel scrolling moved their canvas positions while the main canvas and overlay remained at the same top coordinate. Frontend TypeScript build check and `git diff --check` passed. Scoped Biome lint remains blocked by the repository's nested-root configuration error. An existing TanStack Router devtools console error was observed separately. Implementation committed in `mm_v04` as `7c29b5ba` on `feat/work`; not pushed.

## Toolbar dismissal — 2026-11-25

Draw, Indicators, and Panels use one toolbar-scoped document pointer listener to close open details menus on outside clicks, including switching to another menu. Clicks inside a menu keep it open. Native Candles/Indicators select controls retain browser dismissal behavior. Verified inside clicks, outside clicks, and switching menus in the in-app browser; TypeScript and whitespace checks passed. Destin separately confirmed the pinned-price/lower-panel scrolling behavior above as perfect.

## Hide lower panels — 2026-11-26

Added None beside Normal and Compact. None hides all lower panes (including optional volume/trade count) and the signal-settings footer, allowing price to fill the chart. It preserves the selected panel IDs, their order, colors, and volume preference. Switching back to Normal/Compact restores the selection at 160/80px. None persists under the existing `btPaneSize:v1` key. The old bulk None action is now labelled Clear selection to distinguish clearing checkbox preferences from temporarily hiding panes. Entering/leaving None rebuilds the chart like other pane-layout changes; Normal/Compact size switches still update the existing chart.

Verified in the in-app browser: None leaves only the price pane and time axis; it persists across reload; Normal restores the same eight selected panes at 160px and Compact at 80px. TypeScript and whitespace checks passed. This follow-up is uncommitted.

## Line and arrow drawings — 2026-11-26

The Draw menu now includes Line and Arrow. Drag on the price pane to create a segment, click it with the matching tool active to select it, and use Delete/Backspace or the menu Delete action to remove it. Undo removes the latest drawing of the active type; Clear removes that type. Escape cancels a draft or selection. Endpoints are stored as chart time/price coordinates, so drawings follow the chart view. The arrowhead points toward the drag endpoint.

`ChartLineDrawing.ts` renders both types as a series primitive. Browser storage `btChartLines:v1:<asset_id>:<tf_sec>` retains up to 200 drawings per market/timeframe, with validation on load. Primitive changes also refresh time-scale views to prevent the installed chart library from leaving the candle canvas blank during selection.

Verified line and arrow creation, reload persistence, selection, arrow Undo, and keyboard deletion in the in-app browser. Test drawings were removed and Draw returned to None. Frontend TypeScript passed. Changes remain uncommitted.
