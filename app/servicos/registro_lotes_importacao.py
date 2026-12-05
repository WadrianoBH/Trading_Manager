
# -*- coding: utf-8 -*-
"""
Registro de lotes de importação financeira no Trading Manager.

Versão: 0.1.1

Esta etapa:
- valida os JSONs com o serviço de validação existente;
- associa cada arquivo ao ID de conta informado explicitamente;
- confirma que as contas existem;
- registra somente os lotes em forex.lotes_importacao;
- recebe o UUID definitivo gerado pelo PostgreSQL;
- registra metadados, hash SHA-256 e contagens;
- não insere, atualiza ou exclui registros financeiros;
- não altera snapshots nem conectores.

Todos os lotes enviados em uma mesma execução são registrados em uma
única transação: se algum falhar, nenhum deles será registrado.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import obter_mecanismo_banco
from app.servicos.validacao_importacao_historico import (
    ErroValidacaoPrevia,
    validar_arquivo_pre_visualizacao,
)


VERSAO_SERVICO = "0.1.1"


class ErroRegistroLote(RuntimeError):
    """Erro ao registrar um lote de importação."""


def _quantidade_analisada(contagens: dict[str, Any]) -> int:
    """
    Soma os quatro tipos de registros financeiros candidatos.

    Posições abertas e linhas não classificadas não são registros
    importáveis nesta etapa.
    """
    campos = (
        "operacoes_fechadas",
        "negocios_candidatos",
        "movimentacoes_candidatas",
        "ordens_candidatas",
    )
    return sum(int(contagens.get(campo, 0)) for campo in campos)


def _validar_associacao(
    resultado: dict[str, Any],
    conta_id: int,
    conexao,
) -> None:
    plataforma = resultado["origem"]["plataforma"]

    conta = conexao.execute(
        text("""
            SELECT id
            FROM forex.contas
            WHERE id = :conta_id
        """),
        {"conta_id": conta_id},
    ).mappings().first()

    if conta is None:
        raise ErroRegistroLote(
            f"A conta ID {conta_id} não existe em forex.contas."
        )

    # A associação plataforma/conta foi explicitamente confirmada
    # pelo usuário. O ID é fornecido na linha de comando para cada arquivo.
    if plataforma not in {"MT4", "MT5"}:
        raise ErroRegistroLote(
            f"Plataforma não permitida para a conta ID {conta_id}: "
            f"{plataforma!r}."
        )


def _registrar_um_lote(
    caminho_arquivo: str,
    conta_id: int,
    conexao,
) -> dict[str, Any]:
    resultado = validar_arquivo_pre_visualizacao(caminho_arquivo)

    if resultado.get("status") != "validacao_concluida":
        raise ErroRegistroLote(
            f"A validação não foi concluída para {caminho_arquivo}."
        )

    _validar_associacao(resultado, conta_id, conexao)

    arquivo = resultado["arquivo"]
    origem = resultado["origem"]
    contagens = resultado["contagens"]
    conferencia = resultado["conferencia"]

    # Impede registrar novamente o mesmo arquivo para a mesma conta,
    # exceto quando todos os lotes anteriores desse arquivo foram revertidos.
    lote_existente = conexao.execute(
        text("""
            SELECT id, status
            FROM forex.lotes_importacao
            WHERE conta_id = :conta_id
              AND hash_arquivo = :hash_arquivo
              AND status <> 'revertido'
            ORDER BY criado_em DESC
            LIMIT 1
        """),
        {
            "conta_id": conta_id,
            "hash_arquivo": arquivo["sha256"],
        },
    ).mappings().first()

    if lote_existente is not None:
        raise ErroRegistroLote(
            "Este arquivo já possui lote não revertido para a conta "
            f"ID {conta_id}. UUID existente: {lote_existente['id']} "
            f"(status: {lote_existente['status']}). "
            "Nenhum novo lote foi criado."
        )

    quantidade_analisada = _quantidade_analisada(contagens)
    quantidade_pendente = int(
        conferencia.get("movimentacoes_exigem_conferencia", 0)
    )

    metadados = {
        "versao_servico_registro": VERSAO_SERVICO,
        "arquivo_pre_visualizacao": arquivo["nome"],
        "tamanho_bytes": arquivo["tamanho_bytes"],
        "identificacao_conta_relatorio": (
            origem.get("identificacao_conta_relatorio")
        ),
        "moeda_origem": origem.get("moeda_origem"),
        "contagens": contagens,
        "identificadores": resultado.get("identificadores", {}),
        "conferencia": conferencia,
        "avisos": resultado.get("avisos", []),
        "validacao": {
            "status": resultado["status"],
            "versao_servico": resultado["servico"]["versao"],
            "versao_importador": arquivo["versao_importador"],
        },
        "gravacao_financeira": {
            "registros_inseridos": 0,
            "registros_atualizados": 0,
            "registros_excluidos": 0,
        },
    }

    insercao = conexao.execute(
        text("""
            INSERT INTO forex.lotes_importacao (
                conta_id,
                plataforma,
                corretora,
                nome_arquivo,
                hash_arquivo,
                versao_importador,
                status,
                quantidade_analisada,
                quantidade_inserida,
                quantidade_duplicada,
                quantidade_pendente,
                quantidade_rejeitada,
                metadados,
                confirmado_em,
                observacoes
            )
            VALUES (
                :conta_id,
                :plataforma,
                :corretora,
                :nome_arquivo,
                :hash_arquivo,
                :versao_importador,
                'pre_visualizacao',
                :quantidade_analisada,
                0,
                0,
                :quantidade_pendente,
                0,
                CAST(:metadados AS JSONB),
                NULL,
                :observacoes
            )
            RETURNING id, criado_em, status
        """),
        {
            "conta_id": conta_id,
            "plataforma": origem["plataforma"],
            "corretora": origem.get("corretora"),
            "nome_arquivo": arquivo["nome"],
            "hash_arquivo": arquivo["sha256"],
            "versao_importador": arquivo["versao_importador"],
            "quantidade_analisada": quantidade_analisada,
            "quantidade_pendente": quantidade_pendente,
            "metadados": json.dumps(
                metadados,
                ensure_ascii=False,
            ),
            "observacoes": (
                "Lote registrado após validação da pré-visualização. "
                "Nenhum registro financeiro foi importado."
            ),
        },
    ).mappings().one()

    return {
        "uuid": str(insercao["id"]),
        "conta_id": conta_id,
        "plataforma": origem["plataforma"],
        "corretora": origem.get("corretora"),
        "arquivo": arquivo["nome"],
        "status": insercao["status"],
        "criado_em": insercao["criado_em"].isoformat(),
        "quantidade_analisada": quantidade_analisada,
        "quantidade_pendente": quantidade_pendente,
        "registros_financeiros_inseridos": 0,
    }


def registrar_lotes(
    arquivos: list[str],
    contas_ids: list[int],
) -> list[dict[str, Any]]:
    if len(arquivos) != len(contas_ids):
        raise ErroRegistroLote(
            "Informe exatamente um --conta-id para cada arquivo, "
            "na mesma ordem."
        )

    if len(set(arquivos)) != len(arquivos):
        raise ErroRegistroLote(
            "O mesmo caminho de arquivo foi informado mais de uma vez."
        )

    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise ErroRegistroLote(
            "A conexão com o banco não está configurada."
        )

    resultados = []

    # Uma transação para todos os arquivos. Qualquer erro provoca rollback.
    with mecanismo.begin() as conexao:
        for caminho, conta_id in zip(arquivos, contas_ids):
            resultados.append(
                _registrar_um_lote(caminho, conta_id, conexao)
            )

    return resultados


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Registra lotes de auditoria das pré-visualizações MT4/MT5. "
            "Não importa registros financeiros nem altera conectores."
        )
    )
    parser.add_argument(
        "arquivos",
        nargs="+",
        help="Caminhos dos JSONs de pré-visualização.",
    )
    parser.add_argument(
        "--conta-id",
        type=int,
        action="append",
        required=True,
        help=(
            "ID da conta correspondente ao arquivo na mesma posição. "
            "Repita a opção uma vez para cada arquivo."
        ),
    )
    argumentos = parser.parse_args()

    try:
        resultados = registrar_lotes(
            argumentos.arquivos,
            argumentos.conta_id,
        )
    except (
        ErroValidacaoPrevia,
        ErroRegistroLote,
        SQLAlchemyError,
        OSError,
        ValueError,
    ) as erro:
        print(json.dumps(
            {
                "status": "falha_registro",
                "erro": str(erro),
                "lotes_registrados": 0,
                "observacao": (
                    "A transação foi cancelada. Nenhum lote desta "
                    "execução foi confirmado."
                ),
                "registros_financeiros_alterados": 0,
                "conectores_alterados": False,
            },
            ensure_ascii=False,
            indent=2,
        ))
        return 1

    print(json.dumps(
        {
            "status": "lotes_registrados",
            "versao_servico": VERSAO_SERVICO,
            "lotes": resultados,
            "total_lotes_registrados": len(resultados),
            "registros_financeiros_inseridos": 0,
            "registros_financeiros_atualizados": 0,
            "registros_financeiros_excluidos": 0,
            "snapshots_alterados": False,
            "conectores_alterados": False,
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
