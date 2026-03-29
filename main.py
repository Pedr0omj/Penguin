import logging
import os

import discord
from discord.ext import commands

import config
from database.connection import close_db, init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.tree.interaction_check
async def owner_only_check(interaction: discord.Interaction) -> bool:
    if interaction.type != discord.InteractionType.application_command:
        return True

    command_name = (interaction.data or {}).get("name")
    public_commands = {
        "mvp register",
        "mvp leaderboard",
        "mvp profile",
        "mvp remove",
        "mvp owner add",
        "mvp owner remove",
        "mvp owners",
        "start session",
        "end session",
        "session status",
        "session notes",
    }
    if command_name in public_commands:
        return True

    if interaction.user.id == config.OWNER_UID:
        return True

    if not interaction.response.is_done():
        await interaction.response.send_message(
            "Este bot esta configurado para uso exclusivo do proprietario.",
            ephemeral=True,
        )

    return False


async def setup_hook() -> None:
    os.makedirs("storage/sessoes", exist_ok=True)
    await init_db()
    await bot.load_extension("cogs.notes_cog")
    await bot.load_extension("cogs.mvp_cog")
    await bot.load_extension("cogs.session_cog")
    await bot.tree.sync()
    logger.info("Comandos sincronizados com sucesso.")


bot.setup_hook = setup_hook


@bot.event
async def on_ready() -> None:
    if bot.user is not None:
        logger.info("Bot conectado como %s (%s)", bot.user.name, bot.user.id)


@bot.event
async def on_close() -> None:
    await close_db()


bot.run(config.TOKEN)
