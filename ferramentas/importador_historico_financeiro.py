# -*- coding: utf-8 -*-
"""Leitor de relatórios HTML MT4/MT5. SOMENTE LEITURA; gera JSON local."""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from bs4 import BeautifulSoup
except ImportError:
    print("ERRO: BeautifulSoup não encontrada. Instale com: python -m pip install beautifulsoup4")
    raise SystemExit(2)

VERSAO = "0.3.1"
SECOES = {
    "closed transactions", "open trades", "working orders",
    "posições", "ordens", "transações", "posições abertas",
}

# Correções pontuais confirmadas pelo usuário diretamente no terminal.
# O valor bruto do relatório nunca é descartado nem sobrescrito.
CORRECOES_MANUAIS_TAKE_PROFIT = {
    ("MT5", "250732762"): {
        "valor_confirmado": 3680.00,
        "motivo": "Valor conferido pelo usuário diretamente no MT5; provável erro de exportação do relatório.",
        "origem_confirmacao": "Conferência manual do usuário no MT5",
    },
}


def aplicar_correcao_take_profit(
    registro: dict[str, Any], plataforma: str
) -> dict[str, Any]:
    """Registra correção confirmada sem perder o valor original do relatório."""
    ticket = str(registro.get("ticket_corretora") or "").strip()
    correcao = CORRECOES_MANUAIS_TAKE_PROFIT.get((plataforma, ticket))
    if not correcao or registro.get("take_profit") is None:
        return registro

    valor_original = registro["take_profit"]
    valor_confirmado = correcao["valor_confirmado"]
    if valor_original == valor_confirmado:
        return registro

    registro["take_profit_relatorio_original"] = valor_original
    registro["take_profit"] = valor_confirmado
    registro["correcao_manual"] = {
        "campo": "take_profit",
        "valor_original_relatorio": valor_original,
        "valor_confirmado": valor_confirmado,
        "motivo": correcao["motivo"],
        "origem_confirmacao": correcao["origem_confirmacao"],
        "requer_revisao": True,
    }
    return registro


def ler_html(caminho: Path) -> str:
    dados = caminho.read_bytes()
    if dados.startswith((b"\xff\xfe", b"\xfe\xff")):
        return dados.decode("utf-16", errors="replace")
    if dados.startswith(b"\xef\xbb\xbf"):
        return dados.decode("utf-8-sig", errors="replace")
    for codificacao in ("utf-8", "cp1252", "latin-1"):
        try:
            return dados.decode(codificacao)
        except UnicodeDecodeError:
            continue
    return dados.decode("utf-8", errors="replace")


def texto_celulas(linha) -> list[str]:
    return [" ".join(c.get_text(" ", strip=True).split())
            for c in linha.find_all(["td", "th"], recursive=False)]


def numero(valor: str | None) -> float | None:
    if valor is None:
        return None
    valor = valor.strip().replace("\xa0", "").replace(" ", "")
    if not valor or valor in {"-", "—"}:
        return None
    if "," in valor and "." not in valor:
        valor = valor.replace(",", ".")
    else:
        valor = valor.replace(",", "")
    try:
        return float(valor)
    except ValueError:
        return None


def numero_volume(valor: str | None) -> float | None:
    return numero(valor.split("/", 1)[0].strip()) if valor and "/" in valor else numero(valor)


def volumes_ordem(valor: str | None) -> tuple[float | None, float | None]:
    if not valor:
        return None, None
    partes = [p.strip() for p in valor.split("/", 1)]
    return numero(partes[0]), numero(partes[1]) if len(partes) > 1 else None


def classificar_movimentacao(descricao: str | None) -> str:
    texto = (descricao or "").strip().casefold()
    if "add funds" in texto:
        return "deposito_sugerido"
    if "remove funds" in texto:
        return "retirada_sugerida"
    if "balance correction" in texto:
        return "correcao_saldo_sugerida"
    if "dividend" in texto:
        return "dividendo_sugerido"
    if "transfer from wallet" in texto:
        return "transferencia_interna_entrada"
    return "outro_lancamento_a_classificar"


def data_hora(valor: str | None) -> str | None:
    if not valor:
        return None
    valor = valor.strip()
    for formato in ("%Y.%m.%d %H:%M:%S", "%Y.%m.%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(valor, formato).isoformat(sep=" ")
        except ValueError:
            pass
    return valor or None


def detectar_tipo(soup) -> str:
    texto = soup.get_text(" ", strip=True).lower()
    if "closed transactions" in texto and "working orders" in texto:
        return "MT4"
    if "relatório do histórico de negociação" in texto and "posições abertas" in texto:
        return "MT5"
    raise ValueError("Formato não reconhecido. Selecione um relatório HTML padrão do MT4 ou MT5.")


def encontrar_linha_secao(soup, nome: str):
    alvo = nome.strip().rstrip(":").casefold()
    for linha in soup.find_all("tr"):
        celulas = texto_celulas(linha)
        if len(celulas) == 1 and celulas[0].strip().rstrip(":").casefold() == alvo:
            return linha
    return None


def linhas_da_secao(soup, nome: str) -> list[list[str]]:
    marcador = encontrar_linha_secao(soup, nome)
    if marcador is None:
        return []
    resultado = []
    for linha in marcador.find_all_next("tr"):
        celulas = texto_celulas(linha)
        if not celulas:
            continue
        titulo = celulas[0].strip().rstrip(":").casefold() if len(celulas) == 1 else ""
        if titulo in SECOES:
            break
        resultado.append(celulas)
    return resultado


def metadados_mt4(soup) -> dict[str, Any]:
    texto = soup.get_text(" ", strip=True)
    m = re.search(r"Currency:\s*([A-Z]{3})", texto, re.I)
    moeda = m.group(1).upper() if m else None
    m = re.search(r"Account:\s*([^\s]+)", texto, re.I)
    conta = m.group(1) if m else None
    corretora = "HFM" if "HF Markets" in texto else None
    return {"plataforma": "MT4", "corretora_detectada": corretora,
            "conta_no_relatorio": conta, "moeda_origem": moeda}


def analisar_mt4(soup) -> dict[str, Any]:
    # Lógica de operações e movimentações MT4 preservada da versão 0.1.0.
    # A moeda das movimentações vem exclusivamente dos metadados do relatório.
    meta = metadados_mt4(soup)
    moeda = meta.get("moeda_origem")
    fechadas, movimentacoes, ignoradas = [], [], []
    for c in linhas_da_secao(soup, "Closed Transactions"):
        if len(c) < 3 or c[0].casefold() == "ticket":
            continue
        tipo = c[2].strip().lower()
        if tipo == "balance":
            if len(c) >= 5:
                movimentacoes.append({
                    "origem": "MT4", "identificador_externo": c[0],
                    "ocorrida_em": data_hora(c[1]), "tipo_origem": "balance",
                    "descricao": c[3], "valor": numero(c[-1]), "moeda": moeda,
                    "classificacao_sugerida": classificar_movimentacao(c[3]),
                    "requer_conferencia": True, "linha_original": c,
                })
            else:
                ignoradas.append({"motivo": "Linha de saldo com estrutura inesperada", "linha": c})
        elif tipo in {"buy", "sell"} and len(c) >= 14:
            fechadas.append({
                "origem": "MT4", "ticket_corretora": c[0],
                "aberta_em": data_hora(c[1]), "tipo": tipo,
                "volume": numero(c[3]), "simbolo": c[4],
                "preco_entrada": numero(c[5]), "stop_loss": numero(c[6]),
                "take_profit": numero(c[7]), "fechada_em": data_hora(c[8]),
                "preco_saida": numero(c[9]), "comissao": numero(c[10]),
                "taxas": numero(c[11]), "swap": numero(c[12]),
                "lucro": numero(c[13]), "magic_number": None,
                "estado": "fechada", "linha_original": c,
            })
        elif c[0].strip():
            ignoradas.append({"motivo": "Tipo ou estrutura não reconhecida", "linha": c})

    abertas = linhas_da_secao(soup, "Open Trades")
    ordens = linhas_da_secao(soup, "Working Orders")
    abertas = [r for r in abertas if r and r[0].strip().isdigit()]
    ordens = [r for r in ordens if r and r[0].strip().isdigit()]
    return {
        "metadados": meta, "operacoes_fechadas": fechadas,
        "negocios_candidatos": [], "movimentacoes_candidatas": movimentacoes,
        "ordens_candidatas": [], "ordens_abertas_no_relatorio": ordens,
        "posicoes_abertas_no_relatorio": abertas, "linhas_nao_classificadas": ignoradas,
    }


def metadados_mt5(soup) -> dict[str, Any]:
    resultado = {"plataforma": "MT5"}
    for linha in soup.find_all("tr"):
        c = texto_celulas(linha)
        if len(c) < 2:
            continue
        rotulo, valor = c[0].rstrip(":").strip().casefold(), c[-1].strip()
        if rotulo == "conta":
            resultado["identificacao_conta_relatorio"] = valor
            m = re.search(r"\(([^,]+),", valor)
            if m:
                resultado["moeda_origem"] = m.group(1).strip()
        elif rotulo == "empresa":
            resultado["corretora_detectada"] = valor
        elif rotulo == "data":
            resultado["data_relatorio"] = valor
    return resultado


def linhas_mt5(soup, secao: str) -> list[list[str]]:
    resultado = []
    for c in linhas_da_secao(soup, secao):
        if not c:
            continue
        primeiro = c[0].strip()
        if primeiro.casefold() in {"horário", "horário da abertura", "position",
                                   "ordem", "ativo", "no transactions", "não há transações"}:
            continue
        if re.match(r"^\d{4}\.\d{2}\.\d{2}\s+\d{2}:\d{2}", primeiro):
            resultado.append(c)
    return resultado


def analisar_mt5(soup) -> dict[str, Any]:
    meta = metadados_mt5(soup)
    moeda = meta.get("moeda_origem")
    operacoes, negocios, ordens = [], [], []
    movimentacoes, abertas, nao_classificadas = [], [], []

    # Posições fechadas: a célula oculta colspan=8 é preservada como índice vazio.
    for c in linhas_mt5(soup, "Posições"):
        if len(c) >= 14 and c[3].strip().casefold() in {"buy", "sell"}:
            registro = {
                "origem": "MT5", "ticket_corretora": c[1],
                "aberta_em": data_hora(c[0]), "simbolo": c[2], "tipo": c[3].lower(),
                "volume": numero(c[5]), "preco_entrada": numero(c[6]),
                "stop_loss": numero(c[7]), "take_profit": numero(c[8]),
                "fechada_em": data_hora(c[9]), "preco_saida": numero(c[10]),
                "comissao": numero(c[11]), "swap": numero(c[12]),
                "lucro": numero(c[13]), "magic_number": None,
                "estado": "fechada", "linha_original": c,
            }
            operacoes.append(aplicar_correcao_take_profit(registro, "MT5"))
        else:
            nao_classificadas.append({"secao": "Posições", "linha": c})

    # Ordens termina em Transações; "market" é preservado como texto de origem.
    for c in linhas_mt5(soup, "Ordens"):
        if len(c) >= 11 and c[3].strip().casefold() in {"buy", "sell"}:
            vol_inicial, vol_executado = volumes_ordem(c[4])
            ordens.append({
                "origem": "MT5", "ticket_ordem": c[1],
                "criada_em_terminal": data_hora(c[0]), "simbolo": c[2],
                "tipo_ordem": c[3].lower(), "volume_inicial": vol_inicial,
                "volume_executado": vol_executado, "preco_solicitado": numero(c[5]),
                "preco_solicitado_origem": c[5], "stop_loss": numero(c[6]),
                "take_profit": numero(c[7]), "atualizada_em_terminal": data_hora(c[8]),
                "estado_origem": c[9], "comentario": c[10], "linha_original": c,
            })
        else:
            nao_classificadas.append({"secao": "Ordens", "linha": c})

    # Transações: ticket_negocio (c[1]) e ticket_ordem (c[7]) são distintos.
    for c in linhas_mt5(soup, "Transações"):
        if len(c) >= 15 and c[3].strip().casefold() == "balance":
            descricao = c[14]
            movimentacoes.append({
                "origem": "MT5", "identificador_externo": c[1],
                "ocorrida_em": data_hora(c[0]), "tipo_origem": "balance",
                "descricao": descricao, "valor": numero(c[12]),
                "saldo_apos_lancamento": numero(c[13]), "moeda": moeda,
                "classificacao_sugerida": classificar_movimentacao(descricao),
                "requer_conferencia": True, "linha_original": c,
            })
        elif (len(c) >= 15 and c[3].strip().casefold() in {"buy", "sell"}
              and c[4].strip().casefold() in {"in", "out", "in/out"}):
            negocios.append({
                "origem": "MT5", "ticket_negocio": c[1], "ticket_ordem": c[7],
                "ticket_posicao": None, "simbolo": c[2],
                "tipo_negocio": c[3].lower(), "direcao": c[4].lower(),
                "volume": numero(c[5]), "preco": numero(c[6]),
                "custo": numero(c[8]), "comissao": numero(c[9]),
                "taxas": numero(c[10]), "swap": numero(c[11]),
                "lucro": numero(c[12]), "saldo_apos_negocio": numero(c[13]),
                "moeda": moeda, "ocorrido_em": data_hora(c[0]),
                "magic_number": None, "comentario": c[14], "linha_original": c,
            })
        else:
            nao_classificadas.append({"secao": "Transações", "linha": c})

    for c in linhas_mt5(soup, "Posições Abertas"):
        if len(c) >= 12 and c[3].strip().casefold() in {"buy", "sell"}:
            abertas.append({
                "origem": "MT5", "ticket_corretora": c[1],
                "aberta_em": data_hora(c[0]), "simbolo": c[2], "tipo": c[3].lower(),
                "volume": numero(c[4]), "preco_entrada": numero(c[5]),
                "stop_loss": numero(c[6]), "take_profit": numero(c[7]),
                "preco_mercado": numero(c[8]), "swap": numero(c[9]),
                "lucro_flutuante": numero(c[10]), "comentario": c[11],
                "estado": "aberta", "linha_original": c,
            })
        else:
            nao_classificadas.append({"secao": "Posições Abertas", "linha": c})

    return {
        "metadados": meta, "operacoes_fechadas": operacoes,
        "negocios_candidatos": negocios, "movimentacoes_candidatas": movimentacoes,
        "ordens_candidatas": ordens, "posicoes_abertas_no_relatorio": abertas,
        "linhas_nao_classificadas": nao_classificadas,
    }


def _duplicidades(registros: list[dict[str, Any]], campo: str) -> int:
    valores = [str(r.get(campo)) for r in registros if r.get(campo) not in (None, "")]
    return len(valores) - len(set(valores))


def resumir(resultado: dict[str, Any]) -> dict[str, Any]:
    return {
        "plataforma": resultado["metadados"].get("plataforma"),
        "corretora_detectada": resultado["metadados"].get("corretora_detectada"),
        "moeda_origem": resultado["metadados"].get("moeda_origem"),
        "operacoes_fechadas": len(resultado.get("operacoes_fechadas", [])),
        "negocios_candidatos": len(resultado.get("negocios_candidatos", [])),
        "movimentacoes_candidatas": len(resultado.get("movimentacoes_candidatas", [])),
        "ordens_candidatas": len(resultado.get("ordens_candidatas", [])),
        "ordens_abertas_no_relatorio": len(resultado.get("ordens_abertas_no_relatorio", [])),
        "posicoes_abertas_no_relatorio": len(resultado.get("posicoes_abertas_no_relatorio", [])),
        "correcoes_manuais": sum(
            1 for r in resultado.get("operacoes_fechadas", [])
            if r.get("correcao_manual")
        ),
        "linhas_nao_classificadas": len(resultado.get("linhas_nao_classificadas", [])),
        "possiveis_duplicidades": {
            "operacoes": _duplicidades(resultado.get("operacoes_fechadas", []), "ticket_corretora"),
            "negocios": _duplicidades(resultado.get("negocios_candidatos", []), "ticket_negocio"),
            "movimentacoes": _duplicidades(resultado.get("movimentacoes_candidatas", []), "identificador_externo"),
            "ordens": _duplicidades(resultado.get("ordens_candidatas", []), "ticket_ordem"),
        },
    }


def processar_arquivo(caminho: Path) -> dict[str, Any]:
    soup = BeautifulSoup(ler_html(caminho), "html.parser")
    tipo = detectar_tipo(soup)
    resultado = analisar_mt4(soup) if tipo == "MT4" else analisar_mt5(soup)
    resultado["arquivo_origem"] = caminho.name
    resultado["versao_importador"] = VERSAO
    resultado["resumo"] = resumir(resultado)
    return resultado


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lê relatórios HTML MT4/MT5 e gera pré-visualização. Não grava no banco."
    )
    parser.add_argument("arquivos", nargs="+", help="Arquivos HTML exportados pelo MT4/MT5")
    parser.add_argument("--saida", default="pre_visualizacao_importacao",
                        help="Pasta para os JSON de pré-visualização")
    args = parser.parse_args()
    pasta_saida = Path(args.saida).resolve()
    pasta_saida.mkdir(parents=True, exist_ok=True)
    falhas = 0
    print("\nIMPORTADOR DE HISTÓRICO FINANCEIRO - PRÉ-VISUALIZAÇÃO")
    print("Modo: SOMENTE LEITURA | Banco: NÃO ACESSADO | Conectores: NÃO ALTERADOS\n")
    for nome in args.arquivos:
        caminho = Path(nome).expanduser()
        if not caminho.is_file():
            print(f"ERRO: arquivo não encontrado: {caminho}")
            falhas += 1
            continue
        try:
            resultado = processar_arquivo(caminho)
            destino = pasta_saida / f"{caminho.stem}_pre_visualizacao.json"
            destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
            r = resultado["resumo"]
            print(f"Arquivo: {caminho.name}")
            print(f"  Plataforma: {r['plataforma']} | Corretora: {r['corretora_detectada'] or 'não identificada'} | Moeda: {r['moeda_origem'] or 'não identificada'}")
            print(f"  Operações fechadas: {r['operacoes_fechadas']}")
            print(f"  Negócios (deals): {r['negocios_candidatos']}")
            print(f"  Movimentações candidatas: {r['movimentacoes_candidatas']}")
            print(f"  Ordens candidatas: {r['ordens_candidatas']}")
            print(f"  Posições abertas no relatório: {r['posicoes_abertas_no_relatorio']}")
            print(f"  Correções manuais registradas: {r['correcoes_manuais']}")
            print(f"  Linhas não classificadas: {r['linhas_nao_classificadas']}")
            print(f"  Possíveis duplicidades: {sum(r['possiveis_duplicidades'].values())}")
            print(f"  JSON gerado: {destino}\n")
        except Exception as erro:
            falhas += 1
            print(f"ERRO ao processar {caminho.name}: {erro}\n")
    print("Nenhum registro foi inserido, atualizado ou excluído no Trading Manager.")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
