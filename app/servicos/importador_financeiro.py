
"""Importador financeiro comum para históricos MetaTrader 4 e MetaTrader 5.

Versão: 0.2.1

- Utiliza o JSON produzido pelo leitor 0.3.1.
- Importa operações fechadas, negócios e ordens.
- Registra movimentações como pendências de conferência.
- Mantém auditoria por item e transação única.
- Não importa posições abertas do relatório.
- Não altera conectores, snapshots ou posições atuais.
- Preserva os valores na moeda original, sem conversão.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database import obter_mecanismo_banco


REGISTRADOR = logging.getLogger("importador_financeiro")

VERSAO = "0.2.1"
VERSAO_LEITOR = "0.3.1"

TABELAS_PERMITIDAS = {
    "operacoes",
    "negocios",
    "ordens",
}


class ErroImportacao(Exception):
    """Erro controlado durante a importação financeira."""


def converter_data(valor: Any) -> datetime | None:
    if valor in (None, ""):
        return None

    if isinstance(valor, datetime):
        return valor

    return datetime.fromisoformat(
        str(valor).replace("Z", "+00:00")
    )


def json_seguro(valor: Any) -> str:
    def converter(objeto: Any) -> str:
        if isinstance(objeto, (datetime, date, Decimal, UUID)):
            return str(objeto)

        if isinstance(objeto, Path):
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

    if not isinstance(dados, dict):
        raise ErroImportacao(
            "A pré-visualização não possui estrutura JSON válida."
        )

    if str(dados.get("versao_importador")) != VERSAO_LEITOR:
        raise ErroImportacao(
            f"Versão do leitor incompatível. "
            f"Esperada: {VERSAO_LEITOR}."
        )

    colecoes = (
        "operacoes_fechadas",
        "negocios_candidatos",
        "movimentacoes_candidatas",
        "ordens_candidatas",
        "posicoes_abertas_no_relatorio",
        "linhas_nao_classificadas",
    )

    for nome in colecoes:
        dados.setdefault(nome, [])

        if not isinstance(dados[nome], list):
            raise ErroImportacao(
                f"A coleção {nome} não possui formato de lista."
            )

    metadados = dados.get("metadados") or {}

    if not isinstance(metadados, dict):
        raise ErroImportacao(
            "Os metadados do relatório estão inválidos."
        )

    plataforma = str(
        metadados.get("plataforma") or ""
    ).upper()

    if plataforma not in {"MT4", "MT5"}:
        raise ErroImportacao(
            "A plataforma do relatório não foi identificada como MT4 ou MT5."
        )

    resumo = dados.get("resumo") or {}

    if not isinstance(resumo, dict):
        raise ErroImportacao(
            "O resumo da pré-visualização está inválido."
        )

    for nome in (
        "operacoes_fechadas",
        "negocios_candidatos",
        "movimentacoes_candidatas",
        "ordens_candidatas",
    ):
        quantidade = resumo.get(nome)

        if quantidade is None:
            raise ErroImportacao(
                f"O resumo não informa a quantidade de {nome}."
            )

        if int(quantidade) != len(dados[nome]):
            raise ErroImportacao(
                f"A quantidade da coleção {nome} não confere com o resumo."
            )

    identificadores = {
        "operacoes_fechadas": "ticket_corretora",
        "negocios_candidatos": "ticket_negocio",
        "movimentacoes_candidatas": "identificador_externo",
        "ordens_candidatas": "ticket_ordem",
    }

    for colecao, campo in identificadores.items():
        valores = [
            str(item.get(campo) or "")
            for item in dados[colecao]
        ]

        if any(not valor for valor in valores):
            raise ErroImportacao(
                f"Há item sem identificador em {colecao}."
            )

        if len(valores) != len(set(valores)):
            raise ErroImportacao(
                f"Há identificadores repetidos internamente em {colecao}."
            )

    if dados["linhas_nao_classificadas"]:
        raise ErroImportacao(
            "O relatório contém linhas não classificadas. "
            "Revise a pré-visualização antes de importar."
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
            SELECT
                column_name,
                data_type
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


def primeiro(
    item: dict,
    *campos: str,
    padrao: Any = None,
) -> Any:

    for campo in campos:
        valor = item.get(campo)

        if valor not in (None, ""):
            return valor

    return padrao


def valores_operacao(
    conta_id: int,
    item: dict,
) -> dict:

    return {
        "conta_id": conta_id,
        "ticket_corretora": item.get("ticket_corretora"),
        "simbolo": item.get("simbolo"),
        "tipo": item.get("tipo"),
        "volume": item.get("volume"),
        "aberta_em": converter_data(item.get("aberta_em")),
        "fechada_em": converter_data(item.get("fechada_em")),
        "preco_entrada": item.get("preco_entrada"),
        "preco_saida": item.get("preco_saida"),
        "stop_loss": item.get("stop_loss"),
        "take_profit": item.get("take_profit"),
        "lucro": item.get("lucro"),
        "comissao": item.get("comissao"),
        "taxas": item.get("taxas"),
        "swap": item.get("swap"),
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
        "ticket_negocio": item.get("ticket_negocio"),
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
        "moeda": item.get("moeda"),
        "ocorrido_em": converter_data(item.get("ocorrido_em")),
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
        "ticket_ordem": item.get("ticket_ordem"),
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


def localizar_duplicado(
    conexao,
    tabela: str,
    conta_id: int,
    campo: str,
    identificador: Any,
) -> int | None:

    if tabela not in TABELAS_PERMITIDAS:
        raise ErroImportacao(
            f"Tabela não permitida para consulta: {tabela}"
        )

    campos_permitidos = {
        "operacoes": {"ticket_corretora"},
        "negocios": {"ticket_negocio"},
        "ordens": {"ticket_ordem"},
    }

    if campo not in campos_permitidos[tabela]:
        raise ErroImportacao(
            f"Campo de identificação não permitido: {campo}"
        )

    resultado = conexao.execute(
        text(
            f"""
            SELECT id
            FROM forex.{tabela}
            WHERE conta_id = :conta_id
              AND CAST({campo} AS text) = :identificador
            LIMIT 1
            """
        ),
        {
            "conta_id": conta_id,
            "identificador": str(identificador),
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
            "dados_registro": json_seguro(dados_registro),
            "motivo": motivo,
        },
    )


def inserir_registro(
    conexao,
    tabela: str,
    valores: dict,
    tipos: dict[str, str],
) -> tuple[int, dict]:

    valores_validos = {
        campo: adaptar_valor(valor, tipos[campo])
        for campo, valor in valores.items()
        if campo in tipos
    }

    obrigatorios = {
        "operacoes": (
            "conta_id",
            "ticket_corretora",
            "simbolo",
            "tipo",
            "volume",
            "aberta_em",
            "fechada_em",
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
            "volume_inicial",
            "criada_em_terminal",
        ),
    }[tabela]

    ausentes = [
        campo
        for campo in obrigatorios
        if valores_validos.get(campo) is None
    ]

    if ausentes:
        raise ErroImportacao(
            f"Registro de {tabela} sem dados obrigatórios: "
            f"{', '.join(ausentes)}."
        )

    if not valores_validos:
        raise ErroImportacao(
            f"Nenhum campo válido para inserir em {tabela}."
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


def processar_colecao(
    conexao,
    lote_id: str,
    conta_id: int,
    tabela: str,
    tipo_registro: str,
    campo_id: str,
    itens: list[dict],
    tipos: dict[str, str],
    construtor: Callable,
    contadores: dict,
) -> None:

    for item in itens:
        identificador = item.get(campo_id)

        if identificador in (None, ""):
            raise ErroImportacao(
                f"Item de {tipo_registro} sem identificador {campo_id}."
            )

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
                "Registro já existente na conta. "
                "Nenhum dado foi sobrescrito.",
            )

            contadores["duplicados"] += 1
            continue

        valores = construtor(conta_id, item)

        try:
            registro_id, registro_inserido = inserir_registro(
                conexao,
                tabela,
                valores,
                tipos,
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
            "Inserido pelo importador financeiro comum.",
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

    caminho_arquivo = Path(caminho_arquivo)

    dados = carregar_pre_visualizacao(caminho_arquivo)

    hash_calculado = hash_arquivo(caminho_arquivo)

    metadados_arquivo = dados.get("metadados") or {}

    plataforma_arquivo = str(
        metadados_arquivo.get("plataforma") or ""
    ).upper()

    moeda_origem = metadados_arquivo.get("moeda_origem")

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

        if int(lote["conta_id"]) <= 0:
            raise ErroImportacao(
                "O lote não possui uma conta válida."
            )

        if str(lote["plataforma"]).upper() != plataforma_arquivo:
            raise ErroImportacao(
                "A plataforma do relatório não corresponde "
                "à plataforma registrada no lote."
            )

        if lote["status"] != "pre_visualizacao":
            raise ErroImportacao(
                "Somente lotes em pré-visualização podem ser importados. "
                f"Situação atual: {lote['status']}."
            )

        if lote["hash_arquivo"] != hash_calculado:
            raise ErroImportacao(
                "O SHA-256 do arquivo não corresponde ao arquivo "
                "registrado neste lote. Utilize o JSON original."
            )

        if str(lote["versao_importador"]) != VERSAO_LEITOR:
            raise ErroImportacao(
                "A versão do leitor registrada no lote "
                f"não corresponde a {VERSAO_LEITOR}."
            )

        conta_id = int(lote["conta_id"])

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
            for tabela in TABELAS_PERMITIDAS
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
            valores_operacao,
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

        # Movimentações ficam aguardando conferência.
        # Não são lançadas automaticamente em forex.movimentacoes.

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
                "Movimentação aguardando conferência "
                "e conciliação financeira.",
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
            if contadores["pendentes"] or contadores["rejeitados"]
            else "importado"
        )

        metadados_execucao = {
            "execucao_importador": VERSAO,
            "leitor": VERSAO_LEITOR,
            "plataforma": plataforma_arquivo,
            "hash_sha256_verificado": hash_calculado,
            "moeda_origem": moeda_origem,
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
            "ordens_abertas_no_relatorio_nao_importadas": len(
                dados.get("ordens_abertas_no_relatorio", [])
            ),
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
                    confirmado_em = COALESCE(confirmado_em, NOW()),
                    concluido_em = NOW(),
                    metadados = COALESCE(metadados, '{}'::jsonb)
                                || CAST(:metadados AS jsonb),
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
                "metadados": json_seguro(metadados_execucao),
                "observacao": (
                    f"Importação financeira comum {VERSAO} concluída. "
                    "Valores preservados na moeda original. "
                    "Movimentações aguardam conferência."
                ),
                "lote_id": lote_id,
            },
        )

    return {
        "resultado": "importacao_concluida",
        "versao_importador": VERSAO,
        "uuid_lote": lote_id,
        "conta_id": conta_id,
        "plataforma": plataforma_arquivo,
        "corretora": lote["corretora"],
        "status": status_final,
        "hash_sha256": hash_calculado,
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
        description="Importador financeiro comum MT4/MT5."
    )

    analisador.add_argument(
        "--lote-id",
        required=True,
        help="UUID do lote registrado.",
    )

    analisador.add_argument(
        "--arquivo",
        required=True,
        type=Path,
        help="JSON original da pré-visualização.",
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

    except (ErroImportacao, SQLAlchemyError) as erro:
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
