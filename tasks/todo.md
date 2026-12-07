# Plan: will_it_rain v1

- [x] Scaffold project (git, backend venv, frontend)
- [x] Radar client, colour decode, geo mapping
- [x] Motion estimate, nowcast, point probability
- [x] API + in-memory cache
- [x] Google place lookup proxy (Places API New)
- [x] Frontend: Ask screen, Map screen
- [x] Tests: backend unit + api + live, frontend vitest
- [x] Hebrew UI, single screen with autoplaying map, intensity + current status
- [ ] (Optional) Add Google Maps API key to `backend/.env`; free Photon fallback is used until then
- [ ] Deployment (Dockerfile + host with HTTPS) — host to be chosen
- [ ] Re-run the back-test on more rain days and tune probability constants

## Review (2026-12-07)

Built and verified against live radar on a rainy morning.

- Backend: 48 tests pass (unit + api); live IMS smoke test passes.
- Frontend: 10 vitest tests pass; type-check and build clean.
- Back-test on 08:05–09:50 frames: overlap with what the radar really showed (CSI) 0.39 at +15 min and 0.26 at +30 min, against 0.21 / 0.17 for assuming nothing moves. Forecast percentages tracked observed frequency but ran somewhat high in the 60–100% range; persistence constant lowered from 120 to 90 min afterwards. One morning is not enough to calibrate.
- Browser (phone size): current location → 74% with split; map overlay, 1-minute animation and tap-for-forecast work.
- Not verified: typed place lookup against real Google (no key yet; covered by mocked tests only). Composite-radar fallback is covered only by parser tests, since the radar was healthy.
- Changed from the plan: per-request prediction logging was dropped in favour of the back-test script (no location data stored). Place lookup uses Places API (New) for everything so the key is never in a URL.
