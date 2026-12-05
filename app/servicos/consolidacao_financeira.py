
"""
Consolidação do resultado financeiro das operações fechadas.

Fonte principal:
    forex.operacoes

As tabelas antigas de lotes não são utilizadas para calcular
o resultado financeiro.

Movimentações, negócios e ordens não são somados às operações.

Diagnóstico:
    Identifica campos financeiros ausentes sem alterar os registros.
    Separa campos essenciais de campos complementares.
    Campos ausentes continuam tratados como zero nos cálculos,
    preservando o comportamento financeiro anterior.
"""

from decimal import Decimal, InvalidOperation

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import obter_mecanismo_banco


VERSAO_SERVICO = "0.4.0"

FATORES_CONVERSAO_USD = {
    "USD": Decimal("1"),
    "USC": Decimal("0.01"),
}

CAMPOS_FINANCEIROS = (
    "lucro",
    "comissao",
    "swap",
    "taxas",
)

CAMPOS_ESSENCIAIS = (
    "lucro",
    "comissao",
    "swap",
)

CAMPOS_COMPLEMENTARES = (
    "taxas",
)


def _decimal(valor):
    """Converte valores numéricos preservando a precisão decimal."""

    if valor is None:
        return Decimal("0")

    try:
        numero = Decimal(str(valor))

        if not numero.is_finite():
            return Decimal("0")

        return numero

    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0")


def _fator_escala(valor):
    """Obtém o fator de escala cadastrado para a conta."""

    fator = _decimal(valor)

    if fator <= 0:
        return Decimal("1")

    return fator


def _moeda_operacao(moeda_operacao, moeda_conta):
    """Determina a moeda de referência da operação."""

    return (
        str(moeda_operacao or "").strip().upper()
        or str(moeda_conta or "").strip().upper()
        or "N/D"
    )


def _converter_para_usd(valor, moeda):
    """Converte somente moedas com fator conhecido."""

    fator = FATORES_CONVERSAO_USD.get(
        str(moeda or "").strip().upper()
    )

    if fator is None:
        return None

    return valor * fator


def _numero_json(valor):
    """Prepara Decimal para resposta JSON."""

    if valor is None:
        return None

    return float(valor)


def _data_json(valor):
    """Prepara datas para resposta JSON."""

    if valor is None:
        return None

    return valor.isoformat()


def _novo_diagnostico():
    """Cria os contadores de qualidade dos dados financeiros."""

    return {
        # Indicadores gerais, mantidos por compatibilidade.
        "operacoes_com_algum_campo_ausente": 0,
        "operacoes_com_todos_campos_preenchidos": 0,
        "operacoes_com_todos_campos_ausentes": 0,

        # Indicadores dos campos essenciais.
        "operacoes_com_dados_essenciais_ausentes": 0,
        "operacoes_com_dados_essenciais_preenchidos": 0,

        # Indicadores dos campos complementares.
        "operacoes_com_dados_complementares_ausentes": 0,
        "operacoes_com_dados_complementares_preenchidos": 0,

        # Ausências individuais.
        "campos_ausentes": {
            campo: 0
            for campo in CAMPOS_FINANCEIROS
        },

        "campos_essenciais_ausentes": {
            campo: 0
            for campo in CAMPOS_ESSENCIAIS
        },

        "campos_complementares_ausentes": {
            campo: 0
            for campo in CAMPOS_COMPLEMENTARES
        },
    }


def _diagnosticar_operacao(registro):
    """
    Identifica campos financeiros ausentes em uma operação.

    Retorna os nomes dos campos que estão com NULL.

    Valores iguais a zero são considerados preenchidos.
    """

    return [
        campo
        for campo in CAMPOS_FINANCEIROS
        if registro[campo] is None
    ]


def _atualizar_diagnostico(diagnostico, campos_ausentes):
    """Atualiza os indicadores gerais e separados por importância."""

    ausentes_essenciais = [
        campo
        for campo in CAMPOS_ESSENCIAIS
        if campo in campos_ausentes
    ]

    ausentes_complementares = [
        campo
        for campo in CAMPOS_COMPLEMENTARES
        if campo in campos_ausentes
    ]

    # Diagnóstico geral.
    if campos_ausentes:
        diagnostico["operacoes_com_algum_campo_ausente"] += 1
    else:
        diagnostico["operacoes_com_todos_campos_preenchidos"] += 1

    if len(campos_ausentes) == len(CAMPOS_FINANCEIROS):
        diagnostico["operacoes_com_todos_campos_ausentes"] += 1

    # Diagnóstico dos campos essenciais.
    if ausentes_essenciais:
        diagnostico["operacoes_com_dados_essenciais_ausentes"] += 1
    else:
        diagnostico["operacoes_com_dados_essenciais_preenchidos"] += 1

    # Diagnóstico dos campos complementares.
    if ausentes_complementares:
        diagnostico["operacoes_com_dados_complementares_ausentes"] += 1
    else:
        diagnostico["operacoes_com_dados_complementares_preenchidos"] += 1

    # Contagem individual de todos os campos.
    for campo in campos_ausentes:
        diagnostico["campos_ausentes"][campo] += 1

    # Contagem individual dos campos essenciais.
    for campo in ausentes_essenciais:
        diagnostico["campos_essenciais_ausentes"][campo] += 1

    # Contagem individual dos campos complementares.
    for campo in ausentes_complementares:
        diagnostico["campos_complementares_ausentes"][campo] += 1


def obter_resultado_financeiro():
    """
    Consulta diretamente as operações fechadas.

    Resultado líquido:
        lucro + comissão + swap + taxas

    Os sinais originais dos custos são preservados.

    Campos financeiros NULL:
        São contabilizados no diagnóstico.
        Continuam tratados como zero no cálculo financeiro.
    """

    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise RuntimeError(
            "Banco de dados não configurado."
        )

    try:
        with mecanismo.connect() as conexao:

            registros = conexao.execute(
                text("""
                    SELECT
                        o.id AS operacao_id,
                        o.conta_id,
                        o.fechada_em,
                        o.moeda AS moeda_operacao,

                        o.lucro,
                        o.comissao,
                        o.swap,
                        o.taxas,

                        a.nome_exibicao,
                        a.numero_conta,
                        a.plataforma,
                        a.moeda AS moeda_cadastrada,
                        a.fator_escala,

                        c.nome AS corretora

                    FROM forex.operacoes o

                    JOIN forex.contas a
                        ON a.id = o.conta_id

                    JOIN forex.corretoras c
                        ON c.id = a.corretora_id

                    WHERE o.fechada_em IS NOT NULL

                    ORDER BY
                        o.fechada_em DESC,
                        o.id DESC
                """)
            ).mappings().all()

    except SQLAlchemyError as erro:
        raise RuntimeError(
            "Não foi possível consultar as operações financeiras."
        ) from erro

    grupos = {}

    moedas_encontradas = set()
    contas_encontradas = set()

    totais_por_moeda = {}

    diagnostico_geral = _novo_diagnostico()

    for registro in registros:

        conta_id = int(registro["conta_id"])

        moeda = _moeda_operacao(
            registro["moeda_operacao"],
            registro["moeda_cadastrada"],
        )

        fator = _fator_escala(
            registro["fator_escala"]
        )

        moedas_encontradas.add(moeda)
        contas_encontradas.add(conta_id)

        chave = (conta_id, moeda)

        if chave not in grupos:

            grupos[chave] = {
                "conta_id": conta_id,
                "conta": (
                    registro["nome_exibicao"]
                    or registro["corretora"]
                    or f"Conta {conta_id}"
                ),
                "numero_conta": registro["numero_conta"],
                "corretora": registro["corretora"],
                "plataforma": registro["plataforma"],
                "moeda": moeda,

                "quantidade_operacoes": 0,

                "resultado_bruto": Decimal("0"),
                "comissoes": Decimal("0"),
                "swap": Decimal("0"),
                "taxas": Decimal("0"),
                "resultado_liquido": Decimal("0"),

                "resultado_liquido_usd": Decimal("0"),

                "primeira_operacao": None,
                "ultima_operacao": None,

                # Mantido por compatibilidade.
                # Conta qualquer campo financeiro ausente.
                "registros_com_dados_ausentes": 0,

                "diagnostico_dados_financeiros": _novo_diagnostico(),
            }

        grupo = grupos[chave]

        # Diagnóstico dos campos ausentes.
        campos_ausentes = _diagnosticar_operacao(registro)

        _atualizar_diagnostico(
            diagnostico_geral,
            campos_ausentes,
        )

        _atualizar_diagnostico(
            grupo["diagnostico_dados_financeiros"],
            campos_ausentes,
        )

        # Conversão financeira preservada.
        # NULL continua sendo considerado zero no cálculo.
        valores = {}

        for campo in CAMPOS_FINANCEIROS:

            valor_original = registro[campo]

            valores[campo] = (
                _decimal(valor_original) * fator
            )

        resultado_liquido = (
            valores["lucro"]
            + valores["comissao"]
            + valores["swap"]
            + valores["taxas"]
        )

        grupo["quantidade_operacoes"] += 1

        grupo["resultado_bruto"] += valores["lucro"]
        grupo["comissoes"] += valores["comissao"]
        grupo["swap"] += valores["swap"]
        grupo["taxas"] += valores["taxas"]

        grupo["resultado_liquido"] += resultado_liquido

        equivalente_usd = _converter_para_usd(
            resultado_liquido,
            moeda,
        )

        if equivalente_usd is not None:
            grupo["resultado_liquido_usd"] += equivalente_usd

        if campos_ausentes:
            grupo["registros_com_dados_ausentes"] += 1

        data_operacao = registro["fechada_em"]

        if data_operacao is not None:

            if (
                grupo["primeira_operacao"] is None
                or data_operacao < grupo["primeira_operacao"]
            ):
                grupo["primeira_operacao"] = data_operacao

            if (
                grupo["ultima_operacao"] is None
                or data_operacao > grupo["ultima_operacao"]
            ):
                grupo["ultima_operacao"] = data_operacao

        if moeda not in totais_por_moeda:

            totais_por_moeda[moeda] = {
                "moeda": moeda,
                "quantidade_operacoes": 0,
                "resultado_bruto": Decimal("0"),
                "comissoes": Decimal("0"),
                "swap": Decimal("0"),
                "taxas": Decimal("0"),
                "resultado_liquido": Decimal("0"),
                "resultado_liquido_usd": Decimal("0"),
            }

        total_moeda = totais_por_moeda[moeda]

        total_moeda["quantidade_operacoes"] += 1

        total_moeda["resultado_bruto"] += valores["lucro"]
        total_moeda["comissoes"] += valores["comissao"]
        total_moeda["swap"] += valores["swap"]
        total_moeda["taxas"] += valores["taxas"]
        total_moeda["resultado_liquido"] += resultado_liquido

        if equivalente_usd is not None:
            total_moeda["resultado_liquido_usd"] += equivalente_usd

    resultados_por_conta = []

    for grupo in grupos.values():

        moeda = grupo["moeda"]

        grupo["resultado_liquido_usd"] = (
            _converter_para_usd(
                grupo["resultado_liquido"],
                moeda,
            )
        )

        resultados_por_conta.append({
            **{
                campo: grupo[campo]
                for campo in (
                    "conta_id",
                    "conta",
                    "numero_conta",
                    "corretora",
                    "plataforma",
                    "moeda",
                    "quantidade_operacoes",
                    "registros_com_dados_ausentes",
                )
            },

            "resultado_bruto": _numero_json(
                grupo["resultado_bruto"]
            ),

            "comissoes": _numero_json(
                grupo["comissoes"]
            ),

            "swap": _numero_json(
                grupo["swap"]
            ),

            "taxas": _numero_json(
                grupo["taxas"]
            ),

            "resultado_liquido": _numero_json(
                grupo["resultado_liquido"]
            ),

            "resultado_liquido_usd": _numero_json(
                grupo["resultado_liquido_usd"]
            ),

            "primeira_operacao": _data_json(
                grupo["primeira_operacao"]
            ),

            "ultima_operacao": _data_json(
                grupo["ultima_operacao"]
            ),

            "diagnostico_dados_financeiros": (
                grupo["diagnostico_dados_financeiros"]
            ),
        })

    resultados_por_conta.sort(
        key=lambda item: (
            item["corretora"] or "",
            item["conta"] or "",
            item["moeda"] or "",
        )
    )

    quantidade_operacoes = len(registros)

    quantidade_moedas = len(moedas_encontradas)

    consolidacao_usd_completa = all(
        moeda in FATORES_CONVERSAO_USD
        for moeda in moedas_encontradas
    )

    moeda_principal = None

    resultado_bruto = None
    comissoes = None
    swap = None
    taxas = None
    resultado_liquido = None
    resultado_liquido_usd = None

    if quantidade_operacoes == 0:

        moeda_principal = "USD"

        resultado_bruto = Decimal("0")
        comissoes = Decimal("0")
        swap = Decimal("0")
        taxas = Decimal("0")
        resultado_liquido = Decimal("0")
        resultado_liquido_usd = Decimal("0")

        consolidacao_usd_completa = True

    elif consolidacao_usd_completa:

        moeda_principal = "USD"

        resultado_bruto = Decimal("0")
        comissoes = Decimal("0")
        swap = Decimal("0")
        taxas = Decimal("0")
        resultado_liquido = Decimal("0")
        resultado_liquido_usd = Decimal("0")

        for moeda, total in totais_por_moeda.items():

            fator = FATORES_CONVERSAO_USD[moeda]

            resultado_bruto += (
                total["resultado_bruto"] * fator
            )

            comissoes += (
                total["comissoes"] * fator
            )

            swap += (
                total["swap"] * fator
            )

            taxas += (
                total["taxas"] * fator
            )

            resultado_liquido += (
                total["resultado_liquido"] * fator
            )

        resultado_liquido_usd = resultado_liquido

    elif quantidade_moedas == 1:

        moeda_principal = next(iter(moedas_encontradas))

        total = totais_por_moeda[moeda_principal]

        resultado_bruto = total["resultado_bruto"]
        comissoes = total["comissoes"]
        swap = total["swap"]
        taxas = total["taxas"]
        resultado_liquido = total["resultado_liquido"]

    quantidade_registros_incompletos = (
        diagnostico_geral["operacoes_com_algum_campo_ausente"]
    )

    return {
        "versao_servico": VERSAO_SERVICO,

        "quantidade_operacoes": quantidade_operacoes,
        "quantidade_contas": len(contas_encontradas),

        "quantidade_moedas": quantidade_moedas,
        "moedas": sorted(moedas_encontradas),

        "moeda_principal": moeda_principal,

        "resultado_bruto": _numero_json(
            resultado_bruto
        ),

        "comissoes": _numero_json(
            comissoes
        ),

        "swap": _numero_json(
            swap
        ),

        "taxas": _numero_json(
            taxas
        ),

        "resultado_liquido": _numero_json(
            resultado_liquido
        ),

        "resultado_liquido_usd": _numero_json(
            resultado_liquido_usd
        ),

        "consolidacao_usd_completa": (
            consolidacao_usd_completa
        ),

        # Campo antigo preservado por compatibilidade.
        # Para avaliar a qualidade essencial, use o novo diagnóstico.
        "registros_com_dados_ausentes": (
            quantidade_registros_incompletos
        ),

        "diagnostico_dados_financeiros": (
            diagnostico_geral
        ),

        "resultados_por_conta": resultados_por_conta,

        "resultados_por_moeda": [
            {
                "moeda": total["moeda"],
                "quantidade_operacoes": total["quantidade_operacoes"],
                "resultado_bruto": _numero_json(
                    total["resultado_bruto"]
                ),
                "comissoes": _numero_json(
                    total["comissoes"]
                ),
                "swap": _numero_json(
                    total["swap"]
                ),
                "taxas": _numero_json(
                    total["taxas"]
                ),
                "resultado_liquido": _numero_json(
                    total["resultado_liquido"]
                ),
                "resultado_liquido_usd": _numero_json(
                    _converter_para_usd(
                        total["resultado_liquido"],
                        total["moeda"],
                    )
                ),
            }
            for total in totais_por_moeda.values()
        ],
    }
