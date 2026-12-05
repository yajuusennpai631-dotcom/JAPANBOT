import asyncio
import logging
from contextlib import asynccontextmanager, suppress

import aiosqlite
import discord
from discord.ext import commands
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.config import BOT_TOKEN, DATABASE_PATH, PORT
from app.database import initialize_database

from app.politics import (
    create_party,
    get_citizen,
    get_party,
    join_party,
    leave_party,
    list_parties,
    register_citizen,
    transfer_party_leadership,
)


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



@bot.tree.command(name="register", description="シミュレーション国民として登録します")
async def register_command(interaction: discord.Interaction) -> None:
    if database is None:
        await interaction.response.send_message("データベースが利用できません。", ephemeral=True)
        return

    try:
        created, _ = await register_citizen(
            database,
            str(interaction.user.id),
            interaction.user.display_name,
        )
    except ValueError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return

    message = "国民登録が完了しました。" if created else "すでに国民登録されています。表示名を更新しました。"
    await interaction.response.send_message(message, ephemeral=True)


@bot.tree.command(name="citizen", description="自分の国民登録情報を確認します")
async def citizen_command(interaction: discord.Interaction) -> None:
    if database is None:
        await interaction.response.send_message("データベースが利用できません。", ephemeral=True)
        return

    citizen = await get_citizen(database, str(interaction.user.id))
    if citizen is None:
        await interaction.response.send_message("未登録です。/register で登録してください。", ephemeral=True)
        return

    embed = discord.Embed(title="国民情報", color=discord.Color.dark_teal())
    embed.add_field(name="表示名", value=citizen["display_name"], inline=True)
    embed.add_field(name="状態", value=citizen["status"], inline=True)
    embed.add_field(name="登録日時", value=citizen["registered_at"], inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="party-create", description="新しい政党を設立します")
@discord.app_commands.describe(
    name="政党名（2〜30文字）",
    abbreviation="略称（空白なし2〜8文字）",
    description="政党の説明（300文字以内）",
)
async def party_create_command(
    interaction: discord.Interaction,
    name: str,
    abbreviation: str,
    description: str = "",
) -> None:
    if database is None:
        await interaction.response.send_message("データベースが利用できません。", ephemeral=True)
        return

    try:
        party_id = await create_party(
            database,
            str(interaction.user.id),
            name,
            abbreviation,
            description,
        )
    except ValueError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return

    await interaction.response.send_message(
        f"政党「{name.strip()}」を設立しました。政党ID: {party_id}。あなたが初代代表者です。",
        ephemeral=True,
    )


@bot.tree.command(name="party-list", description="設立されている政党を一覧表示します")
async def party_list_command(interaction: discord.Interaction) -> None:
    if database is None:
        await interaction.response.send_message("データベースが利用できません。", ephemeral=True)
        return

    parties = await list_parties(database)
    if not parties:
        await interaction.response.send_message("現在、設立されている政党はありません。", ephemeral=True)
        return

    embed = discord.Embed(title="政党一覧", color=discord.Color.dark_teal())
    for party in parties[:25]:
        embed.add_field(
            name=f"{party['name']}（{party['abbreviation']}）",
            value=f"党員数: {party['member_count']}人",
            inline=False,
        )
    if len(parties) > 25:
        embed.set_footer(text=f"全{len(parties)}政党中、先頭25件を表示")
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="party-info", description="政党の詳細を確認します")
@discord.app_commands.describe(name="確認する政党の正式名称")
async def party_info_command(interaction: discord.Interaction, name: str) -> None:
    if database is None:
        await interaction.response.send_message("データベースが利用できません。", ephemeral=True)
        return

    party = await get_party(database, name)
    if party is None:
        await interaction.response.send_message("指定された政党が見つかりません。", ephemeral=True)
        return

    embed = discord.Embed(title=party["name"], color=discord.Color.dark_teal())
    embed.add_field(name="略称", value=party["abbreviation"], inline=True)
    embed.add_field(name="党員数", value=f"{party['member_count']}人", inline=True)
    embed.add_field(name="代表者", value=party["leader_name"] or "未設定", inline=True)
    embed.add_field(name="説明", value=party["description"] or "説明なし", inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="party-join", description="指定した政党に加入します")
@discord.app_commands.describe(name="加入する政党の正式名称")
async def party_join_command(interaction: discord.Interaction, name: str) -> None:
    if database is None:
        await interaction.response.send_message("データベースが利用できません。", ephemeral=True)
        return

    try:
        await join_party(database, str(interaction.user.id), name)
    except ValueError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return

    await interaction.response.send_message(f"政党「{name.strip()}」に加入しました。", ephemeral=True)


@bot.tree.command(name="party-leave", description="現在所属している政党から脱退します")
async def party_leave_command(interaction: discord.Interaction) -> None:
    if database is None:
        await interaction.response.send_message("データベースが利用できません。", ephemeral=True)
        return

    try:
        await leave_party(database, str(interaction.user.id))
    except ValueError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return

    await interaction.response.send_message("政党から脱退しました。", ephemeral=True)


@bot.tree.command(name="party-transfer", description="政党代表者の地位を党員に引き継ぎます")
@discord.app_commands.describe(member="代表者を引き継ぐ党員")
async def party_transfer_command(
    interaction: discord.Interaction,
    member: discord.Member,
) -> None:
    if database is None:
        await interaction.response.send_message("データベースが利用できません。", ephemeral=True)
        return

    try:
        await transfer_party_leadership(
            database,
            str(interaction.user.id),
            str(member.id),
        )
    except ValueError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return

    await interaction.response.send_message(
        f"{member.display_name} さんに政党代表者を引き継ぎました。",
        ephemeral=True,
    )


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
    global database

    bot_task = None
    database = await initialize_database(DATABASE_PATH)
    logger.info("SQLite database initialized at %s", DATABASE_PATH)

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
            database = None


app = FastAPI(
    title="JAPANBOT API",
    version="0.2.0",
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
