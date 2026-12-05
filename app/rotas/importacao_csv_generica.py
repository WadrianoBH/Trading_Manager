
# -*- coding: utf-8 -*-
"""
Leitura e importação universal de arquivos CSV do Trading Manager.

Versão: 1.1.1

Responsabilidades:
- Analisar CSVs no modelo universal de 19 campos.
- Reconhecer codificações e delimitadores.
- Identificar contas pelo número, usando corretora e plataforma
  somente para desempatar números de conta repetidos.
- Apresentar prévia sem gravar dados.
- Importar operações encerradas e movimentações reconhecidas.
- Ignorar operações abertas e ordens pendentes.
- Preservar campos vazios como NULL.
- Impedir duplicidades sempre que houver identificação confiável.
- Executar a gravação em transação única.

Não utiliza o controle antigo de lotes de importação.
"""

import csv
import io
import json
import logging
import re
import unicodedata

from datetime import datetime
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, File, HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import obter_mecanismo_banco


registrador = logging.getLogger(__name__)

VERSAO_SERVICO = "1.1.1"
TAMANHO_MAXIMO_ARQUIVO = 15 * 1024 * 1024
LIMITE_REGISTROS = 10000
LIMITE_PREVIA = 500

CAMPOS_MODELO = [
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

CAMPOS_NUMERICOS = [
    "Lote",
    "PrecoAbertura",
    "PrecoFechamento",
    "Lucro",
    "Comissao",
    "Swap",
    "Taxas",
    "ValorMovimentacao",
]

FORMATOS_DATA = [
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%d/%m/%Y",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d.%m.%Y",
    "%d.%m.%Y %H:%M:%S",
    "%Y.%m.%d %H:%M:%S",
]

roteador = APIRouter(
    prefix="/api/importacao-csv",
    tags=["Importação CSV Genérica"],
)


def _normalizar_cabecalho(valor):
    return str(valor or "").replace("\ufeff", "").strip()


def _normalizar_texto(valor):
    valor = str(valor or "").strip().casefold()
    valor = unicodedata.normalize("NFKD", valor)
    valor = "".join(
        caractere for caractere in valor
        if not unicodedata.combining(caractere)
    )
    return re.sub(r"\s+", "", valor)


def _detectar_codificacao(conteudo):
    for codificacao in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return conteudo.decode(codificacao), codificacao
        except UnicodeDecodeError:
            continue

    raise ValueError("Não foi possível identificar a codificação do CSV.")


def _detectar_delimitador(conteudo):
    amostra = conteudo[:12000]

    try:
        return csv.Sniffer().sniff(
            amostra,
            delimiters=";,\t",
        ).delimiter
    except csv.Error:
        primeira_linha = amostra.splitlines()[0] if amostra else ""
        quantidades = {
            ";": primeira_linha.count(";"),
            ",": primeira_linha.count(","),
            "\t": primeira_linha.count("\t"),
        }

        delimitador = max(quantidades, key=quantidades.get)

        if quantidades[delimitador] == 0:
            raise ValueError(
                "Não foi possível identificar o delimitador do CSV."
            )

        return delimitador


def _converter_decimal(valor):
    valor = str(valor or "").strip()

    if not valor:
        return None

    valor = valor.replace(" ", "")

    if "," in valor and "." in valor:
        if valor.rfind(",") > valor.rfind("."):
            valor = valor.replace(".", "").replace(",", ".")
        else:
            valor = valor.replace(",", "")
    elif "," in valor:
        valor = valor.replace(",", ".")

    try:
        numero = Decimal(valor)
    except InvalidOperation:
        raise ValueError(f"Valor numérico inválido: {valor}")

    if not numero.is_finite():
        raise ValueError(f"Valor numérico inválido: {valor}")

    return numero


def _converter_data(valor):
    valor = str(valor or "").strip()

    if not valor:
        return None

    try:
        return datetime.fromisoformat(
            valor.replace("Z", "+00:00")
        )
    except ValueError:
        pass

    for formato in FORMATOS_DATA:
        try:
            return datetime.strptime(valor, formato)
        except ValueError:
            continue

    raise ValueError(f"Data inválida: {valor}")


def _normalizar_tipo_registro(valor):
    valor = _normalizar_texto(valor)

    tipos = {
        "operacao": "Operacao",
        "movimentacao": "Movimentacao",
    }

    resultado = tipos.get(valor)

    if resultado is None:
        raise ValueError(
            "TipoRegistro deve ser Operacao ou Movimentacao."
        )

    return resultado


def _normalizar_conta(valor):
    return re.sub(r"\s+", "", str(valor or "").strip()).casefold()


def _obter_mecanismo():
    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    return mecanismo


def _obter_contas():
    mecanismo = _obter_mecanismo()

    try:
        with mecanismo.connect() as conexao:
            registros = conexao.execute(text("""
                SELECT
                    a.id,
                    a.numero_conta,
                    a.nome_exibicao,
                    a.plataforma,
                    a.moeda,
                    c.nome AS corretora
                FROM forex.contas a
                JOIN forex.corretoras c
                    ON c.id = a.corretora_id
                WHERE a.ativa = TRUE
                  AND c.ativa = TRUE
                ORDER BY a.numero_conta, a.id
            """)).mappings().all()

        return [dict(registro) for registro in registros]

    except SQLAlchemyError:
        registrador.exception(
            "Falha ao consultar contas para importação."
        )
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar as contas cadastradas.",
        )


def _identificar_contas(registros, contas):
    """
    O número da conta é o critério principal.

    Se existir somente uma conta com aquele número, ela será
    reconhecida sem exigir igualdade textual de corretora ou
    plataforma.

    Se houver mais de uma conta com o mesmo número, corretora
    e plataforma serão utilizadas para desempatar.
    """

    indice = {}

    for conta in contas:
        chave = _normalizar_conta(conta["numero_conta"])
        indice.setdefault(chave, []).append(conta)

    for registro in registros:
        dados = registro["dados"]
        numero = dados.get("Conta", "").strip()

        registro["conta_id"] = None
        registro["conta_nome"] = None
        registro["conta_identificada"] = False

        if not numero:
            registro["conta_status"] = "conta_nao_informada"
            continue

        correspondencias = indice.get(
            _normalizar_conta(numero),
            [],
        )

        if not correspondencias:
            registro["conta_status"] = "nao_encontrada"
            continue

        # Uma única correspondência pelo número é suficiente.
        if len(correspondencias) == 1:
            conta = correspondencias[0]

        else:
            plataforma = _normalizar_texto(
                dados.get("Plataforma")
            )
            corretora = _normalizar_texto(
                dados.get("Corretora")
            )

            candidatas = correspondencias

            # Os campos adicionais só são usados para desempate.
            if plataforma:
                filtradas = [
                    conta for conta in candidatas
                    if _normalizar_texto(conta["plataforma"])
                    == plataforma
                ]

                if filtradas:
                    candidatas = filtradas

            if corretora:
                filtradas = [
                    conta for conta in candidatas
                    if _normalizar_texto(conta["corretora"])
                    == corretora
                ]

                if filtradas:
                    candidatas = filtradas

            if len(candidatas) == 1:
                conta = candidatas[0]
            else:
                registro["conta_status"] = (
                    "ambigua" if candidatas else "nao_encontrada"
                )
                continue

        registro["conta_id"] = conta["id"]
        registro["conta_nome"] = (
            conta["nome_exibicao"] or conta["numero_conta"]
        )
        registro["conta_identificada"] = True
        registro["conta_status"] = "identificada"


def _validar_registro(dados, numero_linha):
    erros = []

    try:
        dados["TipoRegistro"] = _normalizar_tipo_registro(
            dados.get("TipoRegistro")
        )
    except ValueError as erro:
        erros.append(str(erro))

    if not str(dados.get("Conta") or "").strip():
        erros.append("O campo Conta não foi preenchido.")

    for campo in CAMPOS_NUMERICOS:
        valor = dados.get(campo, "")

        if str(valor or "").strip():
            try:
                _converter_decimal(valor)
            except ValueError as erro:
                erros.append(f"{campo}: {erro}")

    for campo in ("DataAbertura", "DataFechamento"):
        valor = dados.get(campo, "")

        if str(valor or "").strip():
            try:
                _converter_data(valor)
            except ValueError as erro:
                erros.append(f"{campo}: {erro}")

    identificador = dados.get("Identificador", "").strip()

    if len(identificador) > 100:
        erros.append("Identificador ultrapassa 100 caracteres.")

    if len(dados.get("Ativo", "")) > 40:
        erros.append("Ativo ultrapassa 40 caracteres.")

    if len(dados.get("TipoOperacao", "")) > 20:
        erros.append("TipoOperacao ultrapassa 20 caracteres.")

    moeda = dados.get("Moeda", "").strip()

    if moeda and len(moeda) > 3:
        erros.append("Moeda ultrapassa 3 caracteres.")

    return {
        "linha": numero_linha,
        "valido": not erros,
        "erros": erros,
        "dados": dados,
        "conta_identificada": False,
        "conta_status": "pendente",
        "conta_id": None,
        "conta_nome": None,
    }


def _ler_csv(conteudo):
    texto_csv, codificacao = _detectar_codificacao(conteudo)
    delimitador = _detectar_delimitador(texto_csv)

    leitor = csv.DictReader(
        io.StringIO(texto_csv),
        delimiter=delimitador,
    )

    if not leitor.fieldnames:
        raise ValueError("O arquivo CSV não possui cabeçalho.")

    cabecalhos = [
        _normalizar_cabecalho(campo)
        for campo in leitor.fieldnames
    ]

    if len(cabecalhos) != len(set(cabecalhos)):
        raise ValueError("O CSV possui cabeçalhos duplicados.")

    ausentes = [
        campo for campo in CAMPOS_MODELO
        if campo not in cabecalhos
    ]

    adicionais = [
        campo for campo in cabecalhos
        if campo not in CAMPOS_MODELO
    ]

    if ausentes:
        raise ValueError(
            "Campos ausentes no modelo genérico: "
            + ", ".join(ausentes)
        )

    if adicionais:
        raise ValueError(
            "Campos não pertencentes ao modelo genérico: "
            + ", ".join(adicionais)
        )

    registros = []

    for numero_linha, linha in enumerate(leitor, start=2):
        if None in linha:
            raise ValueError(
                f"A linha {numero_linha} possui colunas excedentes."
            )

        dados = {
            campo: str(linha.get(campo) or "").strip()
            for campo in CAMPOS_MODELO
        }

        if not any(dados.values()):
            continue

        if len(registros) >= LIMITE_REGISTROS:
            raise ValueError(
                f"O arquivo ultrapassou o limite de "
                f"{LIMITE_REGISTROS} registros."
            )

        registros.append(
            _validar_registro(dados, numero_linha)
        )

    if not registros:
        raise ValueError("O CSV não possui registros para analisar.")

    return {
        "registros": registros,
        "codificacao": codificacao,
        "delimitador": delimitador,
        "total_cabecalhos": len(cabecalhos),
    }


def _preparar_payload(dados):
    """
    Mantém o payload estável entre versões do serviço.
    Assim, uma atualização do importador não transforma
    um registro já importado em um registro aparentemente novo.
    """

    return json.dumps(
        {
            "origem": "importacao_csv_generica",
            "dados": dados,
        },
        ensure_ascii=False,
    )


def _eh_ordem_pendente(tipo):
    tipo = _normalizar_texto(tipo)

    termos = (
        "buylimit",
        "selllimit",
        "buystop",
        "sellstop",
        "buystoplimit",
        "sellstoplimit",
    )

    return any(termo in tipo for termo in termos)


def _inserir_operacao(conexao, registro):
    dados = registro["dados"]
    conta_id = registro["conta_id"]

    identificador = (
        dados.get("Identificador", "").strip() or None
    )

    data_fechamento = _converter_data(
        dados.get("DataFechamento")
    )

    # Sem fechamento, não há evidência de operação encerrada.
    if data_fechamento is None:
        return "ignorada_aberta"

    if _eh_ordem_pendente(dados.get("TipoOperacao", "")):
        return "ignorada_pendente"

    payload = _preparar_payload(dados)

    conexao.execute(
        text("SELECT pg_advisory_xact_lock(:chave)"),
        {"chave": int(conta_id)},
    )

    parametros = {
        "conta_id": conta_id,
        "ticket": identificador,
        "simbolo": dados.get("Ativo") or None,
        "tipo": dados.get("TipoOperacao") or None,
        "volume": _converter_decimal(dados.get("Lote")),
        "aberta_em": _converter_data(dados.get("DataAbertura")),
        "fechada_em": data_fechamento,
        "preco_entrada": _converter_decimal(
            dados.get("PrecoAbertura")
        ),
        "preco_saida": _converter_decimal(
            dados.get("PrecoFechamento")
        ),
        "lucro": _converter_decimal(dados.get("Lucro")),
        "comissao": _converter_decimal(dados.get("Comissao")),
        "swap": _converter_decimal(dados.get("Swap")),
        "taxas": _converter_decimal(dados.get("Taxas")),
        "moeda": dados.get("Moeda") or None,
        "payload": payload,
    }

    if identificador:
        resultado = conexao.execute(text("""
            INSERT INTO forex.operacoes (
                conta_id,
                ticket_corretora,
                simbolo,
                tipo,
                volume,
                aberta_em,
                fechada_em,
                preco_entrada,
                preco_saida,
                lucro,
                comissao,
                swap,
                taxas,
                moeda,
                payload_original
            )
            VALUES (
                :conta_id,
                :ticket,
                :simbolo,
                :tipo,
                :volume,
                :aberta_em,
                :fechada_em,
                :preco_entrada,
                :preco_saida,
                :lucro,
                :comissao,
                :swap,
                :taxas,
                :moeda,
                CAST(:payload AS JSONB)
            )
            ON CONFLICT (conta_id, ticket_corretora) DO NOTHING
            RETURNING id
        """), parametros).first()

    else:
        existente = conexao.execute(text("""
            SELECT id
            FROM forex.operacoes
            WHERE conta_id = :conta_id
              AND ticket_corretora IS NULL
              AND payload_original = CAST(:payload AS JSONB)
            LIMIT 1
        """), parametros).first()

        if existente:
            return "duplicada"

        resultado = conexao.execute(text("""
            INSERT INTO forex.operacoes (
                conta_id,
                ticket_corretora,
                simbolo,
                tipo,
                volume,
                aberta_em,
                fechada_em,
                preco_entrada,
                preco_saida,
                lucro,
                comissao,
                swap,
                taxas,
                moeda,
                payload_original
            )
            VALUES (
                :conta_id,
                NULL,
                :simbolo,
                :tipo,
                :volume,
                :aberta_em,
                :fechada_em,
                :preco_entrada,
                :preco_saida,
                :lucro,
                :comissao,
                :swap,
                :taxas,
                :moeda,
                CAST(:payload AS JSONB)
            )
            RETURNING id
        """), parametros).first()

    return "inserida" if resultado else "duplicada"


def _inserir_movimentacao(conexao, registro):
    dados = registro["dados"]
    conta_id = registro["conta_id"]

    identificador = (
        dados.get("Identificador", "").strip() or None
    )

    payload = _preparar_payload(dados)

    conexao.execute(
        text("SELECT pg_advisory_xact_lock(:chave)"),
        {"chave": int(conta_id)},
    )

    parametros = {
        "conta_id": conta_id,
        "identificador": identificador,
        "tipo": dados.get("TipoOperacao") or None,
        "ocorrida_em": _converter_data(
            dados.get("DataFechamento")
            or dados.get("DataAbertura")
        ),
        "valor": _converter_decimal(
            dados.get("ValorMovimentacao")
        ),
        "moeda": dados.get("Moeda") or None,
        "descricao": dados.get("Descricao") or None,
        "payload": payload,
    }

    if identificador:
        resultado = conexao.execute(text("""
            INSERT INTO forex.movimentacoes (
                conta_id,
                identificador_externo,
                tipo,
                ocorrida_em,
                valor,
                moeda,
                descricao,
                payload_original
            )
            VALUES (
                :conta_id,
                :identificador,
                :tipo,
                :ocorrida_em,
                :valor,
                :moeda,
                :descricao,
                CAST(:payload AS JSONB)
            )
            ON CONFLICT (conta_id, identificador_externo) DO NOTHING
            RETURNING id
        """), parametros).first()

    else:
        existente = conexao.execute(text("""
            SELECT id
            FROM forex.movimentacoes
            WHERE conta_id = :conta_id
              AND identificador_externo IS NULL
              AND payload_original = CAST(:payload AS JSONB)
            LIMIT 1
        """), parametros).first()

        if existente:
            return "duplicada"

        resultado = conexao.execute(text("""
            INSERT INTO forex.movimentacoes (
                conta_id,
                identificador_externo,
                tipo,
                ocorrida_em,
                valor,
                moeda,
                descricao,
                payload_original
            )
            VALUES (
                :conta_id,
                NULL,
                :tipo,
                :ocorrida_em,
                :valor,
                :moeda,
                :descricao,
                CAST(:payload AS JSONB)
            )
            RETURNING id
        """), parametros).first()

    return "inserida" if resultado else "duplicada"


def _analisar_arquivo_upload(arquivo, conteudo):
    nome = arquivo.filename or "arquivo.csv"

    if not nome.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Selecione um arquivo com extensão .csv.",
        )

    if not conteudo:
        raise HTTPException(
            status_code=400,
            detail="O arquivo enviado está vazio.",
        )

    if len(conteudo) > TAMANHO_MAXIMO_ARQUIVO:
        raise HTTPException(
            status_code=413,
            detail="O arquivo ultrapassa o limite de 15 MB.",
        )

    try:
        resultado = _ler_csv(conteudo)
    except ValueError as erro:
        raise HTTPException(status_code=422, detail=str(erro))

    registros = resultado["registros"]

    _identificar_contas(registros, _obter_contas())

    return resultado


@roteador.post("/analisar")
async def analisar_csv_generico(
    arquivo: UploadFile = File(...),
):
    """Analisa o CSV sem gravar dados financeiros."""

    try:
        conteudo = await arquivo.read(
            TAMANHO_MAXIMO_ARQUIVO + 1
        )

        resultado = _analisar_arquivo_upload(
            arquivo,
            conteudo,
        )

        registros = resultado["registros"]

        validos = [
            registro for registro in registros
            if registro["valido"]
        ]

        invalidos = [
            registro for registro in registros
            if not registro["valido"]
        ]

        operacoes = sum(
            1 for registro in registros
            if registro["dados"]["TipoRegistro"] == "Operacao"
        )

        movimentacoes = sum(
            1 for registro in registros
            if registro["dados"]["TipoRegistro"] == "Movimentacao"
        )

        return {
            "status": "analise_concluida",
            "versao_servico": VERSAO_SERVICO,
            "arquivo": arquivo.filename or "arquivo.csv",
            "codificacao": resultado["codificacao"],
            "delimitador": (
                "tabulação"
                if resultado["delimitador"] == "\t"
                else resultado["delimitador"]
            ),
            "total_campos": resultado["total_cabecalhos"],
            "total_registros": len(registros),
            "registros_validos": len(validos),
            "registros_com_erro": len(invalidos),
            "operacoes": operacoes,
            "movimentacoes": movimentacoes,
            "contas_identificadas": sum(
                1 for registro in registros
                if registro["conta_identificada"]
            ),
            "contas_ambiguas": sum(
                1 for registro in registros
                if registro["conta_status"] == "ambigua"
            ),
            "contas_nao_encontradas": sum(
                1 for registro in registros
                if registro["conta_status"] == "nao_encontrada"
            ),
            "contas_nao_informadas": sum(
                1 for registro in registros
                if registro["conta_status"] == "conta_nao_informada"
            ),
            "erros_por_linha": [
                {
                    "linha": registro["linha"],
                    "erros": registro["erros"],
                }
                for registro in invalidos
            ],
            "registros": [
                {
                    **registro["dados"],
                    "_linha": registro["linha"],
                    "_valido": registro["valido"],
                    "_erros": registro["erros"],
                    "_conta_status": registro["conta_status"],
                    "_conta_id": registro["conta_id"],
                    "_conta_nome": registro["conta_nome"],
                }
                for registro in registros[:LIMITE_PREVIA]
            ],
            "registros_exibidos": min(
                len(registros),
                LIMITE_PREVIA,
            ),
            "limite_previa": LIMITE_PREVIA,
            "somente_leitura": True,
            "banco_financeiro_alterado": False,
            "importacao_executada": False,
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        registrador.exception(
            "Erro de banco durante análise CSV."
        )
        raise HTTPException(
            status_code=500,
            detail=(
                "Falha ao consultar os dados necessários "
                "para a análise."
            ),
        )

    finally:
        await arquivo.close()


@roteador.post("/importar")
async def importar_csv_generico(
    arquivo: UploadFile = File(...),
):
    """
    Importa o arquivo completo em uma única transação.

    A análise prévia não grava dados. A gravação somente ocorre
    quando este endpoint é chamado explicitamente pelo dashboard.
    """

    try:
        conteudo = await arquivo.read(
            TAMANHO_MAXIMO_ARQUIVO + 1
        )

        resultado = _analisar_arquivo_upload(
            arquivo,
            conteudo,
        )

        registros = resultado["registros"]
        mecanismo = _obter_mecanismo()

        resumo = {
            "inseridas_operacoes": 0,
            "inseridas_movimentacoes": 0,
            "duplicadas": 0,
            "ignoradas_abertas": 0,
            "ignoradas_pendentes": 0,
            "rejeitadas": 0,
            "contas_nao_identificadas": 0,
        }

        with mecanismo.begin() as conexao:
            for registro in registros:

                if not registro["valido"]:
                    resumo["rejeitadas"] += 1
                    continue

                if not registro["conta_identificada"]:
                    resumo["contas_nao_identificadas"] += 1
                    continue

                tipo = registro["dados"]["TipoRegistro"]

                if tipo == "Operacao":
                    situacao = _inserir_operacao(
                        conexao,
                        registro,
                    )

                    if situacao == "inserida":
                        resumo["inseridas_operacoes"] += 1

                    elif situacao == "duplicada":
                        resumo["duplicadas"] += 1

                    elif situacao == "ignorada_aberta":
                        resumo["ignoradas_abertas"] += 1

                    elif situacao == "ignorada_pendente":
                        resumo["ignoradas_pendentes"] += 1

                elif tipo == "Movimentacao":
                    situacao = _inserir_movimentacao(
                        conexao,
                        registro,
                    )

                    if situacao == "inserida":
                        resumo["inseridas_movimentacoes"] += 1
                    else:
                        resumo["duplicadas"] += 1

        total_inserido = (
            resumo["inseridas_operacoes"]
            + resumo["inseridas_movimentacoes"]
        )

        return {
            "status": "importacao_concluida",
            "versao_servico": VERSAO_SERVICO,
            "arquivo": arquivo.filename or "arquivo.csv",
            "total_analisado": len(registros),
            "total_inserido": total_inserido,
            **resumo,
            "transacao_confirmada": True,
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        registrador.exception(
            "Falha na transação de importação CSV."
        )
        raise HTTPException(
            status_code=500,
            detail=(
                "A importação falhou. A transação foi revertida "
                "e nenhum registro desta execução foi confirmado."
            ),
        )

    except Exception:
        registrador.exception(
            "Falha inesperada na importação CSV."
        )
        raise HTTPException(
            status_code=500,
            detail=(
                "Falha inesperada na importação. "
                "A transação foi revertida."
            ),
        )

    finally:
        await arquivo.close()
