# Relatório técnico — Etapa 2A (fundação sem alteração de schema)

Data: 23/11/2026 · Versão: 0.4.0 · Escopo aprovado: configuração, segurança, API, esqueleto do frontend e testes, **sem migrations e sem tocar no banco**.

## 1. Garantias cumpridas
| Condição | Evidência |
|---|---|
| Migrations 0001–0003 imutáveis | `sha256sum -c` idêntico aos arquivos enviados; `planning/models.py` não foi alterado |
| Sem migrations novas | `makemigrations --check --dry-run` → "No changes detected"; o app `core` não tem modelos |
| Sem alteração no PostgreSQL do usuário | Todos os testes rodaram em PostgreSQL 16 **descartável** (porta 5433, apagável) e SQLite; nenhum acesso ao seu banco/volume |
| Modelos, endpoints e funcionalidades preservados | Teste que percorre os 13 endpoints, CRUD e `execute`; `optimizer.py`, `importer.py`, `models.py`, `admin.py` intactos |

## 2. O que foi implementado e por quê
**Backend**
- `core/` (novo, sem modelos): autenticação por sessão (`/api/auth/csrf|login|logout|me`), CSRF exigido inclusive no login, limite de tentativas por IP, respostas 401 (não 403) para sessão ausente, paginação padrão, mixin que aplica `Model.clean()` nos serializers, endpoint `/api/overview/` somente leitura (indicadores reais, sem valores estimados).
- `config/settings.py`: `SECRET_KEY` obrigatória e não-placeholder fora de DEBUG (em DEBUG mantém o fallback antigo para não quebrar seu ambiente); `IsAuthenticated` como padrão; JSON-only fora de DEBUG; cookies/HSTS/redirect HTTPS atrás de `USE_HTTPS`; CSRF para o Vite em DEBUG; validadores de senha mais fortes; logging; OpenAPI (drf-spectacular) protegido por sessão.
- `config/urls.py` e `planning/views.py`: telas HTML existentes passam a exigir login; login/logout HTML próprios (o login do Admin exige `is_staff`).
- `planning/services/capacity.py`: **bug corrigido** — no PostgreSQL, `ORDER BY reference_date DESC` coloca NULL primeiro, então um OEE sem data vencia um OEE datado mais recente (reproduzido: escolhia 0,40 em vez de 0,80). Agora `nulls_last`.
- `planning/api_views.py`: `order_by("id")` em 3 querysets sem ordenação (rotas, fluxos, setups) para a paginação ser estável (sem tocar em `Meta` de modelos, o que geraria migration).
- `planning/serializers.py`: usa `CleanedModelSerializer` (a regra "fim da parada > início" agora vale na API).
- `requirements.txt`: + `drf-spectacular`.

**Docker / ambiente**
- `docker-compose.yml`/`Dockerfile`: removido `makemigrations` da subida; migrations versionadas só são aplicadas com `RUN_MIGRATIONS_ON_START=1`; caso contrário o contêiner avisa se houver pendência. Script inline (sem arquivo `.sh`) para evitar o problema CRLF/LF no Windows.
- Porta do PostgreSQL: continua em `localhost:5432` para pgAdmin/DBeaver, mas ligada a `127.0.0.1` (antes: toda a rede). Reversível com `POSTGRES_BIND=0.0.0.0`. A porta web 8000 **não** foi alterada.
- `.env.example`, `.gitignore`, `.dockerignore` (exclui `backup_*.sql`, `.env`), `.gitattributes` (migrations marcadas como `-text` para nunca serem reescritas por conversão de fim de linha).

**Frontend (`frontend/`)** — React 18 + TypeScript + Vite + Recharts 3
- Cliente HTTP tipado (sessão, CSRF, 401), endpoints tipados, hook `useApi`, contexto de autenticação, rotas protegidas.
- 12 áreas de navegação com estado real: **Parcial** (Visão geral, Cadastros, Otimização, Administração — todas somente leitura) e **Em breve** (8 áreas, com tela "em construção" que declara que nada está implementado e lista o previsto, sem números).
- Identidade OptiPlan (logo, paleta azul-marinho/ciano, "Industrial Intelligence Platform"), layout responsivo com menu em gaveta no celular, tabela genérica com paginação, estados de carregando/erro/vazio.

## 3. Arquivos
**Modificados:** `.env.example`, `.gitignore`, `Dockerfile`, `README.md`, `config/settings.py`, `config/urls.py`, `docker-compose.yml`, `planning/api_views.py`, `planning/serializers.py`, `planning/services/capacity.py`, `planning/tests.py` (testes adicionados; os 3 originais intactos), `planning/views.py`, `requirements.txt`, `templates/planning/base.html`.
**Criados:** `.dockerignore`, `.gitattributes`, `core/**` (app, auth, paginação, throttling, serviço de overview, schema OpenAPI, 3 módulos de testes), `templates/registration/login.html`, `docs/`, `CONTINUACAO.md`, `frontend/**` (+ `package-lock.json`).
**Incluídos sem alteração (cópia fiel do que você enviou):** `planning/migrations/0001`, `0002`, `0003`.
**Não incluído:** `db.sqlite3` (arquivo vazio de 0 bytes do ZIP original), `node_modules`, `dist`, `.env`.

## 4. Testes executados (resultados reais)
| Verificação | Ambiente | Resultado |
|---|---|---|
| `manage.py check` | PG16 | sem problemas |
| `makemigrations --check --dry-run` | PG16 | No changes detected |
| `migrate` das suas 3 migrations do zero | PG16 e SQLite | aplicadas sem erro |
| Suíte backend (42 testes: 3 originais + 39 novos) | PG16 | **42/42 OK** (com `-W error` para o aviso de paginação) |
| Suíte backend | SQLite | **42/42 OK** |
| `spectacular --validate --fail-on-warn` | PG16 | sem avisos (32 caminhos) |
| Instalação limpa só com `requirements.txt` + `check` | venv novo | OK |
| Smoke HTTP real (curl): CSRF, login, `me`, `overview`, paginação, Swagger, Admin, redirect das telas HTML | PG16 | todos conforme esperado |
| Fluxo navegador→**proxy do Vite**→Django (Origin 5173): login, overview, logout, 401 pós-logout | PG16 | OK, sem erros nos logs |
| Frontend: `tsc` (strict), 36 testes (Vitest), `vite build` | Node 22 | **OK** (pacote principal 202 kB; gráficos em pacote separado) |
| Regressão do bug de OEE no PostgreSQL | PG16 | antes 0,40 (errado) → depois 0,80 |

**Cobertura dos testes novos:** acesso anônimo bloqueado em toda a API; login/logout/CSRF; mensagem idêntica para senha errada e usuário inexistente; usuário inativo; limite de tentativas; escrita sem CSRF rejeitada; Admin e telas HTML (anônimo→login, não-staff funciona); paginação; `clean()` na API (POST, PATCH, M2M); overview vazio e com dados; OpenAPI; regras de `SECRET_KEY` (subprocesso); no frontend, cliente HTTP, navegação (12 áreas e etiquetas), tela "em construção", tabela, fluxo de login/erro/sessão expirada/logout, formatação.

## 5. O que NÃO foi possível testar
- **Docker Compose** (não há Docker neste ambiente): a lógica do comando do contêiner foi validada por simulação de shell nas 3 ramificações e o YAML por parsing, mas `docker compose up` real, o bind `127.0.0.1:5432` no Docker Desktop/WSL2 e o healthcheck **não foram executados**. Faça: `docker compose config` e `docker compose up --build` e confirme que o pgAdmin conecta em `localhost:5432`.
- **O seu banco e os seus dados**: não tenho acesso; as contagens de tabelas ainda não foram enviadas.
- **Windows**: nada rodou em Windows.
- **Aparência no navegador**: não há navegador neste ambiente; a UI foi validada por typecheck, testes de componentes, build e requisições reais, **sem inspeção visual**. Revise o layout e a responsividade em `npm run dev`.
- **Importador de planilha**: a planilha não foi enviada; segue não validado.
- **Produção**: `USE_HTTPS=1` (cookies seguros, redirect, HSTS) não foi exercitado atrás de um proxy real.
- Fora do escopo desta etapa: servir o frontend compilado pelo Django (hoje: `npm run dev` com proxy).

## 6. Mudanças de comportamento que exigem sua atenção
1. **API exige login** (antes a leitura era anônima). Qualquer script/cliente existente precisará de sessão.
2. **Listas paginadas** (`{count, next, previous, results}` em vez de array).
3. **Postgres só em localhost** (antes aberto à rede).
4. **Subida do contêiner não aplica migrations por padrão.** No seu banco atual (já migrado) nada muda na prática; em banco novo, rode `migrate` uma vez.
5. **Senha mínima de 10 caracteres** e validadores adicionais (afeta apenas senhas novas).
6. Com `DEBUG=0`, a aplicação **não inicia** sem `SECRET_KEY` própria. Seu `.env` com `DEBUG=1` continua funcionando.

## 7. Limitações e pendências conhecidas
- Sem perfis/permissões por função e sem trilha de auditoria (qualquer usuário autenticado pode escrever) — exige schema (Etapa 2B).
- Motor: **problemas do diagnóstico ainda não corrigidos** (estoque em dobro, setup subcobrado, utilização, snapshot etc.) — ficam para a Etapa 3, **após** a decisão sobre schema. A UI não oferece execução do motor por esse motivo.
- Referências de OEE por cenário (geral, Cogtive, Plano 2026, médias de 3/6/12 meses com registro da referência e do nº de amostras): exige schema.
- Frontend somente leitura; sem edição, sem tela de demanda/estoque/compras.
- Pacote do Recharts (433 kB) é carregado sob demanda na Visão geral.
- `npm audit` não foi avaliado.

## 8. Próxima etapa (depende de você)
**Bloqueio:** enviar as contagens reais das tabelas `planning_*` (comando no README/conversa). Com elas e o backup, a **Etapa 2B (schema)** propõe, **antes de aplicar**, a migration `0004` aditiva (auditoria, perfis, família/planta, snapshot do motor, referência de OEE por cenário), com SQL (`sqlmigrate`) e análise de impacto.
