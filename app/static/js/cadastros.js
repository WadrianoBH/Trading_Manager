
const $ = (seletor) => document.querySelector(seletor);
let dadosAtuais = {corretoras: [], contas: [], terminais: []};
let contaEmEdicao = null;

function escapar(valor) {
  return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[caractere]);
}

function mostrarMensagem(texto, tipo = "sucesso") {
  const area = $("#mensagem");
  area.textContent = texto;
  area.className = `mensagem visivel ${tipo}`;
  window.setTimeout(() => area.classList.remove("visivel"), 6000);
}

async function requisicao(url, opcoes = {}) {
  const resposta = await fetch(url, {
    headers: {"Content-Type": "application/json"},
    ...opcoes
  });
  const dados = await resposta.json().catch(() => ({}));
  if (!resposta.ok) throw new Error(dados.detail || "Não foi possível concluir a operação.");
  return dados;
}

function obterFatorEscala(valor) {
  const fator = Number(valor);

  if (!Number.isFinite(fator) || fator <= 0) {
    throw new Error("Informe um fator de escala maior que zero.");
  }

  return fator;
}

function renderizarCorretoras() {
  $("#total-corretoras").textContent = dadosAtuais.corretoras.length;
  $("#lista-corretoras").innerHTML = dadosAtuais.corretoras.length
    ? dadosAtuais.corretoras.map(item => `
      <div class="item-cadastro">
        <div><strong>${escapar(item.nome)}</strong><small>${escapar(item.pais || "País não informado")}</small></div>
        <div class="acoes-item"><span class="situacao ${item.ativa ? "ligada" : "desligada"}">${item.ativa ? "Ativa" : "Inativa"}</span>
        <button class="botao-secundario" data-tipo="corretora" data-id="${item.id}" data-ativa="${!item.ativa}">${item.ativa ? "Desativar" : "Ativar"}</button></div>
      </div>`).join("")
    : '<div class="vazio">Nenhuma corretora cadastrada.</div>';

  $("#conta-corretora").innerHTML = '<option value="">Selecione</option>' +
    dadosAtuais.corretoras.filter(x => x.ativa).map(x =>
      `<option value="${x.id}">${escapar(x.nome)}</option>`).join("");
}

function renderizarContas() {
  $("#total-contas").textContent = dadosAtuais.contas.length;
  $("#lista-contas").innerHTML = dadosAtuais.contas.length
    ? dadosAtuais.contas.map(item => `
      <div class="item-cadastro">
        <div><strong>${escapar(item.nome_exibicao || item.numero_conta)}</strong>
          <small>${escapar(item.corretora)} · ${escapar(item.plataforma)} · ${escapar(item.tipo_conta)} · ${escapar(item.moeda)}</small>
          <small>Login: ${escapar(item.numero_conta)}${item.alavancagem ? " · Alavancagem: " + escapar(item.alavancagem) : ""}</small>
          <small>Fator de escala: ${escapar(item.fator_escala ?? "1")}</small>
          <small class="identificador">UUID_Conta: ${escapar(item.identificador || "Não disponível")}</small>
        </div>
        <div class="acoes-item">
          <span class="situacao ${item.ativa ? "ligada" : "desligada"}">${item.ativa ? "Ativa" : "Inativa"}</span>
          <button type="button" class="botao-secundario" data-editar-conta="${item.id}">Editar</button>
          <button class="botao-secundario" data-tipo="conta" data-id="${item.id}" data-ativa="${!item.ativa}">${item.ativa ? "Desativar" : "Ativar"}</button>
        </div>
      </div>`).join("")
    : '<div class="vazio">Nenhuma conta cadastrada.</div>';

  $("#terminal-conta").innerHTML = '<option value="">Selecione</option>' +
    dadosAtuais.contas.filter(x => x.ativa).map(x =>
      `<option value="${x.id}">${escapar(x.corretora)} · ${escapar(x.numero_conta)} · ${escapar(x.plataforma)}</option>`).join("");
}

function renderizarTerminais() {
  $("#total-terminais").textContent = dadosAtuais.terminais.length;
  $("#lista-terminais").innerHTML = dadosAtuais.terminais.length
    ? dadosAtuais.terminais.map(item => `
      <div class="item-cadastro">
        <div><strong>${escapar(item.nome_dispositivo || "Terminal")}</strong>
          <small>${escapar(item.corretora)} · conta ${escapar(item.numero_conta)}</small>
          <small>${escapar(item.sistema_operacional || "SO não informado")} · ${escapar(item.versao_terminal || "Versão não informada")}</small>
          <small class="identificador">${escapar(item.identificador_terminal)}</small>
        </div>
        <div class="acoes-item"><span class="situacao ${item.ativo ? "ligada" : "desligada"}">${item.ativo ? "Ativo" : "Inativo"}</span>
        <button class="botao-secundario" data-tipo="terminal" data-id="${item.id}" data-ativa="${!item.ativo}">${item.ativo ? "Desativar" : "Ativar"}</button></div>
      </div>`).join("")
    : '<div class="vazio">Nenhum terminal cadastrado.</div>';
}

function preencherOpcao(select, valor) {
  const valorAtual = String(valor ?? "");
  const existe = Array.from(select.options).some(opcao => opcao.value === valorAtual);

  if (valorAtual && !existe) {
    const opcao = document.createElement("option");
    opcao.value = valorAtual;
    opcao.textContent = valorAtual;
    select.appendChild(opcao);
  }

  select.value = valorAtual;
}

function abrirEdicaoConta(contaId) {
  const conta = dadosAtuais.contas.find(item => Number(item.id) === contaId);

  if (!conta) {
    mostrarMensagem("Não foi possível localizar a conta selecionada.", "erro");
    return;
  }

  contaEmEdicao = contaId;

  $("#edicao-corretora").textContent = conta.corretora || "Não informada";
  $("#edicao-login").textContent = conta.numero_conta || "Não informado";
  $("#edicao-plataforma").textContent = conta.plataforma || "Não informada";
  $("#edicao-uuid").textContent = conta.identificador || "Não disponível";

  $("#edicao-nome").value = conta.nome_exibicao || "";
  preencherOpcao($("#edicao-tipo"), conta.tipo_conta);
  preencherOpcao($("#edicao-moeda"), conta.moeda);
  $("#edicao-alavancagem").value = conta.alavancagem || "";
  $("#edicao-fator-escala").value = String(conta.fator_escala ?? 1);

  $("#dialog-editar-conta").showModal();
}

async function carregarCadastros() {
  try {
    dadosAtuais = await requisicao("/api/cadastros/resumo");
    renderizarCorretoras();
    renderizarContas();
    renderizarTerminais();
  } catch (erro) {
    mostrarMensagem(erro.message, "erro");
  }
}

document.querySelectorAll(".aba").forEach(botao => {
  botao.addEventListener("click", () => {
    document.querySelectorAll(".aba").forEach(x => x.classList.toggle("ativa", x === botao));
    document.querySelectorAll(".conteudo-aba").forEach(x =>
      x.classList.toggle("ativa", x.id === `aba-${botao.dataset.aba}`));
  });
});

$("#form-corretora").addEventListener("submit", async evento => {
  evento.preventDefault();
  const formulario = evento.currentTarget;
  const botaoEnviar = formulario.querySelector('button[type="submit"]');
  const dados = Object.fromEntries(new FormData(formulario));
  if (botaoEnviar) botaoEnviar.disabled = true;
  try {
    await requisicao("/api/cadastros/corretoras", {method: "POST", body: JSON.stringify(dados)});
    formulario.reset();
    await carregarCadastros();
    mostrarMensagem("Corretora cadastrada com sucesso.");
  } catch (erro) {
    mostrarMensagem(erro.message, "erro");
  } finally {
    if (botaoEnviar) botaoEnviar.disabled = false;
  }
});

$("#form-conta").addEventListener("submit", async evento => {
  evento.preventDefault();
  const formulario = evento.currentTarget;
  const botaoEnviar = formulario.querySelector('button[type="submit"]');
  const dados = Object.fromEntries(new FormData(formulario));
  dados.corretora_id = Number(dados.corretora_id);

  try {
    dados.fator_escala = obterFatorEscala(dados.fator_escala);
  } catch (erro) {
    mostrarMensagem(erro.message, "erro");
    return;
  }

  if (botaoEnviar) botaoEnviar.disabled = true;
  try {
    await requisicao("/api/cadastros/contas", {method: "POST", body: JSON.stringify(dados)});
    formulario.reset();
    $("#conta-fator-escala").value = "1";
    await carregarCadastros();
    mostrarMensagem("Conta cadastrada com sucesso.");
  } catch (erro) {
    mostrarMensagem(erro.message, "erro");
  } finally {
    if (botaoEnviar) botaoEnviar.disabled = false;
  }
});

$("#form-editar-conta").addEventListener("submit", async evento => {
  evento.preventDefault();

  if (!contaEmEdicao) {
    mostrarMensagem("Nenhuma conta foi selecionada para edição.", "erro");
    return;
  }

  const formulario = evento.currentTarget;
  const botaoEnviar = formulario.querySelector('button[type="submit"]');

  let fatorEscala;

  try {
    fatorEscala = obterFatorEscala($("#edicao-fator-escala").value);
  } catch (erro) {
    mostrarMensagem(erro.message, "erro");
    return;
  }

  const dados = {
    nome_exibicao: $("#edicao-nome").value.trim() || null,
    tipo_conta: $("#edicao-tipo").value,
    moeda: $("#edicao-moeda").value,
    alavancagem: $("#edicao-alavancagem").value.trim() || null,
    fator_escala: fatorEscala
  };

  if (botaoEnviar) botaoEnviar.disabled = true;

  try {
    await requisicao(`/api/cadastros/contas/${contaEmEdicao}`, {
      method: "PATCH",
      body: JSON.stringify(dados)
    });

    $("#dialog-editar-conta").close();
    contaEmEdicao = null;

    await carregarCadastros();
    mostrarMensagem("Conta atualizada com sucesso.");
  } catch (erro) {
    mostrarMensagem(erro.message, "erro");
  } finally {
    if (botaoEnviar) botaoEnviar.disabled = false;
  }
});

$("#form-terminal").addEventListener("submit", async evento => {
  evento.preventDefault();
  const formulario = evento.currentTarget;
  const botaoEnviar = formulario.querySelector('button[type="submit"]');
  const dados = Object.fromEntries(new FormData(formulario));
  dados.conta_id = Number(dados.conta_id);
  if (botaoEnviar) botaoEnviar.disabled = true;
  try {
    const retorno = await requisicao("/api/cadastros/terminais", {method: "POST", body: JSON.stringify(dados)});
    $("#token-identificador").textContent = retorno.identificador_terminal;
    $("#token-valor").textContent = retorno.token;
    $("#dialog-token").showModal();
    formulario.reset();
    await carregarCadastros();
  } catch (erro) {
    mostrarMensagem(erro.message, "erro");
  } finally {
    if (botaoEnviar) botaoEnviar.disabled = false;
  }
});

document.addEventListener("click", async evento => {
  const botaoEditarConta = evento.target.closest("button[data-editar-conta]");

  if (botaoEditarConta) {
    abrirEdicaoConta(Number(botaoEditarConta.dataset.editarConta));
  }

  const botaoFecharEdicao = evento.target.closest("button[data-fechar-edicao]");

  if (botaoFecharEdicao) {
    $("#dialog-editar-conta").close();
    contaEmEdicao = null;
  }

  const botaoSituacao = evento.target.closest("button[data-tipo]");

  if (botaoSituacao) {
    const tipo = botaoSituacao.dataset.tipo;
    const id = botaoSituacao.dataset.id;
    const ativa = botaoSituacao.dataset.ativa === "true";
    const parametro = tipo === "terminal" ? "ativo" : "ativa";

    try {
      await requisicao(`/api/cadastros/${tipo === "corretora" ? "corretoras" : tipo === "conta" ? "contas" : "terminais"}/${id}/situacao?${parametro}=${ativa}`, {method: "PATCH"});
      await carregarCadastros();
      mostrarMensagem("Situação atualizada.");
    } catch (erro) {
      mostrarMensagem(erro.message, "erro");
    }
  }

  const botaoCopiar = evento.target.closest("button[data-copiar]");

  if (botaoCopiar) {
    const texto = document.getElementById(botaoCopiar.dataset.copiar).textContent;

    try {
      await navigator.clipboard.writeText(texto);
      botaoCopiar.textContent = "Copiado";
      setTimeout(() => botaoCopiar.textContent = "Copiar", 1600);
    } catch {
      mostrarMensagem("Não foi possível copiar automaticamente. Selecione e copie o texto.", "erro");
    }
  }
});

carregarCadastros();
