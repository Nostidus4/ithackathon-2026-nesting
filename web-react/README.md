# KAS-AI dashboard (web-react)

Vite + React + TypeScript + Tailwind. Tabs: Tổng quan, Tối ưu sơ đồ (So sánh / Bố cục / Phân tích / Kiểm tra file), AI dự báo, Doanh nghiệp (ROI), Kiểm chứng.

## Build data (read-only on results/, stdlib + repo .venv)
    cd <repo root>
    PYTHONPATH=src nice -n 19 .venv/bin/python experiments/dashboard/build_data_v3.py
Runs build_data_v2.py (summary.json, layouts, thumbs) then writes `public/data/fair/<set>.json` (equal-budget kas vs sparrow layouts, T=10/100; `--skip-fair-layouts` to skip) and `public/data/product.json` (+ fair_rows, dev200_walls, walls/nubs lists) (eval-200, AI forecast, business model, validity, fresh150 state). `--skip-v2` rewrites product.json only (fast). fresh150 shows results once `results/bench/ai_forecast/fresh150_result.json` exists; re-run the builder.

## Build and run
    cd web-react
    npm run build                 # tsc --noEmit && vite build -> dist/
    npx vite preview --port 8011  # static preview (or serve dist/ with any static server, e.g. port 8010)
    npm run dev                   # HMR dev server (heavier on CPU)

## Screenshots
    BASE=http://localhost:8011/ node scripts/shots_v4.mjs [page]   # -> docs/proposal/fig_v2/dash_v4_<page>.png
