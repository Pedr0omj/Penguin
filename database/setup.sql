PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL COLLATE NOCASE UNIQUE
);

CREATE TABLE IF NOT EXISTS anotacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    categoria_id INTEGER NOT NULL,
    conteudo_texto TEXT NOT NULL,
    data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (categoria_id) REFERENCES categorias(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS anexos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    anotacao_id INTEGER NOT NULL,
    caminho_arquivo TEXT NOT NULL,
    nome_original TEXT NOT NULL,
    tipo_arquivo TEXT NOT NULL,
    tamanho_bytes INTEGER,
    data_adicao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (anotacao_id) REFERENCES anotacoes(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_anotacoes_categoria ON anotacoes(categoria_id);
CREATE INDEX IF NOT EXISTS idx_anexos_anotacao ON anexos(anotacao_id);
CREATE INDEX IF NOT EXISTS idx_anotacoes_texto ON anotacoes(conteudo_texto);

CREATE TRIGGER IF NOT EXISTS trg_atualiza_data_anotacao
AFTER UPDATE ON anotacoes
FOR EACH ROW
BEGIN
    UPDATE anotacoes
    SET data_atualizacao = CURRENT_TIMESTAMP
    WHERE id = NEW.id;
END;

CREATE TABLE IF NOT EXISTS mvp_pontos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alvo_id TEXT NOT NULL,
    alvo_nome TEXT NOT NULL,
    registrado_por_id TEXT NOT NULL,
    registrado_por_nome TEXT NOT NULL,
    pontos INTEGER NOT NULL,
    motivo TEXT NOT NULL,
    data_registro DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS mvp_leaderboard (
    usuario_id TEXT PRIMARY KEY,
    usuario_nome TEXT NOT NULL,
    total_pontos INTEGER NOT NULL DEFAULT 0,
    ultima_atualizacao DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS mvp_donos (
    usuario_id TEXT PRIMARY KEY,
    usuario_nome TEXT NOT NULL,
    adicionado_por_id TEXT NOT NULL,
    data_adicao DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_mvp_leaderboard_pontos ON mvp_leaderboard(total_pontos DESC);

CREATE TRIGGER IF NOT EXISTS trg_atualiza_leaderboard
AFTER INSERT ON mvp_pontos
FOR EACH ROW
BEGIN
    INSERT INTO mvp_leaderboard (usuario_id, usuario_nome, total_pontos)
    VALUES (NEW.alvo_id, NEW.alvo_nome, NEW.pontos)
    ON CONFLICT(usuario_id) DO UPDATE SET
        total_pontos = total_pontos + NEW.pontos,
        usuario_nome = NEW.alvo_nome,
        ultima_atualizacao = CURRENT_TIMESTAMP;
END;

CREATE TABLE IF NOT EXISTS sessoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    canal_id TEXT NOT NULL,
    iniciada_por_id TEXT NOT NULL,
    iniciada_por_nome TEXT NOT NULL,
    data_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    data_encerramento DATETIME,
    status TEXT DEFAULT 'ativa'
);

CREATE TABLE IF NOT EXISTS sessao_mensagens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sessao_id INTEGER NOT NULL,
    autor_id TEXT NOT NULL,
    autor_nome TEXT NOT NULL,
    conteudo TEXT NOT NULL,
    data_envio DATETIME DEFAULT CURRENT_TIMESTAMP,
    processada INTEGER DEFAULT 0,
    FOREIGN KEY (sessao_id) REFERENCES sessoes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sessao_resumos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sessao_id INTEGER NOT NULL,
    numero_bloco INTEGER NOT NULL,
    conteudo_resumo TEXT NOT NULL,
    primeira_mensagem_id INTEGER NOT NULL,
    data_geracao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sessao_id) REFERENCES sessoes(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sessoes_canal_status ON sessoes(canal_id, status);
CREATE INDEX IF NOT EXISTS idx_sessao_msgs_processada ON sessao_mensagens(sessao_id, processada);
