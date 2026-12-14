# Third-party components / Сторонние компоненты

The project itself is AGPL-3.0-only (see `LICENSE`, `NOTICE`). Everything below is permissively licensed (BSD, MIT, Apache-2.0) or is data/services, and can be combined with AGPL-3.0 code; the data licence (ODbL) applies to the data, not to this code. Required notices are kept in the vendored folders and repeated here.

| Component | Where | License | Notes |
|---|---|---|---|
| MapLibre GL JS 4.7.1 | `src/public/vendor/maplibre-gl-4.7.1/`, `test/vendor/` | BSD-3-Clause | © MapLibre contributors; `LICENSE.txt` is included in the folders |
| MapLibre GL JS 6.20.0 | `src/public/vendor/maplibre-gl-6.20.0/` | BSD-3-Clause (the bundled `LICENSE.txt` also carries the notices of Mapbox GL JS 2020 — BSD-3-Clause — and of Evan Wallace — MIT) | keep `LICENSE.txt` next to the files |
| Leaflet 1.9.4 | `src/public/vendor/leaflet-1.9.4/` | BSD-2-Clause | © 2010–2023 Vladimir Agafonkin, © 2010–2011 CloudMade; `LICENSE.txt` is included in the folder |
| Playwright (test tooling) | not vendored; installed with pip | Apache-2.0 | used only to run browser tests |
| fast-check (property tests) | `test/property` (installed with `npm install`) | MIT | tests only |
| OpenStreetMap data, OpenFreeMap tiles | loaded at run time | ODbL 1.0 (data) | © OpenStreetMap contributors; attribution is shown in the app |
| Photon (Komoot), Nominatim (OSMF), OSRM (FOSSGIS) | run-time web services | their usage policies | not bundled; **respect their limits or run your own instances** |
| Bible text | **not included** | Synodal translation (1876) is in the public domain | see `docs/ASSETS.md` for how to install your own copy |

Fonts: the Google Fonts link was removed from the public copy; the CSS falls back to system fonts. If you add fonts, prefer self-hosted files under the SIL Open Font License.

If you notice a missing attribution, please open an issue.
