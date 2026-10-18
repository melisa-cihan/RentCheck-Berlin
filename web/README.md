# MietCheck Berlin – web front end

Next.js 14 (App Router, TypeScript, Tailwind) on top of the FastAPI backend in
`src/mietcheck/api/`. The browser calls `/api/*` on the same origin; `next.config.mjs` forwards
it to `API_URL` (default `http://127.0.0.1:8000`).

```bash
npm install          # also copies MapLibre's worker to public/
npm run dev          # http://localhost:3000 (start the API first: `make api` in the repo root)
npm run build && npm start
npm run typecheck && npm run lint
```

| Path | Content |
|---|---|
| `app/` | one folder per page (overview, karte, mietcheck, explorer, insights, methodik) |
| `components/ui.tsx` | cards, chips, segmented control, status badge, drawer |
| `components/charts.tsx` | hand-built SVG/HTML charts with hover tooltips |
| `components/ChoroplethMap.tsx` | MapLibre map (no external basemap: works offline) |
| `components/explorer/` | table with column groups, card grid, detail drawer |
| `lib/` | typed API client, response types, number formatting, colour palette |

Colours follow the validated reference palette: status colours (always with icon and label), one
blue ramp for magnitudes, categorical slots for up to three series; dark mode has its own tokens.
