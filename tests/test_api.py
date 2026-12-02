import hashlib
import hmac
import json
from urllib.parse import urlencode

import pytest

from app.api import BOT_TOKEN, create_app


def build_init_data(user_id: int = 123, token: str = BOT_TOKEN) -> str:
    params = {
        "auth_date": "1700000000",
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        "user": json.dumps({"id": user_id, "first_name": "Player"}),
    }
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret_key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    params["hash"] = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(params)


@pytest.fixture
async def client(aiohttp_client):
    return await aiohttp_client(create_app())


async def test_api_no_init_data_401(client):
    resp = await client.get("/api/state")
    assert resp.status == 401


async def test_api_fake_signature_401(client):
    bad_data = build_init_data()[:-4] + "0000"
    resp = await client.get("/api/state", headers={"X-Init-Data": bad_data})
    assert resp.status == 401


async def test_api_valid_state_200(client):
    headers = {"X-Init-Data": build_init_data(user_id=77)}
    resp = await client.get("/api/state", headers=headers)
    assert resp.status == 200
    data = await resp.json()
    assert data == {"user_id": 77, "score": 0}


async def test_api_valid_tap_200(client):
    headers = {"X-Init-Data": build_init_data(user_id=77)}
    resp = await client.post("/api/tap", headers=headers, json={"count": 5, "nonce": "n1"})
    assert resp.status == 200
    assert (await resp.json())["score"] == 5


async def test_api_cheat_large_count_400(client):
    headers = {"X-Init-Data": build_init_data(user_id=77)}
    resp = await client.post("/api/tap", headers=headers, json={"count": 100000, "nonce": "n2"})
    assert resp.status == 400


async def test_api_duplicate_nonce_cooldown_429(client):
    headers = {"X-Init-Data": build_init_data(user_id=77)}
    await client.post("/api/tap", headers=headers, json={"count": 1, "nonce": "same"})
    resp = await client.post("/api/tap", headers=headers, json={"count": 1, "nonce": "same"})
    assert resp.status == 429