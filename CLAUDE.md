# Will it rain?

Rain nowcast for Israel: reads the Israel Meteorological Service (IMS) rain radar, tracks where the rain is moving, and gives the chance of rain at a place over the next 15–30 minutes.

## Tech stack

**Backend:** FastAPI, httpx, NumPy, OpenCV (optical flow), Pillow — Python 3.13
**Frontend:** Vite, React 19, TypeScript, Tailwind CSS 4, Leaflet
One deployable unit: FastAPI serves the API and the built frontend (`frontend/dist`).

## Structure

```
backend/
  main.py              # app factory; serves /api, /health and the built frontend
  config.py            # settings from backend/.env
  geocode.py           # Google Places API (New) proxy (key server-side, sent in a header); free Photon/OSM fallback when no key
  routers/api.py       # /api/forecast, /api/frames, /api/geocode, /api/autocomplete
  radar/
    ims_client.py      # IMS frame listing + image download, status/fallback handling
    decode.py          # image colours <-> rain rate (mm/h)
    geo.py             # lat/lon <-> pixel (Web Mercator-linear), image bounds
    motion.py          # optical flow -> smooth motion field + uncertainty
    nowcast.py         # advect a frame forward N minutes
    probability.py     # ensemble -> % chance at a point
    cache.py           # RadarStore: in-memory frames, motion, rendered PNGs
  scripts/backtest.py  # score the nowcast against saved frames
  tests/unit | api | live
frontend/src/
  pages/Home.tsx (search + map + forecast card on one screen), components/MapView.tsx, components/ForecastCard.tsx
  api.ts, lib/forecast.ts (pure display logic, tested)
```

## Commands

```bash
# backend (from backend/)
.venv/bin/python -m uvicorn main:app --port 8010   # http://127.0.0.1:8010 (serves frontend/dist if built)
.venv/bin/python -m pytest tests/unit               # fast, pure logic
.venv/bin/python -m pytest tests/api                # endpoints on recorded radar fixtures, mocked Google
.venv/bin/python -m pytest -m live                  # one call to the real IMS feed
.venv/bin/python -m scripts.backtest <frames dir>   # forecast skill + reliability table

# frontend (from frontend/)
npm run dev      # http://localhost:5180, proxies /api to :8010
npm run build    # type-check + build to dist/
npm test         # vitest
```

## Things worth knowing

- IMS listing: `https://ims.gov.il/he/radar_satellite`. `forecast_time` is Israel local time; frames every 5 min, published about 5 min late, so the newest picture is usually 8–13 minutes old. The forecast accounts for that age.
- File name suffix `_N`: 0 ok, 1 no echoes, 2 maintenance, 3 fault. On 2/3 the 10-minute composite is used.
- IMS does not publish the colour→mm/h table; the rates in `decode.py` are approximate. Ordering and the rain threshold are what matter.
- The probability is a heuristic, not calibrated. Tune `probability.py` constants only with `scripts/backtest.py` evidence from several rain days.
- The UI is Hebrew, right-to-left. Strings live in `lib/forecast.ts`, `api.ts` and the components.
- Secrets: `GOOGLE_MAPS_API_KEY` in `backend/.env` (git-ignored). Needs "Places API (New)" enabled. Without it, `OsmGeocoder` (Photon) is used for typed places and autocomplete.
