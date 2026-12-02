import hashlib
import hmac
import json
from urllib.parse import parse_qsl

from aiohttp import web

BOT_TOKEN = "123456:TEST_TOKEN"


def verify_init_data(init_data: str, bot_token: str = BOT_TOKEN) -> dict | None:
    if not init_data:
        return None
    parsed = dict(parse_qsl(init_data))
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        return None
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calc_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc_hash, received_hash):
        return None
    return parsed


def create_app() -> web.Application:
    app = web.Application()
    app["scores"] = {}
    app["last_action"] = {}

    async def get_state(request: web.Request) -> web.Response:
        user_data = verify_init_data(request.headers.get("X-Init-Data", ""))
        if not user_data:
            return web.json_response({"error": "Unauthorized"}, status=401)
        user = json.loads(user_data.get("user", "{}"))
        uid = user.get("id", 0)
        return web.json_response({"user_id": uid, "score": app["scores"].get(uid, 0)})

    async def post_tap(request: web.Request) -> web.Response:
        user_data = verify_init_data(request.headers.get("X-Init-Data", ""))
        if not user_data:
            return web.json_response({"error": "Unauthorized"}, status=401)
        user = json.loads(user_data.get("user", "{}"))
        uid = user.get("id", 0)
        body = await request.json()
        count = body.get("count", 1)
        if not isinstance(count, int) or count <= 0 or count > 10:
            return web.json_response({"error": "Invalid count"}, status=400)
        if app["last_action"].get(uid) == body.get("nonce"):
            return web.json_response({"error": "Cooldown / duplicate"}, status=429)
        app["last_action"][uid] = body.get("nonce")
        app["scores"][uid] = app["scores"].get(uid, 0) + count
        return web.json_response({"score": app["scores"][uid]})

    app.router.add_get("/api/state", get_state)
    app.router.add_post("/api/tap", post_tap)
    return app