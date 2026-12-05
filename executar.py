import uvicorn
from app.config import configuracoes


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=configuracoes.endereco_host,
        port=configuracoes.porta,
        reload=True,
    )
