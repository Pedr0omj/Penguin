from typing import Any

from database.connection import get_db

ITEMS_PER_PAGE = 5


async def _ensure_category(db, nome: str) -> int:
    await db.execute("INSERT OR IGNORE INTO categorias (nome) VALUES (?)", (nome,))
    async with db.execute("SELECT id FROM categorias WHERE nome = ?", (nome,)) as cursor:
        row = await cursor.fetchone()

    if row is None:
        raise RuntimeError("Falha ao obter categoria.")

    return int(row["id"])


async def insert_note(categoria: str, conteudo: str, anexo_meta: dict[str, Any] | None = None) -> int:
    db = await get_db()

    try:
        categoria_id = await _ensure_category(db, categoria)

        cursor = await db.execute(
            "INSERT INTO anotacoes (categoria_id, conteudo_texto) VALUES (?, ?)",
            (categoria_id, conteudo),
        )
        anotacao_id = int(cursor.lastrowid)

        if anexo_meta is not None:
            await db.execute(
                """
                INSERT INTO anexos (
                    anotacao_id,
                    caminho_arquivo,
                    nome_original,
                    tipo_arquivo,
                    tamanho_bytes
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    anotacao_id,
                    anexo_meta["caminho_arquivo"],
                    anexo_meta["nome_original"],
                    anexo_meta["tipo_arquivo"],
                    anexo_meta["tamanho_bytes"],
                ),
            )

        await db.commit()
        return anotacao_id
    except Exception as exc:
        await db.rollback()
        raise RuntimeError("Erro ao inserir anotação.") from exc


async def update_note(anotacao_id: int, novo_conteudo: str) -> bool:
    db = await get_db()

    try:
        cursor = await db.execute(
            "UPDATE anotacoes SET conteudo_texto = ? WHERE id = ?",
            (novo_conteudo, anotacao_id),
        )
        await db.commit()
        return cursor.rowcount > 0
    except Exception:
        await db.rollback()
        raise


async def get_notes_paginated(categoria: str, page: int = 0) -> tuple[list[dict[str, Any]], int]:
    db = await get_db()
    offset = page * ITEMS_PER_PAGE

    async with db.execute(
        """
        SELECT COUNT(*) AS total
        FROM anotacoes a
        JOIN categorias c ON c.id = a.categoria_id
        WHERE c.nome = ?
        """,
        (categoria,),
    ) as count_cursor:
        count_row = await count_cursor.fetchone()

    total = int(count_row["total"] if count_row else 0)

    async with db.execute(
        """
        SELECT
            a.id,
            a.conteudo_texto,
            a.data_criacao,
            c.nome AS categoria,
            x.nome_original
        FROM anotacoes a
        JOIN categorias c ON c.id = a.categoria_id
        LEFT JOIN anexos x ON x.anotacao_id = a.id
        WHERE c.nome = ?
        ORDER BY a.data_criacao DESC
        LIMIT ? OFFSET ?
        """,
        (categoria, ITEMS_PER_PAGE, offset),
    ) as cursor:
        rows = await cursor.fetchall()

    notes = [dict(row) for row in rows]
    return notes, total


async def delete_note_and_get_attachment_path(anotacao_id: int) -> str | None:
    db = await get_db()

    try:
        async with db.execute(
            "SELECT caminho_arquivo FROM anexos WHERE anotacao_id = ?",
            (anotacao_id,),
        ) as cursor:
            attachment_row = await cursor.fetchone()

        await db.execute("DELETE FROM anotacoes WHERE id = ?", (anotacao_id,))
        await db.commit()

        if attachment_row is None:
            return None

        return str(attachment_row["caminho_arquivo"])
    except Exception:
        await db.rollback()
        raise


async def search_notes(termo: str) -> list[dict[str, Any]]:
    db = await get_db()

    async with db.execute(
        """
        SELECT
            a.id,
            a.conteudo_texto,
            a.data_criacao,
            c.nome AS categoria
        FROM anotacoes a
        JOIN categorias c ON c.id = a.categoria_id
        WHERE a.conteudo_texto LIKE ?
        ORDER BY a.data_criacao DESC
        LIMIT 25
        """,
        (f"%{termo}%",),
    ) as cursor:
        rows = await cursor.fetchall()

    return [dict(row) for row in rows]
