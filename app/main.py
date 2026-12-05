import asyncio
import logging
from contextlib import asynccontextmanager, suppress

import asyncpg
import discord
from discord import app_commands
from discord.ext import commands
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.config import BOT_TOKEN, DATABASE_URL, PORT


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


@bot.tree.command(name="status", description="Botとシステムの稼働状態を確認します")
async def status_command(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(
        "JAPANBOT is online.",
        ephemeral=True,
    )


async def check_database() -> tuple[bool, str]:
    if not DATABASE_URL:
        return False, "not_configured"

    connection = None
    try:
        connection = await asyncpg.connect(
            DATABASE_URL,
            timeout=3,
            command_timeout=3,
        )
        await connection.fetchval("SELECT 1")
        return True, "connected"
    except (asyncpg.PostgresError, OSError, TimeoutError, ValueError):
        logger.exception("Database health check failed")
        return False, "unavailable"
    finally:
        if connection is not None:
            await connection.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    bot_task = None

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
