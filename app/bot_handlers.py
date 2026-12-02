import aiohttp
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

ADMIN_ID = 999


class GameSetup(StatesGroup):
    waiting_room_name = State()
    waiting_bet = State()


def create_bot_router() -> Router:
    router = Router()

    @router.message(CommandStart())
    async def cmd_start(message: Message):
        await message.answer("Добро пожаловать в Морской Бой!")

    @router.message(Command("admin_reset"))
    async def cmd_admin(message: Message):
        if message.from_user.id != ADMIN_ID:
            await message.answer("Доступ запрещён.")
            return
        await message.answer("Сервер перезагружен.")

    @router.callback_query(F.data == "surrender")
    async def cb_surrender(callback: CallbackQuery):
        await callback.answer("Вы сдались.")
        await callback.message.answer("Игра окончена.")

    @router.message(Command("new_room"))
    async def cmd_new_room(message: Message, state: FSMContext):
        await state.set_state(GameSetup.waiting_room_name)
        await message.answer("Введите название комнаты:")

    @router.message(GameSetup.waiting_room_name)
    async def process_room_name(message: Message, state: FSMContext):
        await state.update_data(room=message.text)
        await state.set_state(GameSetup.waiting_bet)
        await message.answer("Введите ставку:")

    @router.message(GameSetup.waiting_bet)
    async def process_bet(message: Message, state: FSMContext):
        data = await state.get_data()
        await state.clear()
        await message.answer(f"Комната «{data['room']}» создана со ставкой {message.text}!")

    @router.message(Command("rate"))
    async def cmd_rate(message: Message, http_session: aiohttp.ClientSession, redis):
        cached = await redis.get("ton_rate")
        try:
            async with http_session.get("https://example.com", timeout=2) as resp:
                if resp.status != 200:
                    raise RuntimeError("Bad status")
                data = await resp.json()
                rate = str(data["price"])
                await redis.set("ton_rate", rate)
                await message.answer(f"Курс TON: {rate}$")
        except Exception:  # noqa: BLE001
            if cached:
                val = cached.decode() if isinstance(cached, bytes) else cached
                await message.answer(f"Курс TON (устаревшие данные): {val}$")
            else:
                await message.answer("Сервис курсов временно недоступен, попробуйте позже.")

    return router