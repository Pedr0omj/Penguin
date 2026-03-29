from typing import Any

from database.connection import get_db


async def insert_attachment(
    anotacao_id: int,
    caminho: str,
    nome_original: str,
    tipo: str,
    tamanho: int | None,
) -> int:
    db = await get_db()

    cursor = await db.execute(
        """
        INSERT INTO anexos (
            anotacao_id,
            caminho_arquivo,
            nome_original,
            tipo_arquivo,
            tamanho_bytes
        ) VALUES (?, ?, ?, ?, ?)
        """,
        (anotacao_id, caminho, nome_original, tipo, tamanho),
    )
    await db.commit()
    return int(cursor.lastrowid)


async def get_by_note_id(anotacao_id: int) -> dict[str, Any] | None:
    db = await get_db()

    async with db.execute(
        "SELECT * FROM anexos WHERE anotacao_id = ?",
        (anotacao_id,),
    ) as cursor:
        row = await cursor.fetchone()

    if row is None:
        return None

    return dict(row)
