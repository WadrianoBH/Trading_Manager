import hashlib
import hmac
import json
import logging

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import obter_mecanismo_banco


registrador = logging.getLogger(__name__)

roteador = APIRouter(
    prefix="/api/v1",
    tags=["Conectores"],
)

esquema_autenticacao = HTTPBearer(auto_error=False)


TIPOS_EVENTO = Literal[
    "heartbeat",
    "snapshot_conta",
    "ordem_atualizada",
    "negocio_novo",
    "posicao_atualizada",
    "movimentacao_conta",
    "sincronizacao_historico_concluida",
]


class EventoEntrada(BaseModel):
    versao_protocolo: Literal[1]
    identificador_evento: UUID
    tipo_evento: TIPOS_EVENTO
    criado_em_utc: datetime
    identificador_terminal: UUID
    identificador_conta: UUID
    plataforma: Literal["MT4", "MT5"]
    dados: dict[str, Any] = Field(default_factory=dict)
    dados_originais: dict[str, Any] | None = None

    @field_validator("criado_em_utc")
    @classmethod
    def validar_data_com_fuso(cls, valor):
        if valor.tzinfo is None or valor.utcoffset() is None:
            raise ValueError(
                "criado_em_utc deve conter informação de fuso horário."
            )

        return valor.astimezone(timezone.utc)


class SnapshotEntrada(BaseModel):
    versao_protocolo: Literal[1]
    identificador_evento: UUID
    criado_em_utc: datetime
    identificador_terminal: UUID
    identificador_conta: UUID
    plataforma: Literal["MT4", "MT5"]
    dados: dict[str, Any]
    dados_originais: dict[str, Any] | None = None

    @field_validator("criado_em_utc")
    @classmethod
    def validar_data_com_fuso(cls, valor):
        if valor.tzinfo is None or valor.utcoffset() is None:
            raise ValueError(
                "criado_em_utc deve conter informação de fuso horário."
            )

        return valor.astimezone(timezone.utc)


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


def _autenticar_terminal(
    conexao,
    identificador_terminal: UUID,
    identificador_conta: UUID,
    plataforma: str,
    credenciais: HTTPAuthorizationCredentials | None,
):
    # BLOCO 1 — Validar o cabeçalho de autenticação.

    if (
        credenciais is None
        or credenciais.scheme.lower() != "bearer"
        or not credenciais.credentials
    ):
        _nao_autorizado()

    # BLOCO 2 — Calcular o hash do token recebido.

    hash_recebido = hashlib.sha256(
        credenciais.credentials.encode("utf-8")
    ).hexdigest()

    # BLOCO 3 — Localizar o terminal e sua conta vinculada.

    terminal = conexao.execute(
        text("""
            SELECT
                t.id AS terminal_id,
                t.token_hash,
                t.ativo AS terminal_ativo,
                t.token_revogado_em,
                a.id AS conta_id,
                a.identificador AS identificador_conta,
                a.plataforma,
                a.ativa AS conta_ativa
            FROM forex.terminais t
            INNER JOIN forex.contas a
                ON a.id = t.conta_id
            WHERE t.identificador_terminal = :identificador_terminal
        """),
        {
            "identificador_terminal": identificador_terminal,
        },
    ).mappings().first()

    if terminal is None:
        _nao_autorizado()

    # BLOCO 4 — Validar situação, conta e plataforma.

    if (
        not terminal["terminal_ativo"]
        or not terminal["conta_ativa"]
        or terminal["token_revogado_em"] is not None
        or not terminal["token_hash"]
    ):
        _nao_autorizado()

    if (
        str(terminal["identificador_conta"])
        != str(identificador_conta)
    ):
        raise HTTPException(
            status_code=403,
            detail="A conta informada não pertence a este terminal.",
        )

    if terminal["plataforma"] != plataforma:
        raise HTTPException(
            status_code=403,
            detail="A plataforma informada não corresponde à conta.",
        )

    # BLOCO 5 — Comparar os hashes de forma segura.

    if not hmac.compare_digest(
        hash_recebido,
        terminal["token_hash"],
    ):
        _nao_autorizado()

    return terminal


def _registrar_comunicacao_terminal(conexao, terminal_id: int):
    """
    Atualiza a presença do terminal após autenticação válida.

    A comunicação é independente do registro financeiro: eventos duplicados
    também comprovam que o terminal está comunicando com o servidor.
    """
    conexao.execute(
        text("""
            UPDATE forex.terminais
            SET ultima_comunicacao = NOW()
            WHERE id = :terminal_id
        """),
        {"terminal_id": terminal_id},
    )


def _registrar_evento(
    conexao,
    terminal_id: int,
    evento: EventoEntrada | SnapshotEntrada,
    payload: dict,
    processado: bool = False,
):
    resultado = conexao.execute(
        text("""
            INSERT INTO forex.eventos_recebidos (
                terminal_id,
                identificador_evento,
                tipo_evento,
                recebido_em,
                processado,
                payload,
                versao_payload,
                processado_em
            )
            VALUES (
                :terminal_id,
                :identificador_evento,
                :tipo_evento,
                NOW(),
                :processado,
                CAST(:payload AS jsonb),
                :versao_payload,
                CASE WHEN :processado THEN NOW() ELSE NULL END
            )
            ON CONFLICT (
                terminal_id,
                identificador_evento
            )
            DO NOTHING
            RETURNING id
        """),
        {
            "terminal_id": terminal_id,
            "identificador_evento": evento.identificador_evento,
            "tipo_evento": (
                evento.tipo_evento
                if isinstance(evento, EventoEntrada)
                else "snapshot_conta"
            ),
            "processado": processado,
            "payload": json.dumps(
                payload,
                ensure_ascii=False,
            ),
            "versao_payload": evento.versao_protocolo,
        },
    )

    return resultado.scalar_one_or_none()


def _decimal_obrigatorio(dados: dict, campo: str) -> Decimal:
    valor = dados.get(campo)

    if valor is None or isinstance(valor, bool):
        raise HTTPException(
            status_code=422,
            detail=f"O campo '{campo}' é obrigatório e deve ser numérico.",
        )

    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        raise HTTPException(
            status_code=422,
            detail=f"O campo '{campo}' deve ser numérico.",
        )

    if not numero.is_finite():
        raise HTTPException(
            status_code=422,
            detail=f"O campo '{campo}' deve ser um número finito.",
        )

    return numero


def _decimal_opcional(dados: dict, campo: str):
    valor = dados.get(campo)

    if valor is None:
        return None

    if isinstance(valor, bool):
        raise HTTPException(
            status_code=422,
            detail=f"O campo '{campo}' deve ser numérico.",
        )

    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        raise HTTPException(
            status_code=422,
            detail=f"O campo '{campo}' deve ser numérico.",
        )

    if not numero.is_finite():
        raise HTTPException(
            status_code=422,
            detail=f"O campo '{campo}' deve ser um número finito.",
        )

    return numero


@roteador.post("/eventos", status_code=202)
def receber_evento(
    evento: EventoEntrada,
    credenciais: HTTPAuthorizationCredentials = Depends(
        esquema_autenticacao
    ),
):
    mecanismo = _conexao()
    payload = evento.model_dump(mode="json")

    try:
        with mecanismo.begin() as conexao:
            terminal = _autenticar_terminal(
                conexao,
                evento.identificador_terminal,
                evento.identificador_conta,
                evento.plataforma,
                credenciais,
            )

            # Comunicação autenticada conta mesmo quando o evento é duplicado.
            _registrar_comunicacao_terminal(
                conexao,
                terminal["terminal_id"],
            )

            evento_id = _registrar_evento(
                conexao,
                terminal["terminal_id"],
                evento,
                payload,
            )

            if evento_id is None:
                return {
                    "status": "duplicado",
                    "mensagem": "Este evento já foi recebido anteriormente.",
                    "identificador_evento": str(
                        evento.identificador_evento
                    ),
                }

        return {
            "status": "recebido",
            "mensagem": "Evento armazenado com sucesso.",
            "identificador_evento": str(
                evento.identificador_evento
            ),
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        registrador.exception(
            "Erro ao receber evento %s.",
            evento.identificador_evento,
        )

        raise HTTPException(
            status_code=500,
            detail="Não foi possível armazenar o evento.",
        )


@roteador.post("/snapshots/conta")
def receber_snapshot(
    snapshot: SnapshotEntrada,
    credenciais: HTTPAuthorizationCredentials = Depends(
        esquema_autenticacao
    ),
):
    mecanismo = _conexao()
    payload = snapshot.model_dump(mode="json")

    # BLOCO 1 — Validar os dados financeiros recebidos.

    moeda = str(snapshot.dados.get("moeda", "")).upper().strip()

    if len(moeda) != 3 or not moeda.isalpha():
        raise HTTPException(
            status_code=422,
            detail="Informe uma moeda válida com três letras.",
        )

    saldo = _decimal_obrigatorio(snapshot.dados, "saldo")
    patrimonio = _decimal_obrigatorio(
        snapshot.dados,
        "patrimonio",
    )

    margem = _decimal_opcional(snapshot.dados, "margem")
    margem_livre = _decimal_opcional(
        snapshot.dados,
        "margem_livre",
    )
    nivel_margem = _decimal_opcional(
        snapshot.dados,
        "nivel_margem",
    )
    lucro_flutuante = _decimal_opcional(
        snapshot.dados,
        "lucro_flutuante",
    )

    try:
        with mecanismo.begin() as conexao:
            # BLOCO 2 — Autenticar o terminal e validar a conta.

            terminal = _autenticar_terminal(
                conexao,
                snapshot.identificador_terminal,
                snapshot.identificador_conta,
                snapshot.plataforma,
                credenciais,
            )

            # Atualiza a comunicação mesmo quando o snapshot for duplicado.
            # O histórico financeiro não é alterado neste procedimento.
            _registrar_comunicacao_terminal(
                conexao,
                terminal["terminal_id"],
            )

            # BLOCO 3 — Registrar o evento para garantir idempotência.

            evento_id = _registrar_evento(
                conexao,
                terminal["terminal_id"],
                snapshot,
                payload,
                processado=True,
            )

            if evento_id is None:
                return {
                    "status": "duplicado",
                    "mensagem": "Este snapshot já foi recebido anteriormente.",
                    "identificador_evento": str(
                        snapshot.identificador_evento
                    ),
                }

            # BLOCO 4 — Gravar o snapshot financeiro.

            conexao.execute(
                text("""
                    INSERT INTO forex.snapshots_contas (
                        conta_id,
                        terminal_id,
                        coletado_em,
                        moeda,
                        saldo,
                        patrimonio,
                        margem,
                        margem_livre,
                        nivel_margem,
                        lucro_flutuante,
                        payload_original,
                        recebido_em
                    )
                    VALUES (
                        :conta_id,
                        :terminal_id,
                        :coletado_em,
                        :moeda,
                        :saldo,
                        :patrimonio,
                        :margem,
                        :margem_livre,
                        :nivel_margem,
                        :lucro_flutuante,
                        CAST(:payload_original AS jsonb),
                        NOW()
                    )
                """),
                {
                    "conta_id": terminal["conta_id"],
                    "terminal_id": terminal["terminal_id"],
                    "coletado_em": snapshot.criado_em_utc,
                    "moeda": moeda,
                    "saldo": saldo,
                    "patrimonio": patrimonio,
                    "margem": margem,
                    "margem_livre": margem_livre,
                    "nivel_margem": nivel_margem,
                    "lucro_flutuante": lucro_flutuante,
                    "payload_original": json.dumps(
                        payload,
                        ensure_ascii=False,
                    ),
                },
            )

        return {
            "status": "recebido",
            "mensagem": "Snapshot da conta armazenado com sucesso.",
            "identificador_evento": str(
                snapshot.identificador_evento
            ),
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        registrador.exception(
            "Erro ao receber snapshot da conta %s.",
            snapshot.identificador_conta,
        )

        raise HTTPException(
            status_code=500,
            detail="Não foi possível armazenar o snapshot.",
        )