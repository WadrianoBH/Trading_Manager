
# -*- coding: utf-8 -*-
"""
Rotas de importação financeira do Trading Manager.

Versão: 0.6.0

Responsabilidades:
- localizar pré-visualizações disponíveis;
- identificar plataforma e conta pelo conteúdo do relatório;
- registrar lotes de auditoria;
- consultar lotes e seus indicadores;
- consultar detalhes e registros de cada lote;
- executar a importação financeira comum MT4/MT5;
- disponibilizar prévia e execução da reversão;
- analisar CSV do modelo genérico de importação.

A análise do CSV genérico é feita em memória.
Não grava registros financeiros nem cria lotes.

A rota não contém regras financeiras específicas de corretoras.
A gravação financeira é responsabilidade exclusiva de
app.servicos.importador_financeiro.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    UploadFile,
)
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import obter_mecanismo_banco

from app.servicos.registro_lotes_importacao import (
    ErroRegistroLote,
    registrar_lotes,
    VERSAO_SERVICO as VERSAO_REGISTRO,
)

from app.servicos.validacao_importacao_historico import (
    ErroValidacaoPrevia,
)

from app.servicos.importador_financeiro import (
    ErroImportacao,
    executar_importacao,
    carregar_pre_visualizacao,
)

from app.servicos.reversao_lotes_importacao import (
    ErroReversao,
    obter_previa_reversao,
    executar_reversao,
)


VERSAO_SERVICO = "0.6.0"

roteador = APIRouter(
    prefix="/api/importacoes",
    tags=["Importações"],
)


DIRETORIO_PREVIAS = (
    Path(__file__).resolve().parents[2]
    / "ferramentas"
    / "pre_visualizacoes_v0.3.1"
)


# ============================================================
# MODELO GENÉRICO DE IMPORTAÇÃO
# ============================================================

CAMPOS_MODELO_GENERICO = [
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

TIPOS_REGISTRO_PERMITIDOS = {
    "operacao": "Operacao",
    "movimentacao": "Movimentacao",
}


# ============================================================
# MODELOS DE ENTRADA
# ============================================================

class RegistroNovoLote(BaseModel):
    arquivo_id: str


class ConfirmacaoReversao(BaseModel):
    confirmar: bool = False


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def _obter_mecanismo():
    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    return mecanismo


def _serializar_datas(dados, campos):
    for campo in campos:
        valor = dados.get(campo)

        if valor is not None and hasattr(valor, "isoformat"):
            dados[campo] = valor.isoformat()

    return dados


def _normalizar_identificacao(valor):
    if valor is None:
        return None

    valor = str(valor).strip()

    if not valor:
        return None

    return re.sub(
        r"[^A-Za-z0-9]",
        "",
        valor,
    ).upper()


def _extrair_numero_inicial(valor):
    """
    Extrai o número da conta quando o relatório apresenta
    o número seguido de informações adicionais.

    Exemplo:
    '50385315 (USC, servidor, real, Hedge)'
    retorna:
    '50385315'

    Se não houver número no início, retorna o valor original.
    """

    if valor is None:
        return None

    texto = str(valor).strip()

    if not texto:
        return None

    correspondencia = re.match(
        r"^\s*(\d+)",
        texto,
    )

    if correspondencia:
        return correspondencia.group(1)

    return texto


def _obter_identificacao_conta(metadados):
    """
    Obtém a identificação da conta diretamente dos metadados.

    Reconhece os campos utilizados pelos relatórios MT4 e MT5.

    Não utiliza corretora ou plataforma para escolher uma conta.
    """

    if not isinstance(metadados, dict):
        return None

    campos = (
        "numero_conta",
        "conta_no_relatorio",
        "identificacao_conta",
        "identificacao_conta_relatorio",
        "account_number",
        "account",
        "login",
        "numero",
    )

    for campo in campos:
        valor = metadados.get(campo)

        if isinstance(valor, dict):
            subcampos = (
                "numero_conta",
                "conta_no_relatorio",
                "account_number",
                "login",
                "numero",
            )

            for subcampo in subcampos:
                valor_interno = valor.get(subcampo)

                if valor_interno not in (None, ""):
                    if campo == "identificacao_conta_relatorio":
                        return _extrair_numero_inicial(
                            valor_interno
                        )

                    return valor_interno

        elif valor not in (None, ""):
            if campo == "identificacao_conta_relatorio":
                return _extrair_numero_inicial(valor)

            return valor

    return None


def _obter_contas(conexao):
    return conexao.execute(
        text("""
            SELECT
                a.id,
                a.numero_conta,
                COALESCE(
                    NULLIF(a.nome_exibicao, ''),
                    a.numero_conta
                ) AS nome_conta,
                c.nome AS nome_corretora
            FROM forex.contas a
            JOIN forex.corretoras c
                ON c.id = a.corretora_id
            ORDER BY
                c.nome,
                a.numero_conta,
                a.id
        """)
    ).mappings().all()


def _identificar_conta(metadados, contas):
    identificacao = _normalizar_identificacao(
        _obter_identificacao_conta(metadados)
    )

    if not identificacao:
        return None

    correspondencias = []

    for conta in contas:
        numero = _normalizar_identificacao(
            conta.get("numero_conta")
        )

        if numero and numero == identificacao:
            correspondencias.append(conta)

    if len(correspondencias) != 1:
        return None

    return correspondencias[0]


def _identificar_conta_csv(numero_conta, corretora, contas):
    """
    Identifica a conta do CSV pelo número.

    Quando a corretora está preenchida, ela também é utilizada
    para eliminar ambiguidades entre contas de mesmo número.

    Se houver mais de uma correspondência, não escolhe
    automaticamente nenhuma conta.
    """

    identificacao = _normalizar_identificacao(numero_conta)

    if not identificacao:
        return None

    corretora_normalizada = _normalizar_identificacao(corretora)

    correspondencias = []

    for conta in contas:
        numero = _normalizar_identificacao(
            conta.get("numero_conta")
        )

        if numero != identificacao:
            continue

        if corretora_normalizada:
            nome_corretora = _normalizar_identificacao(
                conta.get("nome_corretora")
            )

            if nome_corretora != corretora_normalizada:
                continue

        correspondencias.append(conta)

    if len(correspondencias) != 1:
        return None

    return correspondencias[0]


def _identificador_arquivo(caminho):
    """
    Gera identificador estável para o arquivo.

    O identificador não depende do nome da corretora.
    """

    calculador = hashlib.sha256()

    calculador.update(
        caminho.name.encode("utf-8")
    )

    calculador.update(
        str(caminho.stat().st_size).encode("ascii")
    )

    calculador.update(
        str(caminho.stat().st_mtime_ns).encode("ascii")
    )

    return calculador.hexdigest()[:24]


def _listar_arquivos_previa():
    if not DIRETORIO_PREVIAS.is_dir():
        return []

    return sorted(
        (
            caminho
            for caminho in DIRETORIO_PREVIAS.glob("*.json")
            if caminho.is_file()
        ),
        key=lambda caminho: caminho.name.lower(),
    )


def _obter_catalogo(conexao):
    contas = _obter_contas(conexao)
    historicos = []

    for caminho in _listar_arquivos_previa():
        try:
            dados = carregar_pre_visualizacao(caminho)

            metadados = dados.get("metadados") or {}

            plataforma = str(
                metadados.get("plataforma") or ""
            ).upper()

            conta = _identificar_conta(
                metadados,
                contas,
            )

            arquivo_id = _identificador_arquivo(caminho)

            historicos.append({
                "arquivo_id": arquivo_id,
                "conta_id": conta["id"] if conta else None,
                "conta": (
                    conta["nome_conta"]
                    if conta
                    else "Conta não identificada"
                ),
                "numero_conta": (
                    conta["numero_conta"]
                    if conta
                    else None
                ),
                "corretora": (
                    conta["nome_corretora"]
                    if conta
                    else None
                ),
                "plataforma": plataforma,
                "nome_arquivo": caminho.name,
                "arquivo_disponivel": True,
                "conta_disponivel": conta is not None,
                "disponivel": (
                    conta is not None
                    and plataforma in {"MT4", "MT5"}
                ),
                "validacao_previa": True,
            })

        except (
            ErroImportacao,
            ErroValidacaoPrevia,
            OSError,
            ValueError,
            TypeError,
            KeyError,
        ):
            continue

    return historicos


def _localizar_arquivo_catalogo(arquivo_id):
    """
    Localiza novamente o arquivo pelo identificador calculado.

    O navegador nunca fornece um caminho de arquivo.
    """

    for caminho in _listar_arquivos_previa():
        try:
            if _identificador_arquivo(caminho) == arquivo_id:
                return caminho

        except OSError:
            continue

    raise HTTPException(
        status_code=404,
        detail="Histórico não encontrado ou não está mais disponível.",
    )


def _obter_arquivo_do_lote(lote):
    """
    Localiza o arquivo original do lote.

    A associação é feita pelo nome do arquivo.
    A integridade do conteúdo é conferida pelo importador
    por meio do SHA-256 registrado.
    """

    nome_arquivo = lote["nome_arquivo"]

    caminho = DIRETORIO_PREVIAS / nome_arquivo

    try:
        caminho_resolvido = caminho.resolve()
        diretorio_resolvido = DIRETORIO_PREVIAS.resolve()

        if (
            caminho_resolvido.parent != diretorio_resolvido
            or not caminho_resolvido.is_file()
        ):
            raise HTTPException(
                status_code=404,
                detail="Arquivo original do lote não encontrado.",
            )

    except OSError:
        raise HTTPException(
            status_code=404,
            detail="Não foi possível localizar o arquivo original.",
        )

    return caminho_resolvido


def _validar_uuid(valor):
    try:
        return UUID(str(valor))

    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="O UUID informado não é válido.",
        )


# ============================================================
# LEITURA DO CSV GENÉRICO
# ============================================================

def _decodificar_csv(conteudo: bytes) -> str:
    """
    Decodifica o CSV aceitando UTF-8 com ou sem BOM.
    """

    if not conteudo:
        raise ValueError("O arquivo CSV está vazio.")

    try:
        return conteudo.decode("utf-8-sig")

    except UnicodeDecodeError as erro:
        raise ValueError(
            "O CSV precisa estar codificado em UTF-8."
        ) from erro


def _detectar_delimitador(conteudo: str) -> str:
    """
    Reconhece os delimitadores mais comuns.

    O modelo genérico utiliza ponto e vírgula.
    """

    primeira_linha = next(
        (
            linha
            for linha in conteudo.splitlines()
            if linha.strip()
        ),
        "",
    )

    quantidades = {
        ";": primeira_linha.count(";"),
        ",": primeira_linha.count(","),
        "\t": primeira_linha.count("\t"),
    }

    delimitador = max(
        quantidades,
        key=quantidades.get,
    )

    if quantidades[delimitador] == 0:
        raise ValueError(
            "Não foi possível reconhecer o delimitador do CSV."
        )

    return delimitador


def _normalizar_cabecalho(valor):
    return str(valor or "").strip().lstrip("\ufeff")


def _analisar_csv_generico(conteudo: bytes):
    """
    Lê e valida o modelo genérico de importação.

    A identificação é feita pelos cabeçalhos e pelo conteúdo.
    O nome do arquivo não interfere na análise.

    A ordem das colunas pode variar.
    Colunas adicionais são ignoradas.
    """

    texto_csv = _decodificar_csv(conteudo)
    delimitador = _detectar_delimitador(texto_csv)

    leitor = csv.DictReader(
        io.StringIO(texto_csv, newline=""),
        delimiter=delimitador,
    )

    if not leitor.fieldnames:
        raise ValueError(
            "O CSV não possui uma linha de cabeçalho válida."
        )

    cabecalhos = [
        _normalizar_cabecalho(campo)
        for campo in leitor.fieldnames
    ]

    if len(cabecalhos) != len(set(cabecalhos)):
        raise ValueError(
            "O CSV possui nomes de colunas duplicados."
        )

    campos_ausentes = [
        campo
        for campo in CAMPOS_MODELO_GENERICO
        if campo not in cabecalhos
    ]

    if campos_ausentes:
        raise ValueError(
            "O arquivo não corresponde ao modelo genérico. "
            "Colunas ausentes: "
            + ", ".join(campos_ausentes)
        )

    registros = []
    erros = []

    for numero_linha, linha_original in enumerate(
        leitor,
        start=2,
    ):
        if None in linha_original:
            erros.append(
                f"Linha {numero_linha}: quantidade de campos "
                "maior que a quantidade de colunas do cabeçalho."
            )
            continue

        registro = {}

        for campo in CAMPOS_MODELO_GENERICO:
            valor = linha_original.get(campo)

            registro[campo] = (
                str(valor).strip()
                if valor is not None
                else ""
            )

        if not any(registro.values()):
            continue

        tipo_original = registro["TipoRegistro"].strip().casefold()

        tipo_registro = TIPOS_REGISTRO_PERMITIDOS.get(
            tipo_original
        )

        if tipo_registro is None:
            erros.append(
                f"Linha {numero_linha}: TipoRegistro inválido "
                f"({registro['TipoRegistro'] or 'vazio'})."
            )
            continue

        registro["TipoRegistro"] = tipo_registro

        plataforma = registro["Plataforma"].strip().upper()

        if plataforma not in {"MT4", "MT5"}:
            erros.append(
                f"Linha {numero_linha}: plataforma inválida "
                f"({registro['Plataforma'] or 'vazia'})."
            )
            continue

        registro["Plataforma"] = plataforma

        registros.append(registro)

    if erros:
        raise ValueError(
            "Foram encontrados problemas no CSV:\n"
            + "\n".join(erros[:20])
        )

    if not registros:
        raise ValueError(
            "O CSV não contém operações fechadas ou movimentações."
        )

    plataformas = sorted({
        registro["Plataforma"]
        for registro in registros
    })

    contas_csv = {
        registro["Conta"].strip()
        for registro in registros
        if registro["Conta"].strip()
    }

    corretoras_csv = {
        registro["Corretora"].strip()
        for registro in registros
        if registro["Corretora"].strip()
    }

    if len(plataformas) > 1:
        raise ValueError(
            "O arquivo contém registros de plataformas diferentes."
        )

    if len(contas_csv) > 1:
        raise ValueError(
            "O arquivo contém números de contas diferentes."
        )

    if len(corretoras_csv) > 1:
        raise ValueError(
            "O arquivo contém corretoras diferentes."
        )

    quantidade_operacoes = sum(
        1
        for registro in registros
        if registro["TipoRegistro"] == "Operacao"
    )

    quantidade_movimentacoes = sum(
        1
        for registro in registros
        if registro["TipoRegistro"] == "Movimentacao"
    )

    return {
        "campos": CAMPOS_MODELO_GENERICO,
        "registros": registros,
        "plataforma": plataformas[0],
        "conta": next(iter(contas_csv), ""),
        "corretora": next(iter(corretoras_csv), ""),
        "quantidades": {
            "total": len(registros),
            "operacoes_fechadas": quantidade_operacoes,
            "movimentacoes": quantidade_movimentacoes,
        },
    }


# ============================================================
# PRÉVIA DO CSV GENÉRICO
# ============================================================

@roteador.post("/csv/previa")
async def analisar_csv_generico(
    arquivo: UploadFile = File(...),
):
    """
    Recebe e analisa o CSV genérico em memória.

    Não grava registros financeiros.
    Não cria lotes.
    Não altera contas ou snapshots.
    """

    try:
        conteudo = await arquivo.read()

        resultado = _analisar_csv_generico(conteudo)

        mecanismo = _obter_mecanismo()

        with mecanismo.connect() as conexao:
            contas = _obter_contas(conexao)

        conta = _identificar_conta_csv(
            resultado["conta"],
            resultado["corretora"],
            contas,
        )

        return {
            "status": "previa_concluida",
            "versao_servico": VERSAO_SERVICO,
            "arquivo": Path(
                arquivo.filename or "historico.csv"
            ).name,
            "plataforma": resultado["plataforma"],
            "conta": resultado["conta"] or None,
            "corretora": resultado["corretora"] or None,
            "conta_identificada": conta is not None,
            "conta_id": (
                int(conta["id"])
                if conta is not None
                else None
            ),
            "nome_conta": (
                conta["nome_conta"]
                if conta is not None
                else None
            ),
            "corretora_cadastrada": (
                conta["nome_corretora"]
                if conta is not None
                else None
            ),
            "campos": resultado["campos"],
            "registros": resultado["registros"],
            "quantidades": resultado["quantidades"],
            "somente_leitura": True,
            "registros_financeiros_inseridos": 0,
            "lote_criado": False,
        }

    except HTTPException:
        raise

    except ValueError as erro:
        raise HTTPException(
            status_code=400,
            detail=str(erro),
        ) from erro

    except SQLAlchemyError as erro:
        raise HTTPException(
            status_code=500,
            detail=(
                "Não foi possível consultar as contas "
                f"para associar o CSV: {erro}"
            ),
        ) from erro

    finally:
        await arquivo.close()


# ============================================================
# CATÁLOGO DE HISTÓRICOS
# ============================================================

@roteador.get("/catalogo")
def listar_historicos_disponiveis():
    mecanismo = _obter_mecanismo()

    try:
        with mecanismo.connect() as conexao:
            historicos = _obter_catalogo(conexao)

        return {
            "status": "consulta_concluida",
            "versao_servico": VERSAO_SERVICO,
            "versao_registro": VERSAO_REGISTRO,
            "historicos": historicos,
            "total_historicos": len(historicos),
            "somente_leitura": True,
        }

    except HTTPException:
        raise

    except SQLAlchemyError as erro:
        raise HTTPException(
            status_code=500,
            detail=(
                "Não foi possível consultar o catálogo: "
                f"{erro}"
            ),
        )


# ============================================================
# REGISTRO DE NOVO LOTE
# ============================================================

@roteador.post("/registrar")
def registrar_novo_lote(dados: RegistroNovoLote):
    mecanismo = _obter_mecanismo()

    caminho = _localizar_arquivo_catalogo(
        dados.arquivo_id
    )

    try:
        previa = carregar_pre_visualizacao(caminho)

        metadados = previa.get("metadados") or {}

        plataforma = str(
            metadados.get("plataforma") or ""
        ).upper()

        if plataforma not in {"MT4", "MT5"}:
            raise HTTPException(
                status_code=400,
                detail="A plataforma do relatório não é válida.",
            )

        with mecanismo.connect() as conexao:
            contas = _obter_contas(conexao)

            conta = _identificar_conta(
                metadados,
                contas,
            )

        if conta is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Não foi possível identificar uma única conta "
                    "pelo número informado no relatório. "
                    "Confira os metadados e o cadastro da conta."
                ),
            )

        resultados = registrar_lotes(
            arquivos=[str(caminho)],
            contas_ids=[int(conta["id"])],
        )

        resultado = resultados[0]

        return {
            "status": "lote_registrado",
            "versao_servico": VERSAO_SERVICO,
            "versao_registro": VERSAO_REGISTRO,
            "lote": resultado,
            "registros_financeiros_inseridos": 0,
            "registros_financeiros_atualizados": 0,
            "registros_financeiros_excluidos": 0,
            "snapshots_alterados": False,
            "conectores_alterados": False,
        }

    except HTTPException:
        raise

    except (
        ErroRegistroLote,
        ErroValidacaoPrevia,
        ErroImportacao,
    ) as erro:
        raise HTTPException(
            status_code=400,
            detail=str(erro),
        )

    except SQLAlchemyError as erro:
        raise HTTPException(
            status_code=500,
            detail=(
                "Não foi possível registrar o lote: "
                f"{erro}"
            ),
        )

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
    ) as erro:
        raise HTTPException(
            status_code=400,
            detail=(
                "Não foi possível processar o histórico: "
                f"{erro}"
            ),
        )


# ============================================================
# CONSULTA DOS LOTES
# ============================================================

@roteador.get("/lotes")
def listar_lotes_importacao():
    mecanismo = _obter_mecanismo()

    try:
        with mecanismo.connect() as conexao:
            lotes = conexao.execute(
                text("""
                    SELECT
                        l.id AS uuid,
                        l.conta_id,
                        COALESCE(
                            NULLIF(a.nome_exibicao, ''),
                            a.numero_conta
                        ) AS conta,
                        a.numero_conta,
                        COALESCE(
                            NULLIF(l.corretora, ''),
                            c.nome
                        ) AS corretora,
                        l.plataforma,
                        l.nome_arquivo,
                        l.hash_arquivo,
                        l.versao_importador,
                        l.status,
                        l.quantidade_analisada,
                        l.quantidade_inserida,
                        l.quantidade_duplicada,
                        l.quantidade_pendente,
                        l.quantidade_rejeitada,
                        l.criado_em,
                        l.confirmado_em,
                        l.concluido_em,
                        l.revertido_em,
                        l.observacoes
                    FROM forex.lotes_importacao l
                    JOIN forex.contas a
                        ON a.id = l.conta_id
                    JOIN forex.corretoras c
                        ON c.id = a.corretora_id
                    ORDER BY
                        l.criado_em DESC,
                        l.id DESC
                """)
            ).mappings().all()

            indicadores = conexao.execute(
                text("""
                    SELECT
                        COUNT(*) AS total_lotes,

                        COALESCE(
                            SUM(quantidade_inserida),
                            0
                        ) AS total_inseridos,

                        COALESCE(
                            SUM(quantidade_duplicada),
                            0
                        ) AS total_duplicados,

                        COALESCE(
                            SUM(quantidade_pendente),
                            0
                        ) AS total_pendentes,

                        COALESCE(
                            SUM(quantidade_rejeitada),
                            0
                        ) AS total_rejeitados,

                        COUNT(*) FILTER (
                            WHERE status = 'pre_visualizacao'
                        ) AS lotes_em_pre_visualizacao,

                        COUNT(*) FILTER (
                            WHERE status = 'importado_parcial'
                        ) AS lotes_importados_parcialmente,

                        COUNT(*) FILTER (
                            WHERE status IN (
                                'concluido',
                                'importado'
                            )
                        ) AS lotes_concluidos

                    FROM forex.lotes_importacao
                """)
            ).mappings().one()

        lista_lotes = []

        for lote in lotes:
            dados_lote = dict(lote)

            dados_lote["uuid"] = str(
                dados_lote["uuid"]
            )

            _serializar_datas(
                dados_lote,
                (
                    "criado_em",
                    "confirmado_em",
                    "concluido_em",
                    "revertido_em",
                ),
            )

            lista_lotes.append(dados_lote)

        return {
            "status": "consulta_concluida",
            "versao_servico": VERSAO_SERVICO,
            "atualizado_em": datetime.now(
                timezone.utc
            ).isoformat(),
            "indicadores": dict(indicadores),
            "total_lotes": len(lista_lotes),
            "lotes": lista_lotes,
            "somente_leitura": True,
        }

    except SQLAlchemyError as erro:
        raise HTTPException(
            status_code=500,
            detail=(
                "Não foi possível consultar os lotes: "
                f"{erro}"
            ),
        )


# ============================================================
# DETALHES DE UM LOTE
# ============================================================

@roteador.get("/lotes/{lote_uuid}")
def consultar_detalhes_lote(lote_uuid: str):
    identificador = _validar_uuid(lote_uuid)
    mecanismo = _obter_mecanismo()

    try:
        with mecanismo.connect() as conexao:
            lote = conexao.execute(
                text("""
                    SELECT
                        l.id AS uuid,
                        l.conta_id,
                        COALESCE(
                            NULLIF(a.nome_exibicao, ''),
                            a.numero_conta
                        ) AS conta,
                        a.numero_conta,
                        COALESCE(
                            NULLIF(l.corretora, ''),
                            c.nome
                        ) AS corretora,
                        l.plataforma,
                        l.nome_arquivo,
                        l.hash_arquivo,
                        l.versao_importador,
                        l.status,
                        l.quantidade_analisada,
                        l.quantidade_inserida,
                        l.quantidade_duplicada,
                        l.quantidade_pendente,
                        l.quantidade_rejeitada,
                        l.metadados,
                        l.criado_em,
                        l.confirmado_em,
                        l.concluido_em,
                        l.revertido_em,
                        l.observacoes
                    FROM forex.lotes_importacao l
                    JOIN forex.contas a
                        ON a.id = l.conta_id
                    JOIN forex.corretoras c
                        ON c.id = a.corretora_id
                    WHERE l.id = :lote_id
                """),
                {"lote_id": identificador},
            ).mappings().first()

            if lote is None:
                raise HTTPException(
                    status_code=404,
                    detail="Lote não encontrado.",
                )

            registros = conexao.execute(
                text("""
                    SELECT
                        i.id,
                        i.lote_id,
                        i.tipo_registro,
                        i.tabela_destino,
                        i.registro_id,
                        i.identificador_externo,
                        i.acao,
                        i.estado_reversao,
                        i.dados_registro,
                        i.motivo,
                        i.registrado_em,
                        i.revertido_em
                    FROM forex.lotes_importacao_itens i
                    WHERE i.lote_id = :lote_id
                    ORDER BY
                        i.registrado_em ASC,
                        i.id ASC
                """),
                {"lote_id": identificador},
            ).mappings().all()

        dados_lote = dict(lote)

        dados_lote["uuid"] = str(
            dados_lote["uuid"]
        )

        _serializar_datas(
            dados_lote,
            (
                "criado_em",
                "confirmado_em",
                "concluido_em",
                "revertido_em",
            ),
        )

        lista_registros = []

        for registro in registros:
            item = dict(registro)

            item["lote_id"] = str(
                item["lote_id"]
            )

            _serializar_datas(
                item,
                (
                    "registrado_em",
                    "revertido_em",
                ),
            )

            lista_registros.append(item)

        return {
            "status": "consulta_concluida",
            "versao_servico": VERSAO_SERVICO,
            "atualizado_em": datetime.now(
                timezone.utc
            ).isoformat(),
            "lote": dados_lote,
            "total_registros_vinculados": len(
                lista_registros
            ),
            "registros": lista_registros,
            "somente_leitura": True,
        }

    except HTTPException:
        raise

    except SQLAlchemyError as erro:
        raise HTTPException(
            status_code=500,
            detail=(
                "Não foi possível consultar os detalhes: "
                f"{erro}"
            ),
        )


# ============================================================
# IMPORTAÇÃO FINANCEIRA COMUM
# ============================================================

@roteador.post("/lotes/{lote_uuid}/importar")
def importar_lote(lote_uuid: str):
    identificador = _validar_uuid(lote_uuid)
    mecanismo = _obter_mecanismo()

    try:
        with mecanismo.connect() as conexao:
            lote = conexao.execute(
                text("""
                    SELECT
                        id,
                        conta_id,
                        plataforma,
                        corretora,
                        nome_arquivo,
                        hash_arquivo,
                        versao_importador,
                        status
                    FROM forex.lotes_importacao
                    WHERE id = :lote_id
                """),
                {"lote_id": identificador},
            ).mappings().first()

        if lote is None:
            raise HTTPException(
                status_code=404,
                detail="Lote de importação não encontrado.",
            )

        if lote["status"] != "pre_visualizacao":
            raise HTTPException(
                status_code=400,
                detail=(
                    "Este lote não está aguardando importação. "
                    f"Situação atual: {lote['status']}."
                ),
            )

        plataforma = str(
            lote["plataforma"] or ""
        ).upper()

        if plataforma not in {"MT4", "MT5"}:
            raise HTTPException(
                status_code=400,
                detail="A plataforma registrada no lote é inválida.",
            )

        caminho = _obter_arquivo_do_lote(lote)

        # Único caminho de execução financeira para MT4 e MT5.
        resultado = executar_importacao(
            lote_id=str(identificador),
            caminho_arquivo=caminho,
        )

        # O dashboard utiliza o estado "concluido" para
        # contabilizar lotes integralmente importados.
        # Lotes parciais mantêm seu estado próprio.
        if resultado.get("status") == "importado":
            with mecanismo.begin() as conexao:
                conexao.execute(
                    text("""
                        UPDATE forex.lotes_importacao
                        SET status = 'concluido'
                        WHERE id = :lote_id
                          AND status = 'importado'
                    """),
                    {"lote_id": identificador},
                )

            resultado["status"] = "concluido"

        return {
            "status": "importacao_executada",
            "versao_servico": VERSAO_SERVICO,
            "lote_uuid": str(identificador),
            "plataforma": plataforma,
            "corretora": lote["corretora"],
            "resultado": resultado,
        }

    except HTTPException:
        raise

    except ErroImportacao as erro:
        raise HTTPException(
            status_code=400,
            detail=str(erro),
        )

    except SQLAlchemyError as erro:
        raise HTTPException(
            status_code=500,
            detail=(
                "Erro de banco durante a importação: "
                f"{erro}"
            ),
        )

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
    ) as erro:
        raise HTTPException(
            status_code=400,
            detail=(
                "Não foi possível executar a importação: "
                f"{erro}"
            ),
        )


# ============================================================
# PRÉVIA DE REVERSÃO
# ============================================================

@roteador.get("/lotes/{lote_uuid}/previa-reversao")
def consultar_previa_reversao(lote_uuid: str):
    _validar_uuid(lote_uuid)

    try:
        previa = obter_previa_reversao(lote_uuid)

        return {
            **previa,
            "status_rota": "consulta_concluida",
            "versao_rota": VERSAO_SERVICO,
        }

    except ErroReversao as erro:
        raise HTTPException(
            status_code=400,
            detail=str(erro),
        )

    except SQLAlchemyError as erro:
        raise HTTPException(
            status_code=500,
            detail=(
                "Erro ao gerar a prévia da reversão: "
                f"{erro}"
            ),
        )


# ============================================================
# EXECUÇÃO DE REVERSÃO
# ============================================================

@roteador.post("/lotes/{lote_uuid}/reverter")
def reverter_lote_importacao(
    lote_uuid: str,
    dados: ConfirmacaoReversao,
):
    _validar_uuid(lote_uuid)

    if dados.confirmar is not True:
        raise HTTPException(
            status_code=400,
            detail=(
                "A reversão exige confirmação explícita. "
                "Envie confirmar=true."
            ),
        )

    try:
        resultado = executar_reversao(
            lote_uuid=lote_uuid,
            confirmar=True,
        )

        dados_resposta = dict(resultado)

        status_lote = dados_resposta.get("status")

        resultado_operacao = dados_resposta.get(
            "resultado",
            "reversao_concluida",
        )

        return {
            **dados_resposta,
            "status": status_lote,
            "status_lote": status_lote,
            "resultado_operacao": resultado_operacao,
            "versao_rota": VERSAO_SERVICO,
        }

    except ErroReversao as erro:
        raise HTTPException(
            status_code=400,
            detail=str(erro),
        )

    except SQLAlchemyError as erro:
        raise HTTPException(
            status_code=500,
            detail=(
                "Erro ao executar a reversão: "
                f"{erro}"
            ),
        )
