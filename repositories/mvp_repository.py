from typing import Any

from database.connection import get_db


async def insert_mvp(
    alvo_id: str,
    alvo_nome: str,
    registrado_por_id: str,
    registrado_por_nome: str,
    pontos: int,
    motivo: str,
) -> int:
    db = await get_db()

    try:
        cursor = await db.execute(
            """
            INSERT INTO mvp_pontos (
                alvo_id,
                alvo_nome,
                registrado_por_id,
                registrado_por_nome,
                pontos,
                motivo
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (alvo_id, alvo_nome, registrado_por_id, registrado_por_nome, pontos, motivo),
        )
        await db.commit()
        return int(cursor.lastrowid)
    except Exception as exc:
        await db.rollback()
        raise RuntimeError("Erro ao registrar MVP.") from exc


async def get_leaderboard(limit: int = 10) -> list[dict[str, Any]]:
    db = await get_db()

    async with db.execute(
        """
        SELECT usuario_id, usuario_nome, total_pontos
        FROM mvp_leaderboard
        ORDER BY total_pontos DESC
        LIMIT ?
        """,
        (limit,),
    ) as cursor:
        rows = await cursor.fetchall()

    return [dict(row) for row in rows]


async def get_user_total(usuario_id: str) -> int:
    db = await get_db()

    async with db.execute(
        "SELECT total_pontos FROM mvp_leaderboard WHERE usuario_id = ?",
        (usuario_id,),
    ) as cursor:
        row = await cursor.fetchone()

    if row is None:
        return 0

    return int(row["total_pontos"])


async def get_user_history(usuario_id: str, limit: int = 5) -> list[dict[str, Any]]:
    db = await get_db()

    async with db.execute(
        """
        SELECT pontos, motivo, registrado_por_nome, data_registro
        FROM mvp_pontos
        WHERE alvo_id = ?
        ORDER BY data_registro DESC
        LIMIT ?
        """,
        (usuario_id, limit),
    ) as cursor:
        rows = await cursor.fetchall()

    return [dict(row) for row in rows]


async def remove_pontos(alvo_id: str, pontos: int) -> bool:
    db = await get_db()

    try:
        cursor = await db.execute(
            """
            UPDATE mvp_leaderboard
            SET total_pontos = MAX(0, total_pontos - ?),
                ultima_atualizacao = CURRENT_TIMESTAMP
            WHERE usuario_id = ?
            """,
            (pontos, alvo_id),
        )
        await db.commit()
        return cursor.rowcount > 0
    except Exception:
        await db.rollback()
        raise


async def add_owner(usuario_id: str, usuario_nome: str, adicionado_por_id: str) -> bool:
    db = await get_db()

    try:
        cursor = await db.execute(
            """
            INSERT OR IGNORE INTO mvp_donos (usuario_id, usuario_nome, adicionado_por_id)
            VALUES (?, ?, ?)
            """,
            (usuario_id, usuario_nome, adicionado_por_id),
        )
        await db.commit()
        return cursor.rowcount > 0
    except Exception:
        await db.rollback()
        raise


async def remove_owner(usuario_id: str) -> bool:
    db = await get_db()

    try:
        cursor = await db.execute(
            "DELETE FROM mvp_donos WHERE usuario_id = ?",
            (usuario_id,),
        )
        await db.commit()
        return cursor.rowcount > 0
    except Exception:
        await db.rollback()
        raise


async def list_owners() -> list[dict[str, Any]]:
    db = await get_db()

    async with db.execute(
        """
        SELECT usuario_id, usuario_nome, adicionado_por_id, data_adicao
        FROM mvp_donos
        ORDER BY data_adicao DESC
        """
    ) as cursor:
        rows = await cursor.fetchall()

    return [dict(row) for row in rows]


async def is_owner(usuario_id: str) -> bool:
    db = await get_db()

    async with db.execute(
        "SELECT 1 FROM mvp_donos WHERE usuario_id = ?",
        (usuario_id,),
    ) as cursor:
        row = await cursor.fetchone()

    return row is not None
