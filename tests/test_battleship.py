from datetime import datetime, timedelta

import aiohttp
import fakeredis.aioredis as fakeredis
import pytest
from aiogram.methods import AnswerCallbackQuery, SendMessage
from aioresponses import aioresponses

from app.battleship import (
    all_sunk,
    can_shoot,
    process_shot,
    validate_coord,
    validate_fleet,
)
from app.bot_handlers import ADMIN_ID, GameSetup
from tests.conftest import make_callback_update, make_message_update

VALID_FLEET = [
    [(0, 0), (0, 1), (0, 2), (0, 3)],
    [(2, 0), (2, 1), (2, 2)], [(4, 0), (4, 1), (4, 2)],
    [(6, 0), (6, 1)], [(6, 3), (6, 4)], [(6, 6), (6, 7)],
    [(8, 0)], [(8, 2)], [(8, 4)], [(8, 6)],
]


@pytest.mark.parametrize("x,y,expected", [
    (0, 0, True),
    (9, 9, True),
    (-1, 0, False),
    (0, -1, False),
    (10, 5, False),
    (5, 10, False),
])
def test_validate_coord(x, y, expected):
    assert validate_coord(x, y) is expected


def test_validate_fleet_valid():
    assert validate_fleet(VALID_FLEET) is True


def test_validate_fleet_wrong_count():
    assert validate_fleet(VALID_FLEET[:-1]) is False


def test_validate_fleet_out_of_bounds():
    bad = [s.copy() for s in VALID_FLEET]
    bad[-1] = [(10, 10)]
    assert validate_fleet(bad) is False


def test_validate_fleet_touching_ships():
    bad = [s.copy() for s in VALID_FLEET]
    bad[-1] = [(1, 0)]
    assert validate_fleet(bad) is False


@pytest.mark.parametrize("target,expected", [
    ((-1, 0), "invalid"),
    ((5, 5), "miss"),
    ((0, 0), "hit"),
    ((0, 1), "sunk"),
])
def test_process_shot(target, expected):
    ships = [{(0, 0), (0, 1)}]
    hits = {(0, 0)} if expected == "sunk" else set()
    misses = set()
    assert process_shot(ships, hits, misses, target) == expected


def test_process_shot_repeat():
    ships = [{(0, 0)}]
    hits = {(0, 0)}
    assert process_shot(ships, hits, set(), (0, 0)) == "repeat"


def test_all_sunk():
    ships = [{(0, 0)}, {(2, 2)}]
    assert all_sunk(ships, {(0, 0)}) is False
    assert all_sunk(ships, {(0, 0), (2, 2)}) is True


@pytest.mark.parametrize("delta_sec,expected", [
    (None, True),
    (1, False),
    (2, True),
    (10, True),
])
def test_can_shoot_cooldown(delta_sec, expected):
    now = datetime(2026, 1, 1, 12, 0, 10)
    last = None if delta_sec is None else now - timedelta(seconds=delta_sec)
    assert can_shoot(last, now, cooldown_sec=2) is expected


async def test_cmd_start(dp, bot, session):
    await dp.feed_update(bot, make_message_update("/start"))
    assert "добро пожаловать" in session.last(SendMessage).text.lower()


async def test_admin_denied_for_regular_user(dp, bot, session):
    await dp.feed_update(bot, make_message_update("/admin_reset", user_id=123))
    assert "запрещён" in session.last(SendMessage).text.lower()


async def test_admin_allowed(dp, bot, session):
    await dp.feed_update(bot, make_message_update("/admin_reset", user_id=ADMIN_ID))
    assert "перезагружен" in session.last(SendMessage).text.lower()


async def test_callback_surrender(dp, bot, session):
    await dp.feed_update(bot, make_callback_update("surrender"))
    assert session.last(AnswerCallbackQuery).text == "Вы сдались."
    assert "окончена" in session.last(SendMessage).text.lower()


async def test_fsm_create_room_flow(dp, bot, session):
    await dp.feed_update(bot, make_message_update("/new_room", user_id=50))
    ctx = dp.fsm.get_context(bot, user_id=50, chat_id=50)
    assert await ctx.get_state() == GameSetup.waiting_room_name

    await dp.feed_update(bot, make_message_update("Битва", user_id=50))
    assert await ctx.get_state() == GameSetup.waiting_bet

    await dp.feed_update(bot, make_message_update("500", user_id=50))
    assert await ctx.get_state() is None
    assert "Битва" in session.last(SendMessage).text


async def test_rate_api_success_and_caches(dp, bot, session):
    redis = fakeredis.FakeRedis()
    dp["redis"] = redis
    async with aiohttp.ClientSession() as http:
        dp["http_session"] = http
        with aioresponses() as mocked:
            mocked.get("https://example.com", payload={"price": 5.42})
            await dp.feed_update(bot, make_message_update("/rate"))
    assert "5.42" in session.last(SendMessage).text
    assert await redis.get("ton_rate") == b"5.42"


async def test_rate_api_500_uses_stale_cache(dp, bot, session):
    redis = fakeredis.FakeRedis()
    await redis.set("ton_rate", "5.10")
    dp["redis"] = redis
    async with aiohttp.ClientSession() as http:
        dp["http_session"] = http
        with aioresponses() as mocked:
            mocked.get("https://example.com", status=500)
            await dp.feed_update(bot, make_message_update("/rate"))
    assert "устаревшие данные" in session.last(SendMessage).text.lower()


async def test_rate_api_429_without_cache(dp, bot, session):
    redis = fakeredis.FakeRedis()
    dp["redis"] = redis
    async with aiohttp.ClientSession() as http:
        dp["http_session"] = http
        with aioresponses() as mocked:
            mocked.get("https://example.com", status=429)
            await dp.feed_update(bot, make_message_update("/rate"))
    assert "временно недоступен" in session.last(SendMessage).text.lower()


async def test_rate_api_invalid_json(dp, bot, session):
    redis = fakeredis.FakeRedis()
    dp["redis"] = redis
    async with aiohttp.ClientSession() as http:
        dp["http_session"] = http
        with aioresponses() as mocked:
            mocked.get("https://example.com", body="NOT_A_JSON")
            await dp.feed_update(bot, make_message_update("/rate"))
    assert "временно недоступен" in session.last(SendMessage).text.lower()