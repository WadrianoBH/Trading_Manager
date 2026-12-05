
(function () {
    "use strict";

    const INTERVALO_ATUALIZACAO = 15000;

    const elementoData = document.getElementById("painel-diario-data");
    const elementoBotao = document.getElementById("painel-diario-atualizar");
    const elementoStatus = document.getElementById("painel-diario-status");
    const elementoCorretoras = document.getElementById("painel-diario-corretoras");
    const elementoContas = document.getElementById("painel-diario-contas");

    if (
        !elementoData ||
        !elementoBotao ||
        !elementoStatus ||
        !elementoCorretoras ||
        !elementoContas
    ) {
        return;
    }

    let atualizacaoEmAndamento = false;

    function obterDataLocal() {
        const agora = new Date();
        const ano = agora.getFullYear();
        const mes = String(agora.getMonth() + 1).padStart(2, "0");
        const dia = String(agora.getDate()).padStart(2, "0");

        return `${ano}-${mes}-${dia}`;
    }

    function formatarMoeda(valor, moeda) {
        if (valor === null || valor === undefined || valor === "") {
            return "—";
        }

        const numero = Number(valor);

        if (!Number.isFinite(numero)) {
            return "—";
        }

        const codigoMoeda = String(moeda || "USD").trim().toUpperCase();

        try {
            return new Intl.NumberFormat("pt-BR", {
                style: "currency",
                currency: codigoMoeda,
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            }).format(numero);
        } catch (erro) {
            return `${numero.toLocaleString("pt-BR", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            })} ${codigoMoeda}`;
        }
    }

    function formatarDataHora(valor) {
        if (!valor) {
            return "—";
        }

        const data = new Date(valor);

        if (Number.isNaN(data.getTime())) {
            return "—";
        }

        return data.toLocaleString("pt-BR");
    }

    function formatarVariacao(valor, moeda) {
        if (valor === null || valor === undefined || valor === "") {
            return "—";
        }

        const numero = Number(valor);

        if (!Number.isFinite(numero)) {
            return "—";
        }

        const sinal = numero > 0 ? "+" : "";

        return sinal + formatarMoeda(numero, moeda);
    }

    function escaparHTML(valor) {
        return String(valor ?? "")
            .replaceAll("&", "&amp;")
            .replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;")
            .replaceAll('"', "&quot;")
            .replaceAll("'", "&#039;");
    }

    function definirStatus(mensagem) {
        elementoStatus.textContent = mensagem;
    }

    function obterClasseVariacao(valor) {
        if (valor === null || valor === undefined || valor === "") {
            return "daily-neutral";
        }

        const numero = Number(valor);

        if (!Number.isFinite(numero) || numero === 0) {
            return "daily-neutral";
        }

        return numero > 0 ? "daily-positive" : "daily-negative";
    }

    function agruparPorCorretora(registros) {
        const grupos = new Map();

        registros.forEach((conta) => {
            const corretora = conta.corretora || "Sem corretora";
            const moeda = conta.moeda_final || conta.moeda_inicial || "N/D";
            const chave = `${corretora}::${moeda}`;

            if (!grupos.has(chave)) {
                grupos.set(chave, {
                    corretora,
                    moeda,
                    quantidade: 0,
                    variacaoSaldo: 0,
                    variacaoPatrimonio: 0,
                    contasSaldoComparavel: 0,
                    contasPatrimonioComparavel: 0
                });
            }

            const grupo = grupos.get(chave);

            grupo.quantidade += 1;

            if (
                conta.variacao_saldo !== null &&
                conta.variacao_saldo !== undefined &&
                conta.variacao_saldo !== "" &&
                Number.isFinite(Number(conta.variacao_saldo))
            ) {
                grupo.variacaoSaldo += Number(conta.variacao_saldo);
                grupo.contasSaldoComparavel += 1;
            }

            if (
                conta.variacao_patrimonio !== null &&
                conta.variacao_patrimonio !== undefined &&
                conta.variacao_patrimonio !== "" &&
                Number.isFinite(Number(conta.variacao_patrimonio))
            ) {
                grupo.variacaoPatrimonio += Number(conta.variacao_patrimonio);
                grupo.contasPatrimonioComparavel += 1;
            }
        });

        return Array.from(grupos.values()).sort((a, b) => {
            const comparacao = a.corretora.localeCompare(b.corretora, "pt-BR");

            if (comparacao !== 0) {
                return comparacao;
            }

            return a.moeda.localeCompare(b.moeda, "pt-BR");
        });
    }

    function renderizarCorretoras(registros) {
        const grupos = agruparPorCorretora(registros);

        if (grupos.length === 0) {
            elementoCorretoras.innerHTML = `
                <div class="performance-empty">
                    Nenhum registro encontrado para esta data.
                </div>
            `;
            return;
        }

        elementoCorretoras.innerHTML = grupos.map((grupo) => {
            const variacaoSaldo =
                grupo.contasSaldoComparavel === grupo.quantidade
                    ? grupo.variacaoSaldo
                    : null;

            const variacaoPatrimonio =
                grupo.contasPatrimonioComparavel === grupo.quantidade
                    ? grupo.variacaoPatrimonio
                    : null;

            return `
                <article class="daily-broker-card">

                    <div class="daily-broker-card__header">

                        <div class="daily-broker-card__title">
                            ${escaparHTML(grupo.corretora)}
                        </div>

                        <span class="daily-broker-card__currency">
                            ${escaparHTML(grupo.moeda)}
                        </span>

                    </div>

                    <div class="daily-broker-card__accounts">
                        ${grupo.quantidade}
                        ${grupo.quantidade === 1
                            ? "conta monitorada"
                            : "contas monitoradas"}
                    </div>

                    <div class="daily-broker-card__value">

                        <span class="daily-broker-card__label">
                            Variação do saldo
                        </span>

                        <strong class="daily-broker-card__amount ${obterClasseVariacao(variacaoSaldo)}">
                            ${formatarVariacao(variacaoSaldo, grupo.moeda)}
                        </strong>

                    </div>

                    <div class="daily-broker-card__value">

                        <span class="daily-broker-card__label">
                            Variação do patrimônio
                        </span>

                        <strong class="daily-broker-card__amount ${obterClasseVariacao(variacaoPatrimonio)}">
                            ${formatarVariacao(variacaoPatrimonio, grupo.moeda)}
                        </strong>

                    </div>

                </article>
            `;
        }).join("");
    }

    function renderizarContas(registros) {
        if (!registros || registros.length === 0) {
            elementoContas.innerHTML = `
                <tr>
                    <td colspan="10" class="table-empty">
                        Nenhuma conta possui snapshots nesta data.
                    </td>
                </tr>
            `;
            return;
        }

        elementoContas.innerHTML = registros.map((conta) => {
            const moeda = conta.moeda_final || conta.moeda_inicial || "N/D";

            const identificacao = [
                conta.nome_exibicao || "Conta",
                conta.numero_conta ? `#${conta.numero_conta}` : ""
            ].filter(Boolean).join(" ");

            return `
                <tr>
                    <td>
                        <strong>${escaparHTML(identificacao)}</strong>

                        <small class="daily-account-broker">
                            ${escaparHTML(conta.corretora || "—")}
                        </small>
                    </td>

                    <td>${escaparHTML(conta.plataforma || "—")}</td>

                    <td>${escaparHTML(moeda)}</td>

                    <td>${formatarMoeda(conta.saldo_inicial, moeda)}</td>

                    <td>${formatarMoeda(conta.saldo_final, moeda)}</td>

                    <td class="${obterClasseVariacao(conta.variacao_saldo)}">
                        ${formatarVariacao(conta.variacao_saldo, moeda)}
                    </td>

                    <td>${formatarMoeda(conta.patrimonio_inicial, moeda)}</td>

                    <td>${formatarMoeda(conta.patrimonio_final, moeda)}</td>

                    <td class="${obterClasseVariacao(conta.variacao_patrimonio)}">
                        ${formatarVariacao(conta.variacao_patrimonio, moeda)}
                    </td>

                    <td>${formatarMoeda(conta.lucro_flutuante_final, moeda)}</td>
                </tr>

                <tr class="daily-detail-row">
                    <td colspan="10">
                        <span>Primeiro snapshot:</span>
                        ${formatarDataHora(conta.primeiro_snapshot)}

                        <span class="daily-detail-separator">|</span>

                        <span>Último snapshot:</span>
                        ${formatarDataHora(conta.ultimo_snapshot)}
                    </td>
                </tr>
            `;
        }).join("");
    }

    async function atualizarPainel() {
        if (atualizacaoEmAndamento) {
            return;
        }

        const data = elementoData.value;

        if (!data) {
            definirStatus("Selecione uma data para consultar.");
            return;
        }

        atualizacaoEmAndamento = true;
        elementoBotao.disabled = true;

        definirStatus("Consultando snapshots...");

        try {
            const endereco =
                `/api/historico-financeiro/resumo-diario?data_referencia=${encodeURIComponent(data)}`;

            const resposta = await fetch(endereco, {
                method: "GET",
                headers: {
                    "Accept": "application/json"
                },
                cache: "no-store"
            });

            const resultado = await resposta.json();

            if (!resposta.ok) {
                throw new Error(
                    resultado.detail || "Não foi possível consultar o resumo diário."
                );
            }

            if (resultado.status !== "sucesso") {
                throw new Error("A consulta não retornou um resultado válido.");
            }

            const contas = resultado.contas || [];

            renderizarCorretoras(contas);
            renderizarContas(contas);

            const quantidade = resultado.quantidade_contas ?? contas.length;

            definirStatus(
                `${quantidade} ${quantidade === 1 ? "conta encontrada" : "contas encontradas"} — ` +
                `atualizado às ${new Date().toLocaleTimeString("pt-BR")}`
            );

        } catch (erro) {
            console.error("Erro ao atualizar o painel diário:", erro);

            definirStatus(`Erro na consulta: ${erro.message}`);

            elementoCorretoras.innerHTML = `
                <div class="performance-empty">
                    Não foi possível carregar o resumo diário.
                </div>
            `;

            elementoContas.innerHTML = `
                <tr>
                    <td colspan="10" class="table-empty">
                        Verifique a conexão com o servidor e tente novamente.
                    </td>
                </tr>
            `;

        } finally {
            atualizacaoEmAndamento = false;
            elementoBotao.disabled = false;
        }
    }

    elementoData.value = obterDataLocal();

    elementoBotao.addEventListener("click", atualizarPainel);
    elementoData.addEventListener("change", atualizarPainel);

    atualizarPainel();

    window.setInterval(() => {
        if (elementoData.value === obterDataLocal()) {
            atualizarPainel();
        }
    }, INTERVALO_ATUALIZACAO);

})();
