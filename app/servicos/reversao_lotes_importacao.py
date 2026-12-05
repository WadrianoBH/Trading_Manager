"""
Serviço de reversão controlada de lotes de importação financeira.

Versão: 0.1.3

Responsabilidades:
- Gerar prévia dos registros que podem ser revertidos.
- Conferir os registros atuais com a cópia da auditoria.
- Excluir somente registros inseridos pelo lote e sem alterações.
- Preservar registros modificados ou inexistentes.
- Registrar conflitos sem apagar a auditoria.
- Executar a reversão em transação.
- Não alterar conectores, snapshots ou posições abertas.
- Bloquear integralmente a reversão de lotes HFM e Hantec.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
import re
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database import obter_mecanismo_banco


VERSAO = "0.1.3"

TABELAS_PERMITIDAS = {
    "operacoes",
    "negocios",
    "ordens",
    "movimentacoes",
}

STATUS_PERMITIDOS = {
    "importado",
    "importado_parcial",
    "reversao_parcial",
}

CORRETORAS_PROTEGIDAS = {
    "hfm",
    "hfmarkets",
    "hantec",
}

ESTADOS_FINAIS = {
    "excluido",
    "preservado",
    "conflito",
}


class ErroReversao(Exception):
    """Erro controlado durante a reversão de um lote."""


def validar_uuid(lote_uuid: str) -> str:
    """Valida e normaliza o UUID do lote."""

    try:
        return str(UUID(str(lote_uuid)))
    except (ValueError, TypeError, AttributeError) as erro:
        raise ErroReversao(
            "O UUID informado para o lote é inválido."
        ) from erro


def normalizar_valor(valor: Any) -> Any:
    """
    Normaliza valores retornados pelo PostgreSQL para
    comparação com a cópia JSONB da auditoria.
    """

    if isinstance(valor, dict):
        return {
            str(chave): normalizar_valor(conteudo)
            for chave, conteudo in valor.items()
        }

    if isinstance(valor, (list, tuple)):
        return [
            normalizar_valor(item)
            for item in valor
        ]

    if isinstance(valor, (datetime, date, Decimal)):
        return str(valor)

    if isinstance(valor, UUID):
        return str(valor)

    return valor


def obter_registro_auditado(
    dados_registro: Any,
) -> dict | None:
    """Obtém a cópia do registro gravada na auditoria."""

    if not isinstance(dados_registro, dict):
        return None

    registro = dados_registro.get("registro_inserido")

    if not isinstance(registro, dict):
        return None

    return registro


def conferir_registro(
    registro_atual: dict,
    registro_auditado: dict,
) -> bool:
    """Compara integralmente o registro atual com a auditoria."""

    atual = normalizar_valor(registro_atual)
    auditado = normalizar_valor(registro_auditado)

    return atual == auditado


def obter_mecanismo():
    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise ErroReversao(
            "Banco de dados não configurado."
        )

    return mecanismo


def verificar_corretora_protegida(lote: dict) -> None:
    """
    Impede qualquer reversão de lotes HFM e Hantec.

    A identificação ignora diferenças entre maiúsculas,
    minúsculas, espaços, pontuação e sufixos comerciais.
    """

    corretora_original = str(
        lote.get("corretora") or ""
    ).strip()

    corretora_normalizada = re.sub(
        r"[^a-z0-9]",
        "",
        corretora_original.casefold(),
    )

    protegida = any(
        corretora_normalizada.startswith(nome)
        for nome in CORRETORAS_PROTEGIDAS
    )

    if protegida:
        raise ErroReversao(
            f"Operação bloqueada: lotes da corretora "
            f"{lote.get('corretora')} estão protegidos "
            "e não podem ser submetidos à prévia ou "
            "à execução de reversão."
        )


def carregar_lote(
    conexao,
    lote_uuid: str,
    bloquear: bool = False,
) -> dict:
    """Carrega o lote e, quando solicitado, bloqueia sua linha."""

    sql = """
        SELECT
            id,
            conta_id,
            plataforma,
            corretora,
            nome_arquivo,
            status,
            quantidade_analisada,
            quantidade_inserida,
            quantidade_duplicada,
            quantidade_pendente,
            quantidade_rejeitada,
            criado_em,
            confirmado_em,
            concluido_em,
            revertido_em
        FROM forex.lotes_importacao
        WHERE id = CAST(:lote_uuid AS uuid)
    """

    if bloquear:
        sql += " FOR UPDATE"

    lote = conexao.execute(
        text(sql),
        {"lote_uuid": lote_uuid},
    ).mappings().one_or_none()

    if lote is None:
        raise ErroReversao(
            f"Lote não encontrado: {lote_uuid}"
        )

    return dict(lote)


def carregar_itens(
    conexao,
    lote_uuid: str,
    bloquear: bool = False,
) -> list[dict]:
    """Carrega os itens de auditoria do lote."""

    sql = """
        SELECT
            id,
            lote_id,
            tipo_registro,
            tabela_destino,
            registro_id,
            identificador_externo,
            acao,
            estado_reversao,
            dados_registro,
            motivo,
            registrado_em,
            revertido_em
        FROM forex.lotes_importacao_itens
        WHERE lote_id = CAST(:lote_uuid AS uuid)
        ORDER BY id
    """

    if bloquear:
        sql += " FOR UPDATE"

    registros = conexao.execute(
        text(sql),
        {"lote_uuid": lote_uuid},
    ).mappings().all()

    return [
        dict(registro)
        for registro in registros
    ]


def analisar_item(
    conexao,
    item: dict,
    conta_id: int,
    bloquear: bool = False,
) -> dict:
    """
    Analisa um item individual sem excluir registros.

    A consulta dinâmica utiliza exclusivamente tabelas
    permitidas e sempre restringe o registro à conta do lote.
    """

    resultado = {
        "item_id": item["id"],
        "tipo_registro": item["tipo_registro"],
        "tabela_destino": item["tabela_destino"],
        "registro_id": item["registro_id"],
        "identificador_externo": item["identificador_externo"],
        "acao": item["acao"],
        "estado_reversao": item["estado_reversao"],
        "situacao": "nao_aplicavel",
        "motivo": None,
    }

    if item["acao"] != "inserido":
        resultado["motivo"] = (
            "O item não foi inserido pelo lote. "
            "Nenhum registro será excluído."
        )
        return resultado

    if item["estado_reversao"] == "excluido":
        resultado["situacao"] = "ja_excluido"
        resultado["motivo"] = (
            "O registro já consta como excluído na auditoria."
        )
        return resultado

    if item["estado_reversao"] == "preservado":
        resultado["situacao"] = "preservado"
        resultado["motivo"] = (
            "O registro já foi marcado como preservado."
        )
        return resultado

    if item["estado_reversao"] == "conflito":
        resultado["situacao"] = "conflito"
        resultado["motivo"] = (
            "O item já possui conflito registrado. "
            "Não será excluído automaticamente."
        )
        return resultado

    if item["estado_reversao"] != "pendente":
        resultado["situacao"] = "nao_aplicavel"
        resultado["motivo"] = (
            "Estado de reversão não elegível."
        )
        return resultado

    tabela = item["tabela_destino"]

    if tabela not in TABELAS_PERMITIDAS:
        resultado["situacao"] = "conflito"
        resultado["motivo"] = (
            f"Tabela não permitida para reversão: {tabela}."
        )
        return resultado

    if tabela == "movimentacoes":
        resultado["situacao"] = "preservado"
        resultado["motivo"] = (
            "Movimentações não devem ser excluídas "
            "automaticamente por este serviço."
        )
        return resultado

    registro_id = item["registro_id"]

    if registro_id is None:
        resultado["situacao"] = "conflito"
        resultado["motivo"] = (
            "O item inserido não possui ID de registro."
        )
        return resultado

    sql = (
        f"SELECT * FROM forex.{tabela} "
        "WHERE id = :registro_id "
        "AND conta_id = :conta_id"
    )

    if bloquear:
        sql += " FOR UPDATE"

    registro = conexao.execute(
        text(sql),
        {
            "registro_id": registro_id,
            "conta_id": conta_id,
        },
    ).mappings().one_or_none()

    if registro is None:
        resultado["situacao"] = "preservado"
        resultado["motivo"] = (
            "O registro não foi encontrado na tabela de destino "
            "para a conta vinculada ao lote."
        )
        return resultado

    registro_auditado = obter_registro_auditado(
        item["dados_registro"]
    )

    if registro_auditado is None:
        resultado["situacao"] = "conflito"
        resultado["motivo"] = (
            "A cópia integral do registro inserido "
            "não foi encontrada na auditoria."
        )
        return resultado

    if not conferir_registro(
        dict(registro),
        registro_auditado,
    ):
        resultado["situacao"] = "conflito"
        resultado["motivo"] = (
            "O registro atual apresenta diferenças em relação "
            "à cópia original da importação. "
            "Foi preservado para análise manual."
        )
        return resultado

    resultado["situacao"] = "elegivel"
    resultado["motivo"] = (
        "Registro íntegro e idêntico à cópia original "
        "da auditoria."
    )

    return resultado


def obter_previa_reversao(
    lote_uuid: str,
) -> dict:
    """Gera uma prévia somente de leitura da reversão."""

    lote_uuid = validar_uuid(lote_uuid)
    mecanismo = obter_mecanismo()

    with mecanismo.connect() as conexao:
        lote = carregar_lote(
            conexao,
            lote_uuid,
        )

        verificar_corretora_protegida(lote)

        if lote["status"] not in STATUS_PERMITIDOS:
            raise ErroReversao(
                f"O lote não pode ser revertido no status "
                f"atual: {lote['status']}."
            )

        itens = carregar_itens(
            conexao,
            lote_uuid,
        )

        conta_id = int(lote["conta_id"])

        analises = [
            analisar_item(
                conexao,
                item,
                conta_id,
            )
            for item in itens
        ]

    contadores = {
        "total_itens": len(analises),
        "elegiveis": 0,
        "conflitos": 0,
        "preservados": 0,
        "ja_excluidos": 0,
        "nao_aplicaveis": 0,
    }

    for analise in analises:
        situacao = analise["situacao"]

        if situacao == "elegivel":
            contadores["elegiveis"] += 1
        elif situacao == "conflito":
            contadores["conflitos"] += 1
        elif situacao == "preservado":
            contadores["preservados"] += 1
        elif situacao == "ja_excluido":
            contadores["ja_excluidos"] += 1
        else:
            contadores["nao_aplicaveis"] += 1

    return {
        "resultado": "previa_concluida",
        "versao_servico": VERSAO,
        "uuid_lote": lote_uuid,
        "lote": lote,
        "contadores": contadores,
        "registros": analises,
        "somente_leitura": True,
        "exige_confirmacao": True,
    }


def atualizar_estado_item(
    conexao,
    item_id: int,
    estado: str,
    motivo: str,
) -> None:
    """Atualiza o estado de reversão sem apagar a auditoria."""

    if estado not in ESTADOS_FINAIS:
        raise ErroReversao(
            f"Estado de auditoria inválido: {estado}."
        )

    conexao.execute(
        text("""
            UPDATE forex.lotes_importacao_itens
            SET
                estado_reversao = CAST(
                    :estado_atualizar AS character varying
                ),
                motivo = COALESCE(motivo || E'\\n', '')
                    || :motivo,
                revertido_em = CASE
                    WHEN CAST(
                        :estado_verificar AS character varying
                    ) = 'excluido'
                    THEN NOW()
                    ELSE revertido_em
                END
            WHERE id = :item_id
        """),
        {
            "item_id": item_id,
            "estado_atualizar": estado,
            "estado_verificar": estado,
            "motivo": motivo,
        },
    )


def executar_reversao(
    lote_uuid: str,
    confirmar: bool = False,
) -> dict:
    """
    Executa a reversão controlada.

    A confirmação explícita é obrigatória.
    Cada exclusão utiliza um ponto de salvamento para que
    uma restrição individual não cancele as demais.
    """

    lote_uuid = validar_uuid(lote_uuid)

    if confirmar is not True:
        raise ErroReversao(
            "Reversão não autorizada. "
            "É necessário confirmar explicitamente a operação."
        )

    mecanismo = obter_mecanismo()

    contadores = {
        "analisados": 0,
        "excluidos": 0,
        "preservados": 0,
        "conflitos": 0,
        "nao_aplicaveis": 0,
    }

    with mecanismo.begin() as conexao:
        lote = carregar_lote(
            conexao,
            lote_uuid,
            bloquear=True,
        )

        verificar_corretora_protegida(lote)

        if lote["status"] not in STATUS_PERMITIDOS:
            raise ErroReversao(
                f"O lote não pode ser revertido no status "
                f"atual: {lote['status']}."
            )

        itens = carregar_itens(
            conexao,
            lote_uuid,
            bloquear=True,
        )

        conta_id = int(lote["conta_id"])

        for item in itens:
            contadores["analisados"] += 1

            analise = analisar_item(
                conexao,
                item,
                conta_id,
                bloquear=True,
            )

            situacao = analise["situacao"]
            item_id = int(item["id"])

            # Estados finais já registrados não recebem
            # novas atualizações nem repetem mensagens na auditoria.
            if item["estado_reversao"] in ESTADOS_FINAIS:
                if situacao == "preservado":
                    contadores["preservados"] += 1
                elif situacao == "conflito":
                    contadores["conflitos"] += 1
                else:
                    contadores["nao_aplicaveis"] += 1

                continue

            if situacao == "elegivel":
                tabela = item["tabela_destino"]
                registro_id = int(item["registro_id"])

                try:
                    with conexao.begin_nested():
                        exclusao = conexao.execute(
                            text(
                                f"DELETE FROM forex.{tabela} "
                                "WHERE id = :registro_id "
                                "AND conta_id = :conta_id"
                            ),
                            {
                                "registro_id": registro_id,
                                "conta_id": conta_id,
                            },
                        )

                        if exclusao.rowcount != 1:
                            raise ErroReversao(
                                "O registro deixou de estar "
                                "disponível durante a reversão."
                            )

                except IntegrityError:
                    atualizar_estado_item(
                        conexao,
                        item_id,
                        "conflito",
                        "Exclusão bloqueada por restrição "
                        "de integridade do PostgreSQL. "
                        "Registro preservado.",
                    )

                    contadores["conflitos"] += 1
                    continue

                except ErroReversao as erro:
                    atualizar_estado_item(
                        conexao,
                        item_id,
                        "conflito",
                        str(erro),
                    )

                    contadores["conflitos"] += 1
                    continue

                atualizar_estado_item(
                    conexao,
                    item_id,
                    "excluido",
                    "Registro excluído após conferência integral "
                    "com a cópia original da auditoria.",
                )

                contadores["excluidos"] += 1
                continue

            if situacao == "preservado":
                atualizar_estado_item(
                    conexao,
                    item_id,
                    "preservado",
                    analise["motivo"],
                )

                contadores["preservados"] += 1
                continue

            if situacao == "conflito":
                atualizar_estado_item(
                    conexao,
                    item_id,
                    "conflito",
                    analise["motivo"],
                )

                contadores["conflitos"] += 1
                continue

            contadores["nao_aplicaveis"] += 1

        estados_finais = conexao.execute(
            text("""
                SELECT
                    COUNT(*) FILTER (
                        WHERE estado_reversao = 'conflito'
                    ) AS conflitos,
                    COUNT(*) FILTER (
                        WHERE estado_reversao = 'preservado'
                    ) AS preservados
                FROM forex.lotes_importacao_itens
                WHERE lote_id = CAST(:lote_uuid AS uuid)
            """),
            {"lote_uuid": lote_uuid},
        ).mappings().one()

        quantidade_conflitos = int(
            estados_finais["conflitos"] or 0
        )

        quantidade_preservados = int(
            estados_finais["preservados"] or 0
        )

        status_final = (
            "reversao_parcial"
            if (
                quantidade_conflitos > 0
                or quantidade_preservados > 0
            )
            else "revertido"
        )

        observacao = (
            "Reversão controlada executada. "
            f"Excluídos: {contadores['excluidos']}. "
            f"Preservados nesta execução: "
            f"{contadores['preservados']}. "
            f"Conflitos nesta execução: "
            f"{contadores['conflitos']}. "
            f"Total de registros preservados: "
            f"{quantidade_preservados}. "
            f"Total de conflitos registrados: "
            f"{quantidade_conflitos}. "
            "Auditoria original preservada."
        )

        conexao.execute(
            text("""
                UPDATE forex.lotes_importacao
                SET
                    status = :status,
                    revertido_em = NOW(),
                    observacoes = COALESCE(
                        observacoes || E'\\n',
                        ''
                    ) || :observacao
                WHERE id = CAST(:lote_uuid AS uuid)
            """),
            {
                "status": status_final,
                "observacao": observacao,
                "lote_uuid": lote_uuid,
            },
        )

    return {
        "resultado": "reversao_concluida",
        "versao_servico": VERSAO,
        "uuid_lote": lote_uuid,
        "status": status_final,
        "contadores": contadores,
        "auditoria_preservada": True,
        "conectores_alterados": False,
        "snapshots_alterados": False,
    }