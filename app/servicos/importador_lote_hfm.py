
"""
Importador de histórico financeiro HFM MT4.

Versão: 0.1.0

Responsabilidades:
- Importar operações fechadas para forex.operacoes.
- Registrar movimentações como itens pendentes de conferência.
- Preservar o UUID e a auditoria do lote.
- Impedir duplicidade por conta e ticket.
- Executar toda a gravação em uma única transação.

Não altera conectores, snapshots ou posições abertas.
"""

from pathlib import Path

from sqlalchemy import text

from app.database import obter_mecanismo_banco

from app.servicos.importador_lote_hantec import (
    ErroImportacao,
    hash_arquivo,
    json_seguro,
    obter_tipos_colunas,
    processar_colecao,
    registrar_item,
    valores_operacao,
)


VERSAO = "0.1.0"


def carregar_pre_visualizacao(caminho_arquivo: Path) -> dict:
    """Carrega e valida estruturalmente o JSON HFM."""

    import json

    if not caminho_arquivo.exists():
        raise ErroImportacao(
            f"Arquivo de pré-visualização não encontrado: "
            f"{caminho_arquivo}"
        )

    try:
        dados = json.loads(
            caminho_arquivo.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as erro:
        raise ErroImportacao(
            f"Não foi possível ler o JSON HFM: {erro}"
        ) from erro

    if not isinstance(dados, dict):
        raise ErroImportacao(
            "Estrutura inválida: o JSON deve conter um objeto."
        )

    colecoes = (
        "metadados",
        "operacoes_fechadas",
        "movimentacoes_candidatas",
        "ordens_abertas_no_relatorio",
        "posicoes_abertas_no_relatorio",
        "linhas_nao_classificadas",
    )

    for nome in colecoes:
        if nome not in dados:
            raise ErroImportacao(
                f"Coleção obrigatória ausente: {nome}"
            )

    metadados = dados["metadados"]

    if not isinstance(metadados, dict):
        raise ErroImportacao(
            "Metadados do relatório inválidos."
        )

    if str(metadados.get("plataforma", "")).upper() != "MT4":
        raise ErroImportacao(
            "O relatório não foi identificado como MT4."
        )

    if "HFM" not in str(
        metadados.get("corretora_detectada", "")
    ).upper():
        raise ErroImportacao(
            "O relatório não foi identificado como HFM."
        )

    for nome in colecoes[1:]:
        if not isinstance(dados[nome], list):
            raise ErroImportacao(
                f"A coleção {nome} precisa ser uma lista."
            )

    if dados["linhas_nao_classificadas"]:
        raise ErroImportacao(
            "Existem linhas não classificadas no relatório. "
            "A importação foi interrompida."
        )

    return dados


def validar_registros(dados: dict) -> None:
    """Valida os identificadores e as movimentações antes da gravação."""

    operacoes = dados["operacoes_fechadas"]
    movimentacoes = dados["movimentacoes_candidatas"]

    identificadores = set()

    for indice, item in enumerate(operacoes, start=1):
        if not isinstance(item, dict):
            raise ErroImportacao(
                f"Operação {indice} possui estrutura inválida."
            )

        ticket = item.get("ticket_corretora")

        if ticket is None or str(ticket).strip() == "":
            raise ErroImportacao(
                f"Operação {indice} não possui ticket da corretora."
            )

        ticket = str(ticket)

        if ticket in identificadores:
            raise ErroImportacao(
                f"Ticket de operação repetido no arquivo: {ticket}"
            )

        identificadores.add(ticket)

        if not item.get("fechada_em"):
            raise ErroImportacao(
                f"Operação {ticket} não possui data de fechamento."
            )

    for indice, item in enumerate(movimentacoes, start=1):
        if not isinstance(item, dict):
            raise ErroImportacao(
                f"Movimentação {indice} possui estrutura inválida."
            )

        if item.get("requer_conferencia") is not True:
            raise ErroImportacao(
                f"Movimentação {indice} não está marcada "
                "para conferência obrigatória."
            )


def executar_importacao(
    lote_id: str,
    caminho_arquivo: Path,
) -> dict:
    """
    Executa a importação HFM MT4 em uma única transação.

    Operações são inseridas em forex.operacoes.
    Movimentações ficam pendentes na auditoria do lote.
    """

    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise ErroImportacao(
            "Banco de dados não configurado."
        )

    caminho_arquivo = Path(caminho_arquivo)

    dados = carregar_pre_visualizacao(caminho_arquivo)
    validar_registros(dados)

    hash_calculado = hash_arquivo(caminho_arquivo)

    metadados_arquivo = dados["metadados"]
    moeda_origem = metadados_arquivo.get("moeda_origem")

    if not moeda_origem:
        raise ErroImportacao(
            "O relatório HFM não informa a moeda de origem."
        )

    contadores = {
        "inseridos": 0,
        "duplicados": 0,
        "pendentes": 0,
        "rejeitados": 0,
    }

    with mecanismo.begin() as conexao:

        lote = conexao.execute(
            text("""
                SELECT
                    id,
                    conta_id,
                    plataforma,
                    corretora,
                    hash_arquivo,
                    versao_importador,
                    status
                FROM forex.lotes_importacao
                WHERE id = CAST(:lote_id AS uuid)
                FOR UPDATE
            """),
            {"lote_id": lote_id},
        ).mappings().one_or_none()

        if lote is None:
            raise ErroImportacao(
                f"Lote HFM não encontrado: {lote_id}"
            )

        conta_id = int(lote["conta_id"])

        if lote["plataforma"] != "MT4":
            raise ErroImportacao(
                "O lote selecionado não é MT4."
            )

        if "HFM" not in str(
            lote["corretora"] or ""
        ).upper():
            raise ErroImportacao(
                "A corretora registrada no lote não é HFM."
            )

        if lote["status"] != "pre_visualizacao":
            raise ErroImportacao(
                f"Status atual do lote: {lote['status']}. "
                "Somente lotes em pré-visualização podem "
                "ser importados."
            )

        if lote["hash_arquivo"] != hash_calculado:
            raise ErroImportacao(
                "O SHA-256 do arquivo não corresponde "
                "ao arquivo registrado no lote. "
                "Nenhum dado foi gravado."
            )

        if (
            str(dados.get("versao_importador"))
            != str(lote["versao_importador"])
        ):
            raise ErroImportacao(
                "A versão do analisador no JSON não corresponde "
                "à versão registrada no lote."
            )

        conta = conexao.execute(
            text("""
                SELECT id
                FROM forex.contas
                WHERE id = :conta_id
            """),
            {"conta_id": conta_id},
        ).scalar_one_or_none()

        if conta is None:
            raise ErroImportacao(
                "A conta HFM vinculada ao lote não existe."
            )

        tipos_operacoes = obter_tipos_colunas(
            conexao,
            "operacoes",
        )

        processar_colecao(
            conexao=conexao,
            lote_id=lote_id,
            conta_id=conta_id,
            tabela="operacoes",
            tipo_registro="operacao",
            campo_id="ticket_corretora",
            itens=dados["operacoes_fechadas"],
            tipos_colunas=tipos_operacoes,
            construir_valores=lambda conta, item: {
                **valores_operacao(conta, item),
                "moeda": moeda_origem,
            },
            contadores=contadores,
        )

        # Movimentações não são lançadas automaticamente.
        # Permanecem na auditoria para conferência posterior.

        for item in dados["movimentacoes_candidatas"]:

            registrar_item(
                conexao,
                lote_id,
                "movimentacao",
                "movimentacoes",
                None,
                item.get("identificador_externo"),
                "pendente_conferencia",
                "nao_aplicavel",
                {"origem": item},
                (
                    "Movimentação HFM não lançada automaticamente. "
                    "Aguardando conferência da origem e conciliação."
                ),
            )

            contadores["pendentes"] += 1

        quantidade_analisada = (
            len(dados["operacoes_fechadas"])
            + len(dados["movimentacoes_candidatas"])
        )

        status_final = (
            "importado_parcial"
            if (
                contadores["pendentes"]
                or contadores["rejeitados"]
            )
            else "importado"
        )

        metadados_execucao = {
            "execucao_importador": VERSAO,
            "hash_sha256_verificado": hash_calculado,
            "conta_id_utilizado": conta_id,
            "plataforma": "MT4",
            "corretora": "HFM",
            "moeda_origem": moeda_origem,
            "quantidade_operacoes_no_relatorio": len(
                dados["operacoes_fechadas"]
            ),
            "quantidade_movimentacoes_pendentes": len(
                dados["movimentacoes_candidatas"]
            ),
            "ordens_abertas_no_relatorio_nao_importadas": len(
                dados["ordens_abertas_no_relatorio"]
            ),
            "posicoes_abertas_no_relatorio_nao_importadas": len(
                dados["posicoes_abertas_no_relatorio"]
            ),
            "linhas_nao_classificadas": 0,
            "movimentacoes_lancadas_automaticamente": False,
        }

        conexao.execute(
            text("""
                UPDATE forex.lotes_importacao
                SET
                    status = :status,
                    quantidade_analisada = :analisada,
                    quantidade_inserida = :inserida,
                    quantidade_duplicada = :duplicada,
                    quantidade_pendente = :pendente,
                    quantidade_rejeitada = :rejeitada,
                    confirmado_em = COALESCE(
                        confirmado_em,
                        NOW()
                    ),
                    concluido_em = NOW(),
                    metadados = COALESCE(
                        metadados,
                        '{}'::jsonb
                    ) || CAST(:metadados AS jsonb),
                    observacoes = COALESCE(
                        observacoes || E'\\n',
                        ''
                    ) || :observacao
                WHERE id = CAST(:lote_id AS uuid)
            """),
            {
                "status": status_final,
                "analisada": quantidade_analisada,
                "inserida": contadores["inseridos"],
                "duplicada": contadores["duplicados"],
                "pendente": contadores["pendentes"],
                "rejeitada": contadores["rejeitados"],
                "metadados": json_seguro(
                    metadados_execucao
                ),
                "observacao": (
                    "Importação HFM MT4 concluída. "
                    "Operações fechadas registradas. "
                    "Movimentações aguardam conferência. "
                    "Ordens e posições abertas do relatório "
                    "não foram importadas."
                ),
                "lote_id": lote_id,
            },
        )

    return {
        "resultado": "importacao_concluida",
        "versao_importador": VERSAO,
        "uuid_lote": lote_id,
        "conta_id": conta_id,
        "plataforma": "MT4",
        "corretora": "HFM",
        "status": status_final,
        "hash_sha256": hash_calculado,
        "moeda_origem": moeda_origem,
        "quantidade_analisada": quantidade_analisada,
        "quantidade_inserida": contadores["inseridos"],
        "quantidade_duplicada": contadores["duplicados"],
        "quantidade_pendente": contadores["pendentes"],
        "quantidade_rejeitada": contadores["rejeitados"],
        "ordens_abertas_nao_importadas": len(
            dados["ordens_abertas_no_relatorio"]
        ),
        "posicoes_abertas_nao_importadas": len(
            dados["posicoes_abertas_no_relatorio"]
        ),
        "conectores_alterados": False,
        "snapshots_alterados": False,
    }
