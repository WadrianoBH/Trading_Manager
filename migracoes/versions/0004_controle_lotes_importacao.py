
"""Cria estrutura de controle e auditoria das importações financeiras.

Revisão: 0004_controle_lotes_importacao

Cria tabelas independentes para rastrear lotes de importação e seus itens.
Não altera tabelas financeiras existentes, conectores ou snapshots.
"""

from alembic import op

revision = "0004_controle_lotes_importacao"
down_revision = "0003_fator_escala_conta"
branch_labels = None
depends_on = None


def upgrade():
    # Identificação e controle geral de cada importação.
    op.execute("""
        CREATE TABLE IF NOT EXISTS forex.lotes_importacao (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

            conta_id BIGINT NOT NULL
                REFERENCES forex.contas(id) ON DELETE RESTRICT,

            plataforma VARCHAR(10) NOT NULL,
            corretora VARCHAR(150),
            nome_arquivo VARCHAR(255) NOT NULL,
            hash_arquivo VARCHAR(64) NOT NULL,
            versao_importador VARCHAR(20) NOT NULL,

            status VARCHAR(30) NOT NULL DEFAULT 'pre_visualizacao',

            quantidade_analisada INTEGER NOT NULL DEFAULT 0,
            quantidade_inserida INTEGER NOT NULL DEFAULT 0,
            quantidade_duplicada INTEGER NOT NULL DEFAULT 0,
            quantidade_pendente INTEGER NOT NULL DEFAULT 0,
            quantidade_rejeitada INTEGER NOT NULL DEFAULT 0,

            metadados JSONB,

            criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            confirmado_em TIMESTAMPTZ,
            concluido_em TIMESTAMPTZ,
            revertido_em TIMESTAMPTZ,

            observacoes TEXT,

            CONSTRAINT ck_lotes_importacao_plataforma
                CHECK (plataforma IN ('MT4', 'MT5')),

            CONSTRAINT ck_lotes_importacao_status
                CHECK (
                    status IN (
                        'pre_visualizacao',
                        'confirmado',
                        'importado',
                        'importado_parcial',
                        'reversao_parcial',
                        'revertido',
                        'cancelado',
                        'falha'
                    )
                ),

            CONSTRAINT ck_lotes_importacao_quantidades
                CHECK (
                    quantidade_analisada >= 0
                    AND quantidade_inserida >= 0
                    AND quantidade_duplicada >= 0
                    AND quantidade_pendente >= 0
                    AND quantidade_rejeitada >= 0
                )
        )
    """)

    # Registro individual dos itens vinculados a cada lote.
    # A referência ao registro financeiro é rastreada sem FK polimórfica.
    op.execute("""
        CREATE TABLE IF NOT EXISTS forex.lotes_importacao_itens (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

            lote_id UUID NOT NULL
                REFERENCES forex.lotes_importacao(id)
                ON DELETE RESTRICT,

            tipo_registro VARCHAR(20) NOT NULL,
            tabela_destino VARCHAR(30) NOT NULL,
            registro_id BIGINT,

            identificador_externo VARCHAR(150),
            acao VARCHAR(30) NOT NULL,
            estado_reversao VARCHAR(20) NOT NULL DEFAULT 'nao_aplicavel',

            dados_registro JSONB,
            motivo TEXT,

            registrado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            revertido_em TIMESTAMPTZ,

            CONSTRAINT ck_lotes_itens_tipo
                CHECK (
                    tipo_registro IN (
                        'operacao',
                        'negocio',
                        'movimentacao',
                        'ordem'
                    )
                ),

            CONSTRAINT ck_lotes_itens_tabela
                CHECK (
                    tabela_destino IN (
                        'operacoes',
                        'negocios',
                        'movimentacoes',
                        'ordens'
                    )
                ),

            CONSTRAINT ck_lotes_itens_acao
                CHECK (
                    acao IN (
                        'inserido',
                        'ignorado_duplicado',
                        'pendente_conferencia',
                        'rejeitado'
                    )
                ),

            CONSTRAINT ck_lotes_itens_reversao
                CHECK (
                    estado_reversao IN (
                        'nao_aplicavel',
                        'pendente',
                        'excluido',
                        'preservado',
                        'conflito'
                    )
                ),

            CONSTRAINT ck_lotes_itens_registro_inserido
                CHECK (
                    acao <> 'inserido'
                    OR registro_id IS NOT NULL
                ),

            CONSTRAINT uq_lotes_itens_registro
                UNIQUE (lote_id, tipo_registro, registro_id)
        )
    """)

    # Índices para localizar lotes rapidamente.
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_lotes_importacao_conta_data
        ON forex.lotes_importacao (conta_id, criado_em DESC)
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_lotes_importacao_hash
        ON forex.lotes_importacao (hash_arquivo)
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_lotes_importacao_status
        ON forex.lotes_importacao (status, criado_em DESC)
    """)

    # Índices para consulta e reversão seletiva.
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_lotes_itens_lote
        ON forex.lotes_importacao_itens (lote_id, tipo_registro)
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_lotes_itens_registro
        ON forex.lotes_importacao_itens (
            tabela_destino,
            registro_id
        )
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_lotes_itens_reversao
        ON forex.lotes_importacao_itens (
            lote_id,
            estado_reversao
        )
    """)


def downgrade():
    raise RuntimeError(
        "Downgrade automatico bloqueado: as tabelas de auditoria "
        "podem conter historico de importacoes financeiras. "
        "Qualquer reversao estrutural exige backup e procedimento "
        "especifico, sem exclusao automatica dos registros."
    )
