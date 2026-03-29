from math import ceil

import discord
from discord import app_commands
from discord.ext import commands

import config
import repositories.category_repository as cat_repo
import repositories.note_repository as note_repo
import services.file_manager as file_mgr
from repositories.note_repository import ITEMS_PER_PAGE
from services.pagination import PaginationView

COLORS = {
    "success": 0x57F287,
    "error": 0xED4245,
    "info": 0x5865F2,
    "warn": 0xFEE75C,
}


class NotesCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _ensure_owner(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == config.OWNER_UID:
            return True

        embed = discord.Embed(
            title="Acesso negado",
            description="Este bot esta configurado para uso exclusivo do proprietario.",
            color=COLORS["error"],
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return False

    @app_commands.command(name="help", description="Mostra como usar o bot")
    async def help_command(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        if not await self._ensure_owner(interaction):
            return

        embed = discord.Embed(
            title="Guia rapido do bot de anotacoes",
            description="Comandos disponiveis para salvar, listar e buscar suas anotacoes pessoais.",
            color=COLORS["info"],
        )
        embed.add_field(
            name="/Save",
            value="Cria anotacao com categoria e conteudo. Anexo opcional.",
            inline=False,
        )
        embed.add_field(
            name="/List",
            value="Lista anotacoes de uma categoria com paginacao.",
            inline=False,
        )
        embed.add_field(
            name="/Search",
            value="Busca texto nas anotacoes (ate 25 resultados).",
            inline=False,
        )
        embed.add_field(
            name="/Edit",
            value="Atualiza o conteudo de uma anotacao pelo ID.",
            inline=False,
        )
        embed.add_field(
            name="/Delete",
            value="Remove uma anotacao pelo ID e apaga anexo fisico, se existir.",
            inline=False,
        )
        embed.add_field(
            name="Regras de uso",
            value=(
                "- Todas as respostas sao privadas (ephemeral).\n"
                "- IDs de anotação são exibidos para facilitar edição/remocao.\n"
                "- Categorias aceitam autocomplete."
            ),
            inline=False,
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    async def categoria_autocomplete(
        self,
        interaction: discord.Interaction,
        current: str,
    ) -> list[app_commands.Choice[str]]:
        if interaction.user.id != config.OWNER_UID:
            return []

        categories = await cat_repo.list_all()
        filtered = [c for c in categories if current.lower() in c.lower()]
        return [app_commands.Choice(name=c, value=c) for c in filtered[:25]]

    @app_commands.command(name="salvar", description="Salva uma nova anotação")
    @app_commands.autocomplete(categoria=categoria_autocomplete)
    async def salvar(
        self,
        interaction: discord.Interaction,
        categoria: str,
        conteudo: str,
        anexo: discord.Attachment | None = None,
    ) -> None:
        await interaction.response.defer(ephemeral=True)
        if not await self._ensure_owner(interaction):
            return

        try:
            anexo_meta = None
            if anexo is not None:
                anexo_meta = await file_mgr.save_attachment(anexo)

            anotacao_id = await note_repo.insert_note(categoria, conteudo, anexo_meta)

            embed = discord.Embed(title="Anotação salva", color=COLORS["success"])
            embed.add_field(name="Categoria", value=f"**{categoria}**", inline=False)
            embed.add_field(name="ID", value=f"`{anotacao_id}`", inline=True)
            preview = conteudo if len(conteudo) <= 200 else f"{conteudo[:200]}..."
            embed.add_field(name="Conteúdo", value=preview or "_vazio_", inline=False)

            if anexo_meta is not None:
                embed.add_field(
                    name="Anexo",
                    value=(
                        f"Nome: `{anexo_meta['nome_original']}`\n"
                        f"Tamanho: `{anexo_meta['tamanho_bytes']}` bytes"
                    ),
                    inline=False,
                )

            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            error_embed = discord.Embed(
                title="Erro ao salvar anotação",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=error_embed, ephemeral=True)

    @app_commands.command(name="listar", description="Lista anotações por categoria")
    @app_commands.autocomplete(categoria=categoria_autocomplete)
    async def listar(self, interaction: discord.Interaction, categoria: str) -> None:
        await interaction.response.defer(ephemeral=True)
        if not await self._ensure_owner(interaction):
            return

        async def make_page(page: int) -> discord.Embed:
            notes, total = await note_repo.get_notes_paginated(categoria, page)
            total_pages = ceil(total / ITEMS_PER_PAGE) or 1

            embed = discord.Embed(
                title=f"Anotações da categoria **{categoria}**",
                color=COLORS["info"],
            )
            embed.set_footer(text=f"Página {page + 1}/{total_pages} | Total: {total}")

            if not notes:
                embed.description = "_Nenhuma anotação encontrada._"
                return embed

            for note in notes:
                date_str = str(note["data_criacao"])[:10]
                header = f"ID {note['id']} | {date_str}"
                if note.get("nome_original"):
                    header += f" | 📎 {note['nome_original']}"

                text = note["conteudo_texto"]
                preview = text if len(text) <= 200 else f"{text[:200]}..."
                embed.add_field(name=header, value=preview, inline=False)

            return embed

        _, total = await note_repo.get_notes_paginated(categoria, 0)
        total_pages = ceil(total / ITEMS_PER_PAGE) or 1
        first_embed = await make_page(0)

        view = PaginationView(make_page, total_pages)
        message = await interaction.followup.send(embed=first_embed, view=view, ephemeral=True)
        view.message = message

    @app_commands.command(name="deletar", description="Deleta uma anotação pelo ID")
    async def deletar(self, interaction: discord.Interaction, id: int) -> None:
        await interaction.response.defer(ephemeral=True)
        if not await self._ensure_owner(interaction):
            return

        try:
            caminho_arquivo = await note_repo.delete_note_and_get_attachment_path(id)
            if caminho_arquivo:
                file_mgr.delete_physical_file(caminho_arquivo)

            embed = discord.Embed(title="Anotação removida", color=COLORS["warn"])
            embed.add_field(name="ID", value=f"`{id}`", inline=True)
            if caminho_arquivo:
                embed.add_field(name="Anexo removido", value=caminho_arquivo, inline=False)

            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            error_embed = discord.Embed(
                title="Erro ao deletar anotação",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=error_embed, ephemeral=True)

    @app_commands.command(name="buscar", description="Busca anotações por termo")
    async def buscar(self, interaction: discord.Interaction, termo: str) -> None:
        await interaction.response.defer(ephemeral=True)
        if not await self._ensure_owner(interaction):
            return

        try:
            results = await note_repo.search_notes(termo)

            embed = discord.Embed(
                title=f"Resultados para: {termo}",
                color=COLORS["info"],
            )

            if not results:
                embed.description = "Nenhuma anotação encontrada para este termo."
            else:
                for note in results[:10]:
                    date_str = str(note["data_criacao"])[:10]
                    header = f"ID {note['id']} | **{note['categoria']}** | {date_str}"
                    text = note["conteudo_texto"]
                    preview = text if len(text) <= 200 else f"{text[:200]}..."
                    embed.add_field(name=header, value=preview, inline=False)

            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            error_embed = discord.Embed(
                title="Erro na busca",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=error_embed, ephemeral=True)

    @app_commands.command(name="editar", description="Edita o conteúdo de uma anotação")
    async def editar(self, interaction: discord.Interaction, id: int, novo_conteudo: str) -> None:
        await interaction.response.defer(ephemeral=True)
        if not await self._ensure_owner(interaction):
            return

        try:
            updated = await note_repo.update_note(id, novo_conteudo)
            if updated:
                embed = discord.Embed(title="Anotação atualizada", color=COLORS["success"])
                preview = novo_conteudo if len(novo_conteudo) <= 200 else f"{novo_conteudo[:200]}..."
                embed.add_field(name="ID", value=f"`{id}`", inline=True)
                embed.add_field(name="Novo conteúdo", value=preview, inline=False)
            else:
                embed = discord.Embed(
                    title="ID não encontrado",
                    description=f"Nenhuma anotação com ID `{id}`.",
                    color=COLORS["error"],
                )

            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            error_embed = discord.Embed(
                title="Erro ao editar anotação",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=error_embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(NotesCog(bot))
