
(() => {
    "use strict";

    const ENDPOINT = "/api/financeiro/resultado-historico";
    const INTERVALO_ATUALIZACAO = 15000;
    const TOTAL_COLUNAS = 9;

    let temporizadorAtualizacao = null;
    let consultaEmAndamento = false;
    let inicializado = false;

    const obterElemento = (id) => document.getElementById(id);

    function formatarNumero(valor, casasDecimais = 2) {
        if (valor === null || valor === undefined || valor === "") {
            return "—";
        }

        const numero = Number(valor);

        if (!Number.isFinite(numero)) {
            return "—";
        }

        return new Intl.NumberFormat("pt-BR", {
            minimumFractionDigits: casasDecimais,
            maximumFractionDigits: casasDecimais
        }).format(numero);
    }

    function formatarMoeda(valor, moeda = "USD") {
        if (valor === null || valor === undefined || valor === "") {
            return "—";
        }

        const numero = Number(valor);

        if (!Number.isFinite(numero)) {
            return "—";
        }

        try {
            return new Intl.NumberFormat("pt-BR", {
                style: "currency",
                currency: moeda || "USD"
            }).format(numero);
        } catch {
            return `${formatarNumero(numero)} ${moeda || ""}`.trim();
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

        return new Intl.DateTimeFormat("pt-BR", {
            day: "2-digit",
            month: "2-digit",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit"
        }).format(data);
    }

    function criarCelula(valor) {
        const celula = document.createElement("td");
        celula.textContent = valor ?? "";
        return celula;
    }

    function obterCorpoTabela() {
        return obterElemento("tabela-resultado-historico");
    }

    function exibirMensagemTabela(mensagem) {
        const corpo = obterCorpoTabela();

        if (!corpo) {
            return;
        }

        const linha = document.createElement("tr");
        const celula = document.createElement("td");

        celula.colSpan = TOTAL_COLUNAS;
        celula.textContent = mensagem;
        celula.style.textAlign = "center";

        linha.appendChild(celula);

        // Substitui todas as linhas anteriores, inclusive a mensagem inicial.
        corpo.replaceChildren(linha);
    }

    function atualizarHorario(atualizadoEm) {
        const elemento = obterElemento("resultado-historico-atualizacao");

        if (!elemento) {
            return;
        }

        elemento.textContent = atualizadoEm
            ? `Atualizado em ${formatarDataHora(atualizadoEm)}`
            : "Aguardando atualização";
    }

    function criarLinhaConta(conta) {
        const linha = document.createElement("tr");

        const moeda = conta.moeda || "USD";

        const valores = [
            conta.conta || "Conta não identificada",
            conta.plataforma || "—",
            moeda,
            formatarNumero(conta.quantidade_operacoes, 0),
            formatarMoeda(conta.resultado_bruto, moeda),
            formatarMoeda(conta.comissoes, moeda),
            formatarMoeda(conta.swap, moeda),
            formatarMoeda(conta.resultado_liquido, moeda),
            formatarMoeda(conta.resultado_liquido_usd, "USD")
        ];

        valores.forEach((valor) => {
            linha.appendChild(criarCelula(valor));
        });

        return linha;
    }

    function renderizarResultados(resultado) {
        const corpo = obterCorpoTabela();

        if (!corpo) {
            console.warn(
                "Trading Manager: tabela de resultados históricos não encontrada."
            );
            return;
        }

        const contas = Array.isArray(resultado?.resultados_por_conta)
            ? resultado.resultados_por_conta
            : [];

        // Limpa integralmente a tabela antes de inserir os dados atuais.
        // Isso remove a linha inicial "Aguardando resultado financeiro..."
        // e impede que resultados de consultas anteriores permaneçam na tela.
        corpo.replaceChildren();

        if (contas.length === 0) {
            exibirMensagemTabela("Nenhuma operação fechada encontrada.");
            return;
        }

        const fragmento = document.createDocumentFragment();

        contas.forEach((conta) => {
            fragmento.appendChild(criarLinhaConta(conta));
        });

        corpo.appendChild(fragmento);
    }

    async function consultarResultadoHistorico() {
        if (consultaEmAndamento) {
            return;
        }

        consultaEmAndamento = true;

        try {
            const resposta = await fetch(ENDPOINT, {
                method: "GET",
                headers: {
                    "Accept": "application/json"
                },
                cache: "no-store"
            });

            if (!resposta.ok) {
                throw new Error(
                    `Falha na consulta financeira. HTTP ${resposta.status}`
                );
            }

            const dados = await resposta.json();

            if (dados.status !== "consulta_concluida" || !dados.resultado) {
                throw new Error(
                    "A API não retornou um resultado financeiro válido."
                );
            }

            renderizarResultados(dados.resultado);
            atualizarHorario(dados.atualizado_em);

        } catch (erro) {
            console.error(
                "Trading Manager: erro ao consultar resultados históricos:",
                erro
            );

            const corpo = obterCorpoTabela();

            // Não apaga os últimos resultados válidos em caso de falha
            // temporária de comunicação.
            if (corpo && corpo.children.length === 0) {
                exibirMensagemTabela(
                    "Não foi possível carregar os resultados financeiros."
                );
            }

        } finally {
            consultaEmAndamento = false;
        }
    }

    function iniciarAtualizacaoAutomatica() {
        if (temporizadorAtualizacao !== null) {
            return;
        }

        consultarResultadoHistorico();

        temporizadorAtualizacao = window.setInterval(
            consultarResultadoHistorico,
            INTERVALO_ATUALIZACAO
        );
    }

    function inicializar() {
        if (inicializado) {
            return;
        }

        if (!obterCorpoTabela()) {
            return;
        }

        inicializado = true;
        iniciarAtualizacaoAutomatica();

        window.addEventListener("hashchange", () => {
            if (window.location.hash === "#historico") {
                consultarResultadoHistorico();
            }
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", inicializar, {
            once: true
        });
    } else {
        inicializar();
    }
})();
