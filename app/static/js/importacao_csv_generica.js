
(() => {
  "use strict";

  const CAMPOS = [
    "TipoRegistro", "Corretora", "Plataforma", "Conta", "Moeda",
    "Identificador", "Ativo", "TipoOperacao", "Lote", "DataAbertura",
    "PrecoAbertura", "DataFechamento", "PrecoFechamento", "Lucro",
    "Comissao", "Swap", "Taxas", "ValorMovimentacao", "Descricao"
  ];

  const TAMANHO_MAXIMO = 15 * 1024 * 1024;

  let arquivoAtual = null;
  let analiseAtual = null;
  let analisando = false;
  let importando = false;

  const obter = id => document.getElementById(id);

  function escapar(valor) {
    return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#039;"
    })[caractere]);
  }

  function numero(valor) {
    const convertido = Number(valor);
    return Number.isFinite(convertido) ? convertido : 0;
  }

  function formatarQuantidade(valor) {
    return numero(valor).toLocaleString("pt-BR");
  }

  function mostrarMensagem(mensagem, tipo = "info") {
    const elemento = obter("csv-generico-mensagem");
    if (!elemento) return;

    elemento.textContent = mensagem;
    elemento.className = `csv-message ${tipo}`;
  }

  function ativarBotaoAnalise() {
    const botao = obter("csv-generico-analisar");
    if (botao) {
      botao.disabled = !arquivoAtual || analisando || importando;
    }
  }

  function contarIndicador(valor, registros, status) {
    if (Array.isArray(valor)) return valor.length;
    if (typeof valor === "number") return valor;
    if (valor && typeof valor === "object") {
      return Object.keys(valor).length;
    }

    return (registros || []).filter(
      item => item?._conta_status === status
    ).length;
  }

  function removerAcaoImportacao() {
    obter("csv-generico-importacao-acoes")?.remove();
  }

  function limparResultado() {
    analiseAtual = null;
    removerAcaoImportacao();

    const resultado = obter("csv-generico-resultado");
    if (resultado) resultado.hidden = true;

    const erros = obter("csv-generico-erros-lista");
    if (erros) erros.innerHTML = "";

    const corpo = obter("csv-generico-preview-corpo");
    if (corpo) {
      corpo.innerHTML =
        '<tr><td class="table-empty">Nenhum registro para exibir.</td></tr>';
    }

    const cabecalho = obter("csv-generico-preview-cabecalho");
    if (cabecalho) cabecalho.innerHTML = "";
  }

  function normalizarErros(dados, registros) {
    const saida = [];
    const erros = dados.erros_por_linha;

    if (Array.isArray(erros)) {
      erros.forEach(item => {
        if (typeof item === "string") {
          saida.push({ linha: "—", mensagem: item });
          return;
        }

        const linha =
          item.linha ?? item.numero_linha ?? item._linha ?? "—";

        const mensagens =
          item.erros ??
          item.mensagens ??
          item.mensagem ??
          item.detail ??
          item.erro ??
          "Registro inválido";

        (Array.isArray(mensagens) ? mensagens : [mensagens])
          .forEach(mensagem => {
            saida.push({ linha, mensagem: String(mensagem) });
          });
      });
    } else if (erros && typeof erros === "object") {
      Object.entries(erros).forEach(([linha, mensagens]) => {
        (Array.isArray(mensagens) ? mensagens : [mensagens])
          .forEach(mensagem => {
            saida.push({ linha, mensagem: String(mensagem) });
          });
      });
    }

    (registros || []).forEach(registro => {
      if (!Array.isArray(registro?._erros)) return;

      registro._erros.forEach(mensagem => {
        const chave = `${registro._linha ?? "—"}|${mensagem}`;

        if (!saida.some(
          item => `${item.linha}|${item.mensagem}` === chave
        )) {
          saida.push({
            linha: registro._linha ?? "—",
            mensagem: String(mensagem)
          });
        }
      });
    });

    return saida;
  }

  function exibirErros(dados, registros) {
    const painel = obter("csv-generico-erros-painel");
    const lista = obter("csv-generico-erros-lista");

    if (!painel || !lista) return;

    const erros = normalizarErros(dados, registros);

    if (!erros.length) {
      painel.hidden = true;
      lista.innerHTML = "";
      return;
    }

    painel.hidden = false;

    lista.innerHTML = erros.map(item => `
      <div class="csv-error-item">
        <strong>Linha ${escapar(item.linha)}:</strong>
        ${escapar(item.mensagem)}
      </div>
    `).join("");
  }

  function exibirContas(dados, registros) {
    const indicadores = [
      ["csv-contas-identificadas", dados.contas_identificadas, "identificada"],
      ["csv-contas-ambiguas", dados.contas_ambiguas, "ambigua"],
      ["csv-contas-nao-encontradas", dados.contas_nao_encontradas, "nao_encontrada"],
      ["csv-contas-nao-informadas", dados.contas_nao_informadas, "nao_informada"]
    ];

    indicadores.forEach(([id, valor, status]) => {
      const elemento = obter(id);

      if (elemento) {
        elemento.textContent = formatarQuantidade(
          contarIndicador(valor, registros, status)
        );
      }
    });
  }

  function exibirRegistros(registros, limite) {
    const cabecalho = obter("csv-generico-preview-cabecalho");
    const corpo = obter("csv-generico-preview-corpo");

    if (!cabecalho || !corpo) return;

    cabecalho.innerHTML = `<tr>${[
      "Linha", "Validação", "Conta reconhecida", ...CAMPOS
    ].map(campo => `<th>${escapar(campo)}</th>`).join("")}</tr>`;

    if (!Array.isArray(registros) || registros.length === 0) {
      corpo.innerHTML = `
        <tr>
          <td colspan="${CAMPOS.length + 3}" class="table-empty">
            Nenhum registro retornado pela análise.
          </td>
        </tr>
      `;
      return;
    }

    const exibidos = registros.slice(
      0,
      limite > 0 ? limite : registros.length
    );

    corpo.innerHTML = exibidos.map(registro => {
      const valido =
        registro?._valido !== false &&
        !(Array.isArray(registro?._erros) && registro._erros.length);

      const contaStatus = registro?._conta_status || "";

      const contaNome =
        registro?._conta_nome ||
        (registro?._conta_id
          ? `ID ${registro._conta_id}`
          : contaStatus || "—");

      const classe = valido ? "valid" : "invalid";
      const linha = registro?._linha ?? "—";

      const valores = CAMPOS.map(campo => {
        const classeCelula =
          campo === "Descricao" ? "csv-cell-description" : "";

        return `
          <td class="${classeCelula}">
            ${escapar(registro?.[campo] ?? "")}
          </td>
        `;
      }).join("");

      return `
        <tr class="${valido ? "" : "csv-row-error"}">
          <td>${escapar(linha)}</td>
          <td>
            <span class="csv-row-status ${classe}">
              ${valido ? "Válido" : "Com erro"}
            </span>
          </td>
          <td>${escapar(contaNome)}</td>
          ${valores}
        </tr>
      `;
    }).join("");
  }

  function exibirAcaoImportacao(dados) {
    removerAcaoImportacao();

    const resultado = obter("csv-generico-resultado");
    if (!resultado || !arquivoAtual) return;

    const acao = document.createElement("div");
    acao.id = "csv-generico-importacao-acoes";
    acao.className = "csv-import-action";

    const informacao = document.createElement("p");
    informacao.textContent =
      "A análise não gravou dados. Para gravar, confirme a importação do arquivo completo.";

    const botao = document.createElement("button");
    botao.type = "button";
    botao.id = "csv-generico-importar";
    botao.className = "btn btn-primary";
    botao.textContent = "Confirmar e importar";
    botao.addEventListener("click", importarArquivo);

    acao.appendChild(informacao);
    acao.appendChild(botao);
    resultado.appendChild(acao);
  }

  function exibirResultado(dados) {
    analiseAtual = dados;

    const registros = Array.isArray(dados.registros)
      ? dados.registros
      : [];

    const resultado = obter("csv-generico-resultado");
    if (resultado) resultado.hidden = false;

    const totais = [
      ["csv-total-registros", dados.total_registros],
      ["csv-registros-validos", dados.registros_validos],
      ["csv-registros-erros", dados.registros_com_erro],
      ["csv-total-operacoes", dados.operacoes],
      ["csv-total-movimentacoes", dados.movimentacoes]
    ];

    totais.forEach(([id, valor]) => {
      const elemento = obter(id);
      if (elemento) {
        elemento.textContent = formatarQuantidade(valor);
      }
    });

    const nomeArquivo =
      dados.arquivo || arquivoAtual?.name || "Arquivo CSV";

    const resumo = obter("csv-generico-resumo-arquivo");

    if (resumo) {
      const delimitador =
        dados.delimitador === "\t"
          ? "TAB"
          : (dados.delimitador || "não identificado");

      resumo.textContent =
        `${nomeArquivo} · Codificação: ${dados.codificacao || "não informada"} · ` +
        `Separador: ${delimitador} · Serviço ${dados.versao_servico || "N/D"}`;
    }

    const status = obter("csv-generico-status");
    if (status) {
      status.textContent = dados.status || "Análise concluída";
    }

    const previewInfo = obter("csv-generico-preview-info");

    if (previewInfo) {
      previewInfo.textContent =
        `${formatarQuantidade(dados.registros_exibidos ?? registros.length)} ` +
        `registro(s) exibido(s) · Limite de prévia: ` +
        `${formatarQuantidade(dados.limite_previa || registros.length)} · ` +
        "19 campos do modelo universal.";
    }

    exibirContas(dados, registros);
    exibirErros(dados, registros);
    exibirRegistros(
      registros,
      Number(dados.limite_previa || registros.length)
    );

    mostrarMensagem(
      "Análise concluída. Nenhum registro foi gravado no banco.",
      "success"
    );

    if (
      dados.somente_leitura === true &&
      arquivoAtual &&
      Number(dados.total_registros) > 0
    ) {
      exibirAcaoImportacao(dados);
    }
  }

  function obterMensagemErro(dados, resposta) {
    const detalhe = dados.detail;

    if (Array.isArray(detalhe)) {
      return detalhe.map(
        item => item.msg || JSON.stringify(item)
      ).join("; ");
    }

    if (typeof detalhe === "string") return detalhe;

    return `Erro HTTP ${resposta.status}`;
  }

  async function analisarArquivo() {
    if (!arquivoAtual || analisando || importando) return;

    if (arquivoAtual.size > TAMANHO_MAXIMO) {
      mostrarMensagem("O arquivo excede o limite de 15 MB.", "error");
      return;
    }

    analisando = true;
    ativarBotaoAnalise();
    limparResultado();

    const botao = obter("csv-generico-analisar");

    if (botao) botao.textContent = "Analisando...";

    mostrarMensagem(
      "Enviando o CSV para análise. Nenhum dado será gravado.",
      "info"
    );

    try {
      const formulario = new FormData();
      formulario.append("arquivo", arquivoAtual, arquivoAtual.name);

      const resposta = await fetch(
        "/api/importacao-csv/analisar",
        {
          method: "POST",
          body: formulario,
          cache: "no-store"
        }
      );

      const dados = await resposta.json().catch(() => ({}));

      if (!resposta.ok) {
        throw new Error(obterMensagemErro(dados, resposta));
      }

      exibirResultado(dados);

    } catch (erro) {
      mostrarMensagem(
        `Não foi possível analisar o CSV: ${erro.message}`,
        "error"
      );

      console.error("Erro na análise do CSV genérico:", erro);

    } finally {
      analisando = false;

      if (botao) botao.textContent = "Analisar CSV";

      ativarBotaoAnalise();
    }
  }

  async function importarArquivo() {
    if (!arquivoAtual || !analiseAtual || importando) return;

    const confirmacao = window.confirm(
      `Confirma a importação do arquivo "${arquivoAtual.name}"?\n\n` +
      `Registros analisados: ${formatarQuantidade(analiseAtual.total_registros)}\n` +
      `Operações: ${formatarQuantidade(analiseAtual.operacoes)}\n` +
      `Movimentações: ${formatarQuantidade(analiseAtual.movimentacoes)}\n\n` +
      "O servidor processará o arquivo completo. " +
      "Registros abertos e ordens pendentes serão ignorados."
    );

    if (!confirmacao) return;

    importando = true;

    const botao = obter("csv-generico-importar");

    if (botao) {
      botao.disabled = true;
      botao.textContent = "Importando...";
    }

    const botaoAnalisar = obter("csv-generico-analisar");
    if (botaoAnalisar) botaoAnalisar.disabled = true;

    mostrarMensagem(
      "Importação em andamento. Aguarde a confirmação do servidor.",
      "info"
    );

    try {
      const formulario = new FormData();
      formulario.append("arquivo", arquivoAtual, arquivoAtual.name);

      const resposta = await fetch(
        "/api/importacao-csv/importar",
        {
          method: "POST",
          body: formulario,
          cache: "no-store"
        }
      );

      const dados = await resposta.json().catch(() => ({}));

      if (!resposta.ok) {
        throw new Error(obterMensagemErro(dados, resposta));
      }

      removerAcaoImportacao();

      const totais = [
        `Operações inseridas: ${formatarQuantidade(dados.inseridas_operacoes)}`,
        `Movimentações inseridas: ${formatarQuantidade(dados.inseridas_movimentacoes)}`,
        `Duplicadas ignoradas: ${formatarQuantidade(dados.duplicadas)}`,
        `Operações abertas ignoradas: ${formatarQuantidade(dados.ignoradas_abertas)}`,
        `Ordens pendentes ignoradas: ${formatarQuantidade(dados.ignoradas_pendentes)}`,
        `Registros rejeitados: ${formatarQuantidade(dados.rejeitadas)}`,
        `Contas não identificadas: ${formatarQuantidade(dados.contas_nao_identificadas)}`
      ];

      const mensagem = [
        "Importação concluída.",
        ...totais
      ].join("\n");

      mostrarMensagem(mensagem, "success");

      const status = obter("csv-generico-status");
      if (status) status.textContent = "Importação concluída";

      const resumo = obter("csv-generico-resumo-arquivo");
      if (resumo) {
        resumo.textContent =
          `${arquivoAtual.name} · Importação confirmada pelo servidor.`;
      }

      const resultado = obter("csv-generico-resultado");

      if (resultado) {
        const resumoImportacao = document.createElement("pre");
        resumoImportacao.className = "csv-import-summary";
        resumoImportacao.textContent = mensagem;
        resultado.appendChild(resumoImportacao);
      }

      analiseAtual = null;

    } catch (erro) {
      mostrarMensagem(
        `Não foi possível concluir a importação: ${erro.message}`,
        "error"
      );

      console.error("Erro na importação CSV:", erro);

      if (botao) {
        botao.disabled = false;
        botao.textContent = "Tentar importar novamente";
      }

    } finally {
      importando = false;
      ativarBotaoAnalise();
    }
  }

  function limparFormulario() {
    arquivoAtual = null;
    analiseAtual = null;

    const entrada = obter("csv-generico-arquivo");
    if (entrada) entrada.value = "";

    const info = obter("csv-generico-arquivo-info");

    if (info) {
      info.textContent =
        "Nenhum arquivo selecionado. Limite: 15 MB.";
    }

    limparResultado();

    mostrarMensagem(
      "Selecione um arquivo CSV para iniciar a análise.",
      "info"
    );

    ativarBotaoAnalise();
  }

  function iniciar() {
    const entrada = obter("csv-generico-arquivo");
    const botaoAnalisar = obter("csv-generico-analisar");
    const botaoLimpar = obter("csv-generico-limpar");

    if (!entrada || !botaoAnalisar || !botaoLimpar) return;

    entrada.addEventListener("change", () => {
      arquivoAtual = entrada.files?.[0] || null;
      limparResultado();

      const info = obter("csv-generico-arquivo-info");

      if (arquivoAtual) {
        const tamanhoMB = (
          arquivoAtual.size / (1024 * 1024)
        ).toLocaleString("pt-BR", {
          maximumFractionDigits: 2
        });

        if (info) {
          info.textContent =
            `${arquivoAtual.name} · ${tamanhoMB} MB`;
        }

        if (arquivoAtual.size > TAMANHO_MAXIMO) {
          mostrarMensagem(
            "O arquivo excede o limite de 15 MB.",
            "error"
          );
        } else {
          mostrarMensagem(
            "Arquivo selecionado. Clique em Analisar CSV para validar os dados.",
            "info"
          );
        }

      } else {
        if (info) {
          info.textContent =
            "Nenhum arquivo selecionado. Limite: 15 MB.";
        }

        mostrarMensagem(
          "Selecione um arquivo CSV para iniciar a análise.",
          "info"
        );
      }

      ativarBotaoAnalise();
    });

    botaoAnalisar.addEventListener("click", analisarArquivo);
    botaoLimpar.addEventListener("click", limparFormulario);

    ativarBotaoAnalise();
  }

  iniciar();
})();
