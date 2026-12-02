from dataclasses import dataclass, field

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.methods import RefundStarPayment
from aiogram.types import LabeledPrice, Message, PreCheckoutQuery


@dataclass
class Course:
    id: str
    title: str
    price: int
    active: bool = True


@dataclass
class ShopStore:
    courses: dict[str, Course] = field(default_factory=lambda: {
        "python": Course("python", "Python с нуля", 100, True),
        "archive": Course("archive", "Старый курс", 50, False),
    })
    purchased: set[tuple[int, str]] = field(default_factory=set)

    def has_access(self, user_id: int, course_id: str) -> bool:
        return (user_id, course_id) in self.purchased

    def grant_access(self, user_id: int, course_id: str) -> None:
        self.purchased.add((user_id, course_id))


def create_shop_router() -> Router:
    router = Router()

    @router.message(Command("buy"))
    async def cmd_buy(message: Message, store: ShopStore):
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) < 2:
            await message.answer("Укажите код курса: /buy python")
            return
        course_id = parts[1].strip()
        course = store.courses.get(course_id)
        if not course or not course.active:
            await message.answer("Курс недоступен.")
            return
        if store.has_access(message.from_user.id, course_id):
            await message.answer("Курс уже куплен.")
            return
        await message.answer_invoice(
            title=course.title,
            description=f"Доступ к {course.title}",
            payload=course.id,
            currency="XTR",
            prices=[LabeledPrice(label=course.title, amount=course.price)],
        )

    @router.pre_checkout_query()
    async def on_pre_checkout(query: PreCheckoutQuery, store: ShopStore):
        course = store.courses.get(query.invoice_payload)
        if not course or not course.active:
            await query.answer(ok=False, error_message="Товар больше не продаётся.")
            return
        if store.has_access(query.from_user.id, course.id):
            await query.answer(ok=False, error_message="Курс уже оплачен.")
            return
        await query.answer(ok=True)

    @router.message(F.successful_payment)
    async def on_paid(message: Message, bot: Bot, store: ShopStore):
        payment = message.successful_payment
        course_id = payment.invoice_payload
        user_id = message.from_user.id

        if course_id not in store.courses:
            await message.answer("Ошибка: неизвестный товар.")
            return

        # Фикс бага двойной оплаты: возврат звёзд при дубле
        if store.has_access(user_id, course_id):
            await bot(
                RefundStarPayment(
                    user_id=user_id,
                    telegram_payment_charge_id=payment.telegram_payment_charge_id,
                )
            )
            await message.answer("Курс уже был куплен ранее. Звёзды возвращены.")
            return

        store.grant_access(user_id, course_id)
        await message.answer(f"Оплата прошла! Доступ к «{store.courses[course_id].title}» открыт.")

    return router