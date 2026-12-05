
/*
 * Conversor de relatórios HTML do MetaTrader 4 e 5.
 *
 * Envia o relatório para o backend existente e disponibiliza
 * o CSV universal gerado para download.
 *
 * Não altera o app.js nem interfere na importação CSV genérica.
 */

(() => {
  "use strict";

  const campoArquivo = document.getElementById("relatorio-html-arquivo");
  const botaoConverter = document.getElementById("relatorio-html-converter");
  const botaoLimpar = document.getElementById("relatorio-html-limpar");
  const informacaoArquivo = document.getElementById("relatorio-html-arquivo-info");
  const mensagem = document.getElementById("relatorio-html-mensagem");

  if (
    !campoArquivo ||
    !botaoConverter ||
    !botaoLimpar ||
    !informacaoArquivo ||
    !mensagem
  ) {
    return;
  }

  let arquivoSelecionado = null;

  function mostrarMensagem(texto, tipo = "") {
    mensagem.textContent = texto;
    mensagem.className = "csv-message";

    if (tipo) {
      mensagem.classList.add(tipo);
    }
  }

  function atualizarSelecao() {
    arquivoSelecionado = campoArquivo.files?.[0] || null;

    if (!arquivoSelecionado) {
      informacaoArquivo.textContent = "Nenhum arquivo selecionado.";
      botaoConverter.disabled = true;
      return;
    }

    const extensao = arquivoSelecionado.name
      .split(".")
      .pop()
      .toLowerCase();

    if (!["htm", "html"].includes(extensao)) {
      arquivoSelecionado = null;
      campoArquivo.value = "";
      informacaoArquivo.textContent = "Arquivo inválido. Selecione um HTML.";
      botaoConverter.disabled = true;
      mostrarMensagem(
        "Selecione um relatório com extensão .htm ou .html.",
        "error"
      );
      return;
    }

    const tamanhoMB = (
      arquivoSelecionado.size / (1024 * 1024)
    ).toFixed(2);

    informacaoArquivo.textContent =
      `${arquivoSelecionado.name} — ${tamanhoMB} MB`;

    botaoConverter.disabled = false;

    mostrarMensagem(
      "Relatório selecionado. Pronto para gerar o CSV."
    );
  }

  function nomeArquivoCSV(nomeOriginal) {
    const nomeBase = nomeOriginal.replace(/\.(html?|HTML?)$/i, "");

    return `${nomeBase}_Trading_Manager.csv`;
  }

  function baixarCSV(conteudoCSV, nomeArquivo) {
    const arquivoCSV = new Blob(
      [conteudoCSV],
      { type: "text/csv;charset=utf-8;" }
    );

    const endereco = URL.createObjectURL(arquivoCSV);
    const link = document.createElement("a");

    link.href = endereco;
    link.download = nomeArquivo;

    document.body.appendChild(link);
    link.click();
    link.remove();

    URL.revokeObjectURL(endereco);
  }

  async function converterRelatorio() {
    if (!arquivoSelecionado) {
      mostrarMensagem(
        "Selecione primeiro um relatório HTML.",
        "error"
      );
      return;
    }

    const formulario = new FormData();
    formulario.append("arquivo", arquivoSelecionado);

    botaoConverter.disabled = true;
    botaoConverter.textContent = "Convertendo...";

    mostrarMensagem(
      "Enviando relatório e gerando o CSV universal..."
    );

    try {
      const resposta = await fetch(
        "/api/leitura-relatorios/analisar",
        {
          method: "POST",
          body: formulario
        }
      );

      const resultado = await resposta.json();

      if (!resposta.ok) {
        throw new Error(
          resultado.detail || "Não foi possível converter o relatório."
        );
      }

      const conteudoCSV = resultado.conversao?.csv;

      if (
        typeof conteudoCSV !== "string" ||
        conteudoCSV.length === 0
      ) {
        throw new Error(
          "O backend não retornou o conteúdo CSV esperado."
        );
      }

      const nomeCSV = nomeArquivoCSV(
        resultado.arquivo || arquivoSelecionado.name
      );

      baixarCSV(conteudoCSV, nomeCSV);

      const plataforma = resultado.plataforma || "MetaTrader";

      const quantidades = resultado.conversao.quantidades || {};
      const totalOperacoes = quantidades.operacoes ?? 0;
      const totalMovimentacoes = quantidades.movimentacoes ?? 0;

      mostrarMensagem(
        `Conversão concluída: ${plataforma}. ` +
        `${totalOperacoes} operações e ` +
        `${totalMovimentacoes} movimentações. ` +
        `Download iniciado: ${nomeCSV}`,
        "success"
      );

    } catch (erro) {
      mostrarMensagem(
        erro.message || "Erro inesperado durante a conversão.",
        "error"
      );

    } finally {
      botaoConverter.disabled = !arquivoSelecionado;
      botaoConverter.textContent = "Gerar e baixar CSV";
    }
  }

  function limparFormulario() {
    campoArquivo.value = "";
    arquivoSelecionado = null;

    informacaoArquivo.textContent = "Nenhum arquivo selecionado.";
    botaoConverter.disabled = true;
    botaoConverter.textContent = "Gerar e baixar CSV";

    mostrarMensagem(
      "Selecione um relatório HTML do MetaTrader 4 ou 5."
    );
  }

  campoArquivo.addEventListener("change", atualizarSelecao);
  botaoConverter.addEventListener("click", converterRelatorio);
  botaoLimpar.addEventListener("click", limparFormulario);

})();
