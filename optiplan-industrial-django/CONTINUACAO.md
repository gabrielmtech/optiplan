# CONTINUACAO.md — OptiPlan (estado ao fim da Etapa 2A)

## Arquitetura atual
Monólito Django 5.2 + DRF + PostgreSQL 16. Apps: `planning` (preservado, todos os modelos) e `core` (novo, sem modelos: auth por sessão, paginação, overview, mixin de `clean()`). Frontend React+TS+Vite em `frontend/` (proxy `/api`,`/admin`,`/static` → Django). Autenticação por sessão + CSRF; API exige login; OpenAPI em `/api/docs/`.

## Regras do usuário (inegociáveis)
- Migrations `planning/0001..0003` são a fonte oficial do histórico e são **imutáveis**; não gerar nova `0001`; sem `DROP`/volumes apagados/alterações destrutivas.
- Nenhuma migration/alteração de schema antes de: (1) usuário enviar contagens reais das tabelas `planning_*`; (2) apresentação do impacto + SQL (`sqlmigrate`) + backup.
- Não avançar de etapa sem relatório da anterior. Informar sempre o que foi testado e o que não foi.
- Motor determinístico e auditável; IA só consultiva; COGTIVE/Traksys só estrutura (sem inventar endpoints); CP-SAT não declarado como implementado.
- OEE por cenário: geral, Cogtive, Plano 2026, médias 3/6/12 meses (quando disponíveis); cada execução registra a referência usada.

## Concluído (Etapa 2A) — ver `docs/ETAPA_2A_RELATORIO.md`
Settings/segurança, auth, paginação, OpenAPI, `clean()` na API, correção do bug de ordenação de OEE no Postgres, Docker sem `makemigrations`, Postgres em localhost, frontend com 12 áreas, 42 testes backend + 36 frontend.

## Comandos úteis
Backend: `python manage.py check | makemigrations --check --dry-run | test | spectacular --validate --fail-on-warn`
Frontend: `cd frontend && npm install && npm run dev | npm test | npm run typecheck | npm run build`
Testes locais com PostgreSQL: definir `POSTGRES_HOST/PORT/DB/USER/PASSWORD` e `DEBUG=1`.

## Pendências / próximas tarefas
1. **Receber as contagens reais** das tabelas (pendente do usuário).
2. **Etapa 2B (schema, migration `0004+` aditiva):** auditoria, perfis/permissões, família/planta, snapshot imutável do motor (+ versão), referência de OEE por cenário com janela e nº de amostras.
3. **Etapa 3 (motor):** corrigir estoque contado em dobro, setup subcobrado, `utilization` fora de `required_hours`, capacidade compartilhada, demanda não atendida **com causa por demanda**, rotas alternativas tratadas como série, run falho ficando "pendente"; snapshot; testes que reproduzam cada bug.
4. Cadastros editáveis, demanda/metas, estoque/compras, OEE manual completo, dashboard, centro de decisão, IA consultiva (por regras), carga de dados DEMO idempotente e rotulada.

## Não testado até aqui
Docker Compose real, Windows, inspeção visual no navegador, importador (planilha não enviada), `USE_HTTPS` em produção.


## Estado após a Etapa 2 do motor (congelado para revisão técnica)
`optiplan_engine/` 0.1.0 criado (independente do Django). **Nenhuma migration criada/aplicada; nenhuma alteração de banco.** Próximos passos só após a revisão: contagens das tabelas + backup, depois integração Django (migrations 0004+ aditivas). Ver `docs/engine/etapa2/RELATORIO_ETAPA2.md`.
