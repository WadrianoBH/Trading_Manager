
"""Leitor simples de relatórios HTML exportados pelo MetaTrader 4 e 5.

Converte os relatórios para um formato JSON comum.
Não acessa o banco de dados.
"""

from __future__ import annotations

import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


VERSAO = "1.1.1"


class _LeitorHTML(HTMLParser):
    """Extrai as linhas e células das tabelas sem depender de bibliotecas externas."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.linhas: list[list[str]] = []
        self._linha: list[str] | None = None
        self._celula: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "tr":
            self._linha = []
        elif tag.lower() in ("td", "th") and self._linha is not None:
            self._celula = []
        elif tag.lower() == "br" and self._celula is not None:
            self._celula.append(" ")

    def handle_data(self, data: str) -> None:
        if self._celula is not None:
            self._celula.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in ("td", "th") and self._celula is not None:
            texto = " ".join("".join(self._celula).split())
            if self._linha is not None:
                self._linha.append(texto)
            self._celula = None
        elif tag == "tr" and self._linha is not None:
            if self._linha:
                self.linhas.append(self._linha)
            self._linha = None


def _decodificar_conteudo(conteudo: bytes) -> str:
    """Converte o conteúdo recebido para texto, reconhecendo codificações comuns."""

    if conteudo.startswith((b"\xff\xfe", b"\xfe\xff")):
        return conteudo.decode("utf-16", errors="replace")

    if conteudo.startswith(b"\xef\xbb\xbf"):
        return conteudo.decode("utf-8-sig", errors="replace")

    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("cp1252", errors="replace")


def _ler_texto(caminho: Path) -> str:
    return _decodificar_conteudo(caminho.read_bytes())


def _texto(valor: Any) -> str:
    return " ".join(str(valor or "").replace("\xa0", " ").split())


def _numero(valor: Any) -> float | None:
    texto = _texto(valor)
    if not texto or texto in ("-", "—"):
        return None

    texto = texto.replace(" ", "")

    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")

    try:
        return float(texto)
    except ValueError:
        return None


def _valor_rotulado(linhas: list[list[str]], rotulo: str) -> float | None:
    alvo = rotulo.casefold().rstrip(":")

    for linha in reversed(linhas):
        for indice in range(len(linha) - 2, -1, -1):
            if _texto(linha[indice]).casefold().rstrip(":") == alvo:
                valor = _numero(linha[indice + 1])
                if valor is not None:
                    return valor

    return None


def _separar_secao(linhas: list[list[str]], nomes: set[str]) -> list[list[str]]:
    resultado: list[list[str]] = []
    ativo = False

    for linha in linhas:
        primeiro = _texto(linha[0] if linha else "").casefold().rstrip(":")

        if primeiro in nomes:
            ativo = True
            continue

        if ativo and len(linha) == 1 and not _texto(linha[0]):
            continue

        if ativo:
            resultado.append(linha)

    return resultado


def _identificar_plataforma(linhas: list[list[str]], titulo: str) -> str:
    texto = (
        titulo
        + " "
        + " ".join(" ".join(linha) for linha in linhas[:12])
    ).casefold()

    if (
        "relatório do histórico de negociação" in texto
        or "relatorio do historico de negociacao" in texto
        or "posições abertas" in texto
        or "posicoes abertas" in texto
    ):
        return "MT5"

    if (
        "closed transactions" in texto
        or "open trades" in texto
        or "statement:" in texto
    ):
        return "MT4"

    raise ValueError(
        "Não foi possível identificar se o relatório é MT4 ou MT5."
    )


def _metadados_mt4(
    linhas: list[list[str]],
    titulo: str,
) -> dict[str, Any]:

    conta = re.search(
        r"(?:account|conta)\s*:?\s*(\d+)",
        titulo + " " + " ".join(" ".join(linha) for linha in linhas[:4]),
        re.I,
    )

    nome = ""
    moeda = ""
    data = ""

    for linha in linhas[:5]:
        for celula in linha:
            valor = _texto(celula)

            if valor.lower().startswith("name:"):
                nome = valor.split(":", 1)[1].strip()

            elif valor.lower().startswith("currency:"):
                moeda = valor.split(":", 1)[1].strip()

            elif re.search(r"\b20\d{2}\s+[A-Za-z]+\s+\d{1,2},", valor):
                data = valor

    return {
        "numero_conta": conta.group(1) if conta else None,
        "nome": nome or None,
        "moeda": moeda or None,
        "data_relatorio": data or None,
        "empresa": None,
    }


def _metadados_mt5(
    linhas: list[list[str]],
    titulo: str,
) -> dict[str, Any]:

    dados: dict[str, str] = {}

    for linha in linhas[:8]:
        if len(linha) >= 2:
            chave = _texto(linha[0]).casefold().rstrip(":")
            dados[chave] = _texto(linha[1])

    conta_bruta = dados.get("conta", "")
    numero = re.search(r"\d+", conta_bruta or titulo)

    moeda = None
    moeda_match = re.search(r"\(([^,()]+)", conta_bruta)

    if moeda_match:
        moeda = moeda_match.group(1).strip()

    return {
        "numero_conta": numero.group(0) if numero else None,
        "nome": dados.get("nome") or None,
        "moeda": moeda,
        "data_relatorio": dados.get("data") or None,
        "empresa": dados.get("empresa") or None,
    }


def _ler_mt4(linhas: list[list[str]]) -> dict[str, Any]:
    fechadas: list[dict[str, Any]] = []
    movimentacoes: list[dict[str, Any]] = []
    abertas: list[dict[str, Any]] = []
    ordens_abertas: list[dict[str, Any]] = []

    secao = ""
    cabecalho = False

    for linha in linhas:
        primeiro = _texto(
            linha[0] if linha else ""
        ).casefold().rstrip(":")

        if primeiro == "closed transactions":
            secao, cabecalho = "fechadas", False
            continue

        if primeiro == "open trades":
            secao, cabecalho = "abertas", False
            continue

        if primeiro == "working orders":
            secao, cabecalho = "ordens", False
            continue

        if primeiro == "summary":
            secao = "resumo"
            continue

        if not secao or secao == "resumo":
            continue

        if not cabecalho:
            cabecalho = True
            continue

        if not linha or not re.fullmatch(r"\d+", _texto(linha[0])):
            continue

        tipo = _texto(
            linha[2] if len(linha) > 2 else ""
        ).casefold()

        if secao == "fechadas" and tipo == "balance":
            movimentacoes.append({
                "ticket": _texto(linha[0]),
                "data": _texto(linha[1]) if len(linha) > 1 else None,
                "descricao": _texto(linha[3]) if len(linha) > 3 else "",
                "valor": _numero(linha[-1]),
            })

        elif secao == "fechadas" and tipo in ("buy", "sell"):
            fechadas.append({
                "ticket": _texto(linha[0]),
                "data_abertura": _texto(linha[1]) if len(linha) > 1 else None,
                "tipo": tipo,
                "volume": _numero(linha[3]) if len(linha) > 3 else None,
                "ativo": _texto(linha[4]) if len(linha) > 4 else None,
                "preco_abertura": _numero(linha[5]) if len(linha) > 5 else None,
                "stop_loss": _numero(linha[6]) if len(linha) > 6 else None,
                "take_profit": _numero(linha[7]) if len(linha) > 7 else None,
                "data_fechamento": _texto(linha[8]) if len(linha) > 8 else None,
                "preco_fechamento": _numero(linha[9]) if len(linha) > 9 else None,
                "comissao": _numero(linha[10]) if len(linha) > 10 else None,
                "impostos": _numero(linha[11]) if len(linha) > 11 else None,
                "swap": _numero(linha[12]) if len(linha) > 12 else None,
                "resultado": _numero(linha[13]) if len(linha) > 13 else None,
            })

        elif secao == "abertas" and tipo in ("buy", "sell"):
            abertas.append({
                "ticket": _texto(linha[0]),
                "data_abertura": _texto(linha[1]) if len(linha) > 1 else None,
                "tipo": tipo,
                "volume": _numero(linha[3]) if len(linha) > 3 else None,
                "ativo": _texto(linha[4]) if len(linha) > 4 else None,
                "preco_abertura": _numero(linha[5]) if len(linha) > 5 else None,
                "stop_loss": _numero(linha[6]) if len(linha) > 6 else None,
                "take_profit": _numero(linha[7]) if len(linha) > 7 else None,
                "preco_mercado": _numero(linha[9]) if len(linha) > 9 else None,
                "comissao": _numero(linha[10]) if len(linha) > 10 else None,
                "impostos": _numero(linha[11]) if len(linha) > 11 else None,
                "swap": _numero(linha[12]) if len(linha) > 12 else None,
                "lucro_flutuante": _numero(linha[13]) if len(linha) > 13 else None,
            })

        elif secao == "ordens":
            ordens_abertas.append({
                "ticket": _texto(linha[0]),
                "data_abertura": _texto(linha[1]) if len(linha) > 1 else None,
                "tipo": _texto(linha[2]) if len(linha) > 2 else None,
                "volume": _numero(linha[3]) if len(linha) > 3 else None,
                "ativo": _texto(linha[4]) if len(linha) > 4 else None,
                "preco": _numero(linha[5]) if len(linha) > 5 else None,
                "stop_loss": _numero(linha[6]) if len(linha) > 6 else None,
                "take_profit": _numero(linha[7]) if len(linha) > 7 else None,
            })

    return {
        "operacoes_fechadas": fechadas,
        "movimentacoes": movimentacoes,
        "posicoes_abertas": abertas,
        "ordens_abertas": ordens_abertas,
        "negocios": [],
        "ordens": [],
    }


def _ler_mt5(linhas: list[list[str]]) -> dict[str, Any]:
    posicoes_fechadas: list[dict[str, Any]] = []
    ordens: list[dict[str, Any]] = []
    negocios: list[dict[str, Any]] = []
    posicoes_abertas: list[dict[str, Any]] = []
    movimentacoes: list[dict[str, Any]] = []

    secao = ""

    for linha in linhas:
        primeiro = _texto(
            linha[0] if linha else ""
        ).casefold().rstrip(":")

        if primeiro in ("posições", "posicoes"):
            secao = "posicoes_fechadas"
            continue

        if primeiro == "ordens":
            secao = "ordens"
            continue

        if primeiro in ("transações", "transacoes"):
            secao = "negocios"
            continue

        if primeiro in ("posições abertas", "posicoes abertas"):
            secao = "posicoes_abertas"
            continue

        if (
            primeiro in ("resultados", "rebaixamento do saldo")
            or primeiro.startswith((
                "saldo:",
                "facilidade do crédito:",
                "flutuante p/l:",
                "capital líquido:",
            ))
        ):
            secao = "resumo"
            continue

        if not secao or secao == "resumo":
            continue

        if primeiro in (
            "horário",
            "horario",
            "horário da abertura",
            "horario da abertura",
        ):
            continue

        if not linha or not _texto(linha[0]):
            continue

        if secao == "posicoes_fechadas" and len(linha) >= 14:
            posicoes_fechadas.append({
                "data_abertura": _texto(linha[0]),
                "ticket": _texto(linha[1]),
                "ativo": _texto(linha[2]),
                "tipo": _texto(linha[3]).casefold(),
                "volume": _numero(linha[5] if len(linha) > 5 else None),
                "preco_abertura": _numero(linha[6] if len(linha) > 6 else None),
                "stop_loss": _numero(linha[7] if len(linha) > 7 else None),
                "take_profit": _numero(linha[8] if len(linha) > 8 else None),
                "data_fechamento": _texto(linha[9] if len(linha) > 9 else None),
                "preco_fechamento": _numero(linha[10] if len(linha) > 10 else None),
                "comissao": _numero(linha[11] if len(linha) > 11 else None),
                "swap": _numero(linha[12] if len(linha) > 12 else None),
                "resultado": _numero(linha[13] if len(linha) > 13 else None),
            })

        elif secao == "ordens":
            ordens.append({
                "data_abertura": _texto(linha[0]),
                "ticket": _texto(linha[1]) if len(linha) > 1 else None,
                "ativo": _texto(linha[2]) if len(linha) > 2 else None,
                "tipo": _texto(linha[3]) if len(linha) > 3 else None,
                "volume": _texto(linha[4]) if len(linha) > 4 else None,
                "preco": _texto(linha[5]) if len(linha) > 5 else None,
                "stop_loss": _numero(linha[6]) if len(linha) > 6 else None,
                "take_profit": _numero(linha[7]) if len(linha) > 7 else None,
                "data_encerramento": _texto(linha[8]) if len(linha) > 8 else None,
                "estado": _texto(linha[9]) if len(linha) > 9 else None,
                "comentario": _texto(linha[10]) if len(linha) > 10 else "",
            })

        elif secao == "negocios":
            # Linhas com menos de três células não contêm os campos
            # mínimos de uma transação (data, ticket e ativo).
            # Ignorá-las evita erro de índice em linhas incompletas do HTML.
            if len(linha) < 3:
                continue

            tipo = _texto(
                linha[3] if len(linha) > 3 else ""
            ).casefold()

            registro = {
                "data": _texto(linha[0]),
                "ticket": _texto(linha[1]),
                "ativo": _texto(linha[2]),
                "tipo": tipo,
                "direcao": _texto(linha[4]) if len(linha) > 4 else None,
                "volume": _numero(linha[5] if len(linha) > 5 else None),
                "preco": _numero(linha[6] if len(linha) > 6 else None),
                "ordem": _texto(linha[7]) if len(linha) > 7 else None,
                "comissao": _numero(linha[9] if len(linha) > 9 else None),
                "taxa": _numero(linha[10] if len(linha) > 10 else None),
                "swap": _numero(linha[11] if len(linha) > 11 else None),
                "resultado": _numero(linha[12] if len(linha) > 12 else None),
                "saldo": _numero(linha[13] if len(linha) > 13 else None),
                "comentario": _texto(linha[14]) if len(linha) > 14 else "",
            }

            if tipo == "balance":
                movimentacoes.append({
                    "ticket": registro["ticket"],
                    "data": registro["data"],
                    "descricao": registro["comentario"],
                    "valor": registro["resultado"],
                })

            negocios.append(registro)

        elif secao == "posicoes_abertas" and len(linha) >= 11:
            posicoes_abertas.append({
                "data_abertura": _texto(linha[0]),
                "ticket": _texto(linha[1]),
                "ativo": _texto(linha[2]),
                "tipo": _texto(linha[3]).casefold(),
                "volume": _numero(linha[4]),
                "preco_abertura": _numero(linha[5]),
                "stop_loss": _numero(linha[6]),
                "take_profit": _numero(linha[7]),
                "preco_mercado": _numero(linha[8]),
                "swap": _numero(linha[9]),
                "lucro_flutuante": _numero(linha[10]),
                "comentario": _texto(linha[11]) if len(linha) > 11 else "",
            })

    return {
        "operacoes_fechadas": posicoes_fechadas,
        "movimentacoes": movimentacoes,
        "posicoes_abertas": posicoes_abertas,
        "ordens_abertas": [],
        "negocios": negocios,
        "ordens": ordens,
    }


def _processar_html(html: str, nome_arquivo: str) -> dict[str, Any]:
    """Executa a leitura e organiza os dados no layout comum."""

    leitor = _LeitorHTML()
    leitor.feed(html)

    linhas = leitor.linhas

    titulo_match = re.search(
        r"<title[^>]*>(.*?)</title>",
        html,
        re.I | re.S,
    )

    titulo = (
        _texto(re.sub(r"<[^>]+>", " ", titulo_match.group(1)))
        if titulo_match
        else ""
    )

    plataforma = _identificar_plataforma(linhas, titulo)

    metadados = (
        _metadados_mt4(linhas, titulo)
        if plataforma == "MT4"
        else _metadados_mt5(linhas, titulo)
    )

    dados = (
        _ler_mt4(linhas)
        if plataforma == "MT4"
        else _ler_mt5(linhas)
    )

    if plataforma == "MT4":
        resumo = {
            "resultado_fechado": _valor_rotulado(linhas, "Closed P/L"),
            "resultado_flutuante": _valor_rotulado(linhas, "Floating P/L"),
            "saldo": _valor_rotulado(linhas, "Balance"),
            "patrimonio": _valor_rotulado(linhas, "Equity"),
            "margem": _valor_rotulado(linhas, "Margin"),
            "margem_livre": _valor_rotulado(linhas, "Free Margin"),
        }

    else:
        resumo = {
            "resultado_fechado": _valor_rotulado(linhas, "Lucro Líquido Total"),
            "resultado_flutuante": _valor_rotulado(linhas, "Flutuante P/L"),
            "saldo": _valor_rotulado(linhas, "Saldo"),
            "patrimonio": _valor_rotulado(linhas, "Capital Líquido"),
            "margem": _valor_rotulado(linhas, "Margem"),
            "margem_livre": _valor_rotulado(linhas, "Margem Livre"),
        }

    return {
        "formato": "TradingManager.ImportacaoHistorico",
        "versao_layout": "1.0",
        "versao_leitor": VERSAO,
        "arquivo_origem": nome_arquivo,
        "plataforma": plataforma,
        "identificacao": metadados,
        "resumo_financeiro": resumo,
        **dados,
        "quantidades": {
            "operacoes_fechadas": len(dados["operacoes_fechadas"]),
            "movimentacoes": len(dados["movimentacoes"]),
            "posicoes_abertas": len(dados["posicoes_abertas"]),
            "ordens_abertas": len(dados["ordens_abertas"]),
            "negocios": len(dados["negocios"]),
            "ordens": len(dados["ordens"]),
        },
    }


def processar_conteudo(
    conteudo: bytes,
    nome_arquivo: str = "relatorio.html",
) -> dict[str, Any]:
    """Processa um relatório recebido diretamente pelo dashboard."""

    if not conteudo:
        raise ValueError("O arquivo selecionado está vazio.")

    html = _decodificar_conteudo(conteudo)

    return _processar_html(html, Path(nome_arquivo).name)


def processar_relatorio(caminho_arquivo: str | Path) -> dict[str, Any]:
    """Processa um relatório existente no disco."""

    caminho = Path(caminho_arquivo)

    if not caminho.is_file():
        raise FileNotFoundError(
            f"Arquivo não encontrado: {caminho}"
        )

    html = _ler_texto(caminho)

    return _processar_html(html, caminho.name)


def main() -> int:
    analisador = argparse.ArgumentParser(
        description=(
            "Lê relatórios HTML do MetaTrader 4 e 5 "
            "e gera JSON padronizado."
        )
    )

    analisador.add_argument(
        "arquivo",
        help="Caminho do relatório .htm ou .html",
    )

    analisador.add_argument(
        "--saida",
        help="Caminho do JSON gerado",
    )

    argumentos = analisador.parse_args()

    caminho = Path(argumentos.arquivo)

    resultado = processar_relatorio(caminho)

    destino = (
        Path(argumentos.saida)
        if argumentos.saida
        else caminho.with_suffix(".json")
    )

    destino.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Arquivo: {caminho.name}")
    print(f"Plataforma: {resultado['plataforma']}")
    print(
        "Conta: "
        f"{resultado['identificacao']['numero_conta'] or 'não identificada'}"
    )
    print(
        "Moeda: "
        f"{resultado['identificacao']['moeda'] or 'não identificada'}"
    )

    print("Registros encontrados:")

    for nome, quantidade in resultado["quantidades"].items():
        print(f"  {nome.replace('_', ' ').capitalize()}: {quantidade}")

    print(f"JSON gerado: {destino}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
