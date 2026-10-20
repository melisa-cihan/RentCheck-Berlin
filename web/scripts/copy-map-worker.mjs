// Serve MapLibre's worker as a static file: the inline worker of the default build does not
// survive Next.js minification, so the app uses the CSP build with an external worker.
import { copyFileSync, mkdirSync } from "node:fs";

mkdirSync("public", { recursive: true });
copyFileSync("node_modules/maplibre-gl/dist/maplibre-gl-csp-worker.js", "public/maplibre-gl-csp-worker.js");
