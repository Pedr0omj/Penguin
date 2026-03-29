from datetime import datetime

import discord
from discord import app_commands
from discord.ext import commands

import config
import repositories.mvp_repository as mvp_repo
import services.mvp_comment_service as mvp_comment_service

DONO_IDS = config.DONO_IDS
OWNER_UID_STR = str(config.OWNER_UID)

COLORS = {
    "success": 0x57F287,
    "error": 0xED4245,
    "info": 0x5865F2,
    "warn": 0xFEE75C,
}

MEDALHAS = {
    1: "🥇",
    2: "🥈",
    3: "🥉",
}


class MvpCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _is_mvp_admin(self, user_id: str) -> bool:
        if user_id == OWNER_UID_STR:
            return True
        if user_id in DONO_IDS:
            return True
        return await mvp_repo.is_owner(user_id)

    async def _deny_admin(self, interaction: discord.Interaction) -> None:
        embed = discord.Embed(
            title="Acesso negado",
            description="Este comando e restrito aos donos/admins MVP.",
            color=COLORS["error"],
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="mvp-register", description="Registra pontos MVP para um usuario")
    async def mvp_registrar(
        self,
        interaction: discord.Interaction,
        alvo: discord.Member,
        pontos: int,
        motivo: str,
    ) -> None:
        registrador_id = str(interaction.user.id)
        registrador_admin = await self._is_mvp_admin(registrador_id)

        # Comando aberto para todos, mas focado no dono como alvo principal.
        if str(alvo.id) != OWNER_UID_STR and not registrador_admin:
            embed = discord.Embed(
                title="Registro limitado",
                description=(
                    "No momento, o MVP principal esta focado no proprietario do bot. "
                    "Apenas donos/admins podem registrar pontos para outros usuarios."
                ),
                color=COLORS["warn"],
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        if alvo.id == interaction.user.id:
            embed = discord.Embed(
                title="Registro invalido",
                description="Voce nao pode registrar pontos para si mesmo.",
                color=COLORS["error"],
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        if pontos < 1 or pontos > 100:
            embed = discord.Embed(
                title="Registro invalido",
                description="Os pontos devem estar entre 1 e 100.",
                color=COLORS["error"],
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        motivo_limpo = motivo.strip()
        if len(motivo_limpo) < 3 or len(motivo_limpo) > 200:
            embed = discord.Embed(
                title="Registro invalido",
                description="O motivo deve ter entre 3 e 200 caracteres.",
                color=COLORS["error"],
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        await interaction.response.defer(ephemeral=False)

        try:
            await mvp_repo.insert_mvp(
                alvo_id=str(alvo.id),
                alvo_nome=alvo.display_name,
                registrado_por_id=registrador_id,
                registrado_por_nome=interaction.user.display_name,
                pontos=pontos,
                motivo=motivo_limpo,
            )

            comentario = mvp_comment_service.gerar_comentario(
                motivo_limpo,
                pontos,
                alvo.display_name,
            )
            total = await mvp_repo.get_user_total(str(alvo.id))

            embed = discord.Embed(
                title="📋 Registro MVP Concluido",
                color=0x2B2D31,
            )
            guild_name = interaction.guild.name if interaction.guild else "Servidor desconhecido"
            embed.add_field(
                name="Alvo",
                value=f"{alvo.mention} | {guild_name}",
                inline=False,
            )
            embed.add_field(name="Pontos", value=f"⭐ +{pontos}", inline=True)
            embed.add_field(name="Motivo", value=f"```{motivo_limpo}```", inline=False)

            if comentario is not None:
                bot_name = self.bot.user.display_name if self.bot.user else "bot"
                embed.add_field(
                    name=f"Comentario do {bot_name}",
                    value=comentario,
                    inline=False,
                )

            embed.set_footer(
                text=f"Total acumulado: {total} pontos",
                icon_url=alvo.display_avatar.url,
            )

            await interaction.followup.send(embed=embed, ephemeral=False)
        except Exception as exc:
            embed = discord.Embed(
                title="Erro ao registrar MVP",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="mvp-leaderboard", description="Mostra o ranking MVP")
    async def mvp_leaderboard(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=False)

        try:
            ranking = await mvp_repo.get_leaderboard(limit=10)
            embed = discord.Embed(title="🏆 MVP Leaderboard", color=COLORS["info"])

            if not ranking:
                embed.description = "_Nenhum ponto registrado ainda._"
            else:
                lines = []
                for index, item in enumerate(ranking, start=1):
                    medalha = MEDALHAS.get(index, f"{index}.")
                    lines.append(f"{medalha} **{item['usuario_nome']}** - {item['total_pontos']} pts")
                embed.description = "\n".join(lines)

            embed.set_footer(text=datetime.now().strftime("Atualizado em %d/%m/%Y %H:%M:%S"))
            await interaction.followup.send(embed=embed, ephemeral=False)
        except Exception as exc:
            embed = discord.Embed(
                title="Erro ao carregar leaderboard",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="mvp-profile", description="Mostra o perfil MVP de um usuario")
    async def mvp_perfil(
        self,
        interaction: discord.Interaction,
        usuario: discord.Member | None = None,
    ) -> None:
        await interaction.response.defer(ephemeral=True)

        alvo = usuario or interaction.user

        try:
            total = await mvp_repo.get_user_total(str(alvo.id))
            historico = await mvp_repo.get_user_history(str(alvo.id), limit=5)

            embed = discord.Embed(
                title=f"Perfil MVP - {alvo.display_name}",
                color=COLORS["info"],
            )
            embed.set_thumbnail(url=alvo.display_avatar.url)
            embed.add_field(name="Total de Pontos", value=str(total), inline=False)

            if historico:
                lines = [
                    f"+{item['pontos']} pts - {item['motivo']} (por {item['registrado_por_nome']})"
                    for item in historico
                ]
                ultimos = "\n".join(lines)
            else:
                ultimos = "Nenhum registro encontrado."

            embed.add_field(name="Ultimos registros", value=ultimos, inline=False)
            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            embed = discord.Embed(
                title="Erro ao carregar perfil MVP",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="mvp-remove", description="Remove pontos MVP de um usuario")
    async def mvp_remover(
        self,
        interaction: discord.Interaction,
        alvo: discord.Member,
        pontos: int,
    ) -> None:
        if not await self._is_mvp_admin(str(interaction.user.id)):
            await self._deny_admin(interaction)
            return

        if pontos < 1:
            embed = discord.Embed(
                title="Valor invalido",
                description="Informe pelo menos 1 ponto para remover.",
                color=COLORS["error"],
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        try:
            removed = await mvp_repo.remove_pontos(str(alvo.id), pontos)
            if not removed:
                embed = discord.Embed(
                    title="Usuario nao encontrado",
                    description="Esse usuario ainda nao possui pontos no leaderboard.",
                    color=COLORS["error"],
                )
            else:
                total = await mvp_repo.get_user_total(str(alvo.id))
                embed = discord.Embed(
                    title="Pontos removidos",
                    description=(
                        f"Foram removidos {pontos} pontos de {alvo.mention}.\n"
                        f"Total atual: {total}"
                    ),
                    color=COLORS["success"],
                )

            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            embed = discord.Embed(
                title="Erro ao remover pontos",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="mvp-owner-add", description="Adiciona um dono/admin MVP")
    async def mvp_dono_adicionar(self, interaction: discord.Interaction, usuario: discord.Member) -> None:
        if not await self._is_mvp_admin(str(interaction.user.id)):
            await self._deny_admin(interaction)
            return

        if str(usuario.id) == OWNER_UID_STR:
            embed = discord.Embed(
                title="Operacao desnecessaria",
                description="O proprietario principal ja possui acesso total.",
                color=COLORS["warn"],
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        try:
            created = await mvp_repo.add_owner(
                usuario_id=str(usuario.id),
                usuario_nome=usuario.display_name,
                adicionado_por_id=str(interaction.user.id),
            )

            if created:
                embed = discord.Embed(
                    title="Admin MVP adicionado",
                    description=f"{usuario.mention} agora pode administrar o sistema MVP.",
                    color=COLORS["success"],
                )
            else:
                embed = discord.Embed(
                    title="Sem alteracoes",
                    description=f"{usuario.mention} ja estava como admin MVP.",
                    color=COLORS["warn"],
                )

            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            embed = discord.Embed(
                title="Erro ao adicionar admin MVP",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="mvp-owner-remove", description="Remove um dono/admin MVP")
    async def mvp_dono_remover(self, interaction: discord.Interaction, usuario: discord.Member) -> None:
        if not await self._is_mvp_admin(str(interaction.user.id)):
            await self._deny_admin(interaction)
            return

        if str(usuario.id) == OWNER_UID_STR:
            embed = discord.Embed(
                title="Operacao bloqueada",
                description="Nao e possivel remover o proprietario principal.",
                color=COLORS["error"],
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        try:
            removed = await mvp_repo.remove_owner(str(usuario.id))

            if removed:
                embed = discord.Embed(
                    title="Admin MVP removido",
                    description=f"{usuario.mention} nao possui mais permissoes administrativas MVP.",
                    color=COLORS["success"],
                )
            else:
                embed = discord.Embed(
                    title="Nao encontrado",
                    description=f"{usuario.mention} nao estava na lista de admins MVP.",
                    color=COLORS["warn"],
                )

            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            embed = discord.Embed(
                title="Erro ao remover admin MVP",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="mvp-owners", description="Lista os donos/admins MVP")
    async def mvp_donos(self, interaction: discord.Interaction) -> None:
        if not await self._is_mvp_admin(str(interaction.user.id)):
            await self._deny_admin(interaction)
            return

        await interaction.response.defer(ephemeral=True)

        try:
            db_owners = await mvp_repo.list_owners()
            ids = {OWNER_UID_STR}
            ids.update(DONO_IDS)
            ids.update(item["usuario_id"] for item in db_owners)

            lines = []
            for uid in sorted(ids):
                marker = "(owner principal)" if uid == OWNER_UID_STR else ""
                lines.append(f"- {uid} {marker}".strip())

            embed = discord.Embed(title="Donos/Admins MVP", color=COLORS["info"])
            embed.description = "\n".join(lines) if lines else "Nenhum admin configurado."
            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            embed = discord.Embed(
                title="Erro ao listar admins MVP",
                description=str(exc),
                color=COLORS["error"],
            )
            await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(MvpCog(bot))
