
# -*- coding: utf-8 -*-
"""
Recebe relatórios HTML do MetaTrader 4 e 5 pelo dashboard
e devolve os dados reconhecidos para pré-visualização e CSV.

A leitura é feita diretamente em memória.
Não grava nem altera dados no PostgreSQL.
"""

from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from ferramentas.leitor_relatorio_metatrader import processar_conteudo
from app.servicos.conversor_historico import converter_para_modelo


roteador = APIRouter(
    prefix="/api/leitura-relatorios",
    tags=["Leitura de relatórios"],
)


@roteador.post("/analisar")
async def analisar_relatorio(
    arquivo: UploadFile = File(...),
):
    nome_arquivo = Path(
        arquivo.filename or "relatorio.html"
    ).name

    extensao = Path(nome_arquivo).suffix.lower()

    if extensao not in {".html", ".htm"}:
        raise HTTPException(
            status_code=400,
            detail="Selecione um relatório HTML do MetaTrader.",
        )

    conteudo = await arquivo.read()

    if not conteudo:
        raise HTTPException(
            status_code=400,
            detail="O arquivo selecionado está vazio.",
        )

    try:
        resultado = processar_conteudo(
            conteudo=conteudo,
            nome_arquivo=nome_arquivo,
        )

        conversao = converter_para_modelo(resultado)

        return {
            "sucesso": True,
            "arquivo": nome_arquivo,
            "plataforma": resultado.get("plataforma"),
            "resultado": resultado,
            "conversao": conversao,
        }

    except ValueError as erro:
        raise HTTPException(
            status_code=400,
            detail=str(erro),
        ) from erro

    except Exception as erro:
        raise HTTPException(
            status_code=422,
            detail=f"Não foi possível analisar o relatório: {erro}",
        ) from erro
