
import hashlib
import secrets
import uuid
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database import obter_mecanismo_banco

roteador = APIRouter(prefix="/api/cadastros", tags=["Cadastros"])


def _conexao():
    mecanismo = obter_mecanismo_banco()
    if mecanismo is None:
        raise HTTPException(status_code=503, detail="Banco de dados não configurado.")
    return mecanismo


class CorretoraEntrada(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    pais: Optional[str] = Field(default=None, max_length=80)
    site: Optional[str] = Field(default=None, max_length=255)
    observacoes: Optional[str] = None


class ContaEntrada(BaseModel):
    corretora_id: int = Field(gt=0)
    numero_conta: str = Field(min_length=1, max_length=80)
    nome_exibicao: Optional[str] = Field(default=None, max_length=120)
    plataforma: str
    tipo_conta: str = Field(min_length=1, max_length=40)
    moeda: str = Field(min_length=3, max_length=3)
    alavancagem: Optional[str] = Field(default=None, max_length=20)
    fator_escala: Decimal = Field(
        default=Decimal("1"),
        gt=0,
        max_digits=18,
        decimal_places=8
    )


class ContaEdicao(BaseModel):
    nome_exibicao: Optional[str] = Field(default=None, max_length=120)
    tipo_conta: str = Field(min_length=1, max_length=40)
    moeda: str = Field(min_length=3, max_length=3)
    alavancagem: Optional[str] = Field(default=None, max_length=20)
    fator_escala: Decimal = Field(
        default=Decimal("1"),
        gt=0,
        max_digits=18,
        decimal_places=8
    )


class TerminalEntrada(BaseModel):
    conta_id: int = Field(gt=0)
    nome_dispositivo: str = Field(min_length=1, max_length=120)
    sistema_operacional: Optional[str] = Field(default=None, max_length=40)
    versao_terminal: Optional[str] = Field(default=None, max_length=40)


@roteador.get("/resumo")
def listar_cadastros():
    mecanismo = _conexao()
    try:
        with mecanismo.connect() as conexao:
            corretoras = conexao.execute(text("""
                SELECT id, nome, pais, site, ativa, criada_em
                FROM forex.corretoras ORDER BY nome
            """)).mappings().all()

            contas = conexao.execute(text("""
                SELECT a.id, a.corretora_id, c.nome AS corretora, a.identificador,
                       a.numero_conta, a.nome_exibicao, a.plataforma, a.tipo_conta,
                       a.moeda, a.alavancagem, a.fator_escala, a.ativa
                FROM forex.contas a
                JOIN forex.corretoras c ON c.id = a.corretora_id
                ORDER BY c.nome, a.numero_conta
            """)).mappings().all()

            terminais = conexao.execute(text("""
                SELECT t.id, t.conta_id, a.numero_conta, c.nome AS corretora,
                       t.identificador_terminal, t.nome_dispositivo,
                       t.sistema_operacional, t.versao_terminal, t.ativo,
                       t.ultima_comunicacao, t.criado_em
                FROM forex.terminais t
                JOIN forex.contas a ON a.id = t.conta_id
                JOIN forex.corretoras c ON c.id = a.corretora_id
                ORDER BY t.criado_em DESC
            """)).mappings().all()

        return {
            "corretoras": [dict(x) for x in corretoras],
            "contas": [dict(x) for x in contas],
            "terminais": [dict(x) for x in terminais],
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar os cadastros."
        )


@roteador.post("/corretoras", status_code=201)
def criar_corretora(entrada: CorretoraEntrada):
    mecanismo = _conexao()
    try:
        with mecanismo.begin() as conexao:
            resultado = conexao.execute(text("""
                INSERT INTO forex.corretoras (nome, pais, site, observacoes)
                VALUES (:nome, :pais, :site, :observacoes)
                RETURNING id
            """), entrada.model_dump())

            identificador = resultado.scalar_one()

        return {
            "id": identificador,
            "mensagem": "Corretora cadastrada."
        }

    except IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Não foi possível cadastrar a corretora por conflito de dados."
        )
    except SQLAlchemyError:
        raise HTTPException(status_code=500, detail="Erro ao cadastrar corretora.")


@roteador.patch("/corretoras/{corretora_id}/situacao")
def alterar_situacao_corretora(corretora_id: int, ativa: bool):
    mecanismo = _conexao()

    with mecanismo.begin() as conexao:
        resultado = conexao.execute(text("""
            UPDATE forex.corretoras
            SET ativa = :ativa
            WHERE id = :id
        """), {"id": corretora_id, "ativa": ativa})

        if resultado.rowcount == 0:
            raise HTTPException(status_code=404, detail="Corretora não encontrada.")

    return {"mensagem": "Situação da corretora atualizada."}


@roteador.post("/contas", status_code=201)
def criar_conta(entrada: ContaEntrada):
    plataforma = entrada.plataforma.upper().strip()
    moeda = entrada.moeda.upper().strip()

    if plataforma not in {"MT4", "MT5"}:
        raise HTTPException(
            status_code=422,
            detail="A plataforma deve ser MT4 ou MT5."
        )

    if not moeda.isalpha() or len(moeda) != 3:
        raise HTTPException(
            status_code=422,
            detail="Informe uma moeda com três letras, por exemplo USD."
        )

    identificador = str(uuid.uuid4())
    dados = entrada.model_dump()

    dados.update({
        "plataforma": plataforma,
        "moeda": moeda,
        "identificador": identificador
    })

    mecanismo = _conexao()

    try:
        with mecanismo.begin() as conexao:
            corretora = conexao.execute(text("""
                SELECT id
                FROM forex.corretoras
                WHERE id = :id AND ativa = TRUE
            """), {"id": entrada.corretora_id}).first()

            if not corretora:
                raise HTTPException(
                    status_code=422,
                    detail="Selecione uma corretora ativa."
                )

            resultado = conexao.execute(text("""
                INSERT INTO forex.contas
                    (corretora_id, identificador, numero_conta, nome_exibicao,
                     plataforma, tipo_conta, moeda, alavancagem, fator_escala)
                VALUES
                    (:corretora_id, :identificador, :numero_conta, :nome_exibicao,
                     :plataforma, :tipo_conta, :moeda, :alavancagem, :fator_escala)
                RETURNING id
            """), dados)

            conta_id = resultado.scalar_one()

        return {
            "id": conta_id,
            "identificador": identificador,
            "mensagem": "Conta cadastrada."
        }

    except IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Esta conta já está cadastrada nessa corretora."
        )
    except SQLAlchemyError:
        raise HTTPException(status_code=500, detail="Erro ao cadastrar conta.")


@roteador.patch("/contas/{conta_id}")
def editar_conta(conta_id: int, entrada: ContaEdicao):
    tipo_conta = entrada.tipo_conta.strip()
    moeda = entrada.moeda.upper().strip()

    if not tipo_conta:
        raise HTTPException(
            status_code=422,
            detail="Informe o tipo da conta."
        )

    if not moeda.isalpha() or len(moeda) != 3:
        raise HTTPException(
            status_code=422,
            detail="Informe uma moeda com três letras, por exemplo USD."
        )

    dados = entrada.model_dump()

    dados.update({
        "id": conta_id,
        "nome_exibicao": (
            entrada.nome_exibicao.strip()
            if entrada.nome_exibicao and entrada.nome_exibicao.strip()
            else None
        ),
        "tipo_conta": tipo_conta,
        "moeda": moeda,
        "alavancagem": (
            entrada.alavancagem.strip()
            if entrada.alavancagem and entrada.alavancagem.strip()
            else None
        ),
    })

    mecanismo = _conexao()

    try:
        with mecanismo.begin() as conexao:
            resultado = conexao.execute(text("""
                UPDATE forex.contas
                SET nome_exibicao = :nome_exibicao,
                    tipo_conta = :tipo_conta,
                    moeda = :moeda,
                    alavancagem = :alavancagem,
                    fator_escala = :fator_escala
                WHERE id = :id
            """), dados)

            if resultado.rowcount == 0:
                raise HTTPException(
                    status_code=404,
                    detail="Conta não encontrada."
                )

        return {"mensagem": "Conta atualizada com sucesso."}

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Erro ao atualizar conta."
        )


@roteador.patch("/contas/{conta_id}/situacao")
def alterar_situacao_conta(conta_id: int, ativa: bool):
    mecanismo = _conexao()

    with mecanismo.begin() as conexao:
        resultado = conexao.execute(text("""
            UPDATE forex.contas
            SET ativa = :ativa
            WHERE id = :id
        """), {"id": conta_id, "ativa": ativa})

        if resultado.rowcount == 0:
            raise HTTPException(status_code=404, detail="Conta não encontrada.")

    return {"mensagem": "Situação da conta atualizada."}


@roteador.post("/terminais", status_code=201)
def criar_terminal(entrada: TerminalEntrada):
    mecanismo = _conexao()
    identificador_terminal = str(uuid.uuid4())
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    dados = entrada.model_dump()

    dados.update({
        "identificador_terminal": identificador_terminal,
        "token_hash": token_hash,
    })

    try:
        with mecanismo.begin() as conexao:
            conta = conexao.execute(text("""
                SELECT id
                FROM forex.contas
                WHERE id = :id AND ativa = TRUE
            """), {"id": entrada.conta_id}).first()

            if not conta:
                raise HTTPException(
                    status_code=422,
                    detail="Selecione uma conta ativa."
                )

            resultado = conexao.execute(text("""
                INSERT INTO forex.terminais
                    (conta_id, identificador_terminal, nome_dispositivo,
                     sistema_operacional, versao_terminal, token_hash, token_criado_em)
                VALUES
                    (:conta_id, :identificador_terminal, :nome_dispositivo,
                     :sistema_operacional, :versao_terminal, :token_hash, NOW())
                RETURNING id
            """), dados)

            terminal_id = resultado.scalar_one()

        # O token puro é retornado apenas nesta resposta e não é gravado no banco.
        return {
            "id": terminal_id,
            "identificador_terminal": identificador_terminal,
            "token": token,
            "mensagem": "Terminal cadastrado. Copie o token agora; ele não será exibido novamente.",
        }

    except IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Conflito ao cadastrar terminal."
        )
    except SQLAlchemyError:
        raise HTTPException(status_code=500, detail="Erro ao cadastrar terminal.")


@roteador.patch("/terminais/{terminal_id}/situacao")
def alterar_situacao_terminal(terminal_id: int, ativo: bool):
    mecanismo = _conexao()

    with mecanismo.begin() as conexao:
        resultado = conexao.execute(text("""
            UPDATE forex.terminais
            SET ativo = :ativo
            WHERE id = :id
        """), {"id": terminal_id, "ativo": ativo})

        if resultado.rowcount == 0:
            raise HTTPException(status_code=404, detail="Terminal não encontrado.")

    return {"mensagem": "Situação do terminal atualizada."}
