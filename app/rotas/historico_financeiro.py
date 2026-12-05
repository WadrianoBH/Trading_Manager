from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import obter_mecanismo_banco


roteador = APIRouter(
    prefix="/api/historico-financeiro",
    tags=["Histórico Financeiro"],
)


LIMITE_PADRAO = 2000
LIMITE_MAXIMO = 5000
FUSO_HORARIO_HISTORICO = "America/Sao_Paulo"


def obter_fator_escala(valor):
    """
    Obtém o fator de escala cadastrado para a conta.
    """
    if valor is None:
        return Decimal("1")

    fator = Decimal(str(valor))

    if fator <= 0:
        return Decimal("1")

    return fator


def converter_valor(valor, fator):
    """
    Aplica o fator de escala ao valor financeiro.
    """
    if valor is None:
        return None

    return float(Decimal(str(valor)) * fator)


def validar_periodo(inicio, fim):
    """
    Verifica se as datas informadas possuem fuso horário
    e se o período é válido.
    """
    if inicio is not None and inicio.tzinfo is None:
        raise HTTPException(
            status_code=400,
            detail="A data inicial deve informar o fuso horário.",
        )

    if fim is not None and fim.tzinfo is None:
        raise HTTPException(
            status_code=400,
            detail="A data final deve informar o fuso horário.",
        )

    if inicio is not None and fim is not None and inicio > fim:
        raise HTTPException(
            status_code=400,
            detail="A data inicial não pode ser posterior à data final.",
        )


def validar_periodo_diario(inicio, fim):
    """
    Valida o período utilizado nas consultas por data.
    """
    if inicio is not None and fim is not None and inicio > fim:
        raise HTTPException(
            status_code=400,
            detail="A data inicial não pode ser posterior à data final.",
        )


def obter_dados_conta(conexao, conta_id):
    """
    Obtém os dados cadastrais de uma conta.
    """
    conta = conexao.execute(
        text("""
            SELECT
                a.id AS conta_id,
                a.nome_exibicao,
                a.numero_conta,
                a.plataforma,
                a.tipo_conta,
                a.moeda AS moeda_cadastrada,
                a.fator_escala,
                c.nome AS corretora
            FROM forex.contas a
            JOIN forex.corretoras c
                ON c.id = a.corretora_id
            WHERE a.id = :conta_id
        """),
        {
            "conta_id": conta_id,
        },
    ).mappings().first()

    if conta is None:
        raise HTTPException(
            status_code=404,
            detail="Conta não encontrada.",
        )

    return conta


def preparar_registro_historico(registro, fator_escala):
    """
    Prepara um snapshot para apresentação na API.

    Preserva os valores originais e aplica o fator
    de escala somente aos campos financeiros.
    """
    item = dict(registro)

    for campo in ("coletado_em", "recebido_em"):
        if item.get(campo) is not None:
            item[campo] = item[campo].isoformat()

    if item.get("data_referencia") is not None:
        item["data_referencia"] = (
            item["data_referencia"].isoformat()
        )

    if item.get("periodo_inicio") is not None:
        item["periodo_inicio"] = (
            item["periodo_inicio"].isoformat()
        )

    if item.get("periodo_fim") is not None:
        item["periodo_fim"] = (
            item["periodo_fim"].isoformat()
        )

    item["moeda_origem"] = (
        (item.get("moeda") or "").strip().upper()
    )

    item["fator_escala"] = float(fator_escala)

    campos_financeiros = (
        "saldo",
        "patrimonio",
        "lucro_flutuante",
        "margem",
        "margem_livre",
    )

    for campo in campos_financeiros:
        valor_original = item.get(campo)

        item[f"{campo}_original"] = (
            float(valor_original)
            if valor_original is not None
            else None
        )

        item[campo] = converter_valor(
            valor_original,
            fator_escala,
        )

    if item.get("nivel_margem") is not None:
        item["nivel_margem"] = float(
            item["nivel_margem"]
        )

    return item


def calcular_variacoes_patrimonio(historico):
    """
    Calcula a variação entre patrimônios consecutivos.

    A primeira observação não possui variação calculada,
    pois não existe referência anterior dentro do resultado.
    """
    patrimonio_anterior = None

    for item in historico:
        patrimonio_atual = item.get("patrimonio")

        if (
            patrimonio_anterior is None
            or patrimonio_atual is None
        ):
            item["variacao_patrimonio"] = None
            item["variacao_patrimonio_percentual"] = None

        else:
            atual_decimal = Decimal(
                str(patrimonio_atual)
            )

            anterior_decimal = Decimal(
                str(patrimonio_anterior)
            )

            variacao = (
                atual_decimal - anterior_decimal
            )

            item["variacao_patrimonio"] = float(
                variacao
            )

            if anterior_decimal != 0:
                percentual = (
                    variacao / anterior_decimal
                ) * Decimal("100")

                item["variacao_patrimonio_percentual"] = (
                    float(percentual)
                )
            else:
                item["variacao_patrimonio_percentual"] = None

        patrimonio_anterior = patrimonio_atual


@roteador.get("/contas")
def listar_contas_historico():
    """
    Lista as contas disponíveis para consulta histórica.
    """
    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    try:
        with mecanismo.connect() as conexao:
            registros = conexao.execute(
                text("""
                    SELECT
                        a.id AS conta_id,
                        a.nome_exibicao,
                        a.numero_conta,
                        a.plataforma,
                        a.tipo_conta,
                        a.moeda AS moeda_cadastrada,
                        a.fator_escala,
                        a.ativa,
                        c.nome AS corretora,
                        COUNT(s.id) AS total_snapshots,
                        MIN(s.coletado_em) AS primeiro_registro,
                        MAX(s.coletado_em) AS ultimo_registro
                    FROM forex.contas a
                    JOIN forex.corretoras c
                        ON c.id = a.corretora_id
                    LEFT JOIN forex.snapshots_contas s
                        ON s.conta_id = a.id
                    GROUP BY
                        a.id,
                        a.nome_exibicao,
                        a.numero_conta,
                        a.plataforma,
                        a.tipo_conta,
                        a.moeda,
                        a.fator_escala,
                        a.ativa,
                        c.nome
                    ORDER BY
                        c.nome,
                        a.nome_exibicao
                """)
            ).mappings().all()

        contas = []

        for registro in registros:
            conta = dict(registro)

            conta["fator_escala"] = float(
                obter_fator_escala(conta["fator_escala"])
            )

            conta["total_snapshots"] = int(
                conta["total_snapshots"] or 0
            )

            for campo in ("primeiro_registro", "ultimo_registro"):
                if conta[campo] is not None:
                    conta[campo] = conta[campo].isoformat()

            contas.append(conta)

        return {
            "status": "sucesso",
            "total_contas": len(contas),
            "contas": contas,
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar as contas do histórico.",
        )


@roteador.get("/evolucao/{conta_id}")
def consultar_evolucao_financeira(
    conta_id: int,
    inicio: datetime | None = None,
    fim: datetime | None = None,
    limite: int = Query(
        default=LIMITE_PADRAO,
        ge=1,
        le=LIMITE_MAXIMO,
    ),
):
    """
    Consulta a evolução financeira de uma conta.

    Os registros mais recentes são selecionados primeiro
    e depois apresentados em ordem cronológica.
    """
    validar_periodo(inicio, fim)

    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    try:
        with mecanismo.connect() as conexao:

            conta = obter_dados_conta(
                conexao,
                conta_id,
            )

            parametros = {
                "conta_id": conta_id,
                "limite": limite,
            }

            filtros_data = []

            if inicio is not None:
                filtros_data.append("s.coletado_em >= :inicio")
                parametros["inicio"] = inicio

            if fim is not None:
                filtros_data.append("s.coletado_em <= :fim")
                parametros["fim"] = fim

            condicao_data = ""

            if filtros_data:
                condicao_data = (
                    " AND " + " AND ".join(filtros_data)
                )

            registros = conexao.execute(
                text(f"""
                    SELECT
                        s.id AS snapshot_id,
                        s.coletado_em,
                        s.recebido_em,
                        s.moeda,
                        s.saldo,
                        s.patrimonio,
                        s.lucro_flutuante,
                        s.margem,
                        s.margem_livre,
                        s.nivel_margem
                    FROM forex.snapshots_contas s
                    WHERE s.conta_id = :conta_id
                    {condicao_data}
                    ORDER BY
                        s.coletado_em DESC,
                        s.id DESC
                    LIMIT :limite
                """),
                parametros,
            ).mappings().all()

        fator_escala = obter_fator_escala(
            conta["fator_escala"]
        )

        historico = []

        for registro in reversed(registros):
            item = preparar_registro_historico(
                registro,
                fator_escala,
            )
            historico.append(item)

        dados_conta = dict(conta)
        dados_conta["fator_escala"] = float(fator_escala)

        return {
            "status": "sucesso",
            "conta": dados_conta,
            "periodo": {
                "inicio": inicio.isoformat() if inicio else None,
                "fim": fim.isoformat() if fim else None,
            },
            "quantidade_registros": len(historico),
            "limite_aplicado": limite,
            "ordem": "cronologica_crescente",
            "historico": historico,
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar a evolução financeira.",
        )


@roteador.get("/evolucao-diaria/{conta_id}")
def consultar_evolucao_diaria(
    conta_id: int,
    inicio: date | None = None,
    fim: date | None = None,
    limite: int = Query(
        default=365,
        ge=1,
        le=LIMITE_MAXIMO,
    ),
):
    """
    Consulta a evolução diária do saldo e patrimônio.

    Para cada dia, utiliza o último snapshot coletado
    no horário de Brasília.
    """
    validar_periodo_diario(inicio, fim)

    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    try:
        with mecanismo.connect() as conexao:

            conta = obter_dados_conta(
                conexao,
                conta_id,
            )

            parametros = {
                "conta_id": conta_id,
                "limite": limite,
            }

            expressao_data = (
                "DATE(s.coletado_em AT TIME ZONE "
                "'America/Sao_Paulo')"
            )

            filtros_data = []

            if inicio is not None:
                filtros_data.append(
                    f"{expressao_data} >= :inicio"
                )
                parametros["inicio"] = inicio

            if fim is not None:
                filtros_data.append(
                    f"{expressao_data} <= :fim"
                )
                parametros["fim"] = fim

            condicao_data = ""

            if filtros_data:
                condicao_data = (
                    " AND " + " AND ".join(filtros_data)
                )

            registros = conexao.execute(
                text(f"""
                    SELECT DISTINCT ON (
                        {expressao_data}
                    )
                        {expressao_data} AS data_referencia,
                        s.id AS snapshot_id,
                        s.coletado_em,
                        s.recebido_em,
                        s.moeda,
                        s.saldo,
                        s.patrimonio,
                        s.lucro_flutuante,
                        s.margem,
                        s.margem_livre,
                        s.nivel_margem
                    FROM forex.snapshots_contas s
                    WHERE s.conta_id = :conta_id
                    {condicao_data}
                    ORDER BY
                        {expressao_data} DESC,
                        s.coletado_em DESC,
                        s.id DESC
                    LIMIT :limite
                """),
                parametros,
            ).mappings().all()

        fator_escala = obter_fator_escala(
            conta["fator_escala"]
        )

        historico = []

        for registro in reversed(registros):
            item = preparar_registro_historico(
                registro,
                fator_escala,
            )
            historico.append(item)

        calcular_variacoes_patrimonio(historico)

        dados_conta = dict(conta)
        dados_conta["fator_escala"] = float(fator_escala)

        return {
            "status": "sucesso",
            "conta": dados_conta,
            "periodo": {
                "inicio": inicio.isoformat() if inicio else None,
                "fim": fim.isoformat() if fim else None,
                "fuso_horario": FUSO_HORARIO_HISTORICO,
            },
            "quantidade_registros": len(historico),
            "limite_aplicado": limite,
            "criterio": "ultimo_snapshot_de_cada_dia",
            "ordem": "cronologica_crescente",
            "observacao": (
                "A variação representa a diferença entre "
                "patrimônios de fechamentos diários. "
                "Não representa lucro realizado e pode "
                "ser influenciada por depósitos, retiradas "
                "e outras movimentações."
            ),
            "historico": historico,
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar a evolução diária.",
        )


@roteador.get("/evolucao-periodica/{conta_id}")
def consultar_evolucao_periodica(
    conta_id: int,
    periodicidade: str = Query(default="mensal"),
    inicio: date | None = None,
    fim: date | None = None,
    limite: int = Query(
        default=365,
        ge=1,
        le=LIMITE_MAXIMO,
    ),
):
    """
    Consulta a evolução semanal ou mensal.

    Utiliza o último snapshot disponível de cada período.

    Semanal:
        Segunda-feira até domingo.

    Mensal:
        Primeiro até último dia do mês.

    A variação é calculada em relação ao período disponível
    anterior dentro do resultado consultado.
    """
    validar_periodo_diario(inicio, fim)

    periodicidade = periodicidade.strip().lower()

    if periodicidade not in ("semanal", "mensal"):
        raise HTTPException(
            status_code=400,
            detail="Periodicidade inválida. Utilize semanal ou mensal.",
        )

    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    try:
        with mecanismo.connect() as conexao:

            conta = obter_dados_conta(
                conexao,
                conta_id,
            )

            if periodicidade == "semanal":
                expressao_periodo = (
                    "DATE_TRUNC('week', "
                    "s.coletado_em AT TIME ZONE "
                    "'America/Sao_Paulo')::date"
                )

                expressao_fim_periodo = (
                    f"({expressao_periodo} + INTERVAL '6 days')::date"
                )

                criterio_periodo = (
                    "ultimo_snapshot_disponivel_da_semana"
                )

            else:
                expressao_periodo = (
                    "DATE_TRUNC('month', "
                    "s.coletado_em AT TIME ZONE "
                    "'America/Sao_Paulo')::date"
                )

                expressao_fim_periodo = (
                    f"({expressao_periodo} "
                    "+ INTERVAL '1 month' "
                    "- INTERVAL '1 day')::date"
                )

                criterio_periodo = (
                    "ultimo_snapshot_disponivel_do_mes"
                )

            data_atual = (
                "(CURRENT_TIMESTAMP AT TIME ZONE "
                "'America/Sao_Paulo')::date"
            )

            parametros = {
                "conta_id": conta_id,
                "limite": limite,
            }

            filtros_data = []

            # O período é incluído quando se sobrepõe
            # ao intervalo de datas solicitado.
            if inicio is not None:
                filtros_data.append(
                    f"{expressao_fim_periodo} >= :inicio"
                )
                parametros["inicio"] = inicio

            if fim is not None:
                filtros_data.append(
                    f"{expressao_periodo} <= :fim"
                )
                parametros["fim"] = fim

            condicao_data = ""

            if filtros_data:
                condicao_data = (
                    " AND " + " AND ".join(filtros_data)
                )

            registros = conexao.execute(
                text(f"""
                    SELECT DISTINCT ON (
                        {expressao_periodo}
                    )
                        {expressao_periodo} AS periodo_inicio,
                        {expressao_fim_periodo} AS periodo_fim,
                        (
                            {expressao_periodo} <= {data_atual}
                            AND
                            {expressao_fim_periodo} >= {data_atual}
                        ) AS periodo_em_andamento,
                        s.id AS snapshot_id,
                        s.coletado_em,
                        s.recebido_em,
                        s.moeda,
                        s.saldo,
                        s.patrimonio,
                        s.lucro_flutuante,
                        s.margem,
                        s.margem_livre,
                        s.nivel_margem
                    FROM forex.snapshots_contas s
                    WHERE s.conta_id = :conta_id
                    {condicao_data}
                    ORDER BY
                        {expressao_periodo} DESC,
                        s.coletado_em DESC,
                        s.id DESC
                    LIMIT :limite
                """),
                parametros,
            ).mappings().all()

        fator_escala = obter_fator_escala(
            conta["fator_escala"]
        )

        historico = []

        for registro in reversed(registros):
            item = preparar_registro_historico(
                registro,
                fator_escala,
            )

            item["periodo_em_andamento"] = bool(
                item["periodo_em_andamento"]
            )

            historico.append(item)

        calcular_variacoes_patrimonio(historico)

        dados_conta = dict(conta)
        dados_conta["fator_escala"] = float(fator_escala)

        return {
            "status": "sucesso",
            "conta": dados_conta,
            "periodicidade": periodicidade,
            "periodo": {
                "inicio": inicio.isoformat() if inicio else None,
                "fim": fim.isoformat() if fim else None,
                "fuso_horario": FUSO_HORARIO_HISTORICO,
            },
            "quantidade_registros": len(historico),
            "limite_aplicado": limite,
            "criterio": criterio_periodo,
            "ordem": "cronologica_crescente",
            "observacao": (
                "A variação representa a diferença entre "
                "patrimônios dos períodos disponíveis. "
                "Não representa lucro realizado e pode "
                "ser influenciada por depósitos, retiradas "
                "e outras movimentações. Quando houver "
                "períodos sem snapshots, a comparação será "
                "feita com o período disponível anterior."
            ),
            "historico": historico,
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar a evolução periódica.",
        )


@roteador.get("/resumo-diario")
def consultar_resumo_diario(
    data_referencia: date | None = None,
):
    """
    Consulta o resumo financeiro diário de todas as contas.

    Utiliza o primeiro e o último snapshot coletados no dia,
    considerando o fuso horário de São Paulo.

    As variações representam diferenças entre snapshots.
    Não representam lucro realizado.
    """
    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    try:
        with mecanismo.connect() as conexao:
            if data_referencia is None:
                data_referencia = conexao.execute(
                    text("""
                        SELECT (
                            CURRENT_TIMESTAMP AT TIME ZONE
                            'America/Sao_Paulo'
                        )::date
                    """)
                ).scalar_one()

            registros = conexao.execute(
                text("""
                    WITH primeiro_snapshot AS (
                        SELECT DISTINCT ON (s.conta_id)
                            s.conta_id,
                            s.id AS snapshot_id,
                            s.coletado_em,
                            s.moeda,
                            s.saldo,
                            s.patrimonio
                        FROM forex.snapshots_contas s
                        WHERE DATE(
                            s.coletado_em AT TIME ZONE
                            'America/Sao_Paulo'
                        ) = :data_referencia
                        ORDER BY
                            s.conta_id,
                            s.coletado_em ASC,
                            s.id ASC
                    ),
                    ultimo_snapshot AS (
                        SELECT DISTINCT ON (s.conta_id)
                            s.conta_id,
                            s.id AS snapshot_id,
                            s.coletado_em,
                            s.moeda,
                            s.saldo,
                            s.patrimonio,
                            s.lucro_flutuante
                        FROM forex.snapshots_contas s
                        WHERE DATE(
                            s.coletado_em AT TIME ZONE
                            'America/Sao_Paulo'
                        ) = :data_referencia
                        ORDER BY
                            s.conta_id,
                            s.coletado_em DESC,
                            s.id DESC
                    )
                    SELECT
                        a.id AS conta_id,
                        a.nome_exibicao,
                        a.numero_conta,
                        a.plataforma,
                        a.tipo_conta,
                        a.fator_escala,
                        c.nome AS corretora,

                        primeiro.moeda AS moeda_inicial,
                        primeiro.saldo AS saldo_inicial,
                        primeiro.patrimonio AS patrimonio_inicial,
                        primeiro.coletado_em AS primeiro_snapshot,

                        ultimo.moeda AS moeda_final,
                        ultimo.saldo AS saldo_final,
                        ultimo.patrimonio AS patrimonio_final,
                        ultimo.lucro_flutuante AS lucro_flutuante_final,
                        ultimo.coletado_em AS ultimo_snapshot

                    FROM primeiro_snapshot primeiro
                    JOIN ultimo_snapshot ultimo
                        ON ultimo.conta_id = primeiro.conta_id
                    JOIN forex.contas a
                        ON a.id = primeiro.conta_id
                    JOIN forex.corretoras c
                        ON c.id = a.corretora_id
                    ORDER BY
                        c.nome,
                        a.nome_exibicao,
                        a.numero_conta
                """),
                {
                    "data_referencia": data_referencia,
                },
            ).mappings().all()

        contas = []

        for registro in registros:
            conta = dict(registro)
            fator_escala = obter_fator_escala(
                conta["fator_escala"]
            )

            moeda_inicial = (
                (conta.get("moeda_inicial") or "").strip().upper()
            )
            moeda_final = (
                (conta.get("moeda_final") or "").strip().upper()
            )

            saldo_inicial = converter_valor(
                conta.get("saldo_inicial"),
                fator_escala,
            )
            saldo_final = converter_valor(
                conta.get("saldo_final"),
                fator_escala,
            )
            patrimonio_inicial = converter_valor(
                conta.get("patrimonio_inicial"),
                fator_escala,
            )
            patrimonio_final = converter_valor(
                conta.get("patrimonio_final"),
                fator_escala,
            )
            lucro_flutuante_final = converter_valor(
                conta.get("lucro_flutuante_final"),
                fator_escala,
            )

            moedas_compativeis = (
                bool(moeda_inicial)
                and moeda_inicial == moeda_final
            )

            variacao_saldo = None
            variacao_patrimonio = None

            if moedas_compativeis:
                if (
                    saldo_inicial is not None
                    and saldo_final is not None
                ):
                    variacao_saldo = (
                        saldo_final - saldo_inicial
                    )

                if (
                    patrimonio_inicial is not None
                    and patrimonio_final is not None
                ):
                    variacao_patrimonio = (
                        patrimonio_final - patrimonio_inicial
                    )

            for campo in (
                "primeiro_snapshot",
                "ultimo_snapshot",
            ):
                valor = conta.get(campo)
                if valor is not None:
                    conta[campo] = valor.isoformat()

            contas.append({
                "conta_id": conta["conta_id"],
                "nome_exibicao": conta["nome_exibicao"],
                "numero_conta": conta["numero_conta"],
                "corretora": conta["corretora"],
                "plataforma": conta["plataforma"],
                "tipo_conta": conta["tipo_conta"],
                "fator_escala": float(fator_escala),
                "moeda_inicial": moeda_inicial or None,
                "moeda_final": moeda_final or None,
                "saldo_inicial": saldo_inicial,
                "saldo_final": saldo_final,
                "variacao_saldo": variacao_saldo,
                "patrimonio_inicial": patrimonio_inicial,
                "patrimonio_final": patrimonio_final,
                "variacao_patrimonio": variacao_patrimonio,
                "lucro_flutuante_final": lucro_flutuante_final,
                "primeiro_snapshot": conta["primeiro_snapshot"],
                "ultimo_snapshot": conta["ultimo_snapshot"],
                "moedas_compativeis": moedas_compativeis,
            })

        return {
            "status": "sucesso",
            "data_referencia": data_referencia.isoformat(),
            "fuso_horario": FUSO_HORARIO_HISTORICO,
            "quantidade_contas": len(contas),
            "criterio": (
                "variacao_entre_primeiro_e_ultimo_snapshot_do_dia"
            ),
            "observacao": (
                "As variações representam a diferença entre "
                "o primeiro e o último snapshot registrados "
                "na data consultada. Não representam lucro "
                "realizado e podem ser influenciadas por "
                "depósitos, retiradas, créditos, débitos e "
                "variações do lucro flutuante. Quando as "
                "moedas dos snapshots forem diferentes, "
                "as variações financeiras não serão calculadas."
            ),
            "contas": contas,
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar o resumo financeiro diário.",
        )