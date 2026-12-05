
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import obter_mecanismo_banco


roteador = APIRouter(prefix="/api/painel", tags=["Painel"])

# Considera conectado o terminal que enviou snapshot nos últimos 15 segundos.
INTERVALO_ONLINE_SEGUNDOS = 15

# Moedas que possuem conversão direta conhecida para USD.
FATORES_CONVERSAO_USD = {
    "USD": Decimal("1"),
    "USC": Decimal("0.01"),
}

# Períodos permitidos para consulta do histórico.
# O intervalo de agrupamento controla a quantidade de pontos do gráfico.
PERIODOS_EVOLUCAO = {
    "24h": {
        "intervalo": "24 hours",
        "agrupamento": "5 minutes",
    },
    "7d": {
        "intervalo": "7 days",
        "agrupamento": "30 minutes",
    },
    "30d": {
        "intervalo": "30 days",
        "agrupamento": "2 hours",
    },
    "90d": {
        "intervalo": "90 days",
        "agrupamento": "6 hours",
    },
}


def converter_para_usd(valor, moeda):
    """
    Converte valores financeiros para USD quando a moeda é conhecida.

    USD: mantém o valor.
    USC: divide por 100.
    Outras moedas: retorna None.

    O fator de escala da conta deve ser aplicado antes desta conversão.
    """
    if valor is None:
        return None

    moeda = (moeda or "").strip().upper()
    fator = FATORES_CONVERSAO_USD.get(moeda)

    if fator is None:
        return None

    return float(Decimal(str(valor)) * fator)


def obter_moeda_origem(moeda_snapshot, moeda_cadastrada):
    """
    Usa a moeda informada pelo terminal como referência principal.
    Se não houver informação no snapshot, utiliza o cadastro.
    """
    return (
        (moeda_snapshot or "").strip().upper()
        or (moeda_cadastrada or "").strip().upper()
        or "N/D"
    )


def obter_fator_escala(valor):
    """
    Obtém o fator de escala individual da conta.

    Caso não exista valor informado, utiliza 1 para preservar
    o comportamento financeiro anterior.
    """
    if valor is None:
        return Decimal("1")

    fator = Decimal(str(valor))

    if fator <= 0:
        return Decimal("1")

    return fator


def aplicar_fator_escala(valor, fator):
    """
    Aplica o fator de escala ao valor recebido no snapshot.
    """
    if valor is None:
        return None

    return Decimal(str(valor)) * fator


# ============================================================
# EVOLUÇÃO PATRIMONIAL
# ============================================================

@roteador.get("/evolucao")
def obter_evolucao_patrimonial(periodo: str = "7d"):
    """
    Consulta o histórico de saldo, patrimônio e resultado flutuante.

    Os snapshots são agrupados por intervalo de tempo.
    Para cada conta e intervalo, utiliza o snapshot mais recente.

    Os resultados permanecem separados por moeda.
    O fator de escala individual da conta é aplicado aos valores.

    Períodos disponíveis:
    24h, 7d, 30d e 90d.
    """

    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    periodo = (periodo or "").strip().lower()

    configuracao = PERIODOS_EVOLUCAO.get(periodo)

    if configuracao is None:
        raise HTTPException(
            status_code=400,
            detail=(
                "Período inválido. Utilize 24h, 7d, 30d ou 90d."
            ),
        )

    try:
        with mecanismo.connect() as conexao:
            resultados = conexao.execute(
                text("""
                    WITH snapshots_agrupados AS (
                        SELECT
                            DATE_BIN(
                                CAST(:agrupamento AS INTERVAL),
                                s.coletado_em,
                                TIMESTAMPTZ '2000-01-01 00:00:00+00'
                            ) AS periodo,

                            s.conta_id,

                            COALESCE(
                                NULLIF(UPPER(BTRIM(s.moeda)), ''),
                                NULLIF(UPPER(BTRIM(a.moeda)), ''),
                                'N/D'
                            ) AS moeda,

                            s.saldo * (
                                CASE
                                    WHEN a.fator_escala > 0
                                    THEN a.fator_escala
                                    ELSE 1
                                END
                            ) AS saldo,

                            s.patrimonio * (
                                CASE
                                    WHEN a.fator_escala > 0
                                    THEN a.fator_escala
                                    ELSE 1
                                END
                            ) AS patrimonio,

                            s.lucro_flutuante * (
                                CASE
                                    WHEN a.fator_escala > 0
                                    THEN a.fator_escala
                                    ELSE 1
                                END
                            ) AS lucro_flutuante,

                            ROW_NUMBER() OVER (
                                PARTITION BY
                                    DATE_BIN(
                                        CAST(:agrupamento AS INTERVAL),
                                        s.coletado_em,
                                        TIMESTAMPTZ '2000-01-01 00:00:00+00'
                                    ),
                                    s.conta_id,
                                    COALESCE(
                                        NULLIF(UPPER(BTRIM(s.moeda)), ''),
                                        NULLIF(UPPER(BTRIM(a.moeda)), ''),
                                        'N/D'
                                    )
                                ORDER BY
                                    s.coletado_em DESC,
                                    s.id DESC
                            ) AS posicao

                        FROM forex.snapshots_contas s

                        JOIN forex.contas a
                            ON a.id = s.conta_id

                        WHERE s.coletado_em >=
                            NOW() - CAST(:intervalo AS INTERVAL)

                          AND a.ativa = TRUE
                    ),

                    snapshots_selecionados AS (
                        SELECT
                            periodo,
                            conta_id,
                            moeda,
                            saldo,
                            patrimonio,
                            lucro_flutuante

                        FROM snapshots_agrupados

                        WHERE posicao = 1
                    )

                    SELECT
                        periodo,
                        moeda,

                        SUM(COALESCE(saldo, 0)) AS saldo,

                        SUM(COALESCE(patrimonio, 0)) AS patrimonio,

                        SUM(
                            COALESCE(lucro_flutuante, 0)
                        ) AS lucro_flutuante,

                        COUNT(DISTINCT conta_id) AS quantidade_contas

                    FROM snapshots_selecionados

                    GROUP BY periodo, moeda

                    ORDER BY periodo ASC, moeda ASC
                """),
                {
                    "intervalo": configuracao["intervalo"],
                    "agrupamento": configuracao["agrupamento"],
                },
            ).mappings().all()

        # Organiza os pontos do gráfico por moeda.
        series_por_moeda = {}

        for resultado in resultados:
            moeda = resultado["moeda"] or "N/D"

            if moeda not in series_por_moeda:
                series_por_moeda[moeda] = {
                    "moeda": moeda,
                    "pontos": [],
                }

            series_por_moeda[moeda]["pontos"].append({
                "data": resultado["periodo"].isoformat(),
                "saldo": float(resultado["saldo"] or 0),
                "patrimonio": float(resultado["patrimonio"] or 0),
                "lucro_flutuante": float(
                    resultado["lucro_flutuante"] or 0
                ),
                "quantidade_contas": int(
                    resultado["quantidade_contas"] or 0
                ),
            })

        series = list(series_por_moeda.values())

        quantidade_pontos = sum(
            len(item["pontos"])
            for item in series
        )

        return {
            "status": "sucesso",
            "periodo": periodo,
            "intervalo_agrupamento": configuracao["agrupamento"],
            "atualizado_em": datetime.now(timezone.utc).isoformat(),
            "quantidade_moedas": len(series),
            "quantidade_pontos": quantidade_pontos,
            "series": series,
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar a evolução patrimonial.",
        )


# ============================================================
# RESUMO PRINCIPAL DO PAINEL
# ============================================================

@roteador.get("/resumo")
def obter_resumo_painel():
    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    try:
        with mecanismo.connect() as conexao:
            contas = conexao.execute(
                text("""
                    SELECT
                        a.id AS conta_id,
                        c.nome AS corretora,
                        a.numero_conta,
                        a.nome_exibicao,
                        a.plataforma,
                        a.tipo_conta,
                        a.moeda AS moeda_cadastrada,
                        a.fator_escala,
                        t.id AS terminal_id,
                        t.nome_dispositivo,
                        t.ativo AS terminal_ativo,
                        s.moeda,
                        s.saldo,
                        s.patrimonio,
                        s.lucro_flutuante,
                        s.margem,
                        s.margem_livre,
                        s.nivel_margem,
                        s.recebido_em,
                        CASE
                            WHEN t.ativo = TRUE
                             AND s.recebido_em >= NOW()
                                 - (
                                     :intervalo
                                     * INTERVAL '1 second'
                                 )
                            THEN TRUE
                            ELSE FALSE
                        END AS conectado
                    FROM forex.contas a
                    JOIN forex.corretoras c
                        ON c.id = a.corretora_id
                    LEFT JOIN forex.terminais t
                        ON t.id = (
                            SELECT t2.id
                            FROM forex.terminais t2
                            WHERE t2.conta_id = a.id
                              AND t2.ativo = TRUE
                            ORDER BY t2.id DESC
                            LIMIT 1
                        )
                    LEFT JOIN LATERAL (
                        SELECT
                            s2.moeda,
                            s2.saldo,
                            s2.patrimonio,
                            s2.lucro_flutuante,
                            s2.margem,
                            s2.margem_livre,
                            s2.nivel_margem,
                            s2.recebido_em
                        FROM forex.snapshots_contas s2
                        WHERE s2.conta_id = a.id
                          AND (
                              t.id IS NULL
                              OR s2.terminal_id = t.id
                          )
                        ORDER BY s2.recebido_em DESC, s2.id DESC
                        LIMIT 1
                    ) s ON TRUE
                    WHERE a.ativa = TRUE
                    ORDER BY c.nome, a.numero_conta
                """),
                {
                    "intervalo": INTERVALO_ONLINE_SEGUNDOS,
                },
            ).mappings().all()

            terminais_online = conexao.execute(
                text("""
                    SELECT COUNT(DISTINCT s.terminal_id)
                    FROM forex.snapshots_contas s
                    JOIN forex.terminais t
                        ON t.id = s.terminal_id
                    JOIN forex.contas a
                        ON a.id = s.conta_id
                    WHERE t.ativo = TRUE
                      AND a.ativa = TRUE
                      AND s.recebido_em >= NOW()
                          - (
                              :intervalo
                              * INTERVAL '1 second'
                          )
                """),
                {
                    "intervalo": INTERVALO_ONLINE_SEGUNDOS,
                },
            ).scalar_one()

        lista_contas = [dict(conta) for conta in contas]

        # Organiza os totais pelos valores e moedas de origem,
        # utilizando os valores ajustados pelo fator de escala.
        totais_por_moeda = {}

        # Acumula somente valores cuja conversão para USD é conhecida.
        totais_usd = {
            "moeda": "USD",
            "saldo": Decimal("0"),
            "patrimonio": Decimal("0"),
            "lucro_flutuante": Decimal("0"),
            "contas_convertidas": 0,
            "contas_nao_convertidas": 0,
        }

        campos_financeiros = (
            "saldo",
            "patrimonio",
            "lucro_flutuante",
            "margem",
            "margem_livre",
        )

        for conta in lista_contas:
            moeda = obter_moeda_origem(
                conta["moeda"],
                conta["moeda_cadastrada"],
            )

            conta["moeda_origem"] = moeda

            moeda_cadastrada = (
                (conta["moeda_cadastrada"] or "").strip().upper()
            )

            conta["divergencia_moeda"] = (
                bool(moeda_cadastrada)
                and bool(conta["moeda"])
                and moeda_cadastrada != moeda
            )

            # Obtém o fator individual cadastrado para a conta.
            fator_escala = obter_fator_escala(
                conta["fator_escala"]
            )

            conta["fator_escala"] = float(fator_escala)

            # Preserva os valores originais recebidos pelo snapshot.
            # Os campos financeiros principais passam a representar
            # os valores ajustados pelo fator de escala.
            for campo in campos_financeiros:
                valor_original = conta[campo]

                conta[f"{campo}_original"] = (
                    float(valor_original)
                    if valor_original is not None
                    else None
                )

                conta[campo] = aplicar_fator_escala(
                    valor_original,
                    fator_escala,
                )

            # Agrupa os valores ajustados pela moeda efetiva do snapshot.
            if conta["patrimonio"] is not None:
                if moeda not in totais_por_moeda:
                    totais_por_moeda[moeda] = {
                        "moeda": moeda,
                        "patrimonio": Decimal("0"),
                        "lucro_flutuante": Decimal("0"),
                        "saldo": Decimal("0"),
                    }

                totais_por_moeda[moeda]["patrimonio"] += (
                    conta["patrimonio"] or Decimal("0")
                )

                totais_por_moeda[moeda]["lucro_flutuante"] += (
                    conta["lucro_flutuante"] or Decimal("0")
                )

                totais_por_moeda[moeda]["saldo"] += (
                    conta["saldo"] or Decimal("0")
                )

            # Sem snapshot, não existe valor financeiro para converter.
            if conta["patrimonio"] is None:
                totais_usd["contas_nao_convertidas"] += 1

            else:
                # Converte os valores já ajustados pela escala da conta.
                for campo in campos_financeiros:
                    conta[f"{campo}_usd"] = converter_para_usd(
                        conta[campo],
                        moeda,
                    )

                if moeda in FATORES_CONVERSAO_USD:
                    totais_usd["contas_convertidas"] += 1

                    fator_conversao = FATORES_CONVERSAO_USD[moeda]

                    for campo in (
                        "saldo",
                        "patrimonio",
                        "lucro_flutuante",
                    ):
                        totais_usd[campo] += (
                            conta[campo] or Decimal("0")
                        ) * fator_conversao

                else:
                    totais_usd["contas_nao_convertidas"] += 1

            # Converte os campos financeiros ajustados para JSON.
            for campo in campos_financeiros:
                if conta[campo] is not None:
                    conta[campo] = float(conta[campo])

            # Converte o nível de margem, que é percentual
            # e não deve receber o fator de escala.
            if conta["nivel_margem"] is not None:
                conta["nivel_margem"] = float(
                    conta["nivel_margem"]
                )

            # Converte os valores originais para JSON.
            for campo in campos_financeiros:
                if conta[f"{campo}_original"] is not None:
                    conta[f"{campo}_original"] = float(
                        conta[f"{campo}_original"]
                    )

            # Converte datas para formatos aceitos pelo JSON.
            if conta["recebido_em"] is not None:
                conta["recebido_em"] = conta["recebido_em"].isoformat()

        contas_conectadas = sum(
            1 for conta in lista_contas if conta["conectado"]
        )

        # Converte os totais por moeda para formatos aceitos pelo JSON.
        totais_por_moeda_json = []

        for total in totais_por_moeda.values():
            totais_por_moeda_json.append({
                "moeda": total["moeda"],
                "saldo": float(total["saldo"]),
                "patrimonio": float(total["patrimonio"]),
                "lucro_flutuante": float(total["lucro_flutuante"]),
            })

        totais_usd_json = {
            "moeda": "USD",
            "saldo": float(totais_usd["saldo"]),
            "patrimonio": float(totais_usd["patrimonio"]),
            "lucro_flutuante": float(totais_usd["lucro_flutuante"]),
            "contas_convertidas": totais_usd["contas_convertidas"],
            "contas_nao_convertidas": totais_usd["contas_nao_convertidas"],
        }

        return {
            "status": "sucesso",
            "atualizado_em": datetime.now(timezone.utc).isoformat(),
            "intervalo_online_segundos": INTERVALO_ONLINE_SEGUNDOS,
            "indicadores": {
                "total_contas": len(lista_contas),
                "contas_conectadas": contas_conectadas,
                "terminais_online": int(terminais_online or 0),
            },
            "totais_por_moeda": totais_por_moeda_json,
            "totais_usd": totais_usd_json,
            "contas": lista_contas,
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar os dados do painel.",
        )
