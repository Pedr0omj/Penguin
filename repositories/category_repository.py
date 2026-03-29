from database.connection import get_db


async def list_all() -> list[str]:
    db = await get_db()

    async with db.execute("SELECT nome FROM categorias ORDER BY nome") as cursor:
        rows = await cursor.fetchall()

    return [str(row["nome"]) for row in rows]


async def rename(nome_antigo: str, nome_novo: str) -> bool:
    db = await get_db()

    try:
        cursor = await db.execute(
            "UPDATE categorias SET nome = ? WHERE nome = ?",
            (nome_novo, nome_antigo),
        )
        await db.commit()
        return cursor.rowcount > 0
    except Exception:
        await db.rollback()
        raise


async def delete_if_empty(nome: str) -> bool:
    db = await get_db()

    try:
        async with db.execute(
            """
            SELECT COUNT(*) AS total
            FROM anotacoes a
            JOIN categorias c ON c.id = a.categoria_id
            WHERE c.nome = ?
            """,
            (nome,),
        ) as cursor:
            row = await cursor.fetchone()

        if row and int(row["total"]) > 0:
            return False

        cursor = await db.execute("DELETE FROM categorias WHERE nome = ?", (nome,))
        await db.commit()
        return cursor.rowcount > 0
    except Exception:
        await db.rollback()
        raise
