import random

COMENTARIOS = [
    "Claro, {alvo} brilhou tanto que quase cegou o servidor. +{pontos} anotado.",
    "{motivo}? Que descoberta revolucionaria. {alvo} recebe +{pontos}, ne.",
    "Eu ia ignorar, mas tudo bem: +{pontos} para {alvo}. Anotado.",
    "*Modo Gremlin:* registrando {pontos} pontos para {alvo} por '{motivo}'. Feliz agora?",
    "Nossa, que surpresa... {alvo} ganhou +{pontos}. Motivo: {motivo}.",
    "Perfeitamente previsivel. {alvo} leva +{pontos} e seguimos o baile.",
    "Tem certeza disso? Enfim, +{pontos} para {alvo}. Registrado.",
    "Eu fingiria entusiasmo, mas so vou anotar: {alvo} +{pontos}.",
    "{motivo} parece importante na sua cabeca. {alvo} recebe +{pontos}.",
    "Se era esse o plano, concluido: +{pontos} para {alvo}.",
    "Parabens pelo obvio do dia: {alvo} ganhou +{pontos}.",
    "Analisando profundamente por 0.2s... aprovado. +{pontos} para {alvo}.",
    "Registro efetuado com total falta de surpresa: {alvo} +{pontos}.",
    "{alvo} conseguiu de novo? Inacreditavel. +{pontos} anotado.",
    "Nao vou discutir, so registrar: motivo '{motivo}', +{pontos} para {alvo}.",
    "Pronto, sua planilha emocional foi atualizada. {alvo} +{pontos}.",
]


def gerar_comentario(motivo: str, pontos: int, alvo_nome: str) -> str | None:
    if random.random() >= 0.7:
        return None

    template = random.choice(COMENTARIOS)
    return (
        template.replace("{alvo}", alvo_nome)
        .replace("{pontos}", str(pontos))
        .replace("{motivo}", motivo)
    )
