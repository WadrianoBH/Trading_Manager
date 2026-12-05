# Trading Manager v0.1.2

Aplicação web para centralizar contas Forex MT4/MT5, com arquitetura preparada para terminais distribuídos e futura integração B3 e módulo fiscal.

## O que mudou na v0.1.2
- Migração inicial congelada em arquivo próprio; alterações futuras passam a ser revisões novas.
- Nova migração aditiva para ordens, negócios (execuções), vínculo de estratégia por conta/Magic Number e melhorias de eventos.
- Snapshots deixam de depender de unicidade por instante exato; eventos mantêm idempotência por terminal + UUID.
- Campos de credencial do terminal preparados para provisionamento e revogação; token em texto puro não é armazenado.
- Respostas públicas do diagnóstico não expõem mensagens técnicas do PostgreSQL.
- Scripts Windows/Linux passam a ler HOST e PORT do `.env` por meio de `executar.py`.
- Documentação do modelo de dados e especificação do protocolo único MT4/MT5.

## Atualização de uma instalação v0.1.1 existente no Windows

**Faça backup da pasta do projeto e backup PostgreSQL antes de atualizar. Pare o servidor com CTRL+C. Preserve `.env` e `.venv`.**

1. Copie os arquivos desta versão para a pasta do projeto, sem substituir `.env` ou `.venv`.
2. Ative o ambiente virtual existente:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

3. Confirme que a revisão atual está em `0001_fundacao_inicial`:

```powershell
alembic current
```

4. Aplique somente a nova migração:

```powershell
alembic upgrade head
```

A instalação v0.1.1 já foi registrada com `alembic stamp 0001_fundacao_inicial`. Portanto, não execute `alembic stamp` novamente e não execute `sql/001_schema.sql`. A atualização deve avançar de `0001_fundacao_inicial` para `0002_modelo_operacional`.

5. Inicie:

```powershell
python executar.py
```

Ou use `run_windows.bat`. A configuração `HOST` e `PORT` é lida do `.env`.

6. Verifique `http://127.0.0.1:8000/` e `http://127.0.0.1:8000/api/health`.

## Instalação nova no Windows ou Linux

Requisitos: Python 3.11+, PostgreSQL 16+ e navegador atualizado.

Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Configure `DATABASE_URL`, crie um banco vazio e execute:

```bash
alembic upgrade head
```

Não utilize o procedimento de instalação nova em um banco já preenchido.

## Docker

O Dockerfile e o Compose continuam como preparação para implantação futura. Copie `.env.docker.example` para `.env.docker`, configure credenciais fortes e codifique caracteres especiais da senha na URL de conexão. Em banco Docker vazio, execute `alembic upgrade head` após o serviço estar saudável. O Compose mantém a porta da aplicação vinculada a `127.0.0.1` e não publica a porta do PostgreSQL. Não use `docker compose down -v` em ambiente com dados que deseja preservar.

## Estado da integração MT4/MT5

A v0.1.2 prepara o modelo e documenta o protocolo, mas **não implementa ainda endpoints de recepção nem conectores MQL4/MQL5**. Não configure terminais para enviar dados até a entrega das versões correspondentes.

## Segurança
- Aplicação local por padrão em `127.0.0.1`.
- Não exponha a porta 8000 diretamente à internet.
- Não armazene senhas de negociação.
- Conectores serão somente leitura.
- HTTPS, autenticação individual, autorização por conta, fila local e proteção contra repetição serão implementados e testados antes de conexões remotas.

## Documentação
- `PROJETO_STATUS.md`
- `ROADMAP.md`
- `CHANGELOG.md`
- `ARQUIVO_HISTORICO.md`
- `docs/MODELO_DADOS.md`
- `docs/PROTOCOLO_COMUNICACAO_v1.md`
