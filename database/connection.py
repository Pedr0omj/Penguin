import asyncio
import logging
import os
from pathlib import Path

import aiosqlite

from config import DB_DIR

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(DB_DIR, "database.db")
_db: aiosqlite.Connection | None = None
_lock = asyncio.Lock()


async def get_db() -> aiosqlite.Connection:
    global _db

    if _db is None:
        async with _lock:
            if _db is None:
                os.makedirs(DB_DIR, exist_ok=True)
                _db = await aiosqlite.connect(DB_PATH)
                _db.row_factory = aiosqlite.Row
                await _db.execute("PRAGMA foreign_keys = ON")
                await _db.execute("PRAGMA journal_mode = WAL")
                await _db.execute("PRAGMA synchronous = NORMAL")

    return _db


async def close_db() -> None:
    global _db

    if _db is not None:
        await _db.close()
        _db = None


async def init_db() -> None:
    setup_sql_path = Path(__file__).resolve().parent / "setup.sql"

    if not setup_sql_path.exists():
        raise FileNotFoundError(f"Arquivo SQL não encontrado: {setup_sql_path}")

    try:
        db = await get_db()
        script = setup_sql_path.read_text(encoding="utf-8")
        await db.executescript(script)
        await db.commit()
        logger.info("Banco de dados inicializado com sucesso.")
    except Exception:
        logger.exception("Erro ao inicializar banco de dados.")
        raise
