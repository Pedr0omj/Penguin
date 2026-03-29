import logging
import os
import re
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.colors import HexColor

logger = logging.getLogger(__name__)


def _sanitizar_nome(nome: str) -> str:
    """Remove caracteres especiais e limita a 50 caracteres."""
    sanitized = re.sub(r"[^a-zA-Z0-9_-]", "_", nome)
    return sanitized[:50]


def gerar_pdf_sessao(nome_sessao: str, data_sessao: str, conteudo_texto: str) -> str:
    """Gera PDF a partir do documento final da sessão."""
    try:
        sessoes_dir = Path("storage/sessoes")
        sessoes_dir.mkdir(parents=True, exist_ok=True)

        nome_sanitizado = _sanitizar_nome(nome_sessao)
        data_formatada = data_sessao.replace(" ", "_").replace(":", "-")[:10]
        filename = f"sessao_{nome_sanitizado}_{data_formatada}.pdf"
        filepath = sessoes_dir / filename

        # Configurar documento
        styles = getSampleStyleSheet()
        
        # Estilos customizados
        titulo_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=18,
            alignment=1,
            spaceAfter=12,
        )
        
        secao_style = ParagraphStyle(
            "CustomHeading",
            parent=styles["Heading2"],
            fontSize=13,
            spaceAfter=6,
            spaceBefore=16,
        )
        
        corpo_style = ParagraphStyle(
            "CustomBody",
            parent=styles["Normal"],
            fontSize=11,
            leading=16,
            spaceAfter=8,
        )

        # Preparar elementos
        elementos = []
        
        # Processar conteúdo linha por linha
        for linha in conteudo_texto.split("\n"):
            linha = linha.strip()
            
            if not linha:
                elementos.append(Spacer(1, 0.5 * cm))
            elif linha.startswith("#"):
                titulo = linha.lstrip("# ").strip()
                elementos.append(Paragraph(titulo, secao_style))
            else:
                elementos.append(Paragraph(linha, corpo_style))

        # Adicionar rodapé
        elementos.append(Spacer(1, 1 * cm))
        elementos.append(
            Paragraph(
                f"<i>Documento gerado em {data_sessao}</i>",
                ParagraphStyle("Footer", parent=styles["Normal"], fontSize=9, alignment=1, textColor=HexColor("#999999")),
            )
        )

        # Gerar PDF
        doc = SimpleDocTemplate(str(filepath), pagesize=A4, topMargin=2*cm, bottomMargin=2*cm)
        doc.build(elementos)

        return str(filepath)
    except Exception:
        logger.exception("Erro ao gerar PDF")
        raise RuntimeError("Falha ao gerar PDF")
