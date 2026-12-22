from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def home_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📡 GET SIGNAL", callback_data="signals")],
        [InlineKeyboardButton(text="⚙️ SETTINGS", callback_data="settings")],
        [InlineKeyboardButton(text="📊 PERFORMANCE", callback_data="performance")],
        [InlineKeyboardButton(text="❓ HOW IT WORKS", callback_data="help")],
    ])


def market_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="FX LIVE", callback_data="market:fx_live")],
        [InlineKeyboardButton(text="FX OTC", callback_data="market:fx_otc")],
        [InlineKeyboardButton(text="ASSETS", callback_data="market:assets")],
        [InlineKeyboardButton(text="‹ BACK", callback_data="home")],
    ])


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="‹ BACK TO HOME", callback_data="home")]
    ])
