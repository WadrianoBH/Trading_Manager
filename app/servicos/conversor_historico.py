
# -*- coding: utf-8 -*-
"""
Converte os dados reconhecidos nos relatórios MT4 e MT5
para o modelo genérico de importação do Trading Manager.

Somente operações fechadas e movimentações reconhecidas
são incluídas. Não acessa o banco de dados.
"""

from __future__ import annotations

import csv
import io
from typing import Any


CAMPOS = [
    "TipoRegistro",
    "Corretora",
    "Plataforma",
    "Conta",
    "Moeda",
    "Identificador",
    "Ativo",
    "TipoOperacao",
    "Lote",
    "DataAbertura",
    "PrecoAbertura",
    "DataFechamento",
    "PrecoFechamento",
    "Lucro",
    "Comissao",
    "Swap",
    "Taxas",
    "ValorMovimentacao",
    "Descricao",
]


def _texto(valor: Any) -> str:
    if valor is None:
        return ""
    return str(valor).strip()


def _numero(valor: Any) -> str:
    if valor is None:
        return ""

    if isinstance(valor, bool):
        return str(valor)

    return str(valor)


def _registro_base(
    identificacao: dict[str, Any],
    plataforma: str,
) -> dict[str, str]:
    return {
        "TipoRegistro": "",
        "Corretora": _texto(identificacao.get("empresa")),
        "Plataforma": _texto(plataforma),
        "Conta": _texto(identificacao.get("numero_conta")),
        "Moeda": _texto(identificacao.get("moeda")),
        "Identificador": "",
        "Ativo": "",
        "TipoOperacao": "",
        "Lote": "",
        "DataAbertura": "",
        "PrecoAbertura": "",
        "DataFechamento": "",
        "PrecoFechamento": "",
        "Lucro": "",
        "Comissao": "",
        "Swap": "",
        "Taxas": "",
        "ValorMovimentacao": "",
        "Descricao": "",
    }


def converter_para_modelo(
    resultado_leitor: dict[str, Any],
) -> dict[str, Any]:
    identificacao = resultado_leitor.get("identificacao") or {}
    plataforma = _texto(resultado_leitor.get("plataforma"))

    registros: list[dict[str, str]] = []

    # Operações encerradas.
    for operacao in resultado_leitor.get("operacoes_fechadas", []):
        registro = _registro_base(identificacao, plataforma)

        registro.update({
            "TipoRegistro": "Operacao",
            "Identificador": _texto(operacao.get("ticket")),
            "Ativo": _texto(operacao.get("ativo")),
            "TipoOperacao": _texto(operacao.get("tipo")),
            "Lote": _numero(operacao.get("volume")),
            "DataAbertura": _texto(operacao.get("data_abertura")),
            "PrecoAbertura": _numero(operacao.get("preco_abertura")),
            "DataFechamento": _texto(operacao.get("data_fechamento")),
            "PrecoFechamento": _numero(operacao.get("preco_fechamento")),
            "Lucro": _numero(operacao.get("resultado")),
            "Comissao": _numero(operacao.get("comissao")),
            "Swap": _numero(operacao.get("swap")),
            "Taxas": _numero(
                operacao.get("impostos", operacao.get("taxa"))
            ),
        })

        registros.append(registro)

    # Movimentações financeiras reconhecidas.
    for movimentacao in resultado_leitor.get("movimentacoes", []):
        registro = _registro_base(identificacao, plataforma)

        registro.update({
            "TipoRegistro": "Movimentacao",
            "Identificador": _texto(movimentacao.get("ticket")),
            "TipoOperacao": "balance",
            "ValorMovimentacao": _numero(movimentacao.get("valor")),
            "Descricao": _texto(movimentacao.get("descricao")),
        })

        registros.append(registro)

    # Geração do CSV em memória.
    arquivo_csv = io.StringIO(newline="")

    escritor = csv.DictWriter(
        arquivo_csv,
        fieldnames=CAMPOS,
        delimiter=";",
        extrasaction="ignore",
        lineterminator="\n",
    )

    escritor.writeheader()
    escritor.writerows(registros)

    conteudo_csv = "\ufeff" + arquivo_csv.getvalue()

    quantidade_operacoes = sum(
        1 for registro in registros
        if registro["TipoRegistro"] == "Operacao"
    )

    quantidade_movimentacoes = sum(
        1 for registro in registros
        if registro["TipoRegistro"] == "Movimentacao"
    )

    return {
        "campos": CAMPOS,
        "registros": registros,
        "csv": conteudo_csv,
        "quantidades": {
            "total": len(registros),
            "operacoes_fechadas": quantidade_operacoes,
            "movimentacoes": quantidade_movimentacoes,
        },
    }
