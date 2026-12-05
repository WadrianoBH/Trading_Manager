# Trading Manager â€” Mapa Funcional do Frontend

**Documento:** MAPA_FUNCIONAL_FRONTEND.md
**VersÃ£o:** 0.1.0 â€” baseline preliminar
**Data de referÃªncia:** 05/12/2026
**SituaÃ§Ã£o:** levantamento inicial; ainda nÃ£o Ã© autorizaÃ§Ã£o para modificar ou modularizar arquivos.

---

## 1. Objetivo

Registrar as funcionalidades conhecidas da interface, seus arquivos associados, integraÃ§Ãµes e pontos que precisam ser confirmados antes da modularizaÃ§Ã£o do JavaScript.

Este documento Ã© uma referÃªncia de trabalho. NÃ£o declara que o inventÃ¡rio do frontend estÃ¡ completo.

## 2. Regras de preservaÃ§Ã£o

1. O `app.js` mais recente Ã© a referÃªncia principal para a futura migraÃ§Ã£o. CÃ³pias antigas nÃ£o podem substituÃ­-lo.
2. Nenhuma funcionalidade serÃ¡ removida apenas por parecer antiga ou redundante. Primeiro serÃ¡ identificada sua finalidade e se estÃ¡ em uso.
3. Os conectores MT4 e MT5, seus protocolos, identificaÃ§Ã£o de terminais, autenticaÃ§Ã£o, rotas e recepÃ§Ã£o de eventos ficam fora do escopo da reorganizaÃ§Ã£o do frontend.
4. A modularizaÃ§Ã£o serÃ¡ estrutural: nÃ£o deverÃ¡ alterar regras financeiras, contratos de API ou comportamento funcional.
5. NÃ£o serÃ£o realizados testes que gravem no banco sem autorizaÃ§Ã£o explÃ­cita.
6. Uma funcionalidade sÃ³ serÃ¡ marcada como validada quando houver evidÃªncia de teste correspondente.
7. O cÃ³digo original serÃ¡ preservado como referÃªncia para comparaÃ§Ã£o.

## 3. Mapa funcional preliminar

| Ãrea funcional | Arquivos conhecidos | Responsabilidade identificada | SituaÃ§Ã£o |
|---|---|---|---|
| InicializaÃ§Ã£o da aplicaÃ§Ã£o | `main.py` | Registrar e disponibilizar as rotas da aplicaÃ§Ã£o FastAPI | Conhecido; fora da migraÃ§Ã£o JS |
| Estrutura da pÃ¡gina | `app/templates/index.html` | Estrutura visual, elementos da interface e carregamento dos scripts | Arquivo jÃ¡ analisado anteriormente; confirmar novamente as referÃªncias de scripts no inventÃ¡rio final |
| CoordenaÃ§Ã£o da interface | `app/static/js/app.js` | AtualizaÃ§Ã£o do painel, evoluÃ§Ã£o, resultado histÃ³rico e funcionalidades de importaÃ§Ã£o jÃ¡ existentes | ReferÃªncia recente indicada pelo usuÃ¡rio; inventÃ¡rio integral de funÃ§Ãµes e dependÃªncias pendente |
| Resumo financeiro | `app/rotas/painel.py` + `app.js` | Consultar e apresentar contas, saldos, patrimÃ´nio, resultado flutuante e informaÃ§Ãµes agregadas | Backend analisado; integraÃ§Ã£o visual precisa ser mapeada integralmente |
| EvoluÃ§Ã£o financeira | `app/rotas/painel.py` + `app.js` | Consultar sÃ©ries histÃ³ricas e apresentar grÃ¡fico por perÃ­odo e moeda | Backend analisado; comportamento visual conhecido em linhas gerais |
| Resultado financeiro histÃ³rico | `app/rotas/resultado_financeiro.py` + `app/static/js/tabela_resultado_historico.js` | Consultar e exibir o resultado histÃ³rico consolidado | Endpoint e arquivo visual entregues; funcionamento confirmado pelo usuÃ¡rio |
| ImportaÃ§Ã£o CSV genÃ©rica | `app/rotas/importacao_csv_generica.py` + `app/static/js/importacao_csv_generica.js` | Analisar e importar CSV pelo modelo genÃ©rico | Fluxo de importaÃ§Ã£o validado em uma execuÃ§Ã£o anterior; nÃ£o reexecutar o mesmo arquivo de teste |
| Leitura de relatÃ³rio HTML | `app/rotas/leitura_relatorios.py` + `app/static/js/conversor_relatorio_html.js` | Analisar relatÃ³rios HTML exportados do MetaTrader | Endpoint de anÃ¡lise e leitura jÃ¡ exercitados |
| ImportaÃ§Ãµes legadas presentes na interface | `app.js` | CatÃ¡logo, lotes, detalhes e aÃ§Ãµes associadas existentes no cÃ³digo | PresenÃ§a conhecida; inventariar funÃ§Ãµes, dependÃªncias e uso antes de decidir destino |
| Conectores e terminais | Backend de conectores/terminais + EAs MT4/MT5 | RecepÃ§Ã£o de snapshots, identificaÃ§Ã£o e estado dos terminais | Ãrea protegida; nÃ£o alterar nesta migraÃ§Ã£o |
| NavegaÃ§Ã£o e eventos gerais | `index.html` + `app.js` | Eventos de interface, navegaÃ§Ã£o, inicializaÃ§Ã£o e atualizaÃ§Ã£o periÃ³dica | InventÃ¡rio detalhado pendente |

## 4. IntegraÃ§Ãµes conhecidas

### 4.1 APIs utilizadas ou identificadas

| Endpoint | Finalidade | ObservaÃ§Ã£o |
|---|---|---|
| `GET /api/painel/resumo` | Resumo atual das contas e indicadores | Consultado pelo painel |
| `GET /api/painel/evolucao` | SÃ©rie histÃ³rica por perÃ­odo | PerÃ­odos conhecidos: 24h, 7d, 30d e 90d |
| `GET /api/painel/resultado-financeiro` | Resultado financeiro consolidado | Endpoint existente |
| `GET /api/financeiro/resultado-historico` | Dados para a tabela de resultado histÃ³rico | Utilizado por `tabela_resultado_historico.js` |
| Rotas de importaÃ§Ã£o CSV genÃ©rica | AnÃ¡lise e importaÃ§Ã£o de CSV | NÃ£o alterar contrato sem necessidade e validaÃ§Ã£o |
| `POST /api/leitura-relatorios/analisar` | AnÃ¡lise de relatÃ³rio HTML | Fluxo de leitura jÃ¡ exercitado |
| Rotas de conectores e snapshots | RecepÃ§Ã£o e consulta de dados dos terminais | Ãrea protegida |

A lista acima Ã© um inventÃ¡rio parcial. O levantamento do `app.js` e do `index.html` deverÃ¡ identificar todas as URLs, mÃ©todos, parÃ¢metros e formatos de resposta efetivamente usados.

### 4.2 AtualizaÃ§Ãµes periÃ³dicas conhecidas no `app.js`

- AtualizaÃ§Ã£o geral do painel: intervalo informado de 3.000 ms.
- EvoluÃ§Ã£o financeira: intervalo informado de 15.000 ms.
- Resultado financeiro: intervalo informado de 15.000 ms.
- ImportaÃ§Ãµes: intervalo informado de 15.000 ms.

Esses valores sÃ£o referÃªncias jÃ¡ observadas, mas precisam ser reconfirmados no arquivo integral mais recente antes de qualquer alteraÃ§Ã£o.

## 5. Arquivos JavaScript separados jÃ¡ identificados

| Arquivo | Papel conhecido | Regra |
|---|---|---|
| `app.js` | CoordenaÃ§Ã£o e funcionalidades principais da interface | NÃ£o modificar antes do inventÃ¡rio integral e do mapeamento |
| `tabela_resultado_historico.js` | Tabela do resultado histÃ³rico | Manter como mÃ³dulo separado, salvo decisÃ£o tÃ©cnica fundamentada |
| `importacao_csv_generica.js` | Interface do fluxo CSV genÃ©rico | NÃ£o duplicar suas responsabilidades em novos mÃ³dulos |
| `conversor_relatorio_html.js` | Interface de anÃ¡lise de relatÃ³rio HTML | NÃ£o duplicar suas responsabilidades em novos mÃ³dulos |

A existÃªncia e o conteÃºdo de outros arquivos JavaScript deverÃ£o ser confirmados na estrutura real do projeto. NÃ£o presumir a existÃªncia de arquivos apenas porque foram cogitados em propostas anteriores.

## 6. InventÃ¡rio obrigatÃ³rio do `app.js`

Antes de definir os mÃ³dulos finais, o arquivo integral deverÃ¡ ser examinado e classificado nestes grupos:

1. Constantes, configuraÃ§Ãµes e intervalos.
2. VariÃ¡veis globais e estado compartilhado.
3. FunÃ§Ãµes de inicializaÃ§Ã£o.
4. FunÃ§Ãµes de consulta Ã s APIs.
5. FunÃ§Ãµes de atualizaÃ§Ã£o e renderizaÃ§Ã£o do resumo.
6. FunÃ§Ãµes de contas e desempenho por conta/corretora.
7. FunÃ§Ãµes do grÃ¡fico de evoluÃ§Ã£o.
8. FunÃ§Ãµes do resultado histÃ³rico, se ainda presentes no arquivo.
9. FunÃ§Ãµes de importaÃ§Ã£o, catÃ¡logo e listagens.
10. FunÃ§Ãµes de detalhes e aÃ§Ãµes de importaÃ§Ã£o.
11. Eventos, listeners e callbacks.
12. Temporizadores e atualizaÃ§Ãµes periÃ³dicas.
13. DependÃªncias entre funÃ§Ãµes e ordem de execuÃ§Ã£o.
14. Elementos HTML e seletores utilizados.
15. Tratamento de erros, estados vazios e indicadores de carregamento.

Para cada funÃ§Ã£o identificada, registrar: nome, finalidade, variÃ¡veis lidas/escritas, funÃ§Ãµes chamadas, elementos HTML utilizados, endpoints acessados e mÃ³dulo de destino proposto.

## 7. Proposta preliminar de mÃ³dulos

A divisÃ£o abaixo Ã© apenas uma hipÃ³tese de organizaÃ§Ã£o. Os nomes e limites finais dependem do inventÃ¡rio integral.

| MÃ³dulo candidato | Responsabilidade prevista |
|---|---|
| `app.js` | InicializaÃ§Ã£o e coordenaÃ§Ã£o, sem concentrar regras de todos os domÃ­nios |
| `modulos/utilitarios.js` | UtilitÃ¡rios realmente compartilhados |
| `modulos/painel.js` | Resumo geral e atualizaÃ§Ã£o dos indicadores |
| `modulos/desempenho.js` | ApresentaÃ§Ã£o de desempenho por conta e corretora, se a separaÃ§Ã£o for coerente com as dependÃªncias |
| `modulos/evolucao.js` | Consulta, filtros e grÃ¡fico de evoluÃ§Ã£o |
| `modulos/conectores.js` | ApresentaÃ§Ã£o do estado dos conectores, sem alterar a comunicaÃ§Ã£o dos EAs |
| `modulos/importacoes.js` | Funcionalidades de importaÃ§Ã£o existentes que pertenÃ§am ao fluxo principal |
| `modulos/resultado_historico.js` | Somente se o inventÃ¡rio demonstrar que hÃ¡ responsabilidades ainda concentradas em `app.js`; nÃ£o duplicar `tabela_resultado_historico.js` |
| `modulos/navegacao.js` | Somente se houver um conjunto coeso de eventos e navegaÃ§Ã£o que justifique separaÃ§Ã£o |

NÃ£o criar um arquivo por funÃ§Ã£o. A divisÃ£o deve reduzir acoplamento e facilitar manutenÃ§Ã£o, sem multiplicar mÃ³dulos artificialmente.

## 8. CritÃ©rios para aprovar a migraÃ§Ã£o

A migraÃ§Ã£o sÃ³ poderÃ¡ ser considerada concluÃ­da quando:

- Todas as funÃ§Ãµes originais tiverem destino documentado: preservada no coordenador, transferida para um mÃ³dulo, ou removida mediante justificativa e autorizaÃ§Ã£o quando necessÃ¡ria.
- Todas as variÃ¡veis compartilhadas e dependÃªncias estiverem mapeadas.
- Todos os eventos e listeners continuarem funcionando.
- Todos os endpoints, mÃ©todos, parÃ¢metros e formatos de resposta forem preservados.
- Os intervalos e mecanismos de atualizaÃ§Ã£o mantiverem o comportamento esperado.
- Os seletores e elementos HTML utilizados continuarem correspondendo ao `index.html`.
- As funcionalidades de painel, evoluÃ§Ã£o, desempenho, resultado histÃ³rico e importaÃ§Ãµes forem verificadas.
- Nenhum arquivo ou contrato dos conectores tiver sido alterado.
- A comparaÃ§Ã£o com o original nÃ£o apontar perda funcional nÃ£o autorizada.
- Os testes executados e os testes pendentes estiverem registrados.

## 9. PendÃªncias e evidÃªncias

| Item | SituaÃ§Ã£o |
|---|---|
| Conhecer os principais arquivos e domÃ­nios do frontend | Parcialmente concluÃ­do |
| Registrar APIs principais jÃ¡ conhecidas | Parcialmente concluÃ­do |
| Confirmar todas as tags de scripts do `index.html` | Pendente de conferÃªncia final |
| Obter/inventariar integralmente o `app.js` mais recente | Pendente |
| Listar todas as funÃ§Ãµes e variÃ¡veis do `app.js` | Pendente |
| Mapear dependÃªncias entre funÃ§Ãµes | Pendente |
| Definir a divisÃ£o modular final | Pendente |
| Executar a modularizaÃ§Ã£o | NÃ£o iniciada |
| Comparar e testar a versÃ£o modular | NÃ£o iniciado |

## 10. HistÃ³rico deste documento

### VersÃ£o 0.1.0 â€” baseline preliminar

- Criado o primeiro mapa funcional do frontend com base nas informaÃ§Ãµes e validaÃ§Ãµes jÃ¡ registradas do projeto.
- Identificadas as Ã¡reas funcionais, APIs principais e arquivos JavaScript separados conhecidos.
- Registradas as Ã¡reas protegidas e os critÃ©rios de preservaÃ§Ã£o.
- A divisÃ£o modular foi mantida como proposta preliminar, sem declarar inventÃ¡rio completo.
- Nenhum cÃ³digo do projeto foi alterado por este documento.

---

**Regra de atualizaÃ§Ã£o:** toda mudanÃ§a futura no frontend deverÃ¡ atualizar este mapa quando alterar responsabilidades, dependÃªncias, endpoints, eventos, arquivos ou estado de validaÃ§Ã£o.
