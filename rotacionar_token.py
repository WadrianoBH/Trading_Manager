
import hashlib
import secrets
import sys

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import obter_mecanismo_banco


IDENTIFICADOR_TERMINAL = "bbbb912f-9bd3-45b3-9e03-139edb8a42a8"


def executar():
    print("Iniciando a rotação do token do terminal HFM...")

    # BLOCO 1 — Gerar o novo token.

    token_novo = secrets.token_urlsafe(32)

    hash_novo = hashlib.sha256(
        token_novo.encode("utf-8")
    ).hexdigest()

    # BLOCO 2 — Conectar ao banco de dados.

    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        print("ERRO: Banco de dados não configurado.")
        sys.exit(1)

    try:
        # BLOCO 3 — Substituir o hash do token anterior.

        with mecanismo.begin() as conexao:
            resultado = conexao.execute(
                text("""
                    UPDATE forex.terminais
                    SET
                        token_hash = :token_hash,
                        token_criado_em = NOW(),
                        token_revogado_em = NULL
                    WHERE
                        identificador_terminal = :identificador
                        AND ativo = TRUE
                    RETURNING id
                """),
                {
                    "token_hash": hash_novo,
                    "identificador": IDENTIFICADOR_TERMINAL,
                },
            ).mappings().first()

            if resultado is None:
                raise RuntimeError(
                    "Terminal não encontrado ou inativo."
                )

        # BLOCO 4 — Exibir o token somente após a confirmação
        # da gravação no banco.

        print("\nROTAÇÃO CONCLUÍDA COM SUCESSO!")
        print("Terminal ID:", resultado["id"])
        print("\nNOVO TOKEN:")
        print(token_novo)
        print("\nIMPORTANTE:")
        print("Copie e guarde este token em local seguro.")
        print("Ele não será exibido novamente.")

    except (SQLAlchemyError, RuntimeError):
        print("\nERRO: Não foi possível concluir a rotação.")
        print("O novo token não será exibido.")
        raise


if __name__ == "__main__":
    executar()
