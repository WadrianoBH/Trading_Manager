import os
from dataclasses import dataclass
from dotenv import load_dotenv

# Carrega o .env da raiz do projeto, independentemente da pasta atual.
PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQUIVO_AMBIENTE = os.path.join(PASTA_PROJETO, ".env")
load_dotenv(ARQUIVO_AMBIENTE)


@dataclass(frozen=True)
class Configuracoes:
    nome_projeto: str = os.getenv("PROJECT_NAME", "Trading Manager")
    versao: str = "0.2.0"
    endereco_host: str = os.getenv("HOST", "127.0.0.1")
    porta: int = int(os.getenv("PORT", "8000"))
    endereco_banco: str = os.getenv("DATABASE_URL", "").strip()


configuracoes = Configuracoes()
settings = configuracoes
