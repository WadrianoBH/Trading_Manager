
import hashlib
import hmac
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import obter_mecanismo_banco


registrador = logging.getLogger(__name__)

roteador = APIRouter(
    prefix="/api/v1/terminais",
    tags=["Conectores"],
)

esquema_autenticacao = HTTPBearer(auto_error=False)


def _conexao():
    mecanismo = obter_mecanismo_banco()

    if mecanismo is None:
        raise HTTPException(
            status_code=503,
            detail="Banco de dados não configurado.",
        )

    return mecanismo


def _nao_autorizado():
    raise HTTPException(
        status_code=401,
        detail="Terminal não autorizado.",
        headers={"WWW-Authenticate": "Bearer"},
    )


@roteador.post("/{identificador_terminal}/heartbeat")
def receber_heartbeat(
    identificador_terminal: UUID,
    credenciais: HTTPAuthorizationCredentials = Depends(
        esquema_autenticacao
    ),
):
    # BLOCO 1 — Verificar o cabeçalho de autenticação.

    if (
        credenciais is None
        or credenciais.scheme.lower() != "bearer"
        or not credenciais.credentials
    ):
        _nao_autorizado()

    # BLOCO 2 — Calcular o hash do token recebido.

    token_recebido = credenciais.credentials

    hash_recebido = hashlib.sha256(
        token_recebido.encode("utf-8")
    ).hexdigest()

    mecanismo = _conexao()

    try:
        # BLOCO 3 — Consultar e validar o terminal.

        with mecanismo.begin() as conexao:
            terminal = conexao.execute(
                text("""
                    SELECT
                        t.id,
                        t.token_hash,
                        t.ativo,
                        t.token_revogado_em,
                        a.ativa AS conta_ativa
                    FROM forex.terminais t
                    INNER JOIN forex.contas a
                        ON a.id = t.conta_id
                    WHERE t.identificador_terminal = :identificador
                """),
                {
                    "identificador": identificador_terminal,
                },
            ).mappings().first()

            if terminal is None:
                _nao_autorizado()

            if (
                not terminal["ativo"]
                or not terminal["conta_ativa"]
                or terminal["token_revogado_em"] is not None
                or not terminal["token_hash"]
            ):
                _nao_autorizado()

            # BLOCO 4 — Comparar os hashes com segurança.

            if not hmac.compare_digest(
                hash_recebido,
                terminal["token_hash"],
            ):
                _nao_autorizado()

            # BLOCO 5 — Atualizar a comunicação do terminal.

            conexao.execute(
                text("""
                    UPDATE forex.terminais
                    SET
                        ultima_comunicacao = NOW(),
                        ultimo_heartbeat_em = NOW()
                    WHERE id = :terminal_id
                """),
                {
                    "terminal_id": terminal["id"],
                },
            )

            # BLOCO 6 — Registrar o heartbeat no histórico.

            conexao.execute(
                text("""
                    INSERT INTO forex.historico_conexoes (
                        terminal_id,
                        evento,
                        ocorrido_em,
                        detalhes
                    )
                    VALUES (
                        :terminal_id,
                        'heartbeat',
                        NOW(),
                        NULL
                    )
                """),
                {
                    "terminal_id": terminal["id"],
                },
            )

        # BLOCO 7 — Retornar a confirmação.

        return {
            "status": "online",
            "mensagem": "Heartbeat recebido com sucesso.",
            "identificador_terminal": str(
                identificador_terminal
            ),
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        registrador.exception(
            "Erro ao processar heartbeat do terminal %s.",
            identificador_terminal,
        )

        raise HTTPException(
            status_code=500,
            detail="Não foi possível processar o heartbeat.",
        )
