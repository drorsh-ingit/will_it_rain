# Will it rain?

Tells you the chance of rain where you are in the next 15–30 minutes, using the Israel Meteorological Service rain radar.

One Hebrew screen: type a place (with autocomplete), use your current location, or tap the map to get the chance of rain, whether it is raining now and how heavy. The radar animates from now to +15 minutes.

## Run it

```bash
cd backend
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env    # then put your Google Maps key in it
cd ../frontend && npm ci && npm run build
cd ../backend && .venv/bin/python -m uvicorn main:app --port 8010
```

Open http://127.0.0.1:8010. Place search works without a key (OpenStreetMap/Photon). For better results add a Google Maps Platform key with "Places API (New)" enabled.

Radar data © Israel Meteorological Service. Map © OpenStreetMap contributors.
