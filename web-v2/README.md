# RentCheck Berlin – web front end, version 2

Same pages and data as `web/`, different design: soft 3D shapes in the header, two colour sets
(green with golden cards at night, plain green) and the main finding next to the key figures on
the start page. Next.js 14 (App Router, TypeScript, Tailwind) on top of the FastAPI backend in `src/mietcheck/api/`. The browser calls
`/api/*` on the same origin; `next.config.mjs` forwards it to `API_URL` (default
`http://127.0.0.1:8000`).

```bash
npm install          # also copies MapLibre's worker to public/
npm run dev          # http://localhost:3001 (start the API first: `make api` in the repo root)
npm run build && npm start
npm run typecheck && npm run lint
```

| Path | Content |
|---|---|
| `app/` | one folder per page (home, rent-check, map, explorer, insights, methodology) |
| `app/globals.css` | colour sets for light and dark mode |
| `components/PaletteSwitch.tsx` | switch between the two colour sets (green with golden cards at night, plain green) |
| `components/Scene.tsx` | header with the 3D shapes (CSS only) |
| `components/Snapshot.tsx` | main finding and key figures on the start page |
| `components/ui.tsx`, `components/charts.tsx` | cards, chips, badges, drawer; hand-built charts |
| `components/ChoroplethMap.tsx` | MapLibre map (no external basemap: works offline) |
| `lib/` | typed API client, response types, number formatting, colours |
