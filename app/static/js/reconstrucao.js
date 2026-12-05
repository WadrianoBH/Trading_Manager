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

/* FORMATAÃ‡ÃƒO */

function formatarMoeda(valor, moeda) {
  if (valor === null || valor === undefined) return "â€”";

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
    return "Data indisponÃ­vel";
  }

  return dataConvertida.toLocaleString("pt-BR");
}

function formatarDataDetalhe(data) {
  if (!data) return "â€”";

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
    return `${original}<small class="account-detail">Equivalente em USD indisponÃ­vel</small>`;
  }

  if ((moeda || "").toUpperCase() === "USD") {
    return original;
  }

  const equivalente = escaparHTML(formatarMoeda(valorUSD, "USD"));

  return `${original}<small class="account-detail">â‰ˆ ${equivalente}</small>`;
}

/* RESUMO FINANCEIRO CONSOLIDADO EM USD */

function atualizarTotais(totaisUSD) {
  const patrimonio = document.getElementById("total-patrimonio");
  const flutuante = document.getElementById("total-flutuante");
  const notaPatrimonio = document.getElementById("nota-patrimonio");
  const notaFlutuante = document.getElementById("nota-flutuante");

  if (!patrimonio || !flutuante) return;

  if (!totaisUSD) {
    patrimonio.textContent = "â€”";
    flutuante.textContent = "â€”";

    if (notaPatrimonio) {
      notaPatrimonio.textContent = "Aguardando snapshots";
    }

    if (notaFlutuante) {
      notaFlutuante.textContent = "Sem resultados disponÃ­veis";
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
        ? ` Â· ${naoConvertidas} sem conversÃ£o`
        : " Â· Valores consolidados");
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
      ? '<span class="status-ok">â— Online</span>'
      : '<span class="status-wait">â— Offline</span>';

    const avisoMoeda = conta.divergencia_moeda
      ? `<small class="account-detail">AtenÃ§Ã£o: cadastro em ${escaparHTML(conta.moeda_cadastrada)} Â· recebido em ${escaparHTML(moeda)}</small>`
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
            ${corretora} Â· Conta ${numero}
          </small>
          ${avisoMoeda}
        </td>
        <td>${plataforma}</td>
        <td>${saldo}</td>
        <td>${patrimonio}</td>
        <td>${resultado}</td>
        <td title="Ãšltimo recebimento: ${escaparHTML(ultimaAtualizacao)}">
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
        Ainda nÃ£o hÃ¡ resultados flutuantes disponÃ­veis.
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
            <small>${corretora} Â· ${moeda}</small>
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

    const corretora = conta.corretora || "Corretora nÃ£o identificada";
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
        Ainda nÃ£o hÃ¡ resultados por corretora.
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
            ${escaparHTML(grupo.moeda)} Â·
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

/* ATUALIZAÃ‡ÃƒO DOS PAINÃ‰IS DE DESEMPENHO */

function atualizarDesempenho(contas) {
  atualizarDesempenhoContas(contas);
  atualizarDesempenhoCorretoras(contas);
}

/* RESULTADO HISTÃ“RICO DAS OPERAÃ‡Ã•ES */

function atualizarResultadoHistorico(dados) {
  const elementoUSD = document.getElementById("resultado-historico-usd");
  const elementoBruto = document.getElementById("resultado-historico-bruto");
  const elementoComissoes = document.getElementById("resultado-historico-comissoes");
  const elementoSwap = document.getElementById("resultado-historico-swap");
  const elementoQuantidade = document.getElementById("resultado-historico-quantidade");
  const elementoContas = document.getElementById("resultado-historico-contas");

  if (!elementoUSD) return;

  if (!dados) {
    elementoUSD.textContent = "â€”";

    if (elementoBruto) elementoBruto.textContent = "â€”";
    if (elementoComissoes) elementoComissoes.textContent = "â€”";
    if (elementoSwap) elementoSwap.textContent = "â€”";
    if (elementoQuantidade) elementoQuantidade.textContent = "â€”";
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
      `${Number(dados.quantidade_contas || 0).toLocaleString("pt-BR")} conta(s) com histÃ³rico`;
  }
}

/* RESULTADO HISTÃ“RICO - CONSULTA */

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
      throw new Error("A consulta do resultado histÃ³rico nÃ£o foi concluÃ­da.");
    }

    atualizarResultadoHistorico(dados.resultado || null);

  } catch (erro) {
    atualizarResultadoHistorico(null);

    console.error(
      "Erro ao carregar resultado histÃ³rico das operaÃ§Ãµes:",
      erro
    );
  }
}

/* IMPORTAÃ‡Ã•ES - INDICADORES */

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

/* IMPORTAÃ‡Ã•ES - SITUAÃ‡ÃƒO DOS LOTES */

function obterSituacaoLote(status, revertidoEm) {
  if (revertidoEm || status === "revertido") {
    return {
      texto: "Revertido",
      classe: "status-muted"
    };
  }

  const situacoes = {
    pre_visualizacao: {
      texto: "PrÃ©-visualizaÃ§Ã£o",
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
      texto: "ReversÃ£o parcial",
      classe: "status-wait"
    },
    concluido: {
      texto: "ConcluÃ­do",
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
    texto: status || "NÃ£o identificado",
    classe: "status-muted"
  };
}

/* IMPORTAÃ‡Ã•ES - INDICADORES DE ESTADO DOS REGISTROS */

function obterSituacaoRegistro(estado) {
  const situacoes = {
    ativo: "Ativo",
    inserido: "Inserido",
    pendente: "Pendente",
    revertido: "ExcluÃ­do na reversÃ£o",
    excluido: "ExcluÃ­do na reversÃ£o",
    preservado: "Preservado",
    conflito: "Conflito",
    nao_revertido: "NÃ£o revertido",
    nao_aplicavel: "NÃ£o aplicÃ¡vel",
    erro: "Erro"
  };

  return situacoes[estado] || estado || "NÃ£o informado";
}

/* IMPORTAÃ‡Ã•ES - CATÃLOGO E REGISTRO PELO DASHBOARD */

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
        <strong style="font-size:1rem">HistÃ³ricos disponÃ­veis para importaÃ§Ã£o</strong>
        <div class="account-detail">
          Selecione um histÃ³rico validado para registrar um novo lote de auditoria.
        </div>
      </div>
      <button type="button" class="refresh-button" id="atualizar-catalogo-importacoes">
        Atualizar histÃ³ricos
      </button>
    </div>
    <div id="catalogo-importacoes-lista">
      <div class="table-empty">Consultando histÃ³ricos disponÃ­veis...</div>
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
        Nenhum histÃ³rico autorizado foi localizado.
      </div>
    `;
    return;
  }

  lista.innerHTML = historicos.map(historico => {
    const conta = escaparHTML(historico.conta || "Conta nÃ£o identificada");
    const corretora = escaparHTML(historico.corretora || "Corretora nÃ£o identificada");
    const plataforma = escaparHTML(historico.plataforma || "N/D");
    const arquivo = escaparHTML(historico.nome_arquivo || "Arquivo nÃ£o identificado");
    const arquivoId = escaparHTML(historico.arquivo_id || "");

    const disponivel = historico.disponivel === true;

    const situacao = disponivel
      ? '<span class="status-ok">â— Arquivo e conta disponÃ­veis</span>'
      : '<span class="status-wait">â— Arquivo ou conta indisponÃ­vel</span>';

    return `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;padding:12px 0;border-top:1px solid var(--border-color, rgba(128,128,128,.18))">
        <div style="min-width:220px;flex:1">
          <strong>${corretora} Â· ${plataforma}</strong>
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
      <div class="table-empty">Consultando histÃ³ricos disponÃ­veis...</div>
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
      throw new Error("A consulta do catÃ¡logo nÃ£o foi concluÃ­da.");
    }

    atualizarCatalogoImportacoes(dados.historicos || []);
    atualizarStatusCatalogoImportacoes(
      `${Number(dados.total_historicos || 0)} histÃ³rico(s) cadastrado(s) no catÃ¡logo.`
    );

    catalogoImportacoesCarregado = true;

  } catch (erro) {
    atualizarStatusCatalogoImportacoes(
      `NÃ£o foi possÃ­vel consultar os histÃ³ricos: ${erro.message}`,
      true
    );

    if (lista && !catalogoImportacoesCarregado) {
      lista.innerHTML = `
        <div class="table-empty">
          NÃ£o foi possÃ­vel carregar o catÃ¡logo de histÃ³ricos.
        </div>
      `;
    }

    console.error("Erro ao carregar catÃ¡logo de importaÃ§Ãµes:", erro);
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
    "Registrando novo lote de auditoria. Nenhum registro financeiro serÃ¡ importado..."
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
    const uuid = lote.uuid || "UUID nÃ£o retornado";

    atualizarStatusCatalogoImportacoes(
      `Novo lote registrado. UUID: ${uuid}. Nenhum registro financeiro foi inserido.`
    );

    await carregarLotesImportacao();
    await carregarCatalogoImportacoes();

  } catch (erro) {
    atualizarStatusCatalogoImportacoes(
      `NÃ£o foi possÃ­vel registrar o lote: ${erro.message}`,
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
    "Confirma a importaÃ§Ã£o dos registros financeiros deste lote? " +
    "Esta aÃ§Ã£o gravarÃ¡ os registros na conta correspondente."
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
    const status = resultado.status || "ImportaÃ§Ã£o executada";

    window.alert(
      `ImportaÃ§Ã£o processada.\n\n` +
      `Lote: ${loteUuid}\n` +
      `Resultado: ${status}\n\n` +
      `Os indicadores serÃ£o atualizados no dashboard.`
    );

    await carregarLotesImportacao();
    await carregarDetalhesLote(loteUuid);

  } catch (erro) {
    window.alert(
      `NÃ£o foi possÃ­vel executar a importaÃ§Ã£o:\n${erro.message}`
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

/* IMPORTAÃ‡Ã•ES - TABELA DE LOTES */

function atualizarTabelaLotesImportacao(lotes) {
  const tabela = document.getElementById("tabela-lotes-importacao");

  if (!tabela) return;

  if (!Array.isArray(lotes) || lotes.length === 0) {
    tabela.innerHTML = `
      <tr>
        <td colspan="8" class="table-empty">
          Nenhum lote de importaÃ§Ã£o registrado.
        </td>
      </tr>
    `;
    return;
  }

  tabela.innerHTML = lotes.map(lote => {
    const corretora = escaparHTML(
      lote.corretora || "Corretora nÃ£o identificada"
    );

    const conta = escaparHTML(
      lote.conta || `Conta ID ${lote.conta_id}`
    );

    const plataforma = escaparHTML(lote.plataforma || "N/D");
    const arquivo = escaparHTML(lote.nome_arquivo || "Arquivo nÃ£o identificado");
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
            â— ${escaparHTML(situacao.texto)}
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

/* IMPORTAÃ‡Ã•ES - CARREGAMENTO DA API */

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
      throw new Error("A API nÃ£o retornou uma consulta vÃ¡lida de importaÃ§Ãµes.");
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
      atualizacao.textContent = "Falha ao consultar importaÃ§Ãµes";
    }

    if (tabela) {
      tabela.innerHTML = `
        <tr>
          <td colspan="8" class="table-empty">
            NÃ£o foi possÃ­vel carregar os lotes de importaÃ§Ã£o.
            Verifique a conexÃ£o com o servidor.
          </td>
        </tr>
      `;
    }

    console.error("Erro ao carregar lotes de importaÃ§Ã£o:", erro);
  }
}

/* IMPORTAÃ‡Ã•ES - PAINEL DE REVERSÃƒO */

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
          AdministraÃ§Ã£o do lote
        </strong>
        <small class="account-detail">
          Analise os registros antes de confirmar uma reversÃ£o.
        </small>
      </div>

      <button
        type="button"
        class="refresh-button"
        id="botao-analisar-reversao"
      >
        Analisar reversÃ£o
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
        Confirmar reversÃ£o do lote
      </button>

      <small class="account-detail" style="display:block;margin-top:8px;">
        A execuÃ§Ã£o farÃ¡ uma nova verificaÃ§Ã£o de integridade antes de excluir os registros.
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
    botaoAnalisar.textContent = "Analisar reversÃ£o";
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
      "nÃ£o_aplicÃ¡veis",
      "quantidade_nao_aplicavel",
      "quantidade_nao_aplicaveis",
      "total_nao_aplicaveis"
    ]),
    excluidos: procurar([
      "excluidos",
      "excluÃ­dos",
      "quantidade_excluidos",
      "total_excluidos"
    ])
  };
}

function formatarContadorReversao(valor) {
  return valor === null
    ? "NÃ£o informado"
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
          Resultado da anÃ¡lise
        </strong>

        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px;">
          <div>
            <small class="account-detail">ElegÃ­veis para exclusÃ£o</small>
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
            <small class="account-detail">NÃ£o aplicÃ¡veis</small>
            <strong style="display:block;font-size:20px;">
              ${formatarContadorReversao(contadores.naoAplicaveis)}
            </strong>
          </div>
        </div>

        <p style="margin:12px 0 0;">
          ${podeConfirmar
            ? "A anÃ¡lise nÃ£o identificou conflitos. A reversÃ£o pode ser confirmada."
            : contadores.conflitos > 0
              ? "Foram encontrados conflitos. Os registros em conflito nÃ£o serÃ£o excluÃ­dos."
              : "NÃ£o hÃ¡ registros elegÃ­veis para reversÃ£o neste lote."}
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
        Resultado da execuÃ§Ã£o
      </strong>

      <p style="margin:0 0 10px;">
        ${escaparHTML(
          dados.mensagem ||
          dados.resultado ||
          "A solicitaÃ§Ã£o de reversÃ£o foi processada pela API."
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
          NÃ£o foi possÃ­vel analisar a reversÃ£o:
          ${escaparHTML(erro.message)}
        </p>
      `;
    }

    console.error("Erro ao analisar reversÃ£o do lote:", erro);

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
    alert("NÃ£o existem registros elegÃ­veis para reversÃ£o.");
    return;
  }

  const uuidConfirmado = loteDetalheAtual;

  const mensagem =
    `Confirma a reversÃ£o deste lote?\n\n` +
    `Registros elegÃ­veis na anÃ¡lise: ${contadores.elegiveis}\n` +
    `Conflitos identificados: ${contadores.conflitos ?? "NÃ£o informado"}\n\n` +
    `A execuÃ§Ã£o farÃ¡ uma nova verificaÃ§Ã£o de integridade. ` +
    `Registros modificados ou com conflito serÃ£o preservados.`;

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
    botao.textContent = "Executando reversÃ£o...";
  }

  if (resultado) {
    resultado.textContent =
      "Executando reversÃ£o e verificando novamente os registros...";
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
          A reversÃ£o nÃ£o foi concluÃ­da:
          ${escaparHTML(erro.message)}
        </p>
      `;
    }

    console.error("Erro ao executar reversÃ£o:", erro);

  } finally {
    reversaoEmExecucao = false;

    const botaoAtual = document.getElementById(
      "botao-confirmar-reversao"
    );

    if (botaoAtual) {
      botaoAtual.disabled = false;
      botaoAtual.textContent = "Confirmar reversÃ£o do lote";
    }
  }
}

/* IMPORTAÃ‡Ã•ES - LIMPEZA DOS DETALHES */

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
      elemento.textContent = "â€”";
    }
  });

  const observacoes = document.getElementById(
    "detalhe-lote-observacoes"
  );

  if (observacoes) {
    observacoes.textContent = "Nenhuma observaÃ§Ã£o registrada.";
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

/* IMPORTAÃ‡Ã•ES - PREENCHIMENTO DOS DETALHES */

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
      `Detalhes da importaÃ§Ã£o Â· ${lote.nome_arquivo || "Arquivo nÃ£o identificado"}`;
  }

  if (atualizacao) {
    atualizacao.textContent =
      `Consulta realizada em ${formatarData(dados.atualizado_em)}`;
  }

  if (situacaoElemento) {
    situacaoElemento.textContent = `â— ${situacao.texto}`;
    situacaoElemento.className = situacao.classe;
  }

  function preencherCampo(id, valor) {
    const elemento = document.getElementById(id);

    if (elemento) {
      elemento.textContent =
        valor === null || valor === undefined || valor === ""
          ? "â€”"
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
      partes.push(`ObservaÃ§Ãµes:\n${lote.observacoes}`);
    }

    if (lote.metadados) {
      const metadados = typeof lote.metadados === "string"
        ? lote.metadados
        : JSON.stringify(lote.metadados, null, 2);

      partes.push(`Metadados:\n${metadados}`);
    }

    observacoes.textContent = partes.length
      ? partes.join("\n\n")
      : "Nenhuma observaÃ§Ã£o ou metadado adicional registrado.";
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

  // Bloqueio visual adicional. A proteÃ§Ã£o obrigatÃ³ria tambÃ©m deve
  // ser aplicada e validada no endpoint de reversÃ£o do backend.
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

/* IDENTIFICAÃ‡ÃƒO DE CORRETORAS COM REVERSÃƒO BLOQUEADA */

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

/* IMPORTAÃ‡Ã•ES - REGISTROS VINCULADOS */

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
      registro.tipo_registro || "NÃ£o identificado"
    );

    const tabelaDestino = escaparHTML(
      registro.tabela_destino || "â€”"
    );

    const registroId = escaparHTML(
      registro.registro_id ?? "â€”"
    );

    const identificador = escaparHTML(
      registro.identificador_externo || "â€”"
    );

    const acao = escaparHTML(
      registro.acao || "â€”"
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
            â— ${estado}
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

/* IMPORTAÃ‡Ã•ES - CONSULTA DETALHADA PELA API */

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
    titulo.textContent = "Carregando detalhes da importaÃ§Ã£o...";
  }

  if (atualizacao) {
    atualizacao.textContent = `Consultando lote ${loteUuid}`;
  }

  atualizarStatus(
    situacao,
    "â— Consultando",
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
        // MantÃ©m a mensagem HTTP original.
      }

      throw new Error(mensagem);
    }

    const dados = await resposta.json();

    if (numeroRequisicao !== requisicaoDetalhesLote) {
      return;
    }

    if (dados.status !== "consulta_concluida" || !dados.lote) {
      throw new Error(
        "A API nÃ£o retornou os detalhes esperados do lote."
      );
    }

    atualizarDetalhesLote(dados);

  } catch (erro) {
    if (numeroRequisicao !== requisicaoDetalhesLote) {
      return;
    }

    if (titulo) {
      titulo.textContent = "NÃ£o foi possÃ­vel consultar o lote";
    }

    if (atualizacao) {
      atualizacao.textContent = erro.message;
    }

    atualizarStatus(
      situacao,
      "â— Falha na consulta",
      "status-wait"
    );

    if (tabela) {
      tabela.innerHTML = `
        <tr>
          <td colspan="8" class="table-empty">
            NÃ£o foi possÃ­vel consultar os registros deste lote.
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
}/* NOVA IMPORTAÃ‡ÃƒO HTML - SOMENTE LEITURA */

let analiseRelatorioEmAndamento = false;
let resultadoAnaliseRelatorio = null;

function escaparValorPrevia(valor) {
  if (valor === null || valor === undefined) return "â€”";
  if (typeof valor === "object") return escaparHTML(JSON.stringify(valor));
  return escaparHTML(String(valor));
}

function formatarNomeCampoPrevia(nome) {
  return String(nome || "")
    .replace(/_/g, " ")
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/^./, letra => letra.toUpperCase());
}

function criarTabelaPrevia(chave, registros) {
  if (!Array.isArray(registros) || registros.length === 0) {
    return `<div class="currency-note"><strong>${escaparHTML(formatarNomeCampoPrevia(chave))}:</strong> Nenhum registro identificado.</div>`;
  }

  const objetos = registros.filter(item => item && typeof item === "object" && !Array.isArray(item));
  if (objetos.length === 0) {
    return `<div class="currency-note"><strong>${escaparHTML(formatarNomeCampoPrevia(chave))}:</strong> ${registros.map(escaparValorPrevia).join(", ")}</div>`;
  }

  const colunas = [...new Set(objetos.flatMap(item => Object.keys(item)))];
  const limite = 100;
  const linhas = objetos.slice(0, limite).map(item => `
    <tr>${colunas.map(coluna => `<td>${escaparValorPrevia(item[coluna])}</td>`).join("")}</tr>
  `).join("");

  return `
    <div class="panel-subhead"><div><h4>${escaparHTML(formatarNomeCampoPrevia(chave))}</h4><p>${objetos.length} registro(s) identificado(s)</p></div></div>
    <div class="table-container">
      <table class="accounts-table importation-table">
        <thead><tr>${colunas.map(coluna => `<th>${escaparHTML(formatarNomeCampoPrevia(coluna))}</th>`).join("")}</tr></thead>
        <tbody>${linhas}</tbody>
      </table>
    </div>
    ${objetos.length > limite ? `<div class="currency-note">Exibindo os primeiros ${limite} registros de ${objetos.length}. A leitura completa foi mantida na resposta da anÃ¡lise.</div>` : ""}
  `;
}

function apresentarResultadoAnalise(dados) {
  const painel = document.getElementById("importacao-previa");
  const observacoes = document.getElementById("importacao-previa-observacoes");
  if (!painel) return;

  const resultado = dados?.resultado || dados || {};
  resultadoAnaliseRelatorio = resultado;

  const plataforma = dados?.plataforma || resultado.plataforma || resultado.metadados?.plataforma || "NÃ£o identificada";
  const metadados = resultado.metadados || resultado.metadata || {};
  const arrays = Object.entries(resultado).filter(([chave, valor]) => Array.isArray(valor));
  const totalRegistros = arrays.reduce((total, [, valor]) => total + valor.length, 0);

  const resumo = resultado.resumo && typeof resultado.resumo === "object"
    ? Object.entries(resultado.resumo).map(([chave, valor]) => `<div class="historical-result-counter"><span class="historical-counter-label">${escaparHTML(formatarNomeCampoPrevia(chave))}</span><strong>${escaparValorPrevia(valor)}</strong></div>`).join("")
    : `<div class="historical-result-counter"><span class="historical-counter-label">REGISTROS IDENTIFICADOS</span><strong>${totalRegistros}</strong></div>`;

  const camposMeta = Object.entries(metadados).map(([chave, valor]) => `
    <div class="historical-result-counter">
      <span class="historical-counter-label">${escaparHTML(formatarNomeCampoPrevia(chave))}</span>
      <strong>${escaparValorPrevia(valor)}</strong>
    </div>
  `).join("");

  const tabelas = arrays.map(([chave, valor]) => criarTabelaPrevia(chave, valor)).join("");
  const camposSimples = Object.entries(resultado)
    .filter(([chave, valor]) => !Array.isArray(valor) && chave !== "resumo" && chave !== "metadados" && chave !== "metadata" && (valor === null || typeof valor !== "object"))
    .map(([chave, valor]) => `<div class="historical-result-counter"><span class="historical-counter-label">${escaparHTML(formatarNomeCampoPrevia(chave))}</span><strong>${escaparValorPrevia(valor)}</strong></div>`)
    .join("");

  const area = document.getElementById("importacao-previa-conteudo");
  if (area) {
    area.innerHTML = `
      <div class="historical-result-information">${resumo}</div>
      <div class="panel-subhead"><div><h4>IdentificaÃ§Ã£o do relatÃ³rio</h4><p>InformaÃ§Ãµes reconhecidas automaticamente pelo leitor.</p></div></div>
      <div class="historical-result-information">
        <div class="historical-result-counter"><span class="historical-counter-label">PLATAFORMA</span><strong>${escaparHTML(plataforma)}</strong></div>
        ${camposMeta || `<div class="historical-result-counter"><strong>Sem metadados adicionais.</strong></div>`}
        ${camposSimples}
      </div>
      ${tabelas || `<div class="currency-note">O arquivo foi lido, mas nÃ£o foram encontradas listas de registros para exibiÃ§Ã£o.</div>`}
    `;
  }

  if (observacoes) {
    observacoes.textContent = `Leitura concluÃ­da: ${dados?.arquivo || "relatÃ³rio HTML"}. Plataforma: ${plataforma}. Foram identificados ${totalRegistros} registros nas seÃ§Ãµes reconhecidas. Nenhum dado foi gravado no banco.`;
  }

  painel.hidden = false;
}

function configurarInterfaceNovaImportacao() {
  const tela = document.getElementById("importacoes");
  if (!tela) return;

  // MantÃ©m apenas a etapa de seleÃ§Ã£o e prÃ©-visualizaÃ§Ã£o nesta primeira versÃ£o.
  [
    ".importation-summary-cards",
    ".importation-history-panel",
    ".importation-details-panel"
  ].forEach(seletor => tela.querySelectorAll(seletor).forEach(item => { item.hidden = true; }));

  const conta = document.getElementById("importacao-conta");
  const plataforma = document.getElementById("importacao-plataforma");
  [conta, plataforma].forEach(campo => {
    const bloco = campo?.closest(".historical-result-counter");
    if (bloco) bloco.hidden = true;
  });

  const textoAjuda = tela.querySelector(".importation-new-panel .panel-head p");
  if (textoAjuda) textoAjuda.textContent = "Selecione um relatÃ³rio HTML exportado pelo MetaTrader 4 ou MetaTrader 5. A anÃ¡lise Ã© automÃ¡tica e nÃ£o grava dados.";

  const aviso = tela.querySelector(".importation-new-panel .currency-note");
  if (aviso) aviso.textContent = "A leitura Ã© feita diretamente na memÃ³ria. Nenhuma conta precisa ser selecionada e nenhuma informaÃ§Ã£o serÃ¡ gravada nesta etapa.";

  const previa = document.getElementById("importacao-previa");
  if (previa) {
    previa.querySelectorAll(".importation-summary-cards, #botao-confirmar-importacao, #botao-cancelar-importacao").forEach(item => { item.hidden = true; });
    let area = document.getElementById("importacao-previa-conteudo");
    if (!area) {
      area = document.createElement("div");
      area.id = "importacao-previa-conteudo";
      const observacoes = document.getElementById("importacao-previa-observacoes");
      if (observacoes) observacoes.insertAdjacentElement("afterend", area);
      else previa.appendChild(area);
    }
  }

  const mensagem = document.getElementById("importacao-mensagem");
  if (mensagem) mensagem.textContent = "Selecione um relatÃ³rio HTML do MT4 ou MT5 para iniciar a anÃ¡lise.";

  const arquivo = document.getElementById("importacao-arquivo");
  const botaoAnalisar = document.getElementById("botao-analisar-importacao");
  const botaoLimpar = document.getElementById("botao-limpar-importacao");
  if (!arquivo || !botaoAnalisar) return;

  botaoAnalisar.disabled = !arquivo.files?.length;
  arquivo.addEventListener("change", () => {
    botaoAnalisar.disabled = !arquivo.files?.length || analiseRelatorioEmAndamento;
    if (previa) previa.hidden = true;
    resultadoAnaliseRelatorio = null;
    if (mensagem) mensagem.textContent = arquivo.files?.length
      ? `Arquivo selecionado: ${arquivo.files[0].name}. Clique em Analisar arquivo.`
      : "Selecione um relatÃ³rio HTML do MT4 ou MT5 para iniciar a anÃ¡lise.";
  });

  botaoAnalisar.addEventListener("click", analisarRelatorioSelecionado);

  if (botaoLimpar) {
    botaoLimpar.addEventListener("click", () => {
      arquivo.value = "";
      botaoAnalisar.disabled = true;
      resultadoAnaliseRelatorio = null;
      if (previa) previa.hidden = true;
      if (mensagem) mensagem.textContent = "Selecione um relatÃ³rio HTML do MT4 ou MT5 para iniciar a anÃ¡lise.";
    });
  }
}

async function analisarRelatorioSelecionado() {
  const arquivo = document.getElementById("importacao-arquivo");
  const botao = document.getElementById("botao-analisar-importacao");
  const mensagem = document.getElementById("importacao-mensagem");
  const previa = document.getElementById("importacao-previa");

  if (!arquivo?.files?.length || analiseRelatorioEmAndamento) return;

  const selecionado = arquivo.files[0];
  if (!/\.html?$/i.test(selecionado.name)) {
    if (mensagem) mensagem.textContent = "Selecione um arquivo com extensÃ£o .html ou .htm.";
    return;
  }

  const formulario = new FormData();
  formulario.append("arquivo", selecionado);
  analiseRelatorioEmAndamento = true;
  if (botao) { botao.disabled = true; botao.textContent = "Analisando..."; }
  if (mensagem) mensagem.textContent = "Lendo o relatÃ³rio. Aguarde...";
  if (previa) previa.hidden = true;

  try {
    const resposta = await fetch("/api/leitura-relatorios/analisar", {
      method: "POST",
      body: formulario,
      cache: "no-store"
    });
    const dados = await resposta.json().catch(() => ({}));
    if (!resposta.ok || dados.sucesso !== true) {
      throw new Error(dados.detail || `NÃ£o foi possÃ­vel analisar o arquivo (HTTP ${resposta.status}).`);
    }

    apresentarResultadoAnalise(dados);
    if (mensagem) mensagem.textContent = "AnÃ¡lise concluÃ­da. Confira os dados apresentados abaixo. Nenhuma informaÃ§Ã£o foi gravada.";
  } catch (erro) {
    if (mensagem) mensagem.textContent = `Falha na leitura: ${erro.message}`;
    console.error("Erro ao analisar relatÃ³rio HTML:", erro);
  } finally {
    analiseRelatorioEmAndamento = false;
    if (botao) { botao.disabled = !arquivo.files?.length; botao.textContent = "Analisar arquivo"; }
  }
}

function configurarAcoesImportacao() {
  configurarInterfaceNovaImportacao();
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
      atualizarStatus(elemento, "â— NÃ£o cadastrado", "status-muted");
      return;
    }

    const online = contasPlataforma.some(conta => conta.conectado);

    atualizarStatus(
      elemento,
      online ? "â— Online" : "â— Offline",
      online ? "status-ok" : "status-wait"
    );
  });
}

/* DIAGNÃ“STICO DO BANCO */

async function atualizarDiagnostico() {
  const elemento = document.getElementById("db-status");

  atualizarStatus(elemento, "â— Verificando", "status-wait");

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
      atualizarStatus(elemento, "â— Conectado", "status-ok");
    } else if (banco.status === "nao_configurado") {
      atualizarStatus(elemento, "â— NÃ£o configurado", "status-wait");
    } else {
      atualizarStatus(elemento, "â— Erro de conexÃ£o", "status-wait");
      elemento.title = banco.mensagem || "";
    }
  } catch (erro) {
    atualizarStatus(elemento, "â— IndisponÃ­vel", "status-wait");
  }
}

/* EVOLUÃ‡ÃƒO PATRIMONIAL - MENSAGENS */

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

/* EVOLUÃ‡ÃƒO PATRIMONIAL - SELETOR DE PERÃODO */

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

/* EVOLUÃ‡ÃƒO PATRIMONIAL - SELETOR DE MOEDA */

function atualizarSeletorMoedas(series) {
  const seletor = document.getElementById("evolucao-moeda");

  if (!seletor) return;

  const moedas = (series || [])
    .map(item => item.moeda)
    .filter(Boolean);

  const moedasUnicas = [...new Set(moedas)].sort();

  if (moedasUnicas.length === 0) {
    seletor.innerHTML = '<option value="">Sem moedas disponÃ­veis</option>';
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

/* EVOLUÃ‡ÃƒO PATRIMONIAL - CARREGAMENTO DA API */

async function carregarEvolucao() {
  const canvas = document.getElementById("evolucao-grafico");

  if (!canvas) return;

  const numeroRequisicao = ++requisicaoEvolucao;

  mostrarMensagemEvolucao("Carregando histÃ³rico patrimonial...");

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
      throw new Error("A API nÃ£o retornou um histÃ³rico vÃ¡lido.");
    }

    dadosEvolucao = dados;

    atualizarSeletorMoedas(dados.series || []);

    desenharGraficoEvolucao();

    const informacao = document.getElementById("evolucao-informacao");
    const atualizacao = document.getElementById("evolucao-atualizacao");

    if (informacao) {
      informacao.textContent =
        `${dados.quantidade_pontos || 0} ponto(s) histÃ³rico(s) Â· ` +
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
      "NÃ£o foi possÃ­vel carregar a evoluÃ§Ã£o patrimonial."
    );

    const informacao = document.getElementById("evolucao-informacao");

    if (informacao) {
      informacao.textContent = "Erro ao consultar o histÃ³rico.";
    }

    console.error("Erro ao carregar evoluÃ§Ã£o patrimonial:", erro);
  }
}

/* EVOLUÃ‡ÃƒO PATRIMONIAL - DESENHO DO GRÃFICO */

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
      "Ainda nÃ£o existem dados histÃ³ricos para esta moeda e perÃ­odo."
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

  /* GRADE DO SALDO E PATRIMÃ”NIO */

  contexto.font = "11px Arial";
  contexto.fillStyle = cores.texto;
  contexto.textAlign = "right";
  contexto.textBaseline = "middle";

  const divisÃµes = 4;

  for (let i = 0; i <= divisÃµes; i++) {
    const proporcao = i / divisÃµes;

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

  /* MARCADORES DO ÃšLTIMO PONTO */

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

/* ATUALIZAÃ‡ÃƒO DA EVOLUÃ‡ÃƒO */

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

/* ATUALIZAÃ‡ÃƒO DO PAINEL */

async function atualizarPainel() {
  try {
    const resposta = await fetch("/api/painel/resumo", {
      cache: "no-store"
    });

    if (!resposta.ok) {
      throw new Error("NÃ£o foi possÃ­vel consultar o painel.");
    }

    const dados = await resposta.json();

    if (dados.status !== "sucesso") {
      throw new Error("Resposta invÃ¡lida do painel.");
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
      conectadas > 0 ? "â— Recebendo dados" : "â— Sem dados recentes",
      conectadas > 0 ? "status-ok" : "status-wait"
    );

    atualizarStatus(
      document.getElementById("painel-status"),
      conectadas > 0 ? "â— DADOS ATUALIZADOS" : "â— SEM CONEXÃƒO",
      conectadas > 0 ? "status-ok" : "status-wait"
    );

    const atualizacao = document.getElementById("painel-atualizacao");

    if (atualizacao) {
      atualizacao.textContent =
        `Ãšltima atualizaÃ§Ã£o: ${formatarData(dados.atualizado_em)}`;
    }

  } catch (erro) {
    atualizarStatus(
      document.getElementById("painel-status"),
      "â— ERRO DE ATUALIZAÃ‡ÃƒO",
      "status-wait"
    );

    atualizarStatus(
      document.getElementById("recepcao-status"),
      "â— IndisponÃ­vel",
      "status-wait"
    );

    console.error("Erro ao atualizar painel:", erro);
  }
}

/* NAVEGAÃ‡ÃƒO ENTRE AS TELAS */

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
        (nomeTela === "historico" ? "HistÃ³rico" : "VisÃ£o geral");
    }

    if (nomeTela === "historico") {
      carregarResultadoHistorico();
    }

    if (nomeTela === "visao-geral") {
      desenharGraficoEvolucao();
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

/* ATUALIZAÃ‡ÃƒO GERAL */

async function atualizarTudo() {
  await Promise.all([
    atualizarDiagnostico(),
    atualizarPainel(),
    carregarEvolucao(),
    carregarResultadoHistorico()
  ]);
}

/* INICIALIZAÃ‡ÃƒO */

configurarNavegacao();
configurarBotoesEvolucao();
configurarSeletorMoedaEvolucao();
configurarRedimensionamentoGrafico();
configurarAcoesImportacao();

const botaoAtualizar = document.getElementById("refresh-status");

if (botaoAtualizar) {
  botaoAtualizar.addEventListener("click", atualizarTudo);
}

// Primeira atualizaÃ§Ã£o ao abrir o dashboard.
atualizarTudo();

// AtualizaÃ§Ã£o automÃ¡tica dos dados operacionais a cada trÃªs segundos.
setInterval(atualizarPainel, INTERVALO_ATUALIZACAO);

// AtualizaÃ§Ã£o do histÃ³rico patrimonial a cada quinze segundos.
setInterval(carregarEvolucao, INTERVALO_EVOLUCAO);

// AtualizaÃ§Ã£o do resultado histÃ³rico das operaÃ§Ãµes a cada quinze segundos.
setInterval(carregarResultadoHistorico, INTERVALO_RESULTADO_FINANCEIRO);
