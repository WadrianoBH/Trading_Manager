from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.servicos.consolidacao_financeira import (
    obter_resultado_financeiro,
)


roteador = APIRouter(
    tags=["Resultado Financeiro"],
)


def _consultar_resultado():
    try:
        return obter_resultado_financeiro()

    except RuntimeError as erro:

        causa = erro.__cause__

        detalhe = (
            str(causa)
            if causa is not None
            else str(erro)
        )

        raise HTTPException(
            status_code=500,
            detail=detalhe,
        )


@roteador.get("/api/painel/resultado-financeiro")
def consultar_resultado_financeiro():
    """
    Endereço original da consulta financeira.
    """

    resultado = _consultar_resultado()

    resultado["atualizado_em"] = (
        datetime.now(timezone.utc).isoformat()
    )

    return resultado


@roteador.get("/api/financeiro/resultado-historico")
def consultar_resultado_historico():
    """
    Endereço utilizado pelo app.js.

    Mantém o formato de resposta esperado pelo frontend.
    """

    resultado = _consultar_resultado()

    return {
        "status": "consulta_concluida",
        "resultado": resultado,
        "atualizado_em": (
            datetime.now(timezone.utc).isoformat()
        ),
    }