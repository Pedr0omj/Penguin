from typing import Any

from database.connection import get_db


async def create_session(
    nome: str,
    canal_id: str,
    iniciada_por_id: str,
    iniciada_por_nome: str,
) -> int:
    db = await get_db()

    try:
        cursor = await db.execute(
            """
            INSERT INTO sessoes (nome, canal_id, iniciada_por_id, iniciada_por_nome)
            VALUES (?, ?, ?, ?)
            """,
            (nome, canal_id, iniciada_por_id, iniciada_por_nome),
        )
        await db.commit()
        return int(cursor.lastrowid)
    except Exception as exc:
        await db.rollback()
        raise RuntimeError("Erro ao criar sessão.") from exc


async def get_active_session(canal_id: str) -> dict[str, Any] | None:
    db = await get_db()

    async with db.execute(
        "SELECT * FROM sessoes WHERE canal_id = ? AND status = 'ativa'",
        (canal_id,),
    ) as cursor:
        row = await cursor.fetchone()

    if row is None:
        return None

    return dict(row)


async def close_session(sessao_id: int) -> bool:
    db = await get_db()

    try:
        await db.execute(
            """
            UPDATE sessoes
            SET status = 'encerrada', data_encerramento = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (sessao_id,),
        )
        await db.commit()
        return True
    except Exception:
        await db.rollback()
        raise


async def insert_message(
    sessao_id: int,
    autor_id: str,
    autor_nome: str,
    conteudo: str,
) -> int:
    db = await get_db()

    try:
        cursor = await db.execute(
            """
            INSERT INTO sessao_mensagens (sessao_id, autor_id, autor_nome, conteudo, processada)
            VALUES (?, ?, ?, ?, 0)
            """,
            (sessao_id, autor_id, autor_nome, conteudo),
        )
        await db.commit()
        return int(cursor.lastrowid)
    except Exception:
        await db.rollback()
        raise


async def get_unprocessed_count(sessao_id: int) -> int:
    db = await get_db()

    async with db.execute(
        "SELECT COUNT(*) FROM sessao_mensagens WHERE sessao_id = ? AND processada = 0",
        (sessao_id,),
    ) as cursor:
        row = await cursor.fetchone()

    if row is None:
        return 0

    return int(row[0])


async def get_unprocessed_messages(sessao_id: int) -> list[dict[str, Any]]:
    db = await get_db()

    async with db.execute(
        """
        SELECT * FROM sessao_mensagens
        WHERE sessao_id = ? AND processada = 0
        ORDER BY id ASC
        """,
        (sessao_id,),
    ) as cursor:
        rows = await cursor.fetchall()

    return [dict(row) for row in rows]


async def get_all_messages(sessao_id: int) -> list[dict[str, Any]]:
    db = await get_db()

    async with db.execute(
        """
        SELECT * FROM sessao_mensagens
        WHERE sessao_id = ?
        ORDER BY id ASC
        """,
        (sessao_id,),
    ) as cursor:
        rows = await cursor.fetchall()

    return [dict(row) for row in rows]


async def insert_messages_batch(
    sessao_id: int,
    mensagens: list[dict[str, str]],
) -> int:
    db = await get_db()

    if not mensagens:
        return 0

    values = [
        (
            sessao_id,
            msg["autor_id"],
            msg["autor_nome"],
            msg["conteudo"],
        )
        for msg in mensagens
    ]

    try:
        await db.executemany(
            """
            INSERT INTO sessao_mensagens (sessao_id, autor_id, autor_nome, conteudo, processada)
            VALUES (?, ?, ?, ?, 0)
            """,
            values,
        )
        await db.commit()
        return len(values)
    except Exception:
        await db.rollback()
        raise


async def mark_messages_processed(sessao_id: int) -> None:
    db = await get_db()

    try:
        await db.execute(
            """
            UPDATE sessao_mensagens
            SET processada = 1
            WHERE sessao_id = ? AND processada = 0
            """,
            (sessao_id,),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise


async def insert_resumo(
    sessao_id: int,
    numero_bloco: int,
    conteudo_resumo: str,
    primeira_mensagem_id: int,
) -> int:
    db = await get_db()

    try:
        cursor = await db.execute(
            """
            INSERT INTO sessao_resumos (sessao_id, numero_bloco, conteudo_resumo, primeira_mensagem_id)
            VALUES (?, ?, ?, ?)
            """,
            (sessao_id, numero_bloco, conteudo_resumo, primeira_mensagem_id),
        )
        await db.commit()
        return int(cursor.lastrowid)
    except Exception:
        await db.rollback()
        raise


async def get_all_resumos(sessao_id: int) -> list[dict[str, Any]]:
    db = await get_db()

    async with db.execute(
        """
        SELECT * FROM sessao_resumos
        WHERE sessao_id = ?
        ORDER BY numero_bloco ASC
        """,
        (sessao_id,),
    ) as cursor:
        rows = await cursor.fetchall()

    return [dict(row) for row in rows]


async def get_next_block_number(sessao_id: int) -> int:
    db = await get_db()

    async with db.execute(
        "SELECT MAX(numero_bloco) FROM sessao_resumos WHERE sessao_id = ?",
        (sessao_id,),
    ) as cursor:
        row = await cursor.fetchone()

    if row is None or row[0] is None:
        return 1

    return int(row[0]) + 1


async def get_session_info(sessao_id: int) -> dict[str, Any]:
    db = await get_db()

    async with db.execute("SELECT * FROM sessoes WHERE id = ?", (sessao_id,)) as cursor:
        session = await cursor.fetchone()

    async with db.execute(
        "SELECT COUNT(*) FROM sessao_mensagens WHERE sessao_id = ?",
        (sessao_id,),
    ) as cursor:
        total_msgs = await cursor.fetchone()

    async with db.execute(
        "SELECT COUNT(*) FROM sessao_resumos WHERE sessao_id = ?",
        (sessao_id,),
    ) as cursor:
        total_summarized = await cursor.fetchone()

    return {
        "sessao": dict(session) if session else {},
        "total_mensagens": int(total_msgs[0]) if total_msgs else 0,
        "total_resumos": int(total_summarized[0]) if total_summarized else 0,
    }
