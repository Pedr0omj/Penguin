import logging
from typing import Any

import google.generativeai as genai

import config

logger = logging.getLogger(__name__)

genai.configure(api_key=config.GEMINI_API_KEY)

_model_flash = genai.GenerativeModel("gemini-2.0-flash")
_model_pro = genai.GenerativeModel("gemini-2.5-pro")

MAX_CHARS_FINAL_CONTEXT = 120_000


def _extract_response_text(response: Any) -> str:
    """Extrai texto de resposta Gemini com fallback para formatos alternativos."""
    try:
        text = (response.text or "").strip()
        if text:
            return text
    except Exception:
        # Algumas respostas bloqueadas/sem candidates podem falhar em response.text.
        pass

    candidates = getattr(response, "candidates", None) or []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        chunks: list[str] = []
        for part in parts:
            value = getattr(part, "text", "")
            if value:
                chunks.append(value)
        if chunks:
            return "\n".join(chunks).strip()

    return ""


def _gerar_documento_local(
    nome_sessao: str,
    data_inicio: str,
    resumos: list[dict[str, Any]],
) -> str:
    """Fallback final sem IA para garantir que o PDF sempre seja gerado."""
    linhas_eventos = []
    for r in resumos:
        bloco = r.get("numero_bloco", "?")
        conteudo = (r.get("conteudo_resumo", "") or "").strip()
        if not conteudo:
            continue
        linhas_eventos.append(f"### Bloco {bloco}\n{conteudo}")

    eventos = "\n\n".join(linhas_eventos) if linhas_eventos else "Sem eventos consolidados."

    return (
        f"# {nome_sessao}\n"
        f"Data de inicio: {data_inicio}\n\n"
        "## Introducao\n"
        "Documento gerado em modo de contingencia devido a indisponibilidade temporaria da IA.\n\n"
        "## Eventos principais\n"
        f"{eventos}\n\n"
        "## Personagens em destaque\n"
        "Nao identificado automaticamente no modo de contingencia.\n\n"
        "## Locais e itens relevantes\n"
        "Nao identificado automaticamente no modo de contingencia.\n\n"
        "## Ganchos e pendencias\n"
        "Revisar os eventos acima e consolidar os pontos em aberto.\n"
    )


async def resumir_bloco(
    mensagens: list[dict[str, Any]],
    numero_bloco: int,
    nome_sessao: str,
    resumos_anteriores: list[dict[str, Any]],
) -> str:
    system_prompt = """Você é um assistente especializado em registrar sessões de RPG por mensagen no Discord.

Sua tarefa é extrair e registrar:
- Eventos narrativos relevantes
- Ações e decisões de personagens (identificando nome do jogador/personagem)
- Itens ou locais citados com contexto
- Resultados de testes ou rolagens
- Mudanças de estado físico/emocional
- Informações de lore introduzidas

Ignore completamente:
- Mensagens de sistema do Discord
- Reações com emoji sem contexto
- Mensagens de uma palavra sem valor narrativo
- Conversas fora do roleplay

Mantenha nomes próprios exatamente como escritos. Organize em tópicos com traço, direto e sem floreios. Responda APENAS em português."""

    context = ""
    if resumos_anteriores:
        context_parts = [item.get("conteudo_resumo", "") for item in resumos_anteriores[-3:]]
        context = "\n\nContexto dos blocos anteriores:\n" + "\n\n".join(context_parts)

    formatted_messages = "\n".join(
        [f"[{msg['autor_nome']}]: {msg['conteudo']}" for msg in mensagens]
    )

    user_prompt = f"""Sessão: {nome_sessao}
Bloco: {numero_bloco}{context}

Mensagens do bloco:
{formatted_messages}

Gere um mini-resumo deste bloco."""

    try:
        response = await _model_flash.generate_content_async(
            [{"role": "user", "parts": [{"text": user_prompt}]}],
            system_instruction=system_prompt,
        )
        return response.text
    except Exception:
        logger.exception(f"Erro ao resumir bloco {numero_bloco}")
        return f"[Bloco {numero_bloco} não pôde ser processado automaticamente]"


async def gerar_documento_final(
    nome_sessao: str,
    data_inicio: str,
    resumos: list[dict[str, Any]],
) -> str:
    if not config.GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY nao configurada; usando fallback local para documento final.")
        return _gerar_documento_local(nome_sessao, data_inicio, resumos)

    system_prompt = """Você é um escriba oficial responsável pelo registro definitivo de uma sessão de RPG.

O documento final deve ser coeso, narrativo e bem estruturado. Use tom formal mas envolvente."""

    # Limita o contexto para evitar erro por excesso de tokens.
    context_lines: list[str] = []
    total_chars = 0
    for resumo in reversed(resumos):
        line = f"Bloco {resumo['numero_bloco']}: {resumo['conteudo_resumo']}"
        if total_chars + len(line) > MAX_CHARS_FINAL_CONTEXT:
            break
        context_lines.append(line)
        total_chars += len(line)

    context = "\n\n".join(reversed(context_lines))

    user_prompt = f"""Gere um documento oficial completo para a sessão: {nome_sessao} (data: {data_inicio})

Contexto dos blocos:
{context}

Estruture o documento com as seguintes seções em ordem:
1. Título com nome da sessão e data
2. Introdução narrativa (2-3 parágrafos)
3. Eventos principais cronologicamente organizados com subtítulos
4. Seção "Personagens em Destaque" - um parágrafo por personagem
5. Seção "Locais e Itens Relevantes"
6. Seção "Ganchos e Pendências" - o que ficou em aberto

Mantenha tom de crônica oficial, formal mas envolvente."""

    try:
        response = await _model_pro.generate_content_async(
            [{"role": "user", "parts": [{"text": user_prompt}]}],
            system_instruction=system_prompt,
        )
        texto = _extract_response_text(response)
        if texto:
            return texto
        logger.warning("Gemini Pro retornou resposta vazia/sem texto no documento final.")
    except Exception:
        logger.exception("Erro ao gerar documento final com Gemini Pro")

    # Fallback automatico para reduzir impacto de quota/rate-limit/instabilidade.
    fallback_prompt = f"""Gere um documento final da sessão abaixo de forma objetiva e organizada.

Sessão: {nome_sessao}
Data: {data_inicio}

Resumo dos blocos:
{context}

Estruture em:
1. Introdução
2. Eventos principais em ordem cronológica
3. Personagens em destaque
4. Locais e itens relevantes
5. Ganchos e pendências
"""

    try:
        response = await _model_flash.generate_content_async(
            [{"role": "user", "parts": [{"text": fallback_prompt}]}],
            system_instruction=system_prompt,
        )
        texto = _extract_response_text(response)
        if texto:
            logger.warning("Documento final gerado via fallback (gemini-2.0-flash).")
            return texto
        logger.warning("Gemini 2.0 Flash retornou resposta vazia/sem texto no fallback.")
    except Exception:
        logger.exception("Erro ao gerar documento final tambem no fallback gemini-2.0-flash")

    logger.warning("IA indisponivel; gerando documento final local em contingencia.")
    return _gerar_documento_local(nome_sessao, data_inicio, resumos)
