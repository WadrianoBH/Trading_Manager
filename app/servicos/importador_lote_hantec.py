
"""
Importador transacional do lote Hantec MT5 para o Trading Manager.

Versão: 0.1.1
- Importa operações, negócios e ordens.
- Registra movimentos como pendentes de conferência.
- Registra cada item no lote de auditoria.
- Utiliza a conta vinculada ao UUID do lote.
- Preserva a moeda original do relatório, inclusive USC.
- Não altera conectores, snapshots ou posições abertas atuais.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database import obter_mecanismo_banco


REGISTRADOR = logging.getLogger("importador_lote_hantec")
VERSAO = "0.1.1"

TABELAS_PERMITIDAS = {
    "operacoes",
    "negocios",
    "ordens",
    "movimentacoes",
}


class ErroImportacao(Exception):
    """Erro controlado durante a importação."""


def converter_data(valor: Any) -> datetime | None:
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        return valor
    return datetime.fromisoformat(str(valor).replace("Z", "+00:00"))


def json_seguro(valor: Any) -> str:
    def converter(objeto: Any):
        if isinstance(objeto, (datetime, Decimal)):
            return str(objeto)
        raise TypeError(
            f"Tipo não serializável: {type(objeto).__name__}"
        )

    return json.dumps(
        valor,
        ensure_ascii=False,
        separators=(",", ":"),
        default=converter,
    )


def hash_arquivo(caminho: Path) -> str:
    calculador = hashlib.sha256()

    with caminho.open("rb") as arquivo:
        for bloco in iter(
            lambda: arquivo.read(1024 * 1024),
            b"",
        ):
            calculador.update(bloco)

    return calculador.hexdigest()


def carregar_pre_visualizacao(caminho: Path) -> dict:
    if not caminho.is_file():
        raise ErroImportacao(
            f"Arquivo não encontrado: {caminho}"
        )

    try:
        with caminho.open(
            "r",
            encoding="utf-8-sig",
        ) as arquivo:
            dados = json.load(arquivo)

    except (OSError, json.JSONDecodeError) as erro:
        raise ErroImportacao(
            f"Não foi possível ler o JSON: {erro}"
        ) from erro

    colecoes = (
        "operacoes_fechadas",
        "negocios_candidatos",
        "movimentacoes_candidatas",
        "ordens_candidatas",
        "posicoes_abertas_no_relatorio",
        "linhas_nao_classificadas",
    )

    if not isinstance(dados, dict) or any(
        not isinstance(dados.get(nome), list)
        for nome in colecoes
    ):
        raise ErroImportacao(
            "O JSON não possui todas as coleções esperadas "
            "pelo importador 0.3.1."
        )

    if str(dados.get("versao_importador")) != "0.3.1":
        raise ErroImportacao(
            "Versão de pré-visualização incompatível. "
            "Esperada: 0.3.1."
        )

    metadados = dados.get("metadados") or {}
    resumo = dados.get("resumo") or {}

    if metadados.get("plataforma") != "MT5":
        raise ErroImportacao(
            "O arquivo não foi identificado como relatório MT5."
        )

    if metadados.get("moeda_origem") != "USC":
        raise ErroImportacao(
            "A moeda de origem não corresponde a USC."
        )

    if "Hantec" not in str(
        metadados.get("corretora_detectada", "")
    ):
        raise ErroImportacao(
            "A corretora do arquivo não corresponde à Hantec."
        )

    for nome in (
        "operacoes_fechadas",
        "negocios_candidatos",
        "movimentacoes_candidatas",
        "ordens_candidatas",
    ):
        if int(resumo.get(nome, -1)) != len(dados[nome]):
            raise ErroImportacao(
                f"A quantidade da coleção {nome} "
                "não confere com o resumo."
            )

    identificadores = {
        "operacoes_fechadas": "ticket_corretora",
        "negocios_candidatos": "ticket_negocio",
        "movimentacoes_candidatas": "identificador_externo",
        "ordens_candidatas": "ticket_ordem",
    }

    for colecao, campo in identificadores.items():
        valores = [
            str(item.get(campo, ""))
            for item in dados[colecao]
        ]

        if any(not valor for valor in valores):
            raise ErroImportacao(
                f"Há item sem identificador em {colecao}."
            )

        if len(valores) != len(set(valores)):
            raise ErroImportacao(
                f"Há identificadores repetidos internamente "
                f"em {colecao}."
            )

    if dados["linhas_nao_classificadas"]:
        raise ErroImportacao(
            "O relatório contém linhas não classificadas; "
            "importação bloqueada."
        )

    return dados


def obter_tipos_colunas(
    conexao,
    tabela: str,
) -> dict[str, str]:

    if tabela not in TABELAS_PERMITIDAS:
        raise ErroImportacao(
            f"Tabela não permitida: {tabela}"
        )

    linhas = conexao.execute(
        text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'forex'
              AND table_name = :tabela
        """),
        {"tabela": tabela},
    ).mappings().all()

    if not linhas:
        raise ErroImportacao(
            f"A tabela forex.{tabela} não foi encontrada."
        )

    return {
        linha["column_name"]: linha["data_type"]
        for linha in linhas
    }


def adaptar_valor(
    valor: Any,
    tipo_coluna: str,
) -> Any:

    if valor is None:
        return None

    if tipo_coluna in (
        "bigint",
        "integer",
        "smallint",
    ):
        return int(valor)

    if tipo_coluna in (
        "numeric",
        "decimal",
        "real",
        "double precision",
    ):
        return Decimal(str(valor))

    if tipo_coluna in (
        "timestamp without time zone",
        "timestamp with time zone",
    ):
        return converter_data(valor)

    if tipo_coluna in (
        "character varying",
        "character",
        "text",
    ):
        return str(valor)

    if tipo_coluna == "boolean":
        return bool(valor)

    return valor


def inserir_registro(
    conexao,
    tabela: str,
    valores: dict[str, Any],
    tipos: dict[str, str],
) -> tuple[int, dict]:

    valores_validos = {
        campo: adaptar_valor(valor, tipos[campo])
        for campo, valor in valores.items()
        if campo in tipos
    }

    obrigatorios_por_tabela = {
        "operacoes": (
            "conta_id",
            "ticket_corretora",
            "simbolo",
            "tipo",
            "moeda",
            "lucro",
        ),
        "negocios": (
            "conta_id",
            "ticket_negocio",
            "simbolo",
            "tipo_negocio",
            "direcao",
            "volume",
            "preco",
            "ocorrido_em",
        ),
        "ordens": (
            "conta_id",
            "ticket_ordem",
            "simbolo",
            "tipo_ordem",
            "estado",
        ),
    }

    obrigatorios = obrigatorios_por_tabela[tabela]

    ausentes = [
        campo
        for campo in obrigatorios
        if campo not in valores_validos
        or valores_validos[campo] is None
    ]

    if ausentes:
        raise ErroImportacao(
            f"Colunas necessárias ausentes em forex.{tabela}: "
            f"{', '.join(ausentes)}"
        )

    campos = list(valores_validos)
    expressoes = []
    parametros = {}

    for campo in campos:
        if campo == "payload_original":
            expressoes.append(
                f"CAST(:{campo} AS jsonb)"
            )
            parametros[campo] = json_seguro(
                valores[campo]
            )
        else:
            expressoes.append(f":{campo}")
            parametros[campo] = valores_validos[campo]

    sql = (
        f"INSERT INTO forex.{tabela} "
        f"({', '.join(campos)}) "
        f"VALUES ({', '.join(expressoes)}) "
        "RETURNING id"
    )

    registro_id = conexao.execute(
        text(sql),
        parametros,
    ).scalar_one()

    linha = conexao.execute(
        text(
            f"SELECT * FROM forex.{tabela} "
            "WHERE id = :id"
        ),
        {"id": registro_id},
    ).mappings().one()

    return int(registro_id), dict(linha)


def localizar_duplicado(
    conexao,
    tabela: str,
    conta_id: int,
    campo: str,
    identificador: Any,
) -> int | None:

    resultado = conexao.execute(
        text(
            f"SELECT id FROM forex.{tabela} "
            f"WHERE conta_id = :conta_id "
            f"AND {campo} = :identificador "
            "LIMIT 1"
        ),
        {
            "conta_id": conta_id,
            "identificador": identificador,
        },
    ).scalar_one_or_none()

    return (
        int(resultado)
        if resultado is not None
        else None
    )


def registrar_item(
    conexao,
    lote_id: str,
    tipo_registro: str,
    tabela_destino: str,
    registro_id: int | None,
    identificador_externo: Any,
    acao: str,
    estado_reversao: str,
    dados_registro: dict,
    motivo: str | None = None,
) -> None:

    conexao.execute(
        text("""
            INSERT INTO forex.lotes_importacao_itens (
                lote_id,
                tipo_registro,
                tabela_destino,
                registro_id,
                identificador_externo,
                acao,
                estado_reversao,
                dados_registro,
                motivo
            ) VALUES (
                CAST(:lote_id AS uuid),
                :tipo_registro,
                :tabela_destino,
                :registro_id,
                :identificador_externo,
                :acao,
                :estado_reversao,
                CAST(:dados_registro AS jsonb),
                :motivo
            )
        """),
        {
            "lote_id": lote_id,
            "tipo_registro": tipo_registro,
            "tabela_destino": tabela_destino,
            "registro_id": registro_id,
            "identificador_externo": (
                str(identificador_externo)
                if identificador_externo is not None
                else None
            ),
            "acao": acao,
            "estado_reversao": estado_reversao,
            "dados_registro": json_seguro(
                dados_registro
            ),
            "motivo": motivo,
        },
    )


def valores_operacao(
    conta_id: int,
    item: dict,
    moeda_origem: str,
) -> dict:

    return {
        "conta_id": conta_id,
        "ticket_corretora": item["ticket_corretora"],
        "simbolo": item.get("simbolo"),
        "tipo": item.get("tipo"),
        "volume": item.get("volume"),
        "aberta_em": converter_data(
            item.get("aberta_em")
        ),
        "fechada_em": converter_data(
            item.get("fechada_em")
        ),
        "preco_entrada": item.get("preco_entrada"),
        "preco_saida": item.get("preco_saida"),
        "stop_loss": item.get("stop_loss"),
        "take_profit": item.get("take_profit"),
        "lucro": item.get("lucro"),
        "comissao": item.get("comissao"),
        "swap": item.get("swap"),
        "moeda": moeda_origem,
        "magic_number": item.get("magic_number"),
        "comentario": item.get("comentario"),
        "estado": item.get("estado") or "fechada",
        "payload_original": item,
    }


def valores_negocio(
    conta_id: int,
    item: dict,
) -> dict:

    return {
        "conta_id": conta_id,
        "ticket_negocio": item["ticket_negocio"],
        "ticket_ordem": item.get("ticket_ordem"),
        "ticket_posicao": item.get("ticket_posicao"),
        "simbolo": item.get("simbolo"),
        "tipo_negocio": item.get("tipo_negocio"),
        "direcao": item.get("direcao"),
        "volume": item.get("volume"),
        "preco": item.get("preco"),
        "lucro": item.get("lucro"),
        "comissao": item.get("comissao"),
        "swap": item.get("swap"),
        "taxas": item.get("taxas"),
        "moeda": item.get("moeda") or "USC",
        "ocorrido_em": converter_data(
            item.get("ocorrido_em")
        ),
        "magic_number": item.get("magic_number"),
        "comentario": item.get("comentario"),
        "payload_original": item,
    }


def valores_ordem(
    conta_id: int,
    item: dict,
) -> dict:

    return {
        "conta_id": conta_id,
        "ticket_ordem": item["ticket_ordem"],
        "ticket_posicao": item.get("ticket_posicao"),
        "simbolo": item.get("simbolo"),
        "tipo_ordem": item.get("tipo_ordem"),
        "estado": item.get("estado_origem") or "filled",
        "volume_inicial": item.get("volume_inicial"),
        "volume_atual": item.get("volume_executado"),
        "preco_solicitado": item.get("preco_solicitado"),
        "preco_atual": None,
        "stop_loss": item.get("stop_loss"),
        "take_profit": item.get("take_profit"),
        "criada_em_terminal": converter_data(
            item.get("criada_em_terminal")
        ),
        "atualizada_em_terminal": converter_data(
            item.get("atualizada_em_terminal")
        ),
        "magic_number": item.get("magic_number"),
        "comentario": item.get("comentario"),
        "payload_original": item,
    }


def processar_colecao(
    conexao,
    lote_id: str,
    conta_id: int,
    tabela: str,
    tipo_registro: str,
    campo_id: str,
    itens: list[dict],
    tipos_colunas: dict[str, str],
    construir_valores,
    contadores: dict,
) -> None:

    for item in itens:
        identificador = item[campo_id]

        duplicado_id = localizar_duplicado(
            conexao,
            tabela,
            conta_id,
            campo_id,
            identificador,
        )

        if duplicado_id is not None:
            registrar_item(
                conexao,
                lote_id,
                tipo_registro,
                tabela,
                duplicado_id,
                identificador,
                "ignorado_duplicado",
                "nao_aplicavel",
                {
                    "origem": item,
                    "registro_existente_preservado": True,
                },
                "Registro já existia na conta; "
                "nenhum dado foi sobrescrito.",
            )

            contadores["duplicados"] += 1
            continue

        valores = construir_valores(
            conta_id,
            item,
        )

        try:
            registro_id, registro_inserido = inserir_registro(
                conexao,
                tabela,
                valores,
                tipos_colunas,
            )

        except IntegrityError as erro:
            raise ErroImportacao(
                f"Conflito de integridade ao inserir "
                f"{tipo_registro} {identificador}. "
                "A transação inteira será cancelada."
            ) from erro

        registrar_item(
            conexao,
            lote_id,
            tipo_registro,
            tabela,
            registro_id,
            identificador,
            "inserido",
            "pendente",
            {
                "origem": item,
                "registro_inserido": registro_inserido,
            },
            "Inserido pelo lote; reversão condicionada "
            "à conferência integral do registro atual.",
        )

        contadores["inseridos"] += 1


def executar_importacao(
    lote_id: str,
    caminho_arquivo: Path,
) -> dict:

    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise ErroImportacao(
            "Banco de dados não configurado."
        )

    dados = carregar_pre_visualizacao(
        caminho_arquivo
    )

    hash_calculado = hash_arquivo(
        caminho_arquivo
    )

    metadados_arquivo = (
        dados.get("metadados") or {}
    )

    moeda_origem = metadados_arquivo.get(
        "moeda_origem"
    )

    if not moeda_origem:
        raise ErroImportacao(
            "O relatório não informa a moeda de origem."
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
                f"Lote não encontrado: {lote_id}"
            )

        conta_id = int(lote["conta_id"])

        if lote["plataforma"] != "MT5":
            raise ErroImportacao(
                "O lote selecionado não é MT5."
            )

        if "Hantec" not in str(
            lote["corretora"] or ""
        ):
            raise ErroImportacao(
                "A corretora registrada no lote "
                "não corresponde à Hantec."
            )

        if lote["status"] != "pre_visualizacao":
            raise ErroImportacao(
                f"Status atual do lote: {lote['status']}. "
                "Somente lotes em pré-visualização "
                "podem ser importados."
            )

        if lote["hash_arquivo"] != hash_calculado:
            raise ErroImportacao(
                "O SHA-256 do arquivo não corresponde "
                "ao arquivo registrado neste UUID. "
                "Nenhum dado foi gravado. "
                "Use o JSON original registrado no lote."
            )

        if str(lote["versao_importador"]) != "0.3.1":
            raise ErroImportacao(
                "A versão do analisador registrada no lote "
                "não corresponde a 0.3.1."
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
                "A conta vinculada ao lote não existe."
            )

        tipos = {
            tabela: obter_tipos_colunas(
                conexao,
                tabela,
            )
            for tabela in (
                "operacoes",
                "negocios",
                "ordens",
            )
        }

        processar_colecao(
            conexao,
            lote_id,
            conta_id,
            "operacoes",
            "operacao",
            "ticket_corretora",
            dados["operacoes_fechadas"],
            tipos["operacoes"],
            lambda conta, item: valores_operacao(
                conta,
                item,
                moeda_origem,
            ),
            contadores,
        )

        processar_colecao(
            conexao,
            lote_id,
            conta_id,
            "negocios",
            "negocio",
            "ticket_negocio",
            dados["negocios_candidatos"],
            tipos["negocios"],
            valores_negocio,
            contadores,
        )

        processar_colecao(
            conexao,
            lote_id,
            conta_id,
            "ordens",
            "ordem",
            "ticket_ordem",
            dados["ordens_candidatas"],
            tipos["ordens"],
            valores_ordem,
            contadores,
        )

        # Movimentos não são lançados automaticamente.
        # Permanecem pendentes de conferência e conciliação.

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
                "Movimento não lançado: exige conferência "
                "da origem e conciliação com a carteira.",
            )

            contadores["pendentes"] += 1

        quantidade_analisada = (
            len(dados["operacoes_fechadas"])
            + len(dados["negocios_candidatos"])
            + len(dados["movimentacoes_candidatas"])
            + len(dados["ordens_candidatas"])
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
            "quantidade_operacoes_no_relatorio": len(
                dados["operacoes_fechadas"]
            ),
            "quantidade_negocios_no_relatorio": len(
                dados["negocios_candidatos"]
            ),
            "quantidade_ordens_no_relatorio": len(
                dados["ordens_candidatas"]
            ),
            "quantidade_movimentacoes_pendentes": len(
                dados["movimentacoes_candidatas"]
            ),
            "posicoes_abertas_no_relatorio_nao_importadas": len(
                dados["posicoes_abertas_no_relatorio"]
            ),
            "motivo_posicoes_abertas": (
                "Relatório histórico; não representam "
                "necessariamente o estado atual. "
                "Não foram inseridas em posicoes_abertas."
            ),
            "moeda_origem": moeda_origem,
            "lucro_operacoes_e_negocios_nao_deve_ser_somado": True,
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
                    "Importação Hantec MT5 concluída. "
                    "Valores preservados na moeda original. "
                    "Movimentos aguardam conferência. "
                    "Posições abertas do relatório "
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
        "plataforma": "MT5",
        "corretora": "Hantec Markets Ltd",
        "status": status_final,
        "hash_sha256": hash_calculado,
        "moeda_origem": moeda_origem,
        "quantidade_analisada": quantidade_analisada,
        "quantidade_inserida": contadores["inseridos"],
        "quantidade_duplicada": contadores["duplicados"],
        "quantidade_pendente": contadores["pendentes"],
        "quantidade_rejeitada": contadores["rejeitados"],
        "posicoes_abertas_no_relatorio_nao_importadas": len(
            dados["posicoes_abertas_no_relatorio"]
        ),
        "conectores_alterados": False,
        "snapshots_alterados": False,
    }


def criar_argumentos() -> argparse.ArgumentParser:
    analisador = argparse.ArgumentParser(
        description=(
            "Importa o lote Hantec MT5 "
            "com auditoria transacional."
        )
    )

    analisador.add_argument(
        "--lote-id",
        required=True,
        help=(
            "UUID do lote registrado "
            "em forex.lotes_importacao."
        ),
    )

    analisador.add_argument(
        "--arquivo",
        required=True,
        type=Path,
        help=(
            "Caminho do JSON original "
            "da pré-visualização."
        ),
    )

    return analisador


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    argumentos = criar_argumentos().parse_args()

    try:
        resultado = executar_importacao(
            argumentos.lote_id,
            argumentos.arquivo.resolve(),
        )

    except (
        ErroImportacao,
        SQLAlchemyError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
    ) as erro:

        print(
            json.dumps(
                {
                    "resultado": "importacao_cancelada",
                    "uuid_lote": argumentos.lote_id,
                    "erro": str(erro),
                    "transacao": "rollback",
                    "registros_parciais_gravados": False,
                },
                ensure_ascii=False,
                indent=2,
            )
        )

        return 1

    print(
        json.dumps(
            resultado,
            ensure_ascii=False,
            indent=2,
            default=str,
        )
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
