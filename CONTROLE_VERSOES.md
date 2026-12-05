# Trading Manager — Controle de Versões e Entregas

## 1. Princípios

- Manter uma referência identificável para cada arquivo entregue.
- Registrar versão, data, finalidade, alterações e arquivos afetados.
- Distinguir **entregue**, **aplicado localmente** e **validado**.
- Não atribuir hash a arquivo que não foi efetivamente calculado.
- Não declarar estabilidade sem validação adequada.
- Não pedir ao usuário cópias de documentos produzidos pelo assistente apenas para atualizá-los.

## 2. Registro inicial de referências

| Arquivo / grupo | Referência conhecida | Estado de controle |
|---|---|---|
| `app.js` | Conteúdo integral mais recente enviado em 05/12/2026 | Referência de trabalho; não alterar antes do inventário |
| `app/templates/index.html` | Conteúdo integral recebido anteriormente | Referência conhecida; confirmar somente se houver indício de alteração local relevante |
| `app/rotas/painel.py` | Conteúdo integral recebido e analisado | Backend conhecido; sem mudança planejada nesta etapa |
| `app/rotas/resultado_financeiro.py` | Entregue anteriormente | Endpoint de resultado histórico conhecido |
| `app/servicos/consolidacao_financeira.py` | Versão 0.4.0 indicada por retorno local do usuário | Funcionamento confirmado; versão local não será presumida como hash conferido |
| `app/static/js/tabela_resultado_historico.js` | Entregue anteriormente | Usuário confirmou funcionamento |
| `app/static/js/conversor_relatorio_html.js` | Existente e funcional segundo histórico | Preservar |
| `app/static/js/importacao_csv_generica.js` | Existente e testado no fluxo CSV | Preservar comportamento útil |
| Documentação `.md` | Baseline entregue nesta versão documental | Atualizar nas próximas entregas |

## 3. Modelo de registro para cada entrega

Cada alteração futura deve registrar:

- Identificador da entrega;
- data;
- objetivo;
- arquivos criados, alterados ou removidos;
- versão anterior e nova versão de referência;
- resumo das mudanças;
- funcionalidades preservadas;
- riscos e dependências;
- testes realizados e resultados;
- estado: entregue / aplicado / validado;
- SHA-256 quando o arquivo estiver disponível para cálculo.

## 4. Política de comparação local

Só solicitar uma conferência local quando houver uma pergunta objetiva que dependa do estado do computador, por exemplo:
- se a entrega foi aplicada;
- se houve edição manual posterior;
- qual erro ocorre em execução;
- se os dados dinâmicos do banco mudaram.

A solicitação deve ser mínima e acompanhada da justificativa. Não pedir reenvio preventivo de arquivos já conhecidos.

## 5. Próxima ação de controle

Completar o inventário do JavaScript principal e do template antes de iniciar a migração. O arquivo `app.js` permanece protegido até que a correspondência entre funções originais e módulos de destino esteja documentada.
