from datetime import UTC, datetime

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import TelegramMethod
from aiogram.types import (
    CallbackQuery,
    Chat,
    Message,
    PreCheckoutQuery,
    SuccessfulPayment,
    Update,
    User,
)

from app.bot_handlers import create_bot_router
from app.shop import ShopStore, create_shop_router


class MockedSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.requests: list[TelegramMethod] = []

    async def make_request(self, bot, method, timeout=None):
        self.requests.append(method)
        return True

    async def stream_content(self, url, headers=None, timeout=30, chunk_size=65536, raise_for_status=True):
        yield b""

    async def close(self):
        pass

    def last(self, method_type):
        for req in reversed(self.requests):
            if isinstance(req, method_type):
                return req
        return None


@pytest.fixture
def session():
    return MockedSession()


@pytest.fixture
def bot(session):
    return Bot(token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11", session=session)


@pytest.fixture
def store():
    return ShopStore()


@pytest.fixture
def dp(store):
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher["store"] = store
    dispatcher.include_router(create_shop_router())
    dispatcher.include_router(create_bot_router())
    return dispatcher


def make_user(user_id: int = 123) -> User:
    return User(id=user_id, is_bot=False, first_name="Test")


def make_chat(chat_id: int = 123) -> Chat:
    return Chat(id=chat_id, type="private")


def make_message(text: str | None = None, user_id: int = 123, payment: SuccessfulPayment | None = None) -> Message:
    return Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=make_chat(user_id),
        from_user=make_user(user_id),
        text=text,
        successful_payment=payment,
    )


def make_message_update(text: str, user_id: int = 123) -> Update:
    return Update(update_id=1, message=make_message(text=text, user_id=user_id))


def make_callback_update(data: str, user_id: int = 123) -> Update:
    cb = CallbackQuery(
        id="cb_1",
        from_user=make_user(user_id),
        chat_instance="inst_1",
        message=make_message("Menu", user_id=user_id),
        data=data,
    )
    return Update(update_id=2, callback_query=cb)


def make_pre_checkout_update(payload: str, user_id: int = 123) -> Update:
    pcq = PreCheckoutQuery(
        id="pcq_1",
        from_user=make_user(user_id),
        currency="XTR",
        total_amount=100,
        invoice_payload=payload,
    )
    return Update(update_id=3, pre_checkout_query=pcq)


def make_paid_update(payload: str, user_id: int = 123, charge_id: str = "ch_1") -> Update:
    sp = SuccessfulPayment(
        currency="XTR",
        total_amount=100,
        invoice_payload=payload,
        telegram_payment_charge_id=charge_id,
        provider_payment_charge_id="prov_1",
    )
    return Update(update_id=4, message=make_message(user_id=user_id, payment=sp))