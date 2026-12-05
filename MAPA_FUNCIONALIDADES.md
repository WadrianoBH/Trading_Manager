# Trading Manager — Mapa de Funcionalidades

**Situação:** mapa inicial baseado nos componentes e testes conhecidos. O detalhamento função por função da interface depende do inventário integral do JavaScript principal.

| Funcionalidade | Componente conhecido | API / dados | Situação conhecida |
|---|---|---|---|
| Resumo financeiro e operacional | `app.js` + `app/rotas/painel.py` | `GET /api/painel/resumo` | Implementado |
| Evolução financeira | `app.js` + `app/rotas/painel.py` | `GET /api/painel/evolucao` | Implementado |
| Resultado histórico | `tabela_resultado_historico.js` | `GET /api/financeiro/resultado-historico` | Confirmado pelo usuário |
| Consolidação financeira | `app/servicos/consolidacao_financeira.py` | Consulta de operações e contas | Confirmado pelo usuário |
| Conectores | módulos de conectores e terminais | Rotas de conectores/terminais | Área protegida; não inventariada aqui função por função |
| Leitura de relatório HTML | `conversor_relatorio_html.js` | `POST /api/leitura-relatorios/analisar` | Implementado |
| Importação CSV genérica | `importacao_csv_generica.js` | Rotas de importação CSV | Teste XM concluído |
| Cadastros | módulos de cadastros | Rotas de cadastros | Implementado anteriormente |
| Importações anteriores, detalhes e reversão | código presente no `app.js` recente, conforme análise anterior | APIs de importação correspondentes | Exige inventário detalhado antes de qualquer migração |

## Inventário pendente para a interface

Para cada função do `app.js`, registrar:
- nome e finalidade;
- dados e variáveis que lê ou altera;
- eventos que atende;
- elementos HTML associados;
- endpoints chamados;
- funções das quais depende;
- módulo de destino proposto;
- teste de equivalência após a migração.

Nenhuma funcionalidade será removida apenas porque sua implementação está em um arquivo grande ou antigo.
