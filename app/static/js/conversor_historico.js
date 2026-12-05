
"use strict";

(() => {
  const arquivo = document.getElementById("conversor-arquivo");
  const botaoAnalisar = document.getElementById("conversor-analisar");
  const botaoBaixar = document.getElementById("conversor-baixar");
  const botaoLimpar = document.getElementById("conversor-limpar");
  const mensagem = document.getElementById("conversor-mensagem");
  const previa = document.getElementById("conversor-previa");
  const tabela = document.getElementById("conversor-tabela");
  const resumo = document.getElementById("conversor-resumo");

  const totalOperacoes = document.getElementById("conversor-total-operacoes");
  const totalMovimentacoes = document.getElementById("conversor-total-movimentacoes");
  const totalRegistros = document.getElementById("conversor-total-registros");
  const informacoes = document.getElementById("conversor-informacoes");

  if (
    !arquivo ||
    !botaoAnalisar ||
    !botaoBaixar ||
    !botaoLimpar ||
    !mensagem ||
    !previa ||
    !tabela ||
    !resumo
  ) {
    return;
  }

  let csvAtual = "";
  let nomeArquivo = "historico.csv";

  function informar(texto, erro = false) {
    mensagem.textContent = texto;
    mensagem.style.color = erro ? "#c0392b" : "";
  }

  function escaparHTML(valor) {
    return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;"
    })[caractere]);
  }

  function limpar() {
    arquivo.value = "";
    csvAtual = "";
    nomeArquivo = "historico.csv";

    previa.hidden = true;
    resumo.hidden = true;

    botaoBaixar.disabled = true;
    botaoAnalisar.disabled = true;

    tabela.innerHTML = `
      <tr>
        <td colspan="19" class="table-empty">
          Aguardando análise do relatório...
        </td>
      </tr>
    `;

    if (totalOperacoes) totalOperacoes.textContent = "—";
    if (totalMovimentacoes) totalMovimentacoes.textContent = "—";
    if (totalRegistros) totalRegistros.textContent = "—";

    if (informacoes) {
      informacoes.textContent = "Resultado da análise do relatório.";
    }

    informar("Selecione um relatório HTML para começar.");
  }

  arquivo.addEventListener("change", () => {
    const selecionado = arquivo.files?.[0];

    botaoAnalisar.disabled = !selecionado;
    botaoBaixar.disabled = true;

    previa.hidden = true;
    resumo.hidden = true;
    csvAtual = "";

    if (selecionado) {
      informar(`Arquivo selecionado: ${selecionado.name}`);
    } else {
      informar("Selecione um relatório HTML para começar.");
    }
  });

  botaoAnalisar.addEventListener("click", async () => {
    const selecionado = arquivo.files?.[0];

    if (!selecionado) {
      informar("Selecione um arquivo HTML.", true);
      return;
    }

    const dados = new FormData();
    dados.append("arquivo", selecionado);

    botaoAnalisar.disabled = true;
    botaoBaixar.disabled = true;

    previa.hidden = true;
    resumo.hidden = true;

    informar("Analisando relatório...");

    try {
      const resposta = await fetch("/api/leitura-relatorios/analisar", {
        method: "POST",
        body: dados
      });

      const resultado = await resposta.json();

      if (!resposta.ok) {
        throw new Error(
          resultado.detail || "Falha ao analisar o relatório."
        );
      }

      const conversao = resultado.conversao;

      if (!conversao) {
        throw new Error("O servidor não retornou os dados da conversão.");
      }

      const registros = conversao.registros || [];
      const quantidades = conversao.quantidades || {};

      csvAtual = conversao.csv || "";

      nomeArquivo =
        selecionado.name.replace(/\.(html|htm)$/i, "") + ".csv";

      // Atualiza os cartões do resumo sem substituir sua estrutura HTML.
      if (totalOperacoes) {
        totalOperacoes.textContent =
          quantidades.operacoes_fechadas ?? 0;
      }

      if (totalMovimentacoes) {
        totalMovimentacoes.textContent =
          quantidades.movimentacoes ?? 0;
      }

      if (totalRegistros) {
        totalRegistros.textContent =
          quantidades.total ?? registros.length;
      }

      if (informacoes) {
        informacoes.textContent =
          `Plataforma: ${resultado.plataforma || "Não identificada"} | ` +
          `Arquivo: ${selecionado.name}`;
      }

      // Preenche somente o tbody.
      // O cabeçalho já existe no index.html e não deve ser recriado.
      tabela.innerHTML = registros.length
        ? registros.map(registro => `
            <tr>
              ${(conversao.campos || []).map(campo =>
                `<td>${escaparHTML(registro[campo])}</td>`
              ).join("")}
            </tr>
          `).join("")
        : `
            <tr>
              <td colspan="19" class="table-empty">
                Nenhuma operação fechada ou movimentação reconhecida.
              </td>
            </tr>
          `;

      resumo.hidden = false;
      previa.hidden = false;

      botaoBaixar.disabled = !csvAtual;

      informar(
        registros.length
          ? "Análise concluída. Confira os registros antes de baixar o CSV."
          : "Nenhuma operação fechada ou movimentação reconhecida neste relatório."
      );

    } catch (erro) {
      informar(
        erro.message || "Erro ao analisar o arquivo.",
        true
      );

    } finally {
      botaoAnalisar.disabled = !arquivo.files?.length;
    }
  });

  botaoBaixar.addEventListener("click", () => {
    if (!csvAtual) {
      informar("Não existe CSV disponível para baixar.", true);
      return;
    }

    const blob = new Blob(
      [csvAtual],
      { type: "text/csv;charset=utf-8;" }
    );

    const endereco = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = endereco;
    link.download = nomeArquivo;

    document.body.appendChild(link);
    link.click();
    link.remove();

    // Dá tempo ao navegador para iniciar o download.
    setTimeout(() => URL.revokeObjectURL(endereco), 1000);

    informar("Download do CSV solicitado.");
  });

  botaoLimpar.addEventListener("click", limpar);

  limpar();
})();
