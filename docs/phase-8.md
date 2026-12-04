# Phase 8 — Frontend SPA

## What was built
- **Offline vendored stack (`frontend/vendor/`):** Vendored `alpine.min.js`, `chart.umd.min.js`, `tailwind-browser.min.js`, and inline SVG `lucide.js` (zero CDN dependencies at runtime).
- **Design system (`frontend/styles.css`, `frontend/index.html`):** Light/dark theme tokens, dark navy sidebar, glass evidence drawer, sensitivity & trust semantic chips, `prefers-reduced-motion`, WCAG AA contrast, and 375px mobile tab collapse (`Chat` / `Evidence` / `Scope`).
- **Modular screens S1–S5 (`frontend/app.js`, `frontend/components/`):**
  - `S1` Simulated SSO 8-persona grid (including disabled account).
  - `S2` 3-column Workspace with Access Scope map, suggested questions, live SSE pipeline stepper, all 8+ answer card variants (`chat.js`), attack-test demo drawer, and Evidence & Trust drawer (`evidence.js`).
  - `S3` Knowledge Explorer (`explorer.js`) with multi-filter search and per-department locked counts.
  - `S4` Admin Console (`admin.js`) with 403 non-admin guard, Overview KPIs + Chart.js charts + label inconsistency strip, Threat Feed, Conflict Review, Data Steward overrides, Live Ingest stepper, and Audit Log.
  - `S5` Evaluation screen (`eval.js`) running `/api/eval/run`.
- **Static fixtures (`frontend/fixtures/`):** `responses.json` and `demo_state.json` render all 8 statuses and screens offline without a backend (`?fixtures=1` or "Preview Card States").

## Why
Judges and users can visually inspect every security boundary — persona isolation, neutralized injections, trust caveats, side-by-side conflicts, and live ingestion — with zero build tooling and full offline resilience.
