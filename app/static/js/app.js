const INTERVALO_ATUALIZACAO = 3000;
const INTERVALO_EVOLUCAO = 15000;
const INTERVALO_RESULTADO_FINANCEIRO = 15000;
const INTERVALO_IMPORTACOES = 15000;

let periodoEvolucao = "24h";
let moedaEvolucao = "";
let dadosEvolucao = null;
let requisicaoEvolucao = 0;
let requisicaoImportacoes = 0;
let requisicaoDetalhesLote = 0;
let loteDetalheAtual = null;
let previaReversaoAtual = null;
let reversaoEmExecucao = false;

/* FORMATAÇÃO */

function formatarMoeda(valor, moeda) {
  if (valor === null || valor === undefined) return "—";

  const codigoMoeda = moeda || "USD";

  try {
    return new Intl.NumberFormat("pt-BR", {
      style: "currency",
      currency: codigoMoeda
    }).format(valor);
  } catch {
    return `${codigoMoeda} ${Number(valor).toLocaleString("pt-BR", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    })}`;
  }
}

function escaparHTML(valor) {
  return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;"
  })[caractere]);
}

function formatarData(data) {
  if (!data) return "Sem recebimento";

  const dataConvertida = new Date(data);

  if (Number.isNaN(dataConvertida.getTime())) {
    return "Data indisponível";
  }

  return dataConvertida.toLocaleString("pt-BR");
}

function formatarDataDetalhe(data) {
  if (!data) return "—";

  return formatarData(data);
}

function atualizarStatus(elemento, mensagem, classe) {
  if (!elemento) return;

  elemento.textContent = mensagem;
  elemento.className = classe;
}

function obterNumero(valor) {
  if (valor === null || valor === undefined || valor === "") {
    return null;
  }

  const numero = Number(valor);
  return Number.isFinite(numero) ? numero : null;
}

function obterMoedaConta(conta) {
  return (
    conta.moeda_origem ||
    conta.moeda ||
    conta.moeda_cadastrada ||
    "USD"
  ).toUpperCase();
}

function formatarValorComEquivalente(valorOriginal, moeda, valorUSD) {
  const original = escaparHTML(formatarMoeda(valorOriginal, moeda));

  if (valorOriginal === null || valorOriginal === undefined) {
    return original;
  }

  if (valorUSD === null || valorUSD === undefined) {
    return `${original}<small class="account-detail">Equivalente em USD indisponível</small>`;
  }

  if ((moeda || "").toUpperCase() === "USD") {
    return original;
  }

  const equivalente = escaparHTML(formatarMoeda(valorUSD, "USD"));

  return `${original}<small class="account-detail">≈ ${equivalente}</small>`;
}

/* RESUMO FINANCEIRO CONSOLIDADO EM USD */

function atualizarTotais(totaisUSD) {
  const patrimonio = document.getElementById("total-patrimonio");
  const flutuante = document.getElementById("total-flutuante");
  const notaPatrimonio = document.getElementById("nota-patrimonio");
  const notaFlutuante = document.getElementById("nota-flutuante");

  if (!patrimonio || !flutuante) return;

  if (!totaisUSD) {
    patrimonio.textContent = "—";
    flutuante.textContent = "—";

    if (notaPatrimonio) {
      notaPatrimonio.textContent = "Aguardando snapshots";
    }

    if (notaFlutuante) {
      notaFlutuante.textContent = "Sem resultados disponíveis";
    }

    return;
  }

  patrimonio.textContent = formatarMoeda(
    totaisUSD.patrimonio,
    "USD"
  );

  flutuante.textContent = formatarMoeda(
    totaisUSD.lucro_flutuante,
    "USD"
  );

  const convertidas = totaisUSD.contas_convertidas || 0;
  const naoConvertidas = totaisUSD.contas_nao_convertidas || 0;

  if (notaPatrimonio) {
    notaPatrimonio.textContent =
      `${convertidas} conta(s) convertida(s) para USD` +
      (naoConvertidas > 0
        ? ` · ${naoConvertidas} sem conversão`
        : " · Valores consolidados");
  }

  if (notaFlutuante) {
    notaFlutuante.textContent =
      "Resultado flutuante consolidado em USD";
  }
}

/* RESUMO FINANCEIRO SEPARADO POR MOEDA */

function atualizarTotaisPorMoeda(totaisPorMoeda) {
  const tabela = document.getElementById("tabela-totais-moeda");

  if (!tabela) return;

  if (!Array.isArray(totaisPorMoeda) || totaisPorMoeda.length === 0) {
    tabela.innerHTML = `
      <tr>
        <td colspan="4" class="table-empty">
          Aguardando dados financeiros das contas...
        </td>
      </tr>
    `;
    return;
  }

  tabela.innerHTML = totaisPorMoeda.map(total => {
    const moeda = escaparHTML(total.moeda || "N/D");

    const saldo = escaparHTML(
      formatarMoeda(total.saldo, total.moeda)
    );

    const patrimonio = escaparHTML(
      formatarMoeda(total.patrimonio, total.moeda)
    );

    const resultado = escaparHTML(
      formatarMoeda(total.lucro_flutuante, total.moeda)
    );

    return `
      <tr>
        <td><strong>${moeda}</strong></td>
        <td>${saldo}</td>
        <td>${patrimonio}</td>
        <td>${resultado}</td>
      </tr>
    `;
  }).join("");
}

/* INDICADORES */

function atualizarIndicadores(indicadores) {
  const contas = document.getElementById("contas-conectadas");
  const terminais = document.getElementById("terminais-online");

  if (contas) {
    contas.innerHTML =
      `${indicadores.contas_conectadas} <small>/ ${indicadores.total_contas}</small>`;
  }

  if (terminais) {
    terminais.textContent = indicadores.terminais_online;
  }
}

/* TABELA INDIVIDUAL DAS CONTAS */

function atualizarTabela(lista) {
  const tabela = document.getElementById("tabela-contas");

  if (!tabela) return;

  if (!lista || lista.length === 0) {
    tabela.innerHTML = `
      <tr>
        <td colspan="6" class="table-empty">
          Nenhuma conta ativa cadastrada.
        </td>
      </tr>
    `;
    return;
  }

  tabela.innerHTML = lista.map(conta => {
    const nome = escaparHTML(
      conta.nome_exibicao || conta.corretora
    );

    const numero = escaparHTML(conta.numero_conta);
    const corretora = escaparHTML(conta.corretora);
    const plataforma = escaparHTML(conta.plataforma);
    const moeda = obterMoedaConta(conta);

    const status = conta.conectado
      ? '<span class="status-ok">● Online</span>'
      : '<span class="status-wait">● Offline</span>';

    const avisoMoeda = conta.divergencia_moeda
      ? `<small class="account-detail">Atenção: cadastro em ${escaparHTML(conta.moeda_cadastrada)} · recebido em ${escaparHTML(moeda)}</small>`
      : "";

    const saldo = formatarValorComEquivalente(
      conta.saldo,
      moeda,
      conta.saldo_usd
    );

    const patrimonio = formatarValorComEquivalente(
      conta.patrimonio,
      moeda,
      conta.patrimonio_usd
    );

    const resultado = formatarValorComEquivalente(
      conta.lucro_flutuante,
      moeda,
      conta.lucro_flutuante_usd
    );

    const ultimaAtualizacao = formatarData(conta.recebido_em);

    return `
      <tr>
        <td>
          <strong>${nome}</strong>
          <small class="account-detail">
            ${corretora} · Conta ${numero}
          </small>
          ${avisoMoeda}
        </td>
        <td>${plataforma}</td>
        <td>${saldo}</td>
        <td>${patrimonio}</td>
        <td>${resultado}</td>
        <td title="Último recebimento: ${escaparHTML(ultimaAtualizacao)}">
          ${status}
        </td>
      </tr>
    `;
  }).join("");
}

/* DESEMPENHO FINANCEIRO POR CONTA */

function atualizarDesempenhoContas(contas) {
  const painel = document.getElementById("resultado-contas");

  if (!painel) return;

  const validas = (contas || [])
    .filter(conta => obterNumero(conta.lucro_flutuante) !== null)
    .sort((a, b) =>
      obterNumero(b.lucro_flutuante) -
      obterNumero(a.lucro_flutuante)
    );

  if (validas.length === 0) {
    painel.innerHTML = `
      <div class="performance-empty">
        Ainda não há resultados flutuantes disponíveis.
      </div>
    `;
    return;
  }

  const maiorValor = Math.max(
    ...validas.map(conta =>
      Math.abs(obterNumero(conta.lucro_flutuante))
    ),
    0.01
  );

  painel.innerHTML = validas.map(conta => {
    const resultado = obterNumero(conta.lucro_flutuante);
    const moeda = obterMoedaConta(conta);
    const nome = escaparHTML(
      conta.nome_exibicao || conta.corretora || "Conta"
    );

    const corretora = escaparHTML(conta.corretora || "");
    const largura = Math.max(
      2,
      Math.abs(resultado) / maiorValor * 100
    );

    const classe = resultado >= 0 ? "positive" : "negative";
    const sinal = resultado > 0 ? "+" : "";

    return `
      <div class="performance-item">
        <div class="performance-info">
          <div>
            <strong>${nome}</strong>
            <small>${corretora} · ${moeda}</small>
          </div>
          <b class="${classe}">
            ${sinal}${escaparHTML(formatarMoeda(resultado, moeda))}
          </b>
        </div>

        <div class="performance-track">
          <div
            class="performance-bar ${classe}"
            style="width: ${largura}%">
          </div>
        </div>
      </div>
    `;
  }).join("");
}

/* DESEMPENHO AGRUPADO POR CORRETORA E MOEDA */

function atualizarDesempenhoCorretoras(contas) {
  const painel = document.getElementById("resultado-corretoras");

  if (!painel) return;

  const grupos = new Map();

  (contas || []).forEach(conta => {
    const resultado = obterNumero(conta.lucro_flutuante);

    if (resultado === null) return;

    const corretora = conta.corretora || "Corretora não identificada";
    const moeda = obterMoedaConta(conta);
    const chave = `${corretora}::${moeda}`;

    if (!grupos.has(chave)) {
      grupos.set(chave, {
        corretora,
        moeda,
        resultado: 0,
        quantidade: 0
      });
    }

    const grupo = grupos.get(chave);
    grupo.resultado += resultado;
    grupo.quantidade += 1;
  });

  const lista = Array.from(grupos.values()).sort(    (a, b) => a.corretora.localeCompare(b.corretora)
  );

  if (lista.length === 0) {
    painel.innerHTML = `
      <div class="performance-empty">
        Ainda não há resultados por corretora.
      </div>
    `;
    return;
  }

  painel.innerHTML = lista.map(grupo => {
    const classe = grupo.resultado >= 0 ? "positive" : "negative";
    const sinal = grupo.resultado > 0 ? "+" : "";

    return `
      <div class="broker-result-item">
        <div>
          <strong>${escaparHTML(grupo.corretora)}</strong>
          <small>
            ${escaparHTML(grupo.moeda)} ·
            ${grupo.quantidade} conta(s)
          </small>
        </div>

        <b class="${classe}">
          ${sinal}${escaparHTML(
            formatarMoeda(grupo.resultado, grupo.moeda)
          )}
        </b>
      </div>
    `;
  }).join("");
}

/* ATUALIZAÇÃO DOS PAINÉIS DE DESEMPENHO */

function atualizarDesempenho(contas) {
  atualizarDesempenhoContas(contas);
  atualizarDesempenhoCorretoras(contas);
}

/* RESULTADO HISTÓRICO DAS OPERAÇÕES */

function atualizarResultadoHistorico(dados) {
  const elementoUSD = document.getElementById("resultado-historico-usd");
  const elementoBruto = document.getElementById("resultado-historico-bruto");
  const elementoComissoes = document.getElementById("resultado-historico-comissoes");
  const elementoSwap = document.getElementById("resultado-historico-swap");
  const elementoQuantidade = document.getElementById("resultado-historico-quantidade");
  const elementoContas = document.getElementById("resultado-historico-contas");

  if (!elementoUSD) return;

  if (!dados) {
    elementoUSD.textContent = "—";

    if (elementoBruto) elementoBruto.textContent = "—";
    if (elementoComissoes) elementoComissoes.textContent = "—";
    if (elementoSwap) elementoSwap.textContent = "—";
    if (elementoQuantidade) elementoQuantidade.textContent = "—";
    if (elementoContas) elementoContas.textContent = "Aguardando dados";

    return;
  }

  elementoUSD.textContent = formatarMoeda(
    dados.resultado_liquido_usd,
    "USD"
  );

  if (elementoBruto) {
    elementoBruto.textContent = formatarMoeda(
      dados.resultado_bruto,
      dados.moeda_principal || "USD"
    );
  }

  if (elementoComissoes) {
    elementoComissoes.textContent = formatarMoeda(
      dados.comissoes,
      dados.moeda_principal || "USD"
    );
  }

  if (elementoSwap) {
    elementoSwap.textContent = formatarMoeda(
      dados.swap,
      dados.moeda_principal || "USD"
    );
  }

  if (elementoQuantidade) {
    elementoQuantidade.textContent = Number(
      dados.quantidade_operacoes || 0
    ).toLocaleString("pt-BR");
  }

  if (elementoContas) {
    elementoContas.textContent =
      `${Number(dados.quantidade_contas || 0).toLocaleString("pt-BR")} conta(s) com histórico`;
  }
}

/* RESULTADO HISTÓRICO - CONSULTA */

async function carregarResultadoHistorico() {
  try {
    const resposta = await fetch(
      "/api/financeiro/resultado-historico",
      {
        cache: "no-store"
      }
    );

    if (!resposta.ok) {
      throw new Error(`Erro HTTP ${resposta.status}`);
    }

    const dados = await resposta.json();

    if (dados.status !== "consulta_concluida") {
      throw new Error("A consulta do resultado histórico não foi concluída.");
    }

    atualizarResultadoHistorico(dados.resultado || null);

  } catch (erro) {
    atualizarResultadoHistorico(null);

    console.error(
      "Erro ao carregar resultado histórico das operações:",
      erro
    );
  }
}

/* IMPORTAÇÕES - INDICADORES */

function atualizarIndicadoresImportacao(indicadores) {
  const totalLotes = document.getElementById("importacoes-total-lotes");
  const totalInseridos = document.getElementById("importacoes-total-inseridos");
  const totalPendentes = document.getElementById("importacoes-total-pendentes");
  const totalDuplicados = document.getElementById("importacoes-total-duplicados");

  if (totalLotes) {
    totalLotes.textContent = Number(
      indicadores.total_lotes || 0
    ).toLocaleString("pt-BR");
  }

  if (totalInseridos) {
    totalInseridos.textContent = Number(
      indicadores.total_inseridos || 0
    ).toLocaleString("pt-BR");
  }

  if (totalPendentes) {
    totalPendentes.textContent = Number(
      indicadores.total_pendentes || 0
    ).toLocaleString("pt-BR");
  }

  if (totalDuplicados) {
    totalDuplicados.textContent = Number(
      indicadores.total_duplicados || 0
    ).toLocaleString("pt-BR");
  }
}

/* IMPORTAÇÕES - SITUAÇÃO DOS LOTES */

function obterSituacaoLote(status, revertidoEm) {
  if (revertidoEm || status === "revertido") {
    return {
      texto: "Revertido",
      classe: "status-muted"
    };
  }

  const situacoes = {
    pre_visualizacao: {
      texto: "Pré-visualização",
      classe: "status-wait"
    },
    importado: {
      texto: "Importado",
      classe: "status-ok"
    },
    importado_parcial: {
      texto: "Importado parcialmente",
      classe: "status-ok"
    },
    reversao_parcial: {
      texto: "Reversão parcial",
      classe: "status-wait"
    },
    concluido: {
      texto: "Concluído",
      classe: "status-ok"
    },
    em_processamento: {
      texto: "Em processamento",
      classe: "status-wait"
    },
    erro: {
      texto: "Erro",
      classe: "status-wait"
    }
  };

  return situacoes[status] || {
    texto: status || "Não identificado",
    classe: "status-muted"
  };
}

/* IMPORTAÇÕES - INDICADORES DE ESTADO DOS REGISTROS */

function obterSituacaoRegistro(estado) {
  const situacoes = {
    ativo: "Ativo",
    inserido: "Inserido",
    pendente: "Pendente",
    revertido: "Excluído na reversão",
    excluido: "Excluído na reversão",
    preservado: "Preservado",
    conflito: "Conflito",
    nao_revertido: "Não revertido",
    nao_aplicavel: "Não aplicável",
    erro: "Erro"
  };

  return situacoes[estado] || estado || "Não informado";
}

/* IMPORTAÇÕES - CATÁLOGO E REGISTRO PELO DASHBOARD */

let catalogoImportacoesCarregado = false;
let operacaoImportacaoEmAndamento = false;

function garantirPainelCatalogoImportacoes() {
  let painel = document.getElementById(
    "painel-catalogo-importacoes"
  );

  if (painel) return painel;

  const corpoTabela = document.getElementById(
    "tabela-lotes-importacao"
  );

  if (!corpoTabela) return null;

  const tabelaVisual = corpoTabela.closest("table") || corpoTabela;
  const contenedor = tabelaVisual.parentElement;

  if (!contenedor) return null;

  painel = document.createElement("section");
  painel.id = "painel-catalogo-importacoes";
  painel.className = "card";
  painel.style.cssText = [
    "margin-bottom: 18px",
    "padding: 18px",
    "border: 1px solid var(--border-color, rgba(128,128,128,.25))",
    "border-radius: 12px"
  ].join(";");

  painel.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:8px">
      <div>
        <strong style="font-size:1rem">Históricos disponíveis para importação</strong>
        <div class="account-detail">
          Selecione um histórico validado para registrar um novo lote de auditoria.
        </div>
      </div>
      <button type="button" class="refresh-button" id="atualizar-catalogo-importacoes">
        Atualizar históricos
      </button>
    </div>
    <div id="catalogo-importacoes-lista">
      <div class="table-empty">Consultando históricos disponíveis...</div>
    </div>
    <div id="catalogo-importacoes-status" class="account-detail" aria-live="polite" style="margin-top:10px"></div>
  `;

  contenedor.insertBefore(painel, tabelaVisual);

  return painel;
}

function atualizarCatalogoImportacoes(historicos) {
  const lista = document.getElementById(
    "catalogo-importacoes-lista"
  );

  if (!lista) return;

  if (!Array.isArray(historicos) || historicos.length === 0) {
    lista.innerHTML = `
      <div class="table-empty">
        Nenhum histórico autorizado foi localizado.
      </div>
    `;
    return;
  }

  lista.innerHTML = historicos.map(historico => {
    const conta = escaparHTML(historico.conta || "Conta não identificada");
    const corretora = escaparHTML(historico.corretora || "Corretora não identificada");
    const plataforma = escaparHTML(historico.plataforma || "N/D");
    const arquivo = escaparHTML(historico.nome_arquivo || "Arquivo não identificado");
    const arquivoId = escaparHTML(historico.arquivo_id || "");

    const disponivel = historico.disponivel === true;

    const situacao = disponivel
      ? '<span class="status-ok">● Arquivo e conta disponíveis</span>'
      : '<span class="status-wait">● Arquivo ou conta indisponível</span>';

    return `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;padding:12px 0;border-top:1px solid var(--border-color, rgba(128,128,128,.18))">
        <div style="min-width:220px;flex:1">
          <strong>${corretora} · ${plataforma}</strong>
          <small class="account-detail">${conta}</small>
          <small class="account-detail">${arquivo}</small>
          <small class="account-detail">${situacao}</small>
        </div>
        <button
          type="button"
          class="refresh-button botao-registrar-historico"
          data-arquivo-id="${arquivoId}"
          ${disponivel ? "" : "disabled"}
        >
          Registrar novo lote
        </button>
      </div>
    `;
  }).join("");
}

function atualizarStatusCatalogoImportacoes(mensagem, erro = false) {
  const elemento = document.getElementById(
    "catalogo-importacoes-status"
  );

  if (!elemento) return;

  elemento.textContent = mensagem || "";
  elemento.className = erro ? "status-wait" : "account-detail";
}

async function carregarCatalogoImportacoes() {
  const painel = garantirPainelCatalogoImportacoes();

  if (!painel) return;

  const lista = document.getElementById(
    "catalogo-importacoes-lista"
  );

  if (lista && !catalogoImportacoesCarregado) {
    lista.innerHTML = `
      <div class="table-empty">Consultando históricos disponíveis...</div>
    `;
  }

  try {
    const resposta = await fetch("/api/importacoes/catalogo", {
      cache: "no-store"
    });

    const dados = await resposta.json().catch(() => ({}));

    if (!resposta.ok) {
      throw new Error(
        dados.detail || `Erro HTTP ${resposta.status}`
      );
    }

    if (dados.status !== "consulta_concluida") {
      throw new Error("A consulta do catálogo não foi concluída.");
    }

    atualizarCatalogoImportacoes(dados.historicos || []);
    atualizarStatusCatalogoImportacoes(
      `${Number(dados.total_historicos || 0)} histórico(s) cadastrado(s) no catálogo.`
    );

    catalogoImportacoesCarregado = true;

  } catch (erro) {
    atualizarStatusCatalogoImportacoes(
      `Não foi possível consultar os históricos: ${erro.message}`,
      true
    );

    if (lista && !catalogoImportacoesCarregado) {
      lista.innerHTML = `
        <div class="table-empty">
          Não foi possível carregar o catálogo de históricos.
        </div>
      `;
    }

    console.error("Erro ao carregar catálogo de importações:", erro);
  }
}

async function registrarHistoricoImportacao(arquivoId, botao) {
  if (!arquivoId || operacaoImportacaoEmAndamento) return;

  operacaoImportacaoEmAndamento = true;

  if (botao) {
    botao.disabled = true;
    botao.textContent = "Registrando...";
  }

  atualizarStatusCatalogoImportacoes(
    "Registrando novo lote de auditoria. Nenhum registro financeiro será importado..."
  );

  try {
    const resposta = await fetch("/api/importacoes/registrar", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        arquivo_id: arquivoId
      })
    });

    const dados = await resposta.json().catch(() => ({}));

    if (!resposta.ok) {
      throw new Error(
        dados.detail || `Erro HTTP ${resposta.status}`
      );
    }

    const lote = dados.lote || {};
    const uuid = lote.uuid || "UUID não retornado";

    atualizarStatusCatalogoImportacoes(
      `Novo lote registrado. UUID: ${uuid}. Nenhum registro financeiro foi inserido.`
    );

    await carregarLotesImportacao();
    await carregarCatalogoImportacoes();

  } catch (erro) {
    atualizarStatusCatalogoImportacoes(
      `Não foi possível registrar o lote: ${erro.message}`,
      true
    );

    console.error("Erro ao registrar lote pelo dashboard:", erro);

  } finally {
    operacaoImportacaoEmAndamento = false;

    if (botao) {
      botao.disabled = false;
      botao.textContent = "Registrar novo lote";
    }
  }
}

async function importarLotePeloDashboard(loteUuid, botao) {
  if (!loteUuid || operacaoImportacaoEmAndamento) return;

  const confirmado = window.confirm(
    "Confirma a importação dos registros financeiros deste lote? " +
    "Esta ação gravará os registros na conta correspondente."
  );

  if (!confirmado) return;

  operacaoImportacaoEmAndamento = true;

  if (botao) {
    botao.disabled = true;
    botao.textContent = "Importando...";
  }

  try {
    const resposta = await fetch(
      `/api/importacoes/lotes/${encodeURIComponent(loteUuid)}/importar`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({})
      }
    );

    const dados = await resposta.json().catch(() => ({}));

    if (!resposta.ok) {
      throw new Error(
        dados.detail || `Erro HTTP ${resposta.status}`
      );
    }

    const resultado = dados.resultado || {};
    const status = resultado.status || "Importação executada";

    window.alert(
      `Importação processada.\n\n` +
      `Lote: ${loteUuid}\n` +
      `Resultado: ${status}\n\n` +
      `Os indicadores serão atualizados no dashboard.`
    );

    await carregarLotesImportacao();
    await carregarDetalhesLote(loteUuid);

  } catch (erro) {
    window.alert(
      `Não foi possível executar a importação:\n${erro.message}`
    );

    console.error("Erro ao importar lote pelo dashboard:", erro);

  } finally {
    operacaoImportacaoEmAndamento = false;

    if (botao) {
      botao.disabled = false;
      botao.textContent = "Importar registros";
    }
  }
}

/* IMPORTAÇÕES - TABELA DE LOTES */

function atualizarTabelaLotesImportacao(lotes) {
  const tabela = document.getElementById("tabela-lotes-importacao");

  if (!tabela) return;

  if (!Array.isArray(lotes) || lotes.length === 0) {
    tabela.innerHTML = `
      <tr>
        <td colspan="8" class="table-empty">
          Nenhum lote de importação registrado.
        </td>
      </tr>
    `;
    return;
  }

  tabela.innerHTML = lotes.map(lote => {
    const corretora = escaparHTML(
      lote.corretora || "Corretora não identificada"
    );

    const conta = escaparHTML(
      lote.conta || `Conta ID ${lote.conta_id}`
    );

    const plataforma = escaparHTML(lote.plataforma || "N/D");
    const arquivo = escaparHTML(lote.nome_arquivo || "Arquivo não identificado");
    const uuid = escaparHTML(lote.uuid || "");

    const inseridos = Number(lote.quantidade_inserida || 0);
    const analisados = Number(lote.quantidade_analisada || 0);
    const pendentes = Number(lote.quantidade_pendente || 0);

    const situacao = obterSituacaoLote(
      lote.status,
      lote.revertido_em
    );

    const data = formatarData(
      lote.concluido_em ||
      lote.confirmado_em ||
      lote.criado_em
    );

    return `
      <tr>
        <td>
          <strong>${corretora}</strong>
          <small class="account-detail">${conta}</small>
          <small class="account-detail">UUID: ${uuid}</small>
        </td>

        <td>${plataforma}</td>

        <td>
          <strong>${arquivo}</strong>
          <small class="account-detail">
            Importador ${escaparHTML(lote.versao_importador || "N/D")}
          </small>
        </td>        <td>
          <strong>${inseridos.toLocaleString("pt-BR")}</strong>
          <small class="account-detail">
            de ${analisados.toLocaleString("pt-BR")} analisados
          </small>
        </td>

        <td>
          <strong>${pendentes.toLocaleString("pt-BR")}</strong>
        </td>

        <td>
          <span class="${situacao.classe}">
            ● ${escaparHTML(situacao.texto)}
          </span>
        </td>

        <td title="${escaparHTML(data)}">
          ${escaparHTML(data)}
        </td>

        <td>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <button
              type="button"
              class="refresh-button botao-detalhes-lote"
              data-lote-uuid="${uuid}"
            >
              Ver detalhes
            </button>
            ${lote.status === "pre_visualizacao" ? `
              <button
                type="button"
                class="refresh-button botao-importar-lote"
                data-lote-uuid="${uuid}"
              >
                Importar registros
              </button>
            ` : ""}
          </div>
        </td>
      </tr>
    `;
  }).join("");
}

/* IMPORTAÇÕES - CARREGAMENTO DA API */

async function carregarLotesImportacao() {
  const tabela = document.getElementById("tabela-lotes-importacao");

  if (!tabela) return;

  const numeroRequisicao = ++requisicaoImportacoes;

  try {
    const resposta = await fetch("/api/importacoes/lotes", {
      cache: "no-store"
    });

    if (!resposta.ok) {
      throw new Error(`Erro HTTP ${resposta.status}`);
    }

    const dados = await resposta.json();

    if (numeroRequisicao !== requisicaoImportacoes) return;

    if (dados.status !== "consulta_concluida") {
      throw new Error("A API não retornou uma consulta válida de importações.");
    }

    atualizarIndicadoresImportacao(dados.indicadores || {});
    atualizarTabelaLotesImportacao(dados.lotes || []);

    const atualizacao = document.getElementById(
      "importacoes-atualizacao"
    );

    if (atualizacao) {
      atualizacao.textContent =
        `Atualizado: ${formatarData(dados.atualizado_em)}`;
    }

  } catch (erro) {
    if (numeroRequisicao !== requisicaoImportacoes) return;

    const atualizacao = document.getElementById(
      "importacoes-atualizacao"
    );

    if (atualizacao) {
      atualizacao.textContent = "Falha ao consultar importações";
    }

    if (tabela) {
      tabela.innerHTML = `
        <tr>
          <td colspan="8" class="table-empty">
            Não foi possível carregar os lotes de importação.
            Verifique a conexão com o servidor.
          </td>
        </tr>
      `;
    }

    console.error("Erro ao carregar lotes de importação:", erro);
  }
}

/* IMPORTAÇÕES - PAINEL DE REVERSÃO */

function garantirPainelReversao() {
  const painel = document.getElementById(
    "importacao-detalhes-painel"
  );

  if (!painel) return null;

  let area = document.getElementById("painel-acoes-reversao");

  if (area) return area;

  area = document.createElement("section");
  area.id = "painel-acoes-reversao";
  area.className = "card";
  area.style.margin = "18px 0";
  area.style.padding = "18px";
  area.style.border = "1px solid var(--border-color, #d9dee7)";
  area.style.borderRadius = "10px";

  area.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;">
      <div>
        <strong style="display:block;margin-bottom:5px;">
          Administração do lote
        </strong>
        <small class="account-detail">
          Analise os registros antes de confirmar uma reversão.
        </small>
      </div>

      <button
        type="button"
        class="refresh-button"
        id="botao-analisar-reversao"
      >
        Analisar reversão
      </button>
    </div>

    <div
      id="reversao-resultado"
      style="margin-top:14px;"
      aria-live="polite"
    ></div>

    <div
      id="reversao-confirmacao"
      style="display:none;margin-top:14px;"
    >
      <button
        type="button"
        class="refresh-button"
        id="botao-confirmar-reversao"
        style="background:#b45309;"
      >
        Confirmar reversão do lote
      </button>

      <small class="account-detail" style="display:block;margin-top:8px;">
        A execução fará uma nova verificação de integridade antes de excluir os registros.
      </small>
    </div>
  `;

  painel.prepend(area);

  const botaoAnalisar = area.querySelector(
    "#botao-analisar-reversao"
  );

  const botaoConfirmar = area.querySelector(
    "#botao-confirmar-reversao"
  );

  botaoAnalisar.addEventListener("click", analisarReversaoLote);
  botaoConfirmar.addEventListener("click", confirmarReversaoLote);

  return area;
}

function limparPainelReversao() {
  previaReversaoAtual = null;

  const resultado = document.getElementById("reversao-resultado");
  const confirmacao = document.getElementById("reversao-confirmacao");
  const botaoAnalisar = document.getElementById("botao-analisar-reversao");

  if (resultado) resultado.innerHTML = "";

  if (confirmacao) confirmacao.style.display = "none";

  if (botaoAnalisar) {
    botaoAnalisar.disabled = false;
    botaoAnalisar.textContent = "Analisar reversão";
  }
}

function localizarContadoresReversao(dados) {
  const fontes = [
    dados?.contadores,
    dados?.resumo,
    dados?.resultado,
    dados?.previa,
    dados
  ].filter(item => item && typeof item === "object");

  function procurar(chaves) {
    for (const fonte of fontes) {
      for (const chave of chaves) {
        const valor = obterNumero(fonte[chave]);

        if (valor !== null) return valor;
      }
    }

    return null;
  }

  return {
    total: procurar([
      "total_itens",
      "total_registros",
      "total",
      "quantidade_total"
    ]),
    elegiveis: procurar([
      "elegiveis",
      "quantidade_elegivel",
      "quantidade_elegiveis",
      "total_elegiveis",
      "registros_elegiveis"
    ]),
    conflitos: procurar([
      "conflitos",
      "quantidade_conflitos",
      "total_conflitos",
      "registros_em_conflito"
    ]),
    preservados: procurar([
      "preservados",
      "quantidade_preservados",
      "total_preservados",
      "registros_preservados"
    ]),
    naoAplicaveis: procurar([
      "nao_aplicaveis",
      "não_aplicáveis",
      "quantidade_nao_aplicavel",
      "quantidade_nao_aplicaveis",
      "total_nao_aplicaveis"
    ]),
    excluidos: procurar([
      "excluidos",
      "excluídos",
      "quantidade_excluidos",
      "total_excluidos"
    ])
  };
}

function formatarContadorReversao(valor) {
  return valor === null
    ? "Não informado"
    : Number(valor).toLocaleString("pt-BR");
}

function exibirResultadoReversao(dados, tipo) {
  const resultado = document.getElementById("reversao-resultado");
  const confirmacao = document.getElementById("reversao-confirmacao");

  if (!resultado) return;

  const contadores = localizarContadoresReversao(dados);

  if (tipo === "previa") {
    const podeConfirmar =
      contadores.elegiveis !== null &&
      contadores.elegiveis > 0 &&
      contadores.conflitos === 0;

    resultado.innerHTML = `
      <div style="padding:14px;border-radius:8px;background:var(--surface-secondary, rgba(120,130,150,.08));">
        <strong style="display:block;margin-bottom:10px;">
          Resultado da análise
        </strong>

        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px;">
          <div>
            <small class="account-detail">Elegíveis para exclusão</small>
            <strong style="display:block;font-size:20px;">
              ${formatarContadorReversao(contadores.elegiveis)}
            </strong>
          </div>

          <div>
            <small class="account-detail">Conflitos</small>
            <strong style="display:block;font-size:20px;">
              ${formatarContadorReversao(contadores.conflitos)}
            </strong>
          </div>

          <div>
            <small class="account-detail">Preservados</small>
            <strong style="display:block;font-size:20px;">
              ${formatarContadorReversao(contadores.preservados)}
            </strong>
          </div>

          <div>
            <small class="account-detail">Não aplicáveis</small>
            <strong style="display:block;font-size:20px;">
              ${formatarContadorReversao(contadores.naoAplicaveis)}
            </strong>
          </div>
        </div>

        <p style="margin:12px 0 0;">
          ${podeConfirmar
            ? "A análise não identificou conflitos. A reversão pode ser confirmada."
            : contadores.conflitos > 0
              ? "Foram encontrados conflitos. Os registros em conflito não serão excluídos."
              : "Não há registros elegíveis para reversão neste lote."}
        </p>
      </div>
    `;

    if (confirmacao) {
      confirmacao.style.display = podeConfirmar ? "block" : "none";
    }

    return;
  }

  resultado.innerHTML = `
    <div style="padding:14px;border-radius:8px;background:var(--surface-secondary, rgba(120,130,150,.08));">
      <strong style="display:block;margin-bottom:8px;">
        Resultado da execução
      </strong>

      <p style="margin:0 0 10px;">
        ${escaparHTML(
          dados.mensagem ||
          dados.resultado ||
          "A solicitação de reversão foi processada pela API."
        )}
      </p>

      <pre style="white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;max-height:260px;overflow:auto;">${escaparHTML(
        JSON.stringify(dados, null, 2)
      )}</pre>
    </div>
  `;

  if (confirmacao) confirmacao.style.display = "none";
}

async function analisarReversaoLote() {
  if (!loteDetalheAtual) return;

  const botao = document.getElementById("botao-analisar-reversao");
  const resultado = document.getElementById("reversao-resultado");
  const confirmacao = document.getElementById("reversao-confirmacao");

  previaReversaoAtual = null;

  if (confirmacao) confirmacao.style.display = "none";

  if (botao) {
    botao.disabled = true;
    botao.textContent = "Analisando...";
  }

  if (resultado) {
    resultado.textContent = "Verificando a integridade dos registros do lote...";
  }

  try {
    const resposta = await fetch(
      `/api/importacoes/lotes/${encodeURIComponent(loteDetalheAtual)}/previa-reversao`,
      {
        method: "GET",
        cache: "no-store"
      }
    );

    const dados = await resposta.json();

    if (!resposta.ok) {
      throw new Error(
        dados.detail || `Erro HTTP ${resposta.status}`
      );
    }

    previaReversaoAtual = dados;

    exibirResultadoReversao(dados, "previa");

  } catch (erro) {
    if (resultado) {
      resultado.innerHTML = `
        <p class="status-wait">
          Não foi possível analisar a reversão:
          ${escaparHTML(erro.message)}
        </p>
      `;
    }

    console.error("Erro ao analisar reversão do lote:", erro);

  } finally {
    if (botao) {
      botao.disabled = false;
      botao.textContent = "Analisar novamente";
    }
  }
}

async function confirmarReversaoLote() {
  if (!loteDetalheAtual || !previaReversaoAtual || reversaoEmExecucao) {
    return;
  }

  const contadores = localizarContadoresReversao(
    previaReversaoAtual
  );

  if (contadores.elegiveis === null || contadores.elegiveis <= 0) {
    alert("Não existem registros elegíveis para reversão.");
    return;
  }

  const uuidConfirmado = loteDetalheAtual;

  const mensagem =
    `Confirma a reversão deste lote?\n\n` +
    `Registros elegíveis na análise: ${contadores.elegiveis}\n` +
    `Conflitos identificados: ${contadores.conflitos ?? "Não informado"}\n\n` +
    `A execução fará uma nova verificação de integridade. ` +
    `Registros modificados ou com conflito serão preservados.`;

  if (!window.confirm(mensagem)) return;

  reversaoEmExecucao = true;

  const botao = document.getElementById(
    "botao-confirmar-reversao"
  );

  const resultado = document.getElementById(
    "reversao-resultado"
  );

  if (botao) {
    botao.disabled = true;
    botao.textContent = "Executando reversão...";
  }

  if (resultado) {
    resultado.textContent =
      "Executando reversão e verificando novamente os registros...";
  }

  try {
    const resposta = await fetch(
      `/api/importacoes/lotes/${encodeURIComponent(uuidConfirmado)}/reverter`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          confirmar: true
        })
      }
    );

    const dados = await resposta.json();

    if (!resposta.ok) {
      throw new Error(
        dados.detail || `Erro HTTP ${resposta.status}`
      );
    }

    previaReversaoAtual = null;

    exibirResultadoReversao(dados, "execucao");

    await Promise.all([
      carregarDetalhesLote(uuidConfirmado),
      carregarLotesImportacao(),
      carregarResultadoHistorico()
    ]);

    const resultadoAtual = document.getElementById(
      "reversao-resultado"
    );

    if (resultadoAtual) {
      exibirResultadoReversao(dados, "execucao");
    }

  } catch (erro) {
    if (resultado) {
      resultado.innerHTML = `
        <p class="status-wait">
          A reversão não foi concluída:
          ${escaparHTML(erro.message)}
        </p>
      `;
    }

    console.error("Erro ao executar reversão:", erro);

  } finally {
    reversaoEmExecucao = false;

    const botaoAtual = document.getElementById(
      "botao-confirmar-reversao"
    );

    if (botaoAtual) {
      botaoAtual.disabled = false;
      botaoAtual.textContent = "Confirmar reversão do lote";
    }
  }
}

/* IMPORTAÇÕES - LIMPEZA DOS DETALHES */

function limparDetalhesLote() {
  loteDetalheAtual = null;
  limparPainelReversao();

  const campos = [
    "detalhe-lote-uuid",
    "detalhe-lote-conta",
    "detalhe-lote-corretora",
    "detalhe-lote-plataforma",
    "detalhe-lote-arquivo",
    "detalhe-lote-versao",
    "detalhe-lote-hash",
    "detalhe-lote-analisados",
    "detalhe-lote-inseridos",
    "detalhe-lote-duplicados",
    "detalhe-lote-pendentes",
    "detalhe-lote-rejeitados",
    "detalhe-lote-criado",
    "detalhe-lote-confirmado",
    "detalhe-lote-concluido",
    "detalhe-lote-revertido"
  ];

  campos.forEach(id => {
    const elemento = document.getElementById(id);

    if (elemento) {
      elemento.textContent = "—";
    }
  });

  const observacoes = document.getElementById(
    "detalhe-lote-observacoes"
  );

  if (observacoes) {
    observacoes.textContent = "Nenhuma observação registrada.";
  }

  const total = document.getElementById(
    "detalhe-lote-total-registros"
  );

  if (total) {
    total.textContent = "0 registros";
  }

  const tabela = document.getElementById(
    "tabela-registros-lote"
  );

  if (tabela) {
    tabela.innerHTML = `
      <tr>
        <td colspan="8" class="table-empty">
          Aguardando consulta dos registros vinculados.
        </td>
      </tr>
    `;
  }
}

/* IMPORTAÇÕES - PREENCHIMENTO DOS DETALHES */

function atualizarDetalhesLote(dados) {
  const lote = dados.lote || {};

  const painel = document.getElementById(
    "importacao-detalhes-painel"
  );

  if (!painel) return;

  loteDetalheAtual = lote.uuid || loteDetalheAtual;

  garantirPainelReversao();

  const titulo = document.getElementById(
    "importacao-detalhes-titulo"
  );

  const atualizacao = document.getElementById(
    "importacao-detalhes-atualizacao"
  );

  const situacaoElemento = document.getElementById(
    "importacao-detalhes-situacao"
  );

  const situacao = obterSituacaoLote(
    lote.status,
    lote.revertido_em
  );

  if (titulo) {
    titulo.textContent =
      `Detalhes da importação · ${lote.nome_arquivo || "Arquivo não identificado"}`;
  }

  if (atualizacao) {
    atualizacao.textContent =
      `Consulta realizada em ${formatarData(dados.atualizado_em)}`;
  }

  if (situacaoElemento) {
    situacaoElemento.textContent = `● ${situacao.texto}`;
    situacaoElemento.className = situacao.classe;
  }

  function preencherCampo(id, valor) {
    const elemento = document.getElementById(id);

    if (elemento) {
      elemento.textContent =
        valor === null || valor === undefined || valor === ""
          ? "—"
          : String(valor);
    }
  }

  function preencherQuantidade(id, valor) {
    preencherCampo(
      id,
      Number(valor || 0).toLocaleString("pt-BR")
    );
  }

  preencherCampo("detalhe-lote-uuid", lote.uuid);
  preencherCampo("detalhe-lote-conta", lote.conta);
  preencherCampo("detalhe-lote-corretora", lote.corretora);
  preencherCampo("detalhe-lote-plataforma", lote.plataforma);
  preencherCampo("detalhe-lote-arquivo", lote.nome_arquivo);
  preencherCampo("detalhe-lote-versao", lote.versao_importador);
  preencherCampo("detalhe-lote-hash", lote.hash_arquivo);

  preencherQuantidade(
    "detalhe-lote-analisados",
    lote.quantidade_analisada
  );

  preencherQuantidade(
    "detalhe-lote-inseridos",
    lote.quantidade_inserida
  );

  preencherQuantidade(
    "detalhe-lote-duplicados",
    lote.quantidade_duplicada
  );

  preencherQuantidade(
    "detalhe-lote-pendentes",
    lote.quantidade_pendente
  );

  preencherQuantidade(
    "detalhe-lote-rejeitados",
    lote.quantidade_rejeitada
  );

  preencherCampo(
    "detalhe-lote-criado",
    formatarDataDetalhe(lote.criado_em)
  );

  preencherCampo(
    "detalhe-lote-confirmado",
    formatarDataDetalhe(lote.confirmado_em)
  );

  preencherCampo(
    "detalhe-lote-concluido",
    formatarDataDetalhe(lote.concluido_em)
  );

  preencherCampo(
    "detalhe-lote-revertido",
    formatarDataDetalhe(lote.revertido_em)
  );

  const observacoes = document.getElementById(
    "detalhe-lote-observacoes"
  );

  if (observacoes) {
    const partes = [];

    if (lote.observacoes) {
      partes.push(`Observações:\n${lote.observacoes}`);
    }

    if (lote.metadados) {
      const metadados = typeof lote.metadados === "string"
        ? lote.metadados
        : JSON.stringify(lote.metadados, null, 2);

      partes.push(`Metadados:\n${metadados}`);
    }

    observacoes.textContent = partes.length
      ? partes.join("\n\n")
      : "Nenhuma observação ou metadado adicional registrado.";
  }

  atualizarTabelaRegistrosLote(
    dados.registros || []
  );

  const total = document.getElementById(
    "detalhe-lote-total-registros"
  );

  if (total) {
    const quantidade = Number(
      dados.total_registros_vinculados || 0
    );

    total.textContent =
      `${quantidade.toLocaleString("pt-BR")} registro(s)`;
  }

  const statusPermiteReversao = [
    "importado",
    "importado_parcial",
    "reversao_parcial"
  ].includes(lote.status);

  // Bloqueio visual adicional. A proteção obrigatória também deve
  // ser aplicada e validada no endpoint de reversão do backend.
  const corretoraProtegida =
    corretoraPossuiProtecaoContraReversao(lote);

  const podeReverter =
    statusPermiteReversao && !corretoraProtegida;

  const areaReversao = document.getElementById(
    "painel-acoes-reversao"
  );

  if (areaReversao) {
    areaReversao.style.display = podeReverter
      ? "block"
      : "none";
  }

  painel.hidden = false;

  painel.scrollIntoView({
    behavior: "smooth",
    block: "start"
  });
}

/* IDENTIFICAÇÃO DE CORRETORAS COM REVERSÃO BLOQUEADA */

function corretoraPossuiProtecaoContraReversao(lote) {
  if (!lote || typeof lote !== "object") return false;

  const possiveisNomes = [
    lote.corretora,
    lote.corretora_nome,
    lote.nome_corretora,
    lote.broker,
    lote.broker_name
  ];

  const nomes = possiveisNomes
    .map(valor => {
      if (valor && typeof valor === "object") {
        return (
          valor.nome ||
          valor.name ||
          valor.razao_social ||
          valor.apelido ||
          ""
        );
      }

      return valor ?? "";
    })
    .map(valor =>
      String(valor)
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, " ")
        .trim()
    )
    .filter(Boolean);

  return nomes.some(nome =>
    nome === "hfm" ||
    nome.includes("hfm") ||
    nome.includes("hf markets") ||
    nome.includes("hfmarkets") ||
    nome.includes("hantec")
  );
}

/* IMPORTAÇÕES - REGISTROS VINCULADOS */

function atualizarTabelaRegistrosLote(registros) {
  const tabela = document.getElementById(
    "tabela-registros-lote"
  );

  if (!tabela) return;

  if (!Array.isArray(registros) || registros.length === 0) {
    tabela.innerHTML = `
      <tr>
        <td colspan="8" class="table-empty">
          Nenhum registro vinculado encontrado para este lote.        </td>
      </tr>
    `;
    return;
  }

  tabela.innerHTML = registros.map(registro => {
    const id = escaparHTML(registro.id);
    const tipo = escaparHTML(
      registro.tipo_registro || "Não identificado"
    );

    const tabelaDestino = escaparHTML(
      registro.tabela_destino || "—"
    );

    const registroId = escaparHTML(
      registro.registro_id ?? "—"
    );

    const identificador = escaparHTML(
      registro.identificador_externo || "—"
    );

    const acao = escaparHTML(
      registro.acao || "—"
    );

    const estadoOriginal = registro.estado_reversao || "";
    const estado = escaparHTML(
      obterSituacaoRegistro(estadoOriginal)
    );

    const estadoClasse = [
      "revertido",
      "excluido",
      "nao_aplicavel"
    ].includes(estadoOriginal)
      ? "status-muted"
      : [
          "erro",
          "conflito"
        ].includes(estadoOriginal)
          ? "status-wait"
          : "status-ok";

    const registrado = escaparHTML(
      formatarDataDetalhe(registro.registrado_em)
    );

    const motivo = registro.motivo
      ? `<small class="account-detail">Motivo: ${escaparHTML(registro.motivo)}</small>`
      : "";

    return `
      <tr>
        <td>${id}</td>

        <td>
          <strong>${tipo}</strong>
          ${motivo}
        </td>

        <td>${tabelaDestino}</td>

        <td>${registroId}</td>

        <td>${identificador}</td>

        <td>${acao}</td>

        <td>
          <span class="${estadoClasse}">
            ● ${estado}
          </span>

          ${registro.revertido_em
            ? `<small class="account-detail">Em ${escaparHTML(formatarData(registro.revertido_em))}</small>`
            : ""}
        </td>

        <td>${registrado}</td>
      </tr>
    `;
  }).join("");
}

/* IMPORTAÇÕES - CONSULTA DETALHADA PELA API */

async function carregarDetalhesLote(loteUuid) {
  if (!loteUuid) return;

  const painel = document.getElementById(
    "importacao-detalhes-painel"
  );

  if (!painel) return;

  const numeroRequisicao = ++requisicaoDetalhesLote;

  painel.hidden = false;

  limparDetalhesLote();

  loteDetalheAtual = loteUuid;

  const titulo = document.getElementById(
    "importacao-detalhes-titulo"
  );

  const atualizacao = document.getElementById(
    "importacao-detalhes-atualizacao"
  );

  const situacao = document.getElementById(
    "importacao-detalhes-situacao"
  );

  if (titulo) {
    titulo.textContent = "Carregando detalhes da importação...";
  }

  if (atualizacao) {
    atualizacao.textContent = `Consultando lote ${loteUuid}`;
  }

  atualizarStatus(
    situacao,
    "● Consultando",
    "status-wait"
  );

  const tabela = document.getElementById(
    "tabela-registros-lote"
  );

  if (tabela) {
    tabela.innerHTML = `
      <tr>
        <td colspan="8" class="table-empty">
          Consultando registros vinculados ao lote...
        </td>
      </tr>
    `;
  }

  try {
    const resposta = await fetch(
      `/api/importacoes/lotes/${encodeURIComponent(loteUuid)}`,
      {
        cache: "no-store"
      }
    );

    if (!resposta.ok) {
      let mensagem = `Erro HTTP ${resposta.status}`;

      try {
        const erroAPI = await resposta.json();

        if (erroAPI.detail) {
          mensagem = erroAPI.detail;
        }
      } catch {
        // Mantém a mensagem HTTP original.
      }

      throw new Error(mensagem);
    }

    const dados = await resposta.json();

    if (numeroRequisicao !== requisicaoDetalhesLote) {
      return;
    }

    if (dados.status !== "consulta_concluida" || !dados.lote) {
      throw new Error(
        "A API não retornou os detalhes esperados do lote."
      );
    }

    atualizarDetalhesLote(dados);

  } catch (erro) {
    if (numeroRequisicao !== requisicaoDetalhesLote) {
      return;
    }

    if (titulo) {
      titulo.textContent = "Não foi possível consultar o lote";
    }

    if (atualizacao) {
      atualizacao.textContent = erro.message;
    }

    atualizarStatus(
      situacao,
      "● Falha na consulta",
      "status-wait"
    );

    if (tabela) {
      tabela.innerHTML = `
        <tr>
          <td colspan="8" class="table-empty">
            Não foi possível consultar os registros deste lote.
            ${escaparHTML(erro.message)}
          </td>
        </tr>
      `;
    }

    console.error(
      "Erro ao consultar detalhes do lote:",
      erro
    );
  }
}/* IMPORTAÇÕES - AÇÕES DOS LOTES */

function configurarAcoesImportacao() {
  const tabela = document.getElementById(
    "tabela-lotes-importacao"
  );

  if (tabela) {
    tabela.addEventListener("click", evento => {
      const botaoImportar = evento.target.closest(
        ".botao-importar-lote"
      );

      if (botaoImportar) {
        importarLotePeloDashboard(
          botaoImportar.dataset.loteUuid,
          botaoImportar
        );
        return;
      }

      const botaoDetalhes = evento.target.closest(
        ".botao-detalhes-lote"
      );

      if (!botaoDetalhes) return;

      carregarDetalhesLote(
        botaoDetalhes.dataset.loteUuid
      );
    });
  }

  const painelCatalogo = garantirPainelCatalogoImportacoes();

  if (painelCatalogo) {
    painelCatalogo.addEventListener("click", evento => {
      const botaoRegistrar = evento.target.closest(
        ".botao-registrar-historico"
      );

      if (botaoRegistrar) {
        registrarHistoricoImportacao(
          botaoRegistrar.dataset.arquivoId,
          botaoRegistrar
        );
        return;
      }

      const botaoAtualizar = evento.target.closest(
        "#atualizar-catalogo-importacoes"
      );

      if (botaoAtualizar) {
        carregarCatalogoImportacoes();
      }
    });

    carregarCatalogoImportacoes();
  }

  const botaoFechar = document.getElementById(
    "fechar-detalhes-lote"
  );

  if (botaoFechar) {
    botaoFechar.addEventListener("click", () => {
      requisicaoDetalhesLote++;
      loteDetalheAtual = null;
      previaReversaoAtual = null;

      const painel = document.getElementById(
        "importacao-detalhes-painel"
      );

      if (painel) {
        painel.hidden = true;
      }
    });
  }
}

/* STATUS DOS CONECTORES */

function atualizarStatusConectores(contas) {
  const plataformas = ["MT4", "MT5"];

  plataformas.forEach(plataforma => {
    const elemento = document.getElementById(
      plataforma === "MT4" ? "mt4-status" : "mt5-status"
    );

    const contasPlataforma = contas.filter(
      conta => conta.plataforma === plataforma
    );

    if (contasPlataforma.length === 0) {
      atualizarStatus(elemento, "● Não cadastrado", "status-muted");
      return;
    }

    const online = contasPlataforma.some(conta => conta.conectado);

    atualizarStatus(
      elemento,
      online ? "● Online" : "● Offline",
      online ? "status-ok" : "status-wait"
    );
  });
}

/* DIAGNÓSTICO DO BANCO */

async function atualizarDiagnostico() {
  const elemento = document.getElementById("db-status");

  atualizarStatus(elemento, "● Verificando", "status-wait");

  try {
    const resposta = await fetch("/api/health", {
      cache: "no-store"
    });

    if (!resposta.ok) {
      throw new Error("Falha na consulta do sistema.");
    }

    const dados = await resposta.json();
    const banco = dados.banco_de_dados;

    if (banco.status === "conectado") {
      atualizarStatus(elemento, "● Conectado", "status-ok");
    } else if (banco.status === "nao_configurado") {
      atualizarStatus(elemento, "● Não configurado", "status-wait");
    } else {
      atualizarStatus(elemento, "● Erro de conexão", "status-wait");
      elemento.title = banco.mensagem || "";
    }
  } catch (erro) {
    atualizarStatus(elemento, "● Indisponível", "status-wait");
  }
}

/* EVOLUÇÃO PATRIMONIAL - MENSAGENS */

function mostrarMensagemEvolucao(mensagem) {
  const elemento = document.getElementById("evolucao-carregamento");

  if (!elemento) return;

  elemento.textContent = mensagem;
  elemento.style.display = "flex";
}

function ocultarMensagemEvolucao() {
  const elemento = document.getElementById("evolucao-carregamento");

  if (!elemento) return;

  elemento.style.display = "none";
}

/* EVOLUÇÃO PATRIMONIAL - SELETOR DE PERÍODO */

function configurarBotoesEvolucao() {
  const botoes = document.querySelectorAll(
    "#evolucao-periodos [data-periodo]"
  );

  botoes.forEach(botao => {
    botao.addEventListener("click", () => {
      const periodo = botao.dataset.periodo;

      if (!["24h", "7d", "30d", "90d"].includes(periodo)) {
        return;
      }

      if (periodo === periodoEvolucao) return;

      periodoEvolucao = periodo;

      botoes.forEach(item => {
        item.classList.toggle("active", item === botao);
      });

      carregarEvolucao();
    });
  });
}

/* EVOLUÇÃO PATRIMONIAL - SELETOR DE MOEDA */

function atualizarSeletorMoedas(series) {
  const seletor = document.getElementById("evolucao-moeda");

  if (!seletor) return;

  const moedas = (series || [])
    .map(item => item.moeda)
    .filter(Boolean);

  const moedasUnicas = [...new Set(moedas)].sort();

  if (moedasUnicas.length === 0) {
    seletor.innerHTML = '<option value="">Sem moedas disponíveis</option>';
    moedaEvolucao = "";
    return;
  }

  if (!moedasUnicas.includes(moedaEvolucao)) {
    moedaEvolucao = moedasUnicas[0];
  }

  seletor.innerHTML = moedasUnicas.map(moeda => `
    <option value="${escaparHTML(moeda)}">
      ${escaparHTML(moeda)}
    </option>
  `).join("");  seletor.value = moedaEvolucao;
}

/* EVOLUÇÃO PATRIMONIAL - CARREGAMENTO DA API */

async function carregarEvolucao() {
  const canvas = document.getElementById("evolucao-grafico");

  if (!canvas) return;

  const numeroRequisicao = ++requisicaoEvolucao;

  mostrarMensagemEvolucao("Carregando histórico patrimonial...");

  try {
    const resposta = await fetch(
      `/api/painel/evolucao?periodo=${encodeURIComponent(periodoEvolucao)}`,
      { cache: "no-store" }
    );

    if (!resposta.ok) {
      throw new Error(`Erro HTTP ${resposta.status}`);
    }

    const dados = await resposta.json();

    if (numeroRequisicao !== requisicaoEvolucao) return;

    if (dados.status !== "sucesso") {
      throw new Error("A API não retornou um histórico válido.");
    }

    dadosEvolucao = dados;

    atualizarSeletorMoedas(dados.series || []);

    desenharGraficoEvolucao();

    const informacao = document.getElementById("evolucao-informacao");
    const atualizacao = document.getElementById("evolucao-atualizacao");

    if (informacao) {
      informacao.textContent =
        `${dados.quantidade_pontos || 0} ponto(s) histórico(s) · ` +
        `${dados.quantidade_moedas || 0} moeda(s)`;
    }

    if (atualizacao) {
      atualizacao.textContent =
        `Atualizado: ${formatarData(dados.atualizado_em)}`;
    }

  } catch (erro) {
    if (numeroRequisicao !== requisicaoEvolucao) return;

    dadosEvolucao = null;

    mostrarMensagemEvolucao(
      "Não foi possível carregar a evolução patrimonial."
    );

    const informacao = document.getElementById("evolucao-informacao");

    if (informacao) {
      informacao.textContent = "Erro ao consultar o histórico.";
    }

    console.error("Erro ao carregar evolução patrimonial:", erro);
  }
}

/* EVOLUÇÃO PATRIMONIAL - DESENHO DO GRÁFICO */

function desenharGraficoEvolucao() {
  const canvas = document.getElementById("evolucao-grafico");

  if (!canvas) return;

  const contexto = canvas.getContext("2d");

  if (!contexto) return;

  const larguraCSS = canvas.clientWidth;
  const alturaCSS = canvas.clientHeight;

  if (larguraCSS <= 0 || alturaCSS <= 0) return;

  const escala = window.devicePixelRatio || 1;

  canvas.width = Math.round(larguraCSS * escala);
  canvas.height = Math.round(alturaCSS * escala);

  contexto.setTransform(escala, 0, 0, escala, 0, 0);

  contexto.clearRect(0, 0, larguraCSS, alturaCSS);

  const serie = (dadosEvolucao?.series || []).find(
    item => item.moeda === moedaEvolucao
  );

  const pontos = (serie?.pontos || [])
    .map(ponto => ({
      data: new Date(ponto.data),
      saldo: obterNumero(ponto.saldo),
      patrimonio: obterNumero(ponto.patrimonio),
      lucro: obterNumero(ponto.lucro_flutuante)
    }))
    .filter(ponto =>
      !Number.isNaN(ponto.data.getTime()) &&
      ponto.saldo !== null &&
      ponto.patrimonio !== null &&
      ponto.lucro !== null
    )
    .sort((a, b) => a.data - b.data);

  if (pontos.length === 0) {
    mostrarMensagemEvolucao(
      "Ainda não existem dados históricos para esta moeda e período."
    );
    return;
  }

  ocultarMensagemEvolucao();

  const cores = {
    saldo: "#4388d6",
    patrimonio: "#16a879",
    lucro: "#d69b38",
    grade: "rgba(130, 145, 165, 0.18)",
    texto: "#8993a3",
    fundo: "transparent"
  };

  const margem = {
    esquerda: 76,
    direita: 18,
    superior: 24,
    inferior: 32
  };

  const larguraGrafico =
    larguraCSS - margem.esquerda - margem.direita;

  const alturaDisponivel =
    alturaCSS - margem.superior - margem.inferior;

  if (larguraGrafico <= 0 || alturaDisponivel <= 0) return;

  const alturaPrincipal = alturaDisponivel * 0.67;
  const espacamento = 30;
  const alturaFlutuante = alturaDisponivel -
    alturaPrincipal - espacamento;

  const topoPrincipal = margem.superior;
  const basePrincipal = topoPrincipal + alturaPrincipal;  const topoFlutuante = basePrincipal + espacamento;
  const baseFlutuante = topoFlutuante + alturaFlutuante;

  const valoresPrincipais = pontos.flatMap(ponto => [
    ponto.saldo,
    ponto.patrimonio
  ]);

  let minimoPrincipal = Math.min(...valoresPrincipais);
  let maximoPrincipal = Math.max(...valoresPrincipais);

  if (minimoPrincipal === maximoPrincipal) {
    const margemValor = Math.abs(minimoPrincipal * 0.05) || 1;
    minimoPrincipal -= margemValor;
    maximoPrincipal += margemValor;
  } else {
    const margemValor = (maximoPrincipal - minimoPrincipal) * 0.10;
    minimoPrincipal -= margemValor;
    maximoPrincipal += margemValor;
  }

  const maiorFlutuante = Math.max(
    ...pontos.map(ponto => Math.abs(ponto.lucro)),
    0.01
  );

  const limiteFlutuante = maiorFlutuante * 1.20;

  const inicio = pontos[0].data.getTime();
  const fim = pontos[pontos.length - 1].data.getTime();
  const duracao = fim - inicio;

  function posicaoX(indice) {
    if (pontos.length === 1 || duracao <= 0) {
      return margem.esquerda + larguraGrafico / 2;
    }

    return margem.esquerda +
      ((pontos[indice].data.getTime() - inicio) / duracao) *
      larguraGrafico;
  }

  function posicaoYPrincipal(valor) {
    return basePrincipal -
      ((valor - minimoPrincipal) /
        (maximoPrincipal - minimoPrincipal)) *
      alturaPrincipal;
  }

  function posicaoYFlutuante(valor) {
    return topoFlutuante +
      ((limiteFlutuante - valor) / (limiteFlutuante * 2)) *
      alturaFlutuante;
  }

  function desenharLinha(valores, obterY, cor, espessura) {
    contexto.beginPath();
    contexto.strokeStyle = cor;
    contexto.lineWidth = espessura;
    contexto.lineJoin = "round";
    contexto.lineCap = "round";

    valores.forEach((valor, indice) => {
      const x = posicaoX(indice);
      const y = obterY(valor);

      if (indice === 0) {
        contexto.moveTo(x, y);
      } else {
        contexto.lineTo(x, y);
      }
    });

    contexto.stroke();
  }

  function formatarEixo(valor) {
    return Number(valor).toLocaleString("pt-BR", {
      maximumFractionDigits: 2
    });
  }

  /* GRADE DO SALDO E PATRIMÔNIO */

  contexto.font = "11px Arial";
  contexto.fillStyle = cores.texto;
  contexto.textAlign = "right";
  contexto.textBaseline = "middle";

  const divisões = 4;

  for (let i = 0; i <= divisões; i++) {
    const proporcao = i / divisões;

    const y = topoPrincipal + alturaPrincipal * proporcao;

    const valor =
      maximoPrincipal -
      (maximoPrincipal - minimoPrincipal) * proporcao;

    contexto.beginPath();
    contexto.strokeStyle = cores.grade;
    contexto.lineWidth = 1;
    contexto.moveTo(margem.esquerda, y);
    contexto.lineTo(larguraCSS - margem.direita, y);
    contexto.stroke();

    contexto.fillText(
      formatarEixo(valor),
      margem.esquerda - 10,
      y
    );
  }

  /* LINHAS PRINCIPAIS */

  desenharLinha(
    pontos.map(ponto => ponto.saldo),
    posicaoYPrincipal,
    cores.saldo,
    2
  );

  desenharLinha(
    pontos.map(ponto => ponto.patrimonio),
    posicaoYPrincipal,
    cores.patrimonio,
    2.5
  );

  /* GRADE DO RESULTADO FLUTUANTE */

  contexto.font = "11px Arial";
  contexto.fillStyle = cores.texto;
  contexto.textAlign = "right";
  contexto.textBaseline = "middle";

  const valoresEixoFlutuante = [
    limiteFlutuante,
    limiteFlutuante / 2,
    0,
    -limiteFlutuante / 2,
    -limiteFlutuante
  ];

  valoresEixoFlutuante.forEach(valor => {
    const y = posicaoYFlutuante(valor);

    contexto.beginPath();
    contexto.strokeStyle = valor === 0
      ? "rgba(130, 145, 165, 0.55)"
      : cores.grade;

    contexto.lineWidth = valor === 0 ? 1.5 : 1;
    contexto.moveTo(margem.esquerda, y);
    contexto.lineTo(larguraCSS - margem.direita, y);
    contexto.stroke();

    contexto.fillText(
      formatarEixo(valor),
      margem.esquerda - 10,
      y
    );
  });

  /* LINHA DO RESULTADO FLUTUANTE */

  desenharLinha(
    pontos.map(ponto => ponto.lucro),
    posicaoYFlutuante,
    cores.lucro,
    2
  );

  /* MARCADORES DO ÚLTIMO PONTO */

  const ultimo = pontos[pontos.length - 1];

  [
    {
      valor: ultimo.saldo,
      obterY: posicaoYPrincipal,
      cor: cores.saldo
    },
    {
      valor: ultimo.patrimonio,
      obterY: posicaoYPrincipal,
      cor: cores.patrimonio
    },
    {
      valor: ultimo.lucro,
      obterY: posicaoYFlutuante,
      cor: cores.lucro
    }
  ].forEach(item => {
    const x = posicaoX(pontos.length - 1);
    const y = item.obterY(item.valor);

    contexto.beginPath();
    contexto.fillStyle = item.cor;
    contexto.arc(x, y, 3.5, 0, Math.PI * 2);
    contexto.fill();
  });

  /* DATAS NO EIXO HORIZONTAL */

  contexto.fillStyle = cores.texto;
  contexto.font = "10px Arial";
  contexto.textAlign = "center";
  contexto.textBaseline = "top";

  const quantidadeEtiquetas = Math.min(
    5,
    pontos.length
  );

  for (let i = 0; i < quantidadeEtiquetas; i++) {
    const indice = quantidadeEtiquetas === 1
      ? 0
      : Math.round(
          i * (pontos.length - 1) /
          (quantidadeEtiquetas - 1)
        );

    const ponto = pontos[indice];
    const x = posicaoX(indice);

    const dataFormatada = ponto.data.toLocaleDateString(
      "pt-BR",
      { day: "2-digit", month: "2-digit" }
    );

    const horaFormatada = ponto.data.toLocaleTimeString(
      "pt-BR",
      { hour: "2-digit", minute: "2-digit" }
    );

    contexto.fillText(
      periodoEvolucao === "24h"
        ? horaFormatada
        : dataFormatada,
      x,
      baseFlutuante + 9
    );  }
}

/* ATUALIZAÇÃO DA EVOLUÇÃO */

function configurarSeletorMoedaEvolucao() {
  const seletor = document.getElementById("evolucao-moeda");

  if (!seletor) return;

  seletor.addEventListener("change", () => {
    moedaEvolucao = seletor.value;
    desenharGraficoEvolucao();
  });
}

function configurarRedimensionamentoGrafico() {
  window.addEventListener("resize", () => {
    desenharGraficoEvolucao();
  });
}

/* ATUALIZAÇÃO DO PAINEL */

async function atualizarPainel() {
  try {
    const resposta = await fetch("/api/painel/resumo", {
      cache: "no-store"
    });

    if (!resposta.ok) {
      throw new Error("Não foi possível consultar o painel.");
    }

    const dados = await resposta.json();

    if (dados.status !== "sucesso") {
      throw new Error("Resposta inválida do painel.");
    }

    atualizarTotais(dados.totais_usd);
    atualizarTotaisPorMoeda(dados.totais_por_moeda);
    atualizarIndicadores(dados.indicadores);
    atualizarTabela(dados.contas);

    // Comparativos de desempenho flutuante.
    atualizarDesempenho(dados.contas);

    atualizarStatusConectores(dados.contas);

    const conectadas = dados.indicadores.contas_conectadas;

    atualizarStatus(
      document.getElementById("recepcao-status"),
      conectadas > 0 ? "● Recebendo dados" : "● Sem dados recentes",
      conectadas > 0 ? "status-ok" : "status-wait"
    );

    atualizarStatus(
      document.getElementById("painel-status"),
      conectadas > 0 ? "● DADOS ATUALIZADOS" : "● SEM CONEXÃO",
      conectadas > 0 ? "status-ok" : "status-wait"
    );

    const atualizacao = document.getElementById("painel-atualizacao");

    if (atualizacao) {
      atualizacao.textContent =
        `Última atualização: ${formatarData(dados.atualizado_em)}`;
    }

  } catch (erro) {
    atualizarStatus(
      document.getElementById("painel-status"),
      "● ERRO DE ATUALIZAÇÃO",
      "status-wait"
    );

    atualizarStatus(
      document.getElementById("recepcao-status"),
      "● Indisponível",
      "status-wait"
    );

    console.error("Erro ao atualizar painel:", erro);
  }
}

/* NAVEGAÇÃO ENTRE AS TELAS */

function configurarNavegacao() {
  const linksNavegacao = document.querySelectorAll(
    ".menu-item[data-view]"
  );

  const telas = document.querySelectorAll(".page-view");
  const titulo = document.getElementById("titulo-pagina");

  if (linksNavegacao.length === 0 || telas.length === 0) {
    return;
  }

  function abrirTela(nomeTela, linkAtivo) {
    const telaDestino = document.getElementById(nomeTela);

    if (!telaDestino) return;

    telas.forEach(tela => {
      const ativa = tela.id === nomeTela;

      tela.hidden = !ativa;
      tela.classList.toggle("active", ativa);
    });

    linksNavegacao.forEach(link => {
      link.classList.toggle("active", link === linkAtivo);
    });

    if (titulo) {
      titulo.textContent =
        linkAtivo?.dataset.pageTitle ||
        linkAtivo?.textContent.trim() ||
        (nomeTela === "historico" ? "Histórico" : "Visão geral");
    }

    if (nomeTela === "historico") {
      carregarResultadoHistorico();
    }

    if (nomeTela === "visao-geral") {
      desenharGraficoEvolucao();
    }

    if (nomeTela === "importacoes") {
      carregarLotesImportacao();
    }
  }

  linksNavegacao.forEach(link => {
    link.addEventListener("click", evento => {
      const nomeTela = link.dataset.view;

      if (!nomeTela) return;

      evento.preventDefault();

      abrirTela(nomeTela, link);

      if (nomeTela === "historico") {
        history.replaceState(null, "", "#historico");
      } else if (nomeTela === "importacoes") {
        history.replaceState(null, "", "#importacoes");
      } else {
        history.replaceState(null, "", "/");
      }
    });
  });

  const linkInicial = Array.from(linksNavegacao).find(
    link => link.dataset.view === "visao-geral"
  );

  const telaInicial = window.location.hash === "#historico"
    ? "historico"
    : window.location.hash === "#importacoes"
      ? "importacoes"
      : "visao-geral";

  const linkHistorico = Array.from(linksNavegacao).find(
    link => link.dataset.view === "historico"
  );

  const linkImportacoes = Array.from(linksNavegacao).find(
    link => link.dataset.view === "importacoes"
  );

  let linkInicialSelecionado = linkInicial;

  if (telaInicial === "historico") {
    linkInicialSelecionado = linkHistorico;
  } else if (telaInicial === "importacoes") {
    linkInicialSelecionado = linkImportacoes;
  }

  abrirTela(telaInicial, linkInicialSelecionado);
}

/* ATUALIZAÇÃO GERAL */

async function atualizarTudo() {
  await Promise.all([
    atualizarDiagnostico(),
    atualizarPainel(),
    carregarEvolucao(),
    carregarResultadoHistorico(),
    carregarLotesImportacao()
  ]);
}

/* INICIALIZAÇÃO */

configurarNavegacao();
configurarBotoesEvolucao();
configurarSeletorMoedaEvolucao();
configurarRedimensionamentoGrafico();
configurarAcoesImportacao();

const botaoAtualizar = document.getElementById("refresh-status");

if (botaoAtualizar) {
  botaoAtualizar.addEventListener("click", atualizarTudo);
}

// Primeira atualização ao abrir o dashboard.
atualizarTudo();

// Atualização automática dos dados operacionais a cada três segundos.
setInterval(atualizarPainel, INTERVALO_ATUALIZACAO);

// Atualização do histórico patrimonial a cada quinze segundos.
setInterval(carregarEvolucao, INTERVALO_EVOLUCAO);

// Atualização do resultado histórico das operações a cada quinze segundos.
setInterval(carregarResultadoHistorico, INTERVALO_RESULTADO_FINANCEIRO);

// Atualização dos lotes de importação a cada quinze segundos.
setInterval(carregarLotesImportacao, INTERVALO_IMPORTACOES);
