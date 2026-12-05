# -*- coding: utf-8 -*-
"""
Serviço de validação de pré-visualizações do Importador de Histórico Financeiro.

Versão: 0.1.1

Esta etapa é somente de leitura:
- lê o JSON produzido pelo importador;
- valida estrutura, versão, contagens e identificadores;
- calcula o SHA-256 do arquivo;
- gera um UUID provisório para identificar esta análise;
- não acessa o banco de dados;
- não grava registros financeiros;
- não altera conectores nem o importador original.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import uuid

from collections import Counter
from pathlib import Path
from typing import Any


VERSAO_SERVICO = "0.1.1"
VERSAO_IMPORTADOR_MINIMA = (0, 3, 1)
TAMANHO_MAXIMO_ARQUIVO = 25 * 1024 * 1024

COLECOES = {
    "operacoes_fechadas": "operacoes",
    "negocios_candidatos": "negocios",
    "movimentacoes_candidatas": "movimentacoes",
    "ordens_candidatas": "ordens",
    "ordens_abertas_no_relatorio": "ordens_abertas",
    "posicoes_abertas_no_relatorio": "posicoes_abertas",
    "linhas_nao_classificadas": "linhas_nao_classificadas",
}

CAMPOS_IDENTIFICADORES = {
    "operacoes_fechadas": "ticket_corretora",
    "negocios_candidatos": "ticket_negocio",
    "movimentacoes_candidatas": "identificador_externo",
    "ordens_candidatas": "ticket_ordem",
}

CAMPOS_RESUMO = {
    "operacoes_fechadas": "operacoes_fechadas",
    "negocios_candidatos": "negocios_candidatos",
    "movimentacoes_candidatas": "movimentacoes_candidatas",
    "ordens_candidatas": "ordens_candidatas",
    "ordens_abertas_no_relatorio": "ordens_abertas_no_relatorio",
    "posicoes_abertas_no_relatorio": "posicoes_abertas_no_relatorio",
    "linhas_nao_classificadas": "linhas_nao_classificadas",
}


class ErroValidacaoPrevia(ValueError):
    """Erro de estrutura ou consistência da pré-visualização."""


def _versao_em_tupla(valor: Any) -> tuple[int, int, int]:
    texto = str(valor or "").strip()
    correspondencia = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", texto)

    if correspondencia is None:
        raise ErroValidacaoPrevia(
            f"Versão do importador inválida ou ausente: {texto!r}."
        )

    return tuple(int(parte) for parte in correspondencia.groups())


def _exigir_lista(
    dados: dict[str, Any],
    campo: str,
    *,
    opcional: bool = False,
) -> list:
    valor = dados.get(campo)

    # O relatório MT5 não fornece a coleção de ordens abertas.
    # Nesse caso, a ausência equivale a uma lista vazia.
    if valor is None and opcional and campo not in dados:
        return []

    if not isinstance(valor, list):
        raise ErroValidacaoPrevia(
            f"O campo {campo!r} deve conter uma lista."
        )

    for indice, registro in enumerate(valor):
        if not isinstance(registro, dict):
            raise ErroValidacaoPrevia(
                f"O item {indice} da coleção {campo!r} não é um objeto JSON."
            )

    return valor


def _validar_identificadores(
    registros: list[dict[str, Any]],
    campo: str,
    nome_colecao: str,
) -> dict[str, Any]:
    identificadores = []

    for indice, registro in enumerate(registros):
        valor = registro.get(campo)

        if valor is None or str(valor).strip() == "":
            raise ErroValidacaoPrevia(
                f"{nome_colecao}[{indice}] não possui {campo}."
            )

        identificadores.append(str(valor).strip())

    contagem = Counter(identificadores)
    repetidos = sorted(
        identificador
        for identificador, quantidade in contagem.items()
        if quantidade > 1
    )

    return {
        "total": len(identificadores),
        "identificadores_unicos": len(contagem),
        "duplicados": repetidos,
        "quantidade_duplicada": sum(
            quantidade - 1
            for quantidade in contagem.values()
            if quantidade > 1
        ),
    }


def _validar_moeda_movimentacoes(
    movimentacoes: list[dict[str, Any]],
    moeda_origem: str | None,
) -> None:
    for indice, registro in enumerate(movimentacoes):
        moeda = str(registro.get("moeda") or "").strip().upper()

        if not moeda:
            raise ErroValidacaoPrevia(
                f"Movimentação {indice} sem moeda de origem."
            )

        if moeda_origem and moeda != moeda_origem:
            raise ErroValidacaoPrevia(
                f"Movimentação {indice} possui moeda {moeda}, "
                f"mas o relatório informa {moeda_origem}."
            )


def _validar_correcao_manual(
    operacoes: list[dict[str, Any]],
) -> int:
    quantidade = 0

    for indice, operacao in enumerate(operacoes):
        correcao = operacao.get("correcao_manual")

        if correcao is None:
            continue

        if not isinstance(correcao, dict):
            raise ErroValidacaoPrevia(
                f"A correção manual da operação {indice} está malformada."
            )

        if operacao.get("take_profit_relatorio_original") is None:
            raise ErroValidacaoPrevia(
                "Uma operação com correção manual não preserva "
                "take_profit_relatorio_original."
            )

        if operacao.get("take_profit") is None:
            raise ErroValidacaoPrevia(
                "Uma operação com correção manual não possui "
                "o Take Profit confirmado."
            )

        if not correcao.get("requer_revisao", False):
            raise ErroValidacaoPrevia(
                "A correção manual deve permanecer marcada para revisão."
            )

        quantidade += 1

    return quantidade


def validar_arquivo_pre_visualizacao(
    caminho_arquivo: str | Path,
) -> dict[str, Any]:
    """
    Valida um JSON de pré-visualização sem acessar o banco.

    O UUID retornado nesta etapa é provisório. Ele será persistido como
    UUID oficial do lote quando a etapa de registro de auditoria for
    implementada e confirmada.
    """
    caminho = Path(caminho_arquivo).expanduser()

    if not caminho.is_file():
        raise ErroValidacaoPrevia(
            f"Arquivo não encontrado: {caminho}"
        )

    tamanho = caminho.stat().st_size

    if tamanho <= 0:
        raise ErroValidacaoPrevia("O arquivo está vazio.")

    if tamanho > TAMANHO_MAXIMO_ARQUIVO:
        raise ErroValidacaoPrevia(
            "O arquivo excede o limite de 25 MB."
        )

    conteudo_bruto = caminho.read_bytes()
    hash_sha256 = hashlib.sha256(conteudo_bruto).hexdigest()

    try:
        conteudo_texto = conteudo_bruto.decode("utf-8-sig")
        dados = json.loads(conteudo_texto)
    except (UnicodeDecodeError, json.JSONDecodeError) as erro:
        raise ErroValidacaoPrevia(
            f"Não foi possível interpretar o JSON: {erro}"
        ) from erro

    if not isinstance(dados, dict):
        raise ErroValidacaoPrevia(
            "A raiz do JSON deve ser um objeto."
        )

    versao_importador = str(
        dados.get("versao_importador") or ""
    ).strip()

    versao = _versao_em_tupla(versao_importador)

    if versao < VERSAO_IMPORTADOR_MINIMA:
        raise ErroValidacaoPrevia(
            "Versão incompatível. É necessário utilizar o importador "
            "0.3.1 ou superior."
        )

    metadados = dados.get("metadados")
    resumo = dados.get("resumo")

    if not isinstance(metadados, dict):
        raise ErroValidacaoPrevia(
            "O JSON não contém metadados válidos."
        )

    if not isinstance(resumo, dict):
        raise ErroValidacaoPrevia(
            "O JSON não contém um resumo válido."
        )

    plataforma = str(
        metadados.get("plataforma") or ""
    ).strip().upper()

    if plataforma not in {"MT4", "MT5"}:
        raise ErroValidacaoPrevia(
            f"Plataforma não reconhecida: {plataforma!r}."
        )

    moeda_origem = str(
        metadados.get("moeda_origem") or ""
    ).strip().upper() or None

    if not moeda_origem:
        raise ErroValidacaoPrevia(
            "O relatório não informa a moeda de origem."
        )

    colecoes = {
        campo: _exigir_lista(
            dados,
            campo,
            opcional=(campo == "ordens_abertas_no_relatorio"),
        )
        for campo in COLECOES
    }

    contagens = {
        campo: len(registros)
        for campo, registros in colecoes.items()
    }

    divergencias_resumo = []

    for campo_colecao, campo_resumo in CAMPOS_RESUMO.items():
        valor_resumo = resumo.get(campo_resumo)

        if valor_resumo is None:
            divergencias_resumo.append(
                f"{campo_resumo}: ausente no resumo"
            )
            continue

        if int(valor_resumo) != contagens[campo_colecao]:
            divergencias_resumo.append(
                f"{campo_resumo}: resumo={valor_resumo}, "
                f"lista={contagens[campo_colecao]}"
            )

    if divergencias_resumo:
        raise ErroValidacaoPrevia(
            "As contagens do resumo não correspondem às listas: "
            + "; ".join(divergencias_resumo)
        )

    identificadores = {}

    for colecao, campo_id in CAMPOS_IDENTIFICADORES.items():
        identificadores[colecao] = _validar_identificadores(
            colecoes[colecao],
            campo_id,
            colecao,
        )

    _validar_moeda_movimentacoes(
        colecoes["movimentacoes_candidatas"],
        moeda_origem,
    )

    quantidade_correcoes = _validar_correcao_manual(
        colecoes["operacoes_fechadas"]
    )

    quantidade_movimentacoes_pendentes = sum(
        1
        for registro in colecoes["movimentacoes_candidatas"]
        if registro.get("requer_conferencia") is True
    )

    quantidade_movimentacoes_sem_conferencia = (
        len(colecoes["movimentacoes_candidatas"])
        - quantidade_movimentacoes_pendentes
    )

    if quantidade_movimentacoes_sem_conferencia:
        raise ErroValidacaoPrevia(
            "Há movimentações candidatas sem a marcação "
            "'requer_conferencia=True'."
        )

    duplicidades_resumo = resumo.get(
        "possiveis_duplicidades", {}
    )

    if not isinstance(duplicidades_resumo, dict):
        raise ErroValidacaoPrevia(
            "O campo possiveis_duplicidades está malformado."
        )

    duplicidades_encontradas = {
        nome: dados_id["quantidade_duplicada"]
        for nome, dados_id in identificadores.items()
        if dados_id["quantidade_duplicada"] > 0
    }

    if duplicidades_encontradas:
        raise ErroValidacaoPrevia(
            "Foram encontrados identificadores repetidos dentro "
            f"do próprio arquivo: {duplicidades_encontradas}."
        )

    avisos = []

    if quantidade_movimentacoes_pendentes:
        avisos.append(
            f"{quantidade_movimentacoes_pendentes} movimentação(ões) "
            "exigem conferência manual."
        )

    if quantidade_correcoes:
        avisos.append(
            f"{quantidade_correcoes} operação(ões) possuem correção "
            "manual que deverá permanecer identificada na importação."
        )

    if contagens["linhas_nao_classificadas"]:
        avisos.append(
            f"{contagens['linhas_nao_classificadas']} linha(s) "
            "não foram classificadas pelo importador."
        )

    uuid_provisorio = str(uuid.uuid4())

    return {
        "status": "validacao_concluida",
        "servico": {
            "versao": VERSAO_SERVICO,
        },
        "lote": {
            "uuid_provisorio": uuid_provisorio,
            "uuid_persistido": False,
            "status": "pre_visualizacao",
        },
        "arquivo": {
            "nome": caminho.name,
            "tamanho_bytes": tamanho,
            "sha256": hash_sha256,
            "versao_importador": versao_importador,
        },
        "origem": {
            "plataforma": plataforma,
            "corretora": (
                metadados.get("corretora_detectada")
                or metadados.get("empresa")
            ),
            "moeda_origem": moeda_origem,
            "identificacao_conta_relatorio": (
                metadados.get("identificacao_conta_relatorio")
                or metadados.get("conta_no_relatorio")
            ),
        },
        "contagens": contagens,
        "identificadores": identificadores,
        "conferencia": {
            "resumo_compativel_com_listas": True,
            "identificadores_internos_sem_duplicidade": True,
            "moedas_movimentacoes_compativeis": True,
            "movimentacoes_exigem_conferencia": (
                quantidade_movimentacoes_pendentes
            ),
            "correcoes_manuais": quantidade_correcoes,
            "duplicidades_resumo_importador": duplicidades_resumo,
        },
        "avisos": avisos,
        "gravacao": {
            "banco_acessado": False,
            "lote_registrado_no_banco": False,
            "registros_financeiros_inseridos": 0,
            "registros_financeiros_atualizados": 0,
            "registros_financeiros_excluidos": 0,
            "conectores_alterados": False,
        },
        "proxima_etapa": (
            "Validar a associação do relatório à conta cadastrada e, "
            "somente depois, registrar o lote de auditoria."
        ),
    }


def main() -> int:
    """Executa a validação pela linha de comando, sem acessar o banco."""
    parser = argparse.ArgumentParser(
        description=(
            "Valida JSONs de pré-visualização MT4/MT5. "
            "Não grava no banco nem altera conectores."
        )
    )
    parser.add_argument(
        "arquivos",
        nargs="+",
        help="Um ou mais arquivos JSON de pré-visualização.",
    )
    argumentos = parser.parse_args()
    falhas = 0

    for nome_arquivo in argumentos.arquivos:
        print(f"\n=== {nome_arquivo} ===")
        try:
            resultado = validar_arquivo_pre_visualizacao(nome_arquivo)
            print(json.dumps(
                resultado,
                ensure_ascii=False,
                indent=2,
            ))
        except (ErroValidacaoPrevia, OSError) as erro:
            falhas += 1
            print(json.dumps(
                {
                    "status": "falha_validacao",
                    "arquivo": str(nome_arquivo),
                    "erro": str(erro),
                },
                ensure_ascii=False,
                indent=2,
            ))

    print(
        "\nValidação concluída. "
        "Nenhum banco foi acessado e nenhum registro financeiro foi alterado."
    )
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
