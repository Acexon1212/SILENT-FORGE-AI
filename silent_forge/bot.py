import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message

from silent_forge.config import settings
from silent_forge.keyboards import back_keyboard, home_keyboard, market_keyboard

log = logging.getLogger(__name__)
dp = Dispatcher()


@dp.message(CommandStart())
async def start(message: Message) -> None:
    await message.answer(
        "🟢 SILENT FORGE AI\n"
        "TF://SIGNAL_ENGINE v0.1\n"
        "STATUS: ONLINE\n\n"
        "Research-first signal terminal. Manual trading only.\n"
        "Live signals are unavailable until verified market feeds and strategies pass validation.",
        reply_markup=home_keyboard(),
    )


@dp.callback_query(F.data == "home")
async def home(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "🟢 SILENT FORGE AI\nTF://SIGNAL_ENGINE v0.1\nSTATUS: ONLINE",
        reply_markup=home_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data == "signals")
async def signals(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "// SELECT_MARKET :: CHOOSE_PAIR\n\n"
        "Choose a market category. Instruments will only be enabled when their data source is verified.",
        reply_markup=market_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("market:"))
async def market(callback: CallbackQuery) -> None:
    category = callback.data.split(":", maxsplit=1)[1]
    await callback.message.edit_text(
        f"// MARKET :: {category.upper()}\n\n"
        "WAIT-DATA — no verified feed is connected to this market yet. "
        "No trade signal has been generated.",
        reply_markup=back_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data == "settings")
async def settings_page(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "// SYSTEM_SETTINGS\n\n"
        "Signal confidence: 80% (provisional default)\n"
        "Noise rejection: 75%\n"
        "Volatility guard: ON\n"
        "Martingale: DISABLED\n"
        "Settings controls will be enabled with the Mini App.",
        reply_markup=back_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data == "performance")
async def performance(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "// PERFORMANCE\n\nNo evaluated signals yet. "
        "Statistics will appear only after outcomes have been recorded.",
        reply_markup=back_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data == "help")
async def help_page(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "SILENT FORGE AI is a research and manual-signal project. "
        "It does not execute trades, guarantee outcomes, or recommend doubling after losses. "
        "A signal will only be issued when its market data and validation checks are available.",
        reply_markup=back_keyboard(),
    )
    await callback.answer()


async def run_bot() -> None:
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is missing. Set it in the deployment environment.")
    bot = Bot(token=settings.telegram_bot_token)
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
