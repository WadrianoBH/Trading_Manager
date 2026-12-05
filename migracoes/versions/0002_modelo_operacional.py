"""Expande o modelo de dados para integração normalizada MT4/MT5.

Revisão: 0002_modelo_operacional
Esta migração é aditiva, exceto pela remoção da restrição de unicidade
inadequada dos snapshots, sem remoção de registros.
"""

from alembic import op

revision = "0002_modelo_operacional"
down_revision = "0001_fundacao_inicial"
branch_labels = None
depends_on = None


def upgrade():
    # Credenciais: o token em texto puro nunca é armazenado no servidor.
    op.execute("ALTER TABLE forex.terminais ADD COLUMN IF NOT EXISTS token_criado_em TIMESTAMPTZ")
    op.execute("ALTER TABLE forex.terminais ADD COLUMN IF NOT EXISTS token_revogado_em TIMESTAMPTZ")
    op.execute("ALTER TABLE forex.terminais ADD COLUMN IF NOT EXISTS ultimo_heartbeat_em TIMESTAMPTZ")
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_terminais_token_hash ON forex.terminais (token_hash) WHERE token_hash IS NOT NULL")

    # O histórico de snapshots não deve rejeitar duas coletas no mesmo instante.
    # A idempotência será garantida pelo identificador único dos eventos recebidos.
    op.execute("ALTER TABLE forex.snapshots_contas DROP CONSTRAINT IF EXISTS snapshots_contas_conta_id_coletado_em_key")
    op.execute("CREATE INDEX IF NOT EXISTS ix_snapshots_conta_data_id ON forex.snapshots_contas (conta_id, coletado_em DESC, id DESC)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_snapshots_terminal_data ON forex.snapshots_contas (terminal_id, coletado_em DESC)")

    # Controle operacional e diagnóstico de eventos recebidos.
    op.execute("ALTER TABLE forex.eventos_recebidos ADD COLUMN IF NOT EXISTS versao_payload SMALLINT NOT NULL DEFAULT 1")
    op.execute("ALTER TABLE forex.eventos_recebidos ADD COLUMN IF NOT EXISTS tentativas_processamento INTEGER NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE forex.eventos_recebidos ADD COLUMN IF NOT EXISTS erro_processamento TEXT")
    op.execute("ALTER TABLE forex.eventos_recebidos ADD COLUMN IF NOT EXISTS processado_em TIMESTAMPTZ")
    op.execute("CREATE INDEX IF NOT EXISTS ix_eventos_pendentes ON forex.eventos_recebidos (recebido_em, id) WHERE processado = FALSE")
    op.execute("CREATE INDEX IF NOT EXISTS ix_eventos_terminal_recebido ON forex.eventos_recebidos (terminal_id, recebido_em DESC)")

    # Ordens representam instruções enviadas/registradas no terminal.
    op.execute("""
        CREATE TABLE IF NOT EXISTS forex.ordens (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            conta_id BIGINT NOT NULL REFERENCES forex.contas(id),
            terminal_id BIGINT REFERENCES forex.terminais(id),
            ticket_ordem VARCHAR(100) NOT NULL,
            ticket_posicao VARCHAR(100),
            simbolo VARCHAR(40) NOT NULL,
            tipo_ordem VARCHAR(30) NOT NULL,
            estado VARCHAR(30) NOT NULL,
            volume_inicial NUMERIC(20,8),
            volume_atual NUMERIC(20,8),
            preco_solicitado NUMERIC(20,10),
            preco_atual NUMERIC(20,10),
            stop_loss NUMERIC(20,10),
            take_profit NUMERIC(20,10),
            criada_em_terminal TIMESTAMPTZ,
            atualizada_em_terminal TIMESTAMPTZ,
            magic_number BIGINT,
            comentario TEXT,
            payload_original JSONB,
            recebido_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            atualizado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (conta_id, ticket_ordem)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_ordens_conta_data ON forex.ordens (conta_id, criada_em_terminal DESC)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_ordens_conta_estado ON forex.ordens (conta_id, estado)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_ordens_magic ON forex.ordens (conta_id, magic_number)")

    # Negócios representam execuções efetivas; um negócio pode estar ligado a uma ordem/posição.
    op.execute("""
        CREATE TABLE IF NOT EXISTS forex.negocios (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            conta_id BIGINT NOT NULL REFERENCES forex.contas(id),
            terminal_id BIGINT REFERENCES forex.terminais(id),
            ticket_negocio VARCHAR(100) NOT NULL,
            ticket_ordem VARCHAR(100),
            ticket_posicao VARCHAR(100),
            simbolo VARCHAR(40) NOT NULL,
            tipo_negocio VARCHAR(30) NOT NULL,
            direcao VARCHAR(20),
            volume NUMERIC(20,8) NOT NULL,
            preco NUMERIC(20,10) NOT NULL,
            lucro NUMERIC(20,8) NOT NULL DEFAULT 0,
            comissao NUMERIC(20,8) NOT NULL DEFAULT 0,
            swap NUMERIC(20,8) NOT NULL DEFAULT 0,
            taxas NUMERIC(20,8) NOT NULL DEFAULT 0,
            moeda CHAR(3) NOT NULL,
            ocorrido_em TIMESTAMPTZ NOT NULL,
            magic_number BIGINT,
            comentario TEXT,
            payload_original JSONB,
            recebido_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (conta_id, ticket_negocio)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_negocios_conta_data ON forex.negocios (conta_id, ocorrido_em DESC)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_negocios_conta_ordem ON forex.negocios (conta_id, ticket_ordem)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_negocios_conta_posicao ON forex.negocios (conta_id, ticket_posicao)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_negocios_magic_data ON forex.negocios (conta_id, magic_number, ocorrido_em DESC)")

    # Vínculo de estratégia por conta: o mesmo Magic Number pode existir em contas distintas.
    op.execute("""
        CREATE TABLE IF NOT EXISTS forex.contas_estrategias (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            conta_id BIGINT NOT NULL REFERENCES forex.contas(id),
            estrategia_id BIGINT NOT NULL REFERENCES forex.estrategias(id),
            magic_number BIGINT NOT NULL,
            ativa BOOLEAN NOT NULL DEFAULT TRUE,
            observacoes TEXT,
            criada_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (conta_id, magic_number),
            UNIQUE (conta_id, estrategia_id)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_contas_estrategias_estrategia ON forex.contas_estrategias (estrategia_id)")

    # Preserva as tabelas legadas e acrescenta referências de origem para transição gradual.
    op.execute("ALTER TABLE forex.operacoes ADD COLUMN IF NOT EXISTS terminal_id BIGINT REFERENCES forex.terminais(id)")
    op.execute("ALTER TABLE forex.operacoes ADD COLUMN IF NOT EXISTS ticket_ordem VARCHAR(100)")
    op.execute("ALTER TABLE forex.operacoes ADD COLUMN IF NOT EXISTS ticket_posicao VARCHAR(100)")
    op.execute("ALTER TABLE forex.operacoes ADD COLUMN IF NOT EXISTS estado VARCHAR(30)")
    op.execute("ALTER TABLE forex.operacoes ADD COLUMN IF NOT EXISTS atualizado_em TIMESTAMPTZ")
    op.execute("CREATE INDEX IF NOT EXISTS ix_operacoes_conta_magic_data ON forex.operacoes (conta_id, magic_number, aberta_em DESC)")

    op.execute("ALTER TABLE forex.posicoes_abertas ADD COLUMN IF NOT EXISTS terminal_id BIGINT REFERENCES forex.terminais(id)")
    op.execute("ALTER TABLE forex.posicoes_abertas ADD COLUMN IF NOT EXISTS ticket_ordem_abertura VARCHAR(100)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_posicoes_conta_magic ON forex.posicoes_abertas (conta_id, magic_number)")

    op.execute("ALTER TABLE forex.movimentacoes ADD COLUMN IF NOT EXISTS terminal_id BIGINT REFERENCES forex.terminais(id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_movimentacoes_conta_data ON forex.movimentacoes (conta_id, ocorrida_em DESC)")


def downgrade():
    raise RuntimeError(
        "Downgrade automático bloqueado: esta revisão altera o modelo de dados "
        "e pode conter dados financeiros. Faça backup e planeje reversão específica."
    )
