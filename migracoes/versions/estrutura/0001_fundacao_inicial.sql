-- Trading Manager | Estrutura inicial v0.1.0
-- Execute conectado ao banco Trading_Manager.
CREATE SCHEMA IF NOT EXISTS forex;

CREATE TABLE IF NOT EXISTS forex.corretoras (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nome VARCHAR(120) NOT NULL,
    pais VARCHAR(80),
    site VARCHAR(255),
    observacoes TEXT,
    ativa BOOLEAN NOT NULL DEFAULT TRUE,
    criada_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS forex.contas (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    corretora_id BIGINT NOT NULL REFERENCES forex.corretoras(id),
    identificador VARCHAR(40) NOT NULL UNIQUE,
    numero_conta VARCHAR(80) NOT NULL,
    nome_exibicao VARCHAR(120),
    plataforma VARCHAR(3) NOT NULL CHECK (plataforma IN ('MT4','MT5')),
    tipo_conta VARCHAR(40),
    moeda CHAR(3) NOT NULL DEFAULT 'USD',
    alavancagem VARCHAR(20),
    ativa BOOLEAN NOT NULL DEFAULT TRUE,
    criada_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (corretora_id, numero_conta)
);

CREATE TABLE IF NOT EXISTS forex.terminais (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conta_id BIGINT NOT NULL REFERENCES forex.contas(id),
    identificador_terminal UUID NOT NULL UNIQUE,
    nome_dispositivo VARCHAR(120),
    sistema_operacional VARCHAR(40),
    versao_terminal VARCHAR(40),
    token_hash VARCHAR(255),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    ultima_comunicacao TIMESTAMPTZ,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS forex.snapshots_contas (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conta_id BIGINT NOT NULL REFERENCES forex.contas(id),
    terminal_id BIGINT REFERENCES forex.terminais(id),
    coletado_em TIMESTAMPTZ NOT NULL,
    moeda CHAR(3) NOT NULL,
    saldo NUMERIC(20,8) NOT NULL,
    patrimonio NUMERIC(20,8) NOT NULL,
    margem NUMERIC(20,8),
    margem_livre NUMERIC(20,8),
    nivel_margem NUMERIC(20,8),
    lucro_flutuante NUMERIC(20,8),
    payload_original JSONB,
    recebido_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (conta_id, coletado_em)
);
CREATE INDEX IF NOT EXISTS ix_snapshots_conta_data
    ON forex.snapshots_contas (conta_id, coletado_em DESC);

CREATE TABLE IF NOT EXISTS forex.operacoes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conta_id BIGINT NOT NULL REFERENCES forex.contas(id),
    ticket_corretora VARCHAR(100) NOT NULL,
    simbolo VARCHAR(40) NOT NULL,
    tipo VARCHAR(20) NOT NULL,
    volume NUMERIC(20,8),
    aberta_em TIMESTAMPTZ,
    fechada_em TIMESTAMPTZ,
    preco_entrada NUMERIC(20,10),
    preco_saida NUMERIC(20,10),
    stop_loss NUMERIC(20,10),
    take_profit NUMERIC(20,10),
    lucro NUMERIC(20,8) NOT NULL DEFAULT 0,
    comissao NUMERIC(20,8) NOT NULL DEFAULT 0,
    swap NUMERIC(20,8) NOT NULL DEFAULT 0,
    moeda CHAR(3) NOT NULL,
    magic_number BIGINT,
    comentario TEXT,
    payload_original JSONB,
    recebido_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (conta_id, ticket_corretora)
);
CREATE INDEX IF NOT EXISTS ix_operacoes_conta_fechamento
    ON forex.operacoes (conta_id, fechada_em DESC);

CREATE TABLE IF NOT EXISTS forex.posicoes_abertas (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conta_id BIGINT NOT NULL REFERENCES forex.contas(id),
    ticket_corretora VARCHAR(100) NOT NULL,
    simbolo VARCHAR(40) NOT NULL,
    tipo VARCHAR(20) NOT NULL,
    volume NUMERIC(20,8),
    aberta_em TIMESTAMPTZ,
    preco_entrada NUMERIC(20,10),
    preco_atual NUMERIC(20,10),
    stop_loss NUMERIC(20,10),
    take_profit NUMERIC(20,10),
    lucro_flutuante NUMERIC(20,8),
    swap NUMERIC(20,8),
    comissao NUMERIC(20,8),
    moeda CHAR(3),
    magic_number BIGINT,
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    payload_original JSONB,
    UNIQUE (conta_id, ticket_corretora)
);

CREATE TABLE IF NOT EXISTS forex.movimentacoes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conta_id BIGINT NOT NULL REFERENCES forex.contas(id),
    identificador_externo VARCHAR(100),
    tipo VARCHAR(30) NOT NULL,
    ocorrida_em TIMESTAMPTZ NOT NULL,
    valor NUMERIC(20,8) NOT NULL,
    moeda CHAR(3) NOT NULL,
    descricao TEXT,
    payload_original JSONB,
    recebido_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (conta_id, identificador_externo)
);

CREATE TABLE IF NOT EXISTS forex.estrategias (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nome VARCHAR(120) NOT NULL,
    magic_number BIGINT,
    descricao TEXT,
    ativa BOOLEAN NOT NULL DEFAULT TRUE,
    criada_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS forex.historico_conexoes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    terminal_id BIGINT NOT NULL REFERENCES forex.terminais(id),
    evento VARCHAR(30) NOT NULL,
    ocorrido_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    detalhes JSONB
);

CREATE TABLE IF NOT EXISTS forex.eventos_recebidos (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    terminal_id BIGINT NOT NULL REFERENCES forex.terminais(id),
    identificador_evento UUID NOT NULL,
    tipo_evento VARCHAR(40) NOT NULL,
    recebido_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    processado BOOLEAN NOT NULL DEFAULT FALSE,
    payload JSONB NOT NULL,
    UNIQUE (terminal_id, identificador_evento)
);

-- Preparação para fiscal: as tabelas de regras, apurações e livro fiscal
-- serão adicionadas em uma migração própria, após definição das fontes e
-- critérios tributários aplicáveis a cada modalidade e ano-calendário.
