import asyncio
import logging
from datetime import datetime

import discord
from discord import app_commands
from discord.ext import commands

import config
import repositories.session_repository as session_repo
import services.gemini_service as gemini_service
import services.pdf_generator as pdf_generator

logger = logging.getLogger(__name__)

DONO_IDS = config.DONO_IDS
OWNER_UID = config.OWNER_UID


class SessionCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._processing_lock = asyncio.Lock()

    def _get_channel_id(self, message: discord.Message) -> str:
        """Extrai o ID do canal de forma confiável (suporta threads e canais normais)."""
        if isinstance(message.channel, discord.Thread):
            return str(message.channel.id)
        return str(message.channel.id)

    def _gerar_documento_bruto(
        self,
        nome_sessao: str,
        data_inicio: str,
        mensagens: list[dict],
    ) -> str:
        """Gera documento sem IA para garantir entrega do PDF em caso de falha."""
        linhas = [
            f"# {nome_sessao}",
            f"Data de início: {data_inicio}",
            "",
            "## Registro bruto da sessão",
            "Documento gerado sem revisão do Gemini (modo de contingência).",
            "",
        ]

        for msg in mensagens:
            data_envio = str(msg.get("data_envio", ""))
            autor = str(msg.get("autor_nome", "Desconhecido"))
            conteudo = str(msg.get("conteudo", "")).strip()
            if not conteudo:
                continue
            linhas.append(f"[{data_envio}] {autor}: {conteudo}")

        if len(linhas) <= 6:
            linhas.append("Nenhuma mensagem registrada para compor o documento.")

        return "\n".join(linhas)

    def _chunk_messages(self, mensagens: list[dict], chunk_size: int) -> list[list[dict]]:
        if chunk_size <= 0:
            chunk_size = 35
        return [mensagens[i:i + chunk_size] for i in range(0, len(mensagens), chunk_size)]

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return

        if not message.content or not message.content.strip():
            return

        channel_id = self._get_channel_id(message)
        session = await session_repo.get_active_session(channel_id)
        if session is None:
            return

        sessao_id = session["id"]

        await session_repo.insert_message(
            sessao_id=sessao_id,
            autor_id=str(message.author.id),
            autor_nome=message.author.display_name,
            conteudo=message.content,
        )

        unprocessed = await session_repo.get_unprocessed_count(sessao_id)
        if unprocessed < config.SESSION_CHUNK_SIZE:
            return

        try:
            async with asyncio.timeout(5):
                async with self._processing_lock:
                    mensagens = await session_repo.get_unprocessed_messages(sessao_id)
                    if not mensagens:
                        return

                    await session_repo.mark_messages_processed(sessao_id)

                    resumos_anteriores = await session_repo.get_all_resumos(sessao_id)
                    numero_bloco = await session_repo.get_next_block_number(sessao_id)

                    resumo = await gemini_service.resumir_bloco(
                        mensagens,
                        numero_bloco,
                        session["nome"],
                        resumos_anteriores,
                    )

                    primeira_msg_id = mensagens[0]["id"]
                    await session_repo.insert_resumo(
                        sessao_id,
                        numero_bloco,
                        resumo,
                        primeira_msg_id,
                    )
                    logger.info(f"Bloco {numero_bloco} processado para sessão {sessao_id}")
        except asyncio.TimeoutError:
            logger.warning(f"Timeout ao tentar processar bloco da sessão {sessao_id}")
        except Exception:
            logger.exception(f"Erro ao processar bloco da sessão {sessao_id}")
        
        await self.bot.process_commands(message)

    @app_commands.command(name="start-session", description="Inicia uma sessão de RPG")
    async def sessao_iniciar(
        self,
        interaction: discord.Interaction,
        nome: str,
        canal: discord.TextChannel | discord.Thread | None = None,
    ) -> None:
        channel = canal or interaction.channel
        
        # Valida se é canal ou thread válido
        if not isinstance(channel, (discord.TextChannel, discord.Thread)):
            embed = discord.Embed(
                title="Canal inválido",
                description="Use um canal de texto ou thread dentro de um fórum.",
                color=0xED4245,
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        perms_check = (
            interaction.user.id == OWNER_UID
            or str(interaction.user.id) in DONO_IDS
            or (
                interaction.user.guild_permissions.manage_messages
                if interaction.user.guild_permissions
                else False
            )
        )

        if not perms_check:
            embed = discord.Embed(
                title="Permissão insuficiente",
                description="Você não tem permissão para iniciar sessões.",
                color=0xED4245,
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        channel_id = str(channel.id)
        existing = await session_repo.get_active_session(channel_id)
        if existing:
            embed = discord.Embed(
                title="Sessão já ativa",
                description=f"Já existe uma sessão '{existing['nome']}' ativa neste canal. Encerre-a primeiro.",
                color=0xED4245,
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        try:
            sessao_id = await session_repo.create_session(
                nome=nome,
                canal_id=channel_id,
                iniciada_por_id=str(interaction.user.id),
                iniciada_por_nome=interaction.user.display_name,
            )

            embed = discord.Embed(
                title="📖 Sessão Iniciada",
                description=f"A sessão '{nome}' começou a registrar mensagens.",
                color=0x57F287,
            )
            embed.add_field(name="Canal", value=channel.mention, inline=False)
            embed.add_field(name="Iniciada por", value=interaction.user.mention, inline=True)
            embed.add_field(
                name="Como encerrar",
                value="Use `/end-session` para finalizar e gerar o documento.",
                inline=False,
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

            emb_public = discord.Embed(
                title="📖 Sessão Iniciada",
                description=f"A sessão **{nome}** está sendo registrada. Todas as mensagens serão documentadas.",
                color=0x5865F2,
            )
            await channel.send(embed=emb_public, delete_after=30)
        except Exception as exc:
            embed = discord.Embed(
                title="Erro ao iniciar sessão",
                description=str(exc),
                color=0xED4245,
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="end-session", description="Encerra a sessão e gera documento")
    async def sessao_encerrar(self, interaction: discord.Interaction) -> None:
        perms_check = (
            interaction.user.id == OWNER_UID
            or str(interaction.user.id) in DONO_IDS
            or (
                interaction.user.guild_permissions.manage_messages
                if interaction.user.guild_permissions
                else False
            )
        )

        if not perms_check:
            embed = discord.Embed(
                title="Permissão insuficiente",
                description="Você não tem permissão para encerrar sessões.",
                color=0xED4245,
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        await interaction.response.defer(ephemeral=False)

        channel_id = str(interaction.channel.id)
        session = await session_repo.get_active_session(channel_id)
        if not session:
            embed = discord.Embed(
                title="Nenhuma sessão ativa",
                description="Não há sessão ativa neste canal.",
                color=0xED4245,
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        sessao_id = session["id"]
        msg = await interaction.followup.send(
            "⏳ Encerrando sessão e gerando documento..."
        )

        try:
            await session_repo.close_session(sessao_id)

            unprocessed = await session_repo.get_unprocessed_count(sessao_id)
            if unprocessed >= 3:
                try:
                    mensagens = await session_repo.get_unprocessed_messages(sessao_id)
                    resumos_anteriores = await session_repo.get_all_resumos(sessao_id)
                    numero_bloco = await session_repo.get_next_block_number(sessao_id)

                    resumo = await gemini_service.resumir_bloco(
                        mensagens,
                        numero_bloco,
                        session["nome"],
                        resumos_anteriores,
                    )

                    primeira_msg_id = mensagens[0]["id"]
                    await session_repo.insert_resumo(
                        sessao_id,
                        numero_bloco,
                        resumo,
                        primeira_msg_id,
                    )
                except Exception:
                    logger.exception("Falha ao gerar resumo final de bloco no encerramento")

            resumos = await session_repo.get_all_resumos(sessao_id)
            data_inicio = session["data_inicio"]

            conteudo = ""
            usou_modo_bruto = False
            if resumos:
                try:
                    conteudo = await gemini_service.gerar_documento_final(
                        session["nome"],
                        data_inicio,
                        resumos,
                    )
                except Exception:
                    logger.exception("Falha ao gerar documento com Gemini; ativando modo bruto")

            if not conteudo.strip():
                todas_mensagens = await session_repo.get_all_messages(sessao_id)
                conteudo = self._gerar_documento_bruto(
                    session["nome"],
                    data_inicio,
                    todas_mensagens,
                )
                usou_modo_bruto = True

            caminho_pdf = pdf_generator.gerar_pdf_sessao(
                session["nome"],
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                conteudo,
            )

            canal_destino = self.bot.get_channel(config.PRIVATE_CHANNEL_ID)
            if not canal_destino:
                logger.warning(
                    f"Canal privado {config.PRIVATE_CHANNEL_ID} não encontrado; enviando no canal atual."
                )
                canal_destino = interaction.channel

            await canal_destino.send(
                file=discord.File(caminho_pdf),
                content=f"📄 **{session['nome']}** — sessão encerrada",
            )

            if usou_modo_bruto:
                await msg.edit(
                    content="✅ Sessão encerrada. PDF enviado em modo de contingência (sem revisão do Gemini)."
                )
            else:
                await msg.edit(
                    content="✅ Sessão encerrada. Documento gerado e enviado com sucesso."
                )
        except Exception as exc:
            logger.exception("Erro ao encerrar sessão")
            await msg.edit(content=f"❌ Erro ao processar encerramento: {str(exc)}")

    @app_commands.command(name="session-status", description="Mostra status da sessão ativa")
    async def sessao_status(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)

        channel_id = str(interaction.channel.id)
        session = await session_repo.get_active_session(channel_id)
        if not session:
            embed = discord.Embed(
                title="Nenhuma sessão ativa",
                description="Não há sessão sendo registrada neste canal.",
                color=0xFEE75C,
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        info = await session_repo.get_session_info(session["id"])
        total_msgs = info["total_mensagens"]
        total_resumos = info["total_resumos"]
        pendentes = await session_repo.get_unprocessed_count(session["id"])
        percentual = (pendentes / config.SESSION_CHUNK_SIZE) * 100

        embed = discord.Embed(
            title=f"📖 Status: {session['nome']}",
            color=0x5865F2,
        )
        embed.add_field(name="Iniciada por", value=session["iniciada_por_nome"], inline=True)
        embed.add_field(
            name="Data de início",
            value=session["data_inicio"][:10],
            inline=True,
        )
        embed.add_field(name="Mensagens capturadas", value=str(total_msgs), inline=True)
        embed.add_field(name="Blocos resumidos", value=str(total_resumos), inline=True)
        embed.add_field(
            name="Progresso do bloco",
            value=f"{pendentes}/{config.SESSION_CHUNK_SIZE} ({percentual:.0f}%)",
            inline=False,
        )

        await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(
        name="session-notes",
        description="Lê o histórico completo de um chat, resume com IA e gera PDF",
    )
    async def sessao_ler_chat(
        self,
        interaction: discord.Interaction,
        nome: str,
        canal: discord.TextChannel | discord.Thread | None = None,
        incluir_bots: bool = False,
    ) -> None:
        channel = canal or interaction.channel

        if not isinstance(channel, (discord.TextChannel, discord.Thread)):
            embed = discord.Embed(
                title="Canal inválido",
                description="Use um canal de texto ou thread dentro de um fórum.",
                color=0xED4245,
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        perms_check = (
            interaction.user.id == OWNER_UID
            or str(interaction.user.id) in DONO_IDS
            or (
                interaction.user.guild_permissions.manage_messages
                if interaction.user.guild_permissions
                else False
            )
        )

        if not perms_check:
            embed = discord.Embed(
                title="Permissão insuficiente",
                description="Você não tem permissão para gerar documento por leitura completa.",
                color=0xED4245,
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        bot_member = None
        if interaction.guild is not None:
            bot_member = interaction.guild.me or interaction.guild.get_member(self.bot.user.id)

        if bot_member is not None:
            perms = channel.permissions_for(bot_member)
            if not perms.view_channel or not perms.read_message_history:
                await interaction.response.send_message(
                    embed=discord.Embed(
                        title="Sem acesso ao histórico",
                        description=(
                            "Não tenho permissão para ver esse canal/thread ou ler o histórico. "
                            "Permissões necessárias: View Channel e Read Message History."
                        ),
                        color=0xED4245,
                    ),
                    ephemeral=True,
                )
                return

        await interaction.response.defer(ephemeral=False)

        existing = await session_repo.get_active_session(str(channel.id))
        if existing:
            await interaction.followup.send(
                embed=discord.Embed(
                    title="Sessão já ativa",
                    description=(
                        f"Já existe uma sessão '{existing['nome']}' ativa neste canal. "
                        "Encerre-a antes de usar leitura completa."
                    ),
                    color=0xED4245,
                ),
                ephemeral=True,
            )
            return

        status_msg = await interaction.followup.send(
            "⏳ Lendo histórico completo do chat e preparando resumos..."
        )

        try:
            sessao_id = await session_repo.create_session(
                nome=nome,
                canal_id=str(channel.id),
                iniciada_por_id=str(interaction.user.id),
                iniciada_por_nome=interaction.user.display_name,
            )

            historico: list[dict[str, str]] = []
            try:
                async for message in channel.history(limit=None, oldest_first=True):
                    if message.author.bot and not incluir_bots:
                        continue

                    content = (message.content or "").strip()
                    if not content:
                        continue

                    historico.append(
                        {
                            "autor_id": str(message.author.id),
                            "autor_nome": message.author.display_name,
                            "conteudo": content,
                        }
                    )
            except discord.Forbidden:
                await session_repo.close_session(sessao_id)
                await status_msg.edit(
                    content=(
                        "❌ Não consegui ler o histórico desse chat (Missing Access). "
                        "Garanta as permissões View Channel e Read Message History para o bot."
                    )
                )
                return

            if not historico:
                await session_repo.close_session(sessao_id)
                await status_msg.edit(content="❌ Não encontrei mensagens de texto para processar nesse chat.")
                return

            await session_repo.insert_messages_batch(sessao_id, historico)
            mensagens_db = await session_repo.get_all_messages(sessao_id)

            chunks = self._chunk_messages(mensagens_db, config.SESSION_CHUNK_SIZE)
            for index, chunk in enumerate(chunks, start=1):
                try:
                    resumos_anteriores = await session_repo.get_all_resumos(sessao_id)
                    resumo = await gemini_service.resumir_bloco(
                        chunk,
                        index,
                        nome,
                        resumos_anteriores,
                    )
                    await session_repo.insert_resumo(
                        sessao_id,
                        index,
                        resumo,
                        int(chunk[0]["id"]),
                    )
                except Exception:
                    logger.exception("Falha ao resumir bloco %s na leitura completa", index)
                    await session_repo.insert_resumo(
                        sessao_id,
                        index,
                        f"[Bloco {index} não pôde ser resumido automaticamente]",
                        int(chunk[0]["id"]),
                    )

            resumos = await session_repo.get_all_resumos(sessao_id)
            session = await session_repo.get_session_info(sessao_id)
            data_inicio = session["sessao"].get("data_inicio", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

            conteudo = ""
            usou_modo_bruto = False
            if resumos:
                try:
                    conteudo = await gemini_service.gerar_documento_final(
                        nome,
                        data_inicio,
                        resumos,
                    )
                except Exception:
                    logger.exception("Falha ao gerar documento final da leitura completa")

            if not conteudo.strip():
                conteudo = self._gerar_documento_bruto(nome, data_inicio, mensagens_db)
                usou_modo_bruto = True

            caminho_pdf = pdf_generator.gerar_pdf_sessao(
                nome,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                conteudo,
            )

            await session_repo.close_session(sessao_id)

            canal_destino = self.bot.get_channel(config.PRIVATE_CHANNEL_ID)
            if not canal_destino:
                canal_destino = interaction.channel

            try:
                await canal_destino.send(
                    file=discord.File(caminho_pdf),
                    content=f"📄 **{nome}** — leitura completa do chat finalizada",
                )
            except discord.Forbidden:
                logger.warning("Sem acesso ao canal de destino para envio do PDF; usando canal atual.")
                await interaction.channel.send(
                    file=discord.File(caminho_pdf),
                    content=f"📄 **{nome}** — leitura completa do chat finalizada",
                )

            if usou_modo_bruto:
                await status_msg.edit(
                    content=(
                        "✅ Leitura completa concluída. PDF enviado em modo de contingência "
                        "(sem revisão final do Gemini)."
                    )
                )
            else:
                await status_msg.edit(content="✅ Leitura completa concluída. PDF enviado com sucesso.")
        except Exception as exc:
            logger.exception("Erro na leitura completa do chat")
            await status_msg.edit(content=f"❌ Erro ao processar leitura completa: {str(exc)}")


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(SessionCog(bot))
