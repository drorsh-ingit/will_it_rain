from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from config import settings
from geocode import GoogleGeocoder, OsmGeocoder
from radar.cache import RadarStore
from routers.api import router


def create_app() -> FastAPI:
    app = FastAPI(title="Will it rain?")
    app.state.store = RadarStore()
    app.state.geocoder = (
        GoogleGeocoder(settings.google_maps_api_key) if settings.google_maps_api_key else OsmGeocoder()
    )
    app.include_router(router)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    dist = Path(settings.frontend_dist)
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8010, reload=True)
