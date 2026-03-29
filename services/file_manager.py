import logging
import os
import uuid
from pathlib import Path
from typing import Any

import discord

from config import STORAGE_DIR

logger = logging.getLogger(__name__)


def _ensure_storage_dir() -> None:
    os.makedirs(STORAGE_DIR, exist_ok=True)


async def save_attachment(attachment: discord.Attachment) -> dict[str, Any]:
    _ensure_storage_dir()

    extension = os.path.splitext(attachment.filename)[1]
    unique_name = f"{uuid.uuid4().hex}{extension}"
    file_path = Path(STORAGE_DIR) / unique_name

    await attachment.save(str(file_path))

    return {
        "caminho_arquivo": str(file_path),
        "nome_original": attachment.filename,
        "tipo_arquivo": attachment.content_type or "unknown",
        "tamanho_bytes": attachment.size,
    }


def delete_physical_file(caminho_arquivo: str) -> None:
    if not os.path.exists(caminho_arquivo):
        logger.warning("Arquivo não encontrado para remoção: %s", caminho_arquivo)
        return

    try:
        os.remove(caminho_arquivo)
    except OSError:
        logger.error("Erro ao remover arquivo: %s", caminho_arquivo, exc_info=True)
