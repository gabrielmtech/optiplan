# OptiPlan — Industrial Intelligence Platform (v0.4 · Etapa 2A)

Base evolutiva Django + PostgreSQL para gestão de dados industriais, capacidade preliminar e execução heurística inicial, agora com autenticação obrigatória, API paginada e documentada e uma interface web (React + TypeScript).

> Protótipo em desenvolvimento. O motor continua sendo uma heurística inicial (veja "Limitações importantes"). Nenhuma conformidade regulatória é declarada.

## Stack
- Python 3.12+
- Django 5.2
- PostgreSQL 16 (Docker)
- Django REST Framework + django-filter
- Pandas + openpyxl
- drf-spectacular (OpenAPI/Swagger)
- Frontend: React 18 + TypeScript + Vite + Recharts (pasta `frontend/`)

## Módulos disponíveis

### Cadastros e dados industriais
- Produtos, equipamentos, rotas, etapas e linhas.
- Ligações de fluxo, com tipos direto, buffer e alternativa.
- OEE por equipamento, fonte, período, turno e data de referência.
- Cenários com referência de OEE.
- Paradas, jornadas, feriados e setups.
- Demanda por produto e janela de datas.
- Estoque de produto acabado, semiacabado ou matéria-prima.
- Compras previstas e datas esperadas.
- Capacidade disponível por equipamento e janela (override).

### API REST
- `/api/products/`
- `/api/equipment/`
- `/api/routes/`
- `/api/flows/`
- `/api/downtimes/`
- `/api/oee/`
- `/api/scenarios/`
- `/api/demand/`
- `/api/inventory/`
- `/api/purchases/`
- `/api/setups/`
- `/api/capacity-overrides/`
- `/api/optimization-runs/`
- `POST /api/optimization-runs/{id}/execute/`

Endpoints adicionados na Etapa 2A:
- `GET /api/auth/csrf/`, `POST /api/auth/login/`, `POST /api/auth/logout/`, `GET /api/auth/me/` (sessão + CSRF)
- `GET /api/overview/` (indicadores reais, somente leitura)
- `GET /api/schema/` e `GET /api/docs/` (OpenAPI e Swagger, exigem sessão)

**Mudanças de contrato da API na Etapa 2A (leia antes de integrar outros clientes):**
- **Autenticação obrigatória.** Antes, a leitura era anônima (`IsAuthenticatedOrReadOnly`); agora toda a API exige sessão (401 sem login). O Admin do Django não muda.
- **Listas paginadas.** As listas passam a responder `{count, next, previous, results}` (50 por página; `?page=` e `?page_size=`, máximo 200), e não mais um array simples.
- **Validação dos modelos na API.** Regras de `clean()` (ex.: fim da parada posterior ao início) agora também valem na API.
- Integrações externas futuras (COGTIVE, Traksys) terão mecanismo de autenticação próprio, definido em etapa posterior; esta etapa não cria nem presume acesso a essas APIs.

Ainda **não** há perfis/permissões por função nem trilha de auditoria (previstos para a Etapa 2B, pois exigem alteração de schema). Hoje qualquer usuário autenticado pode escrever. Não exponha em rede pública sem HTTPS (`USE_HTTPS=1` atrás de proxy), `SECRET_KEY` própria e `DEBUG=0`.

## Variáveis de ambiente
Copie `.env.example` para `.env`. Principais variáveis novas: `SECRET_KEY` (obrigatória com `DEBUG=0`, não pode ser o valor de exemplo), `CSRF_TRUSTED_ORIGINS`, `USE_HTTPS`, `LOGIN_THROTTLE_RATE`, `POSTGRES_BIND`, `POSTGRES_HOST_PORT`, `RUN_MIGRATIONS_ON_START`. Os nomes das variáveis já existentes foram preservados.

## Banco de dados e migrations (política)
- As migrations `planning/migrations/0001`, `0002` e `0003` são o **histórico oficial** e são **imutáveis**: não edite, renomeie nem apague. Mudanças de schema entram sempre como migrations novas (`0004+`), aditivas, revisadas com `sqlmigrate` e aplicadas somente após backup.
- O contêiner **não executa mais `makemigrations`** ao subir (isso gerava arquivos soltos no seu disco). Por padrão ele apenas **avisa** se houver migration pendente. Para aplicar as migrations versionadas ao subir, defina `RUN_MIGRATIONS_ON_START=1` no `.env`; ou aplique manualmente:
```powershell
docker compose exec web python manage.py migrate --check   # verifica pendências sem aplicar
docker compose exec web python manage.py migrate           # aplica as migrations versionadas
```
- Em um banco novo/vazio, rode `migrate` uma vez.
- Backup antes de qualquer migration nova:
```powershell
docker compose exec -T db pg_dump -U optiplan -d optiplan > backup_optiplan.sql
```
- Nunca use `docker compose down -v` (apaga o volume do banco). Os arquivos `backup_*.sql` estão no `.gitignore` e no `.dockerignore`.
- **Porta do PostgreSQL:** continua publicada em `localhost:5432` (pgAdmin, DBeaver e `psql` locais seguem funcionando), mas agora **somente nesta máquina** (`127.0.0.1`); antes ficava aberta a toda a rede. Para liberar à rede, defina `POSTGRES_BIND=0.0.0.0` (não recomendado); para mudar a porta local, `POSTGRES_HOST_PORT`.

## Como executar localmente
**Backend (Docker):**
```powershell
copy .env.example .env      # só na primeira vez; ajuste SECRET_KEY/senhas
docker compose up --build
docker compose exec web python manage.py createsuperuser   # só na primeira vez
```
Backend em http://localhost:8000 (Admin em `/admin/`, Swagger em `/api/docs/` após login).

**Frontend (Node 20+):**
```powershell
cd frontend
npm install
npm run dev          # http://localhost:5173 (proxy para o Django em localhost:8000)
```
Faça login com um usuário do Django. Para apontar para outro backend: `VITE_API_PROXY` em `frontend/.env` (veja `frontend/.env.example`).

**Testes:**
```powershell
docker compose exec web python manage.py test              # backend (rode com DEBUG=1 ou SECRET_KEY definida)
cd frontend; npm test; npm run typecheck; npm run build    # frontend
```

## Frontend (visão geral)
`frontend/src`: `api/` (cliente HTTP tipado, endpoints, hook de dados), `auth/` (sessão), `navigation/` (as 12 áreas e o estado real de cada uma), `components/` (layout, tabela, cartões, avisos), `pages/`. Regras de negócio e cálculos ficam no backend; o frontend só exibe. Áreas sem funcionalidade mostram uma tela "em construção" que não exibe dados fictícios. Telas funcionais nesta etapa, todas **somente leitura**: Visão geral, Cadastros (produtos e equipamentos), Otimização (execuções registradas) e Administração (atalhos).

## Importação
```powershell
docker compose exec web python manage.py import_planilha "/app/Cópia de Planejamento Estratégico UPPII V5 Setembro.xlsx"
```
A importação atualiza os cadastros de produto, equipamento e etapas de rota, e registra valores COGTIVE preenchidos. Faça backup antes de reimportar: as etapas da rota principal são recriadas pela rotina atual. O importador ainda precisa de uma próxima evolução com pré-validação na interface, relatório por linha e importação idempotente mais abrangente.

## Criar cenário
No Admin, crie um `PlanningScenario`, escolha a referência COGTIVE e, opcionalmente, informe o período que deverá ser priorizado.

## Executar uma simulação heurística
1. Cadastre demanda em **Demandas de produtos**.
2. Confira se cada produto possui rota ativa.
3. Confira se cada etapa possui velocidade.
4. Cadastre OEE da referência selecionada para todos os equipamentos necessários.
5. Crie `OptimizationRun` no Admin com cenário, motor `heuristic`, período e horas disponíveis.
6. Execute pelo endpoint `POST /api/optimization-runs/{id}/execute/` (exige sessão e CSRF) ou:
```powershell
docker compose exec web python manage.py run_optimization ID_DA_EXECUCAO
```
7. Consulte o resultado em `/api/optimization-runs/ID/`.

## O que o motor heurístico faz hoje
- Ordena demandas por prioridade (menor número primeiro).
- Considera estoque de produto acabado associado diretamente ao produto.
- Usa a rota ativa principal.
- Calcula capacidade de cada etapa por velocidade e OEE selecionado.
- Limita a produção pela menor capacidade da rota.
- Desconta horas já alocadas a um mesmo equipamento físico compartilhado entre produtos.
- Considera uma regra simples de setup por equipamento/produto de destino ou o setup padrão do equipamento.
- Registra alocações por produto, etapa e equipamento e informa demandas não atendidas.

## Limitações importantes — não é APS industrial final
O motor é uma heurística inicial para validar fluxo técnico e contratos. Ainda NÃO:
- agenda operações em timestamps e não resolve sequenciamento temporal de máquinas;
- calcula transições completas A→B→A com estado inicial e setups dependentes de sequência;
- resolve buffers dinamicamente, transferências, alimentação concorrente ou sincronização temporal;
- desconta automaticamente turnos, feriados e paradas na disponibilidade do motor (usar `CapacityOverride` explícito nesta fase);
- faz MRP de matérias-primas, consumo de BOM ou validação de compras/lead time contra necessidade;
- trata rotas alternativas como decisão de otimização (usa a primeira rota ativa);
- implementa CP-SAT. A opção CP-SAT retorna erro explicativo até a implementação matemática correspondente;
- garante ótimo global, nem deve ser usada para liberar plano de produção sem validação do processo.

O cálculo de capacidade na tela anterior continua sendo diagnóstico por etapa, não substitui a execução do motor.

## Próximas evoluções
1. Importação completa e pré-validação de todos os parâmetros da planilha.
2. Calendário efetivo com interseção de turnos, feriados e paradas.
3. Modelo temporal de buffers e recursos compartilhados.
4. Sequenciamento com setup dependente da sequência.
5. MRP / materiais e lead time.
6. CP-SAT com as mesmas restrições e objetivo do heurístico.
7. Testes de integração com cenários industriais reais.
8. Perfis/permissões, auditoria e isolamento multiempresa (OpenAPI e autenticação por sessão já entregues na Etapa 2A).


---

## Motor de planejamento (optiplan_engine) — Etapa 2, versão 0.1.0

Pacote Python **independente do Django** (não importa `django` nem `planning`, não acessa o banco). Contrato: `EngineRequest -> EngineResponse` (JSON, `schema_version 1.0`). Duas camadas: MILP agregado (OR-Tools: CBC/SCIP/HiGHS, e HiGHS direto) + sequenciador determinístico (setup por troca de código, campanha em dias corridos, retomada de lote, setup atravessando turnos). Documentação completa, evidências e limitações: `docs/engine/etapa2/RELATORIO_ETAPA2.md`.

Referência de paridade: o **modelo do V10 reconstruído** a partir dos valores salvos no arquivo; **não** é um resultado resolvido pelo Excel/OpenSolver.

```bash
pip install -r requirements.txt                       # inclui ortools e highspy
python -m optiplan_engine import-check --xlsm ARQUIVO.xlsm
python -m optiplan_engine parity       --xlsm ARQUIVO.xlsm --objective legacy|units --out engine_runs
python -m optiplan_engine operational  --xlsm ARQUIVO.xlsm --objective units --out engine_runs
# valor financeiro fica BLOQUEADO até a unidade do preço ser confirmada (--price-unit per_box|per_unit)
OPTIPLAN_V10_XLSM=ARQUIVO.xlsm python -m unittest discover -s tests -t . -p "test_*.py"   # suíte do motor
python manage.py test planning core                                                     # suíte do projeto (legado)
```
Nenhum comando acima altera o banco, executa migrations ou lê credenciais.
