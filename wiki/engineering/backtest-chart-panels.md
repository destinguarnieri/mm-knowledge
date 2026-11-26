# Backtest chart panels

Status: in progress

## Panel size presets — 2026-11-25

The Panels menu in `TradingViewChart.tsx` offers Normal (default) at 160 CSS pixels per lower pane and Compact at 80. `frontend/src/config/backtestPaneSizing.ts` owns these heights. Every lower pane is equal, including position, signals, performance, and optional volume/trade-count panes. Browser localStorage `btPaneSize:v1` persists the selection; unavailable or invalid storage falls back to Normal.

The original proportional sizing and subsequent fit-to-viewport cap are superseded: the cap could collapse both presets to the same size. Destin's screenshot had eight lower panels; the first browser test loaded a separate selection with twelve. The corrected behavior maintains exact 160/80px heights. When panes exceed the available height, the price pane stays pinned and lower panes scroll underneath. Vertical wheel gestures over lower panes scroll that section; main-chart wheel behavior and control-wheel zoom remain with the chart. Price uses remaining space when panes fit, otherwise reserves up to 320px (capped at half the viewport). The shared chart supplies the same control to Position Replay.

Sizing runs after pane creation, preset changes, and viewport resize; data updates preserve manual pane resizing. Switching presets uses the existing chart and preserves its time range. Price overlays remain pinned; drawing coordinates use the viewport, and an observer keeps overlay height aligned with manual price-pane resizing.

Verification: in-app browser measurements with the eight panels from Destin's screenshot showed all eight at 160px in Normal and 80px in Compact. Lower-panel wheel scrolling moved their canvas positions while the main canvas and overlay remained at the same top coordinate. Frontend TypeScript build check and `git diff --check` passed. Scoped Biome lint remains blocked by the repository's nested-root configuration error. An existing TanStack Router devtools console error was observed separately. Implementation committed in `mm_v04` as `7c29b5ba` on `feat/work`; not pushed.

## Toolbar dismissal — 2026-11-25

Draw, Indicators, and Panels use one toolbar-scoped document pointer listener to close open details menus on outside clicks, including switching to another menu. Clicks inside a menu keep it open. Native Candles/Indicators select controls retain browser dismissal behavior. Verified inside clicks, outside clicks, and switching menus in the in-app browser; TypeScript and whitespace checks passed. Destin separately confirmed the pinned-price/lower-panel scrolling behavior above as perfect.
