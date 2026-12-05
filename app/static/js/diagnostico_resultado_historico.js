
/*
 * Diagnóstico da qualidade dos dados financeiros.
 *
 * Versão: 1.0.0
 *
 * Função:
 *   Exibir no Histórico a situação dos campos financeiros.
 *
 * Fonte:
 *   GET /api/financeiro/resultado-historico
 *
 * Segurança:
 *   Somente leitura.
 *   Não altera o banco.
 *   Não interfere no app.js.
 *   Não modifica os cálculos financeiros.
 */

(function () {
  "use strict";

  const ENDPOINT =
    "/api/financeiro/resultado-historico";

  const INTERVALO_ATUALIZACAO = 15000;

  const ID_PAINEL =
    "diagnostico-dados-financeiros";

  function formatarQuantidade(valor) {
    const numero = Number(valor || 0);

    if (!Number.isFinite(numero)) {
      return "0";
    }

    return numero.toLocaleString("pt-BR");
  }

  function obterElementoPainel() {
    const painel = document.querySelector(
      ".historical-result-panel"
    );

    if (!painel) {
      return null;
    }

    const elementoAtualizacao = document.getElementById(
      "resultado-historico-atualizacao"
    );

    if (!elementoAtualizacao) {
      return null;
    }

    const blocoInformacoes =
      elementoAtualizacao.closest(
        ".historical-result-information"
      );

    if (!blocoInformacoes) {
      return null;
    }

    let diagnostico = document.getElementById(ID_PAINEL);

    if (!diagnostico) {
      diagnostico = document.createElement("section");

      diagnostico.id = ID_PAINEL;
      diagnostico.className =
        "historical-diagnostic-panel";

      blocoInformacoes.insertAdjacentElement(
        "afterend",
        diagnostico
      );
    }

    return diagnostico;
  }

  function exibirMensagem(mensagem, erro = false) {
    const elemento = obterElementoPainel();

    if (!elemento) {
      return;
    }

    elemento.innerHTML = `
      <div class="panel-subhead">
        <div>
          <h4>Qualidade dos dados financeiros</h4>
          <p>
            ${mensagem}
          </p>
        </div>
      </div>
    `;

    elemento.dataset.erro = erro ? "true" : "false";
  }

  function exibirDiagnostico(diagnostico) {
    const elemento = obterElementoPainel();

    if (!elemento) {
      return;
    }

    const essenciaisPreenchidos =
      formatarQuantidade(
        diagnostico.operacoes_com_dados_essenciais_preenchidos
      );

    const essenciaisAusentes =
      formatarQuantidade(
        diagnostico.operacoes_com_dados_essenciais_ausentes
      );

    const complementaresAusentes =
      formatarQuantidade(
        diagnostico.operacoes_com_dados_complementares_ausentes
      );

    const taxasAusentes =
      formatarQuantidade(
        diagnostico.campos_complementares_ausentes?.taxas
      );

    const essenciaisOk =
      Number(
        diagnostico.operacoes_com_dados_essenciais_ausentes || 0
      ) === 0;

    const classeStatus = essenciaisOk
      ? "status-ok"
      : "status-wait";

    const textoStatus = essenciaisOk
      ? "Dados essenciais preenchidos"
      : "Existem dados essenciais ausentes";

    elemento.innerHTML = `
      <div class="panel-subhead">
        <div>
          <h4>Qualidade dos dados financeiros</h4>
          <p>
            Conferência dos campos utilizados na consolidação
            do resultado das operações fechadas.
          </p>
        </div>

        <strong class="${classeStatus}">
          ${textoStatus}
        </strong>
      </div>

      <div class="historical-result-information">

        <div class="historical-result-counter">
          <span class="historical-counter-label">
            DADOS ESSENCIAIS PREENCHIDOS
          </span>

          <strong>${essenciaisPreenchidos}</strong>
        </div>

        <div class="historical-result-counter">
          <span class="historical-counter-label">
            DADOS ESSENCIAIS AUSENTES
          </span>

          <strong>${essenciaisAusentes}</strong>
        </div>

        <div class="historical-result-counter">
          <span class="historical-counter-label">
            DADOS COMPLEMENTARES AUSENTES
          </span>

          <strong>${complementaresAusentes}</strong>
        </div>

        <div class="historical-result-counter">
          <span class="historical-counter-label">
            CAMPO TAXAS AUSENTE
          </span>

          <strong>${taxasAusentes}</strong>
        </div>

      </div>

      <div class="currency-note">
        Os campos essenciais são lucro, comissão e swap.
        O campo taxas é complementar. Sua ausência é
        identificada separadamente e continua sendo tratada
        como zero na consolidação, sem alterar os registros
        originais do banco de dados.
      </div>
    `;

    elemento.dataset.erro = "false";
  }

  async function atualizarDiagnostico() {
    try {
      const resposta = await fetch(
        ENDPOINT,
        {
          method: "GET",
          cache: "no-store"
        }
      );

      if (!resposta.ok) {
        throw new Error(
          `Erro HTTP ${resposta.status}`
        );
      }

      const dados = await resposta.json();

      if (dados.status !== "consulta_concluida") {
        throw new Error(
          "A consulta financeira não foi concluída."
        );
      }

      const resultado = dados.resultado || {};

      const diagnostico =
        resultado.diagnostico_dados_financeiros;

      if (!diagnostico) {
        exibirMensagem(
          "O serviço financeiro não retornou os indicadores de qualidade."
        );

        return;
      }

      exibirDiagnostico(diagnostico);

    } catch (erro) {
      console.error(
        "Erro ao atualizar diagnóstico financeiro:",
        erro
      );

      exibirMensagem(
        "Não foi possível consultar a qualidade dos dados financeiros.",
        true
      );
    }
  }

  function iniciar() {
    atualizarDiagnostico();

    window.setInterval(
      atualizarDiagnostico,
      INTERVALO_ATUALIZACAO
    );
  }

  if (document.readyState === "loading") {
    document.addEventListener(
      "DOMContentLoaded",
      iniciar,
      { once: true }
    );
  } else {
    iniciar();
  }

})();
