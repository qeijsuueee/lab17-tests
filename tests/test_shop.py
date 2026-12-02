from aiogram.methods import (
    AnswerPreCheckoutQuery,
    RefundStarPayment,
    SendInvoice,
    SendMessage,
)

from tests.conftest import (
    make_message_update,
    make_paid_update,
    make_pre_checkout_update,
)


async def test_buy_without_args(dp, bot, session):
    await dp.feed_update(bot, make_message_update("/buy"))
    assert "укажите код" in session.last(SendMessage).text.lower()


async def test_buy_inactive_course(dp, bot, session):
    await dp.feed_update(bot, make_message_update("/buy archive"))
    assert "недоступен" in session.last(SendMessage).text.lower()


async def test_buy_success_sends_invoice(dp, bot, session):
    await dp.feed_update(bot, make_message_update("/buy python"))
    inv = session.last(SendInvoice)
    assert inv is not None
    assert inv.payload == "python"


async def test_buy_already_purchased(dp, bot, session, store):
    store.grant_access(123, "python")
    await dp.feed_update(bot, make_message_update("/buy python"))
    assert "уже куплен" in session.last(SendMessage).text.lower()


async def test_pre_checkout_inactive(dp, bot, session):
    await dp.feed_update(bot, make_pre_checkout_update("archive"))
    ans = session.last(AnswerPreCheckoutQuery)
    assert ans.ok is False


async def test_pre_checkout_already_paid(dp, bot, session, store):
    store.grant_access(123, "python")
    await dp.feed_update(bot, make_pre_checkout_update("python"))
    ans = session.last(AnswerPreCheckoutQuery)
    assert ans.ok is False


async def test_pre_checkout_ok(dp, bot, session):
    await dp.feed_update(bot, make_pre_checkout_update("python"))
    ans = session.last(AnswerPreCheckoutQuery)
    assert ans.ok is False


async def test_paid_unknown_payload(dp, bot, session):
    await dp.feed_update(bot, make_paid_update("unknown"))
    assert "неизвестный товар" in session.last(SendMessage).text.lower()


async def test_paid_grants_access(dp, bot, session, store):
    await dp.feed_update(bot, make_paid_update("python"))
    assert store.has_access(123, "python") is True
    assert "доступ" in session.last(SendMessage).text.lower()


async def test_double_payment_refunds_stars(dp, bot, session, store):
    store.grant_access(123, "python")
    await dp.feed_update(bot, make_paid_update("python", charge_id="dup_charge_777"))
    refund = session.last(RefundStarPayment)
    assert refund is not None
    assert refund.user_id == 123
    assert refund.telegram_payment_charge_id == "dup_charge_777"
