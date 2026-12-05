import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import aiosqlite
import discord
from discord.ext import commands
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.config import BOT_TOKEN, DATABASE_PATH, PORT


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("japanbot")


class JapanBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self) -> None:
        await self.tree.sync()
        logger.info("Discord application commands synchronized")


bot = JapanBot()
database: aiosqlite.Connection | None = None


@bot.tree.command(name="status", description="Botとシステムの稼働状態を確認します")
async def status_command(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(
        "JAPANBOT is online.",
        ephemeral=True,
    )


async def initialize_database() -> None:
    global database

    database_path = Path(DATABASE_PATH)
    database_path.parent.mkdir(parents=True, exist_ok=True)

    database = await aiosqlite.connect(database_path)
    await database.execute("PRAGMA journal_mode=WAL")
    await database.execute("PRAGMA foreign_keys=ON")
    await database.execute("SELECT 1")
    await database.commit()
    logger.info("SQLite database initialized at %s", database_path)


async def check_database() -> tuple[bool, str]:
    if database is None:
        return False, "not_initialized"

    try:
        async with database.execute("SELECT 1") as cursor:
            await cursor.fetchone()
        return True, "connected"
    except aiosqlite.Error:
        logger.exception("SQLite health check failed")
        return False, "unavailable"


@asynccontextmanager
async def lifespan(_: FastAPI):
    bot_task = None
    await initialize_database()

    if BOT_TOKEN:
        bot_task = asyncio.create_task(bot.start(BOT_TOKEN))
        logger.info("Discord bot startup scheduled")
    else:
        logger.warning("BOT_TOKEN is not configured; API-only mode enabled")

    try:
        yield
    finally:
        if bot_task is not None:
            if not bot.is_closed():
                await bot.close()
            with suppress(asyncio.CancelledError):
                await bot_task

        if database is not None:
            await database.close()


app = FastAPI(
    title="JAPANBOT API",
    version="0.1.0",
    description="仮想日本政治シミュレーションの基盤API",
    lifespan=lifespan,
)


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": "JAPANBOT",
        "status": "online",
        "mode": "simulation",
    }


@app.get("/health")
async def health() -> dict[str, object]:
    return {
        "status": "online",
        "bot_configured": bool(BOT_TOKEN),
        "bot_connected": not bot.is_closed() and bot.is_ready(),
    }


@app.get("/health/ready")
async def readiness() -> JSONResponse:
    database_ok, database_status = await check_database()
    bot_ok = not BOT_TOKEN or (not bot.is_closed() and bot.is_ready())
    ready = database_ok and bot_ok

    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "ready": ready,
            "database": database_status,
            "bot_configured": bool(BOT_TOKEN),
            "bot_connected": not bot.is_closed() and bot.is_ready(),
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=PORT,
        log_level="info",
    )
