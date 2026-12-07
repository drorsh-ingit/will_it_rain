import httpx
import pytest

from radar import ims_client
from radar.decode import decode_image_bytes


@pytest.mark.live
def test_real_ims_feed():
    import asyncio

    async def run():
        async with httpx.AsyncClient(timeout=30) as client:
            listing = await ims_client.fetch_listing(client)
            assert listing.frames, "IMS returned no radar frames"
            data = await ims_client.fetch_image(client, listing.frames[-1])
            return listing, decode_image_bytes(data)

    listing, rate = asyncio.run(run())
    assert listing.source in {"ims", "composite"}
    assert rate.shape[0] == rate.shape[1] and rate.shape[0] > 500
