
import logging
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import configuracoes
from app.database import verificar_banco_de_dados

from app.rotas.cadastros import roteador as roteador_cadastros
from app.rotas.terminais import roteador as roteador_terminais
from app.rotas.conectores import roteador as roteador_conectores
from app.rotas.painel import roteador as roteador_painel

from app.rotas.historico_financeiro import (
    roteador as roteador_historico_financeiro,
)

from app.rotas.resultado_financeiro import (
    roteador as roteador_resultado_financeiro,
)

from app.rotas.importacoes import (
    roteador as roteador_importacoes,
)

from app.rotas.leitura_relatorios import (
    roteador as roteador_leitura_relatorios,
)

from app.rotas.importacao_csv_generica import (
    roteador as roteador_importacao_csv_generica,
)


PASTA_APLICACAO = Path(__file__).resolve().parent
PASTA_ESTATICA = PASTA_APLICACAO / "app" / "static"
PASTA_MODELOS = PASTA_APLICACAO / "app" / "templates"

registrador = logging.getLogger(__name__)


@asynccontextmanager
async def ciclo_de_vida(aplicacao: FastAPI):
    registrador.info(
        "Iniciando %s versão %s",
        configuracoes.nome_projeto,
        configuracoes.versao,
    )
    yield
    registrador.info("Encerrando %s", configuracoes.nome_projeto)


aplicacao = FastAPI(
    title=configuracoes.nome_projeto,
    version="0.2.0",
    description="Centralizador de contas Forex MT4/MT5 e, futuramente, B3.",
    lifespan=ciclo_de_vida,
)


# BLOCO 1 — Arquivos estáticos e modelos HTML.

aplicacao.mount(
    "/static",
    StaticFiles(directory=str(PASTA_ESTATICA)),
    name="static",
)

modelos = Jinja2Templates(directory=str(PASTA_MODELOS))


# BLOCO 2 — Registro das rotas da aplicação.

aplicacao.include_router(roteador_cadastros)
aplicacao.include_router(roteador_terminais)
aplicacao.include_router(roteador_conectores)
aplicacao.include_router(roteador_painel)
aplicacao.include_router(roteador_historico_financeiro)
aplicacao.include_router(roteador_resultado_financeiro)
aplicacao.include_router(roteador_importacoes)
aplicacao.include_router(roteador_leitura_relatorios)
aplicacao.include_router(roteador_importacao_csv_generica)


# BLOCO 3 — Página principal.

@aplicacao.get("/", include_in_schema=False)
def painel_principal(requisicao: Request):
    return modelos.TemplateResponse(
        request=requisicao,
        name="index.html",
        context={
            "project_name": configuracoes.nome_projeto,
            "version": "0.2.0",
        },
    )


# BLOCO 4 — Página de cadastros.

@aplicacao.get("/cadastros", include_in_schema=False)
def pagina_cadastros(requisicao: Request):
    return modelos.TemplateResponse(
        request=requisicao,
        name="cadastros.html",
        context={
            "project_name": configuracoes.nome_projeto,
            "version": "0.2.0",
        },
    )


# BLOCO 5 — Verificação do sistema.

@aplicacao.get("/api/health", tags=["Sistema"])
def estado_do_sistema():
    return {
        "status": "online",
        "aplicacao": configuracoes.nome_projeto,
        "versao": "0.2.0",
        "banco_de_dados": verificar_banco_de_dados(),
    }


app = aplicacao
