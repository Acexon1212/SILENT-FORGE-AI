# ruff: noqa: I001
import asyncio
import logging

from silent_forge.bot import run_bot
from silent_forge.config import settings


if __name__ == "__main__":
    logging.basicConfig(level=settings.log_level.upper())
    asyncio.run(run_bot())
