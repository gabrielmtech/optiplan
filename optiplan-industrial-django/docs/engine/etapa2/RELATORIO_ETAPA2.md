# OptiPlan · Industrial Intelligence Engine — Relatório da Etapa 2 (versão congelada para revisão técnica)

**Identificação:** `optiplan_engine` **0.1.0** · contrato `schema_version 1.0` · sobre OptiPlan **v0.4.0 (Etapa 2A)** · pacote `optiplan-industrial-django-etapa2-engine-0_1_0.zip` (o SHA-256 do ZIP é informado na mensagem de entrega; o SHA-256 de cada arquivo está em `docs/engine/etapa2/MANIFEST.sha256`).
**Escopo desta entrega:** motor independente do Django, executado por CLI e por testes. **Sem migrations, sem alteração de banco, sem integração com o projeto principal.**

> **Referência de paridade:** o **modelo do V10 reconstruído** a partir dos valores salvos no arquivo. **Não** é um resultado resolvido pelo Excel/OpenSolver nem um resultado oficial da equipe (o V10 foi salvo sem solução).

---

## 1. Pedido × entrega × evidência

| # | Item pedido | Onde está | Situação |
|---|---|---|---|
| 1 | ZIP completo do projeto, estrutura preservada | o próprio ZIP | entregue |
| 2 | Todo o código de `optiplan_engine` | `optiplan_engine/` (41 arquivos `.py`, incluindo `__init__.py`; 2.019 linhas) | entregue |
| 3 | Testes unitários e de integração | `tests/` (9 arquivos `.py`: 6 módulos de teste, `helpers.py` e 2 `__init__.py`; 751 linhas; **98 testes**) | entregue |
| 4 | Relatórios individuais das 4 execuções da CLI | `docs/engine/etapa2/evidencias/cli/N-*/*.md` (+ JSON de cada execução) | entregue; **gerados na reexecução** (ver nota 1) |
| 5 | Logs brutos, códigos de saída e tempos | `docs/engine/etapa2/evidencias/cli/N-*/stdout.log`, `stderr.log`, `execucao.txt` e `docs/engine/etapa2/evidencias/cli/execucoes.tsv` | entregue; **gerados na reexecução** (nota 1) |
| 6 | Testes de sequenciador, campanha, fluxo, perdas, materiais, monitorador | `docs/engine/etapa2/evidencias/testes/test_sequencer.log` e `test_rules_flow_materials_adapters.log` | entregue como log `unittest -v` (nota 2) |
| 7 | Orquestração ponta a ponta | `docs/engine/etapa2/evidencias/testes/test_orchestrator.log` | entregue |
| 8 | Funcionalidades e limitações | este documento (seções 3 e 7) | entregue |

**Nota 1 — reexecução.** Na primeira vez em que as 4 execuções da CLI e os testes foram rodados, a saída foi apenas exibida no terminal e **não foi gravada em arquivo**. Os logs e relatórios desta entrega vêm de uma **reexecução dos mesmos comandos**, com captura completa (stdout, stderr, código de saída, início/fim). Os números reproduziram os da primeira vez (objetivos 121.189,9 / 128.015,5 / 39.329.886). Os identificadores de execução (`run_id`) são novos.
**Nota 2 — formato.** Não há relatório HTML/JUnit. A evidência dos testes é o log completo de `python -m unittest -v` por módulo, com o resumo em `docs/engine/etapa2/evidencias/testes/resumo.tsv`. **A cobertura de código não foi medida.**

---

## 2. Resultados das 4 execuções pela CLI

Dados: `Orçam Fevereiro 02. 2027 UPPII - V10.xlsm` (não incluído no ZIP; é o seu arquivo). Cada comando da paridade grava as duas políticas de dados lado a lado.

| # | Execução | Status | Solver | Objetivo | Cobertura da demanda | Saída | Tempo |
|---|---|---|---|---|---|---|---|
| 1 | `parity` / `legacy` / dados `as_is` | ok | ortools-cbc (optimal, gap 0.0) | 121.189,9 | 56,2% | 0 | 20.9 s |
| 1 | `parity` / `legacy` / dados `normalized` | ok | ortools-cbc (optimal, gap 0.0) | 128.015,5 | 56,6% | 0 | 20.9 s |
| 2 | `parity` / `units` / dados `as_is` | ok | ortools-cbc (optimal, gap 0.001) | 38.106.157,5 | 64,8% | 0 | 18.2 s |
| 2 | `parity` / `units` / dados `normalized` | ok | ortools-cbc (optimal, gap 0.001) | 39.701.612,0 | 65,3% | 0 | 18.2 s |
| 3 | `operational` / `units` / dados `normalized` | ok | ortools-cbc (optimal, gap 0.001) | 39.329.886,0 | 65,2% | 0 | 17.25 s |
| 4 | `operational` / `value` / dados `normalized` | blocked | — (—, gap —) | — | — | 2 | 17.45 s |

**Leitura dos resultados**
- **Execução 1 (paridade, objetivo legado do V10):** V10 "como está" 121.189,9 × normalizado 128.015,5. A única diferença de volume por produto é o **9069** (0 × 26.591 cx), causada por linhas de demanda duplicadas (a restrição do V10 é por linha, então o teto vira o mínimo, inclusive 0). Os solvers CBC e HiGHS (direto) concordam nas duas políticas: com gap 0 os valores são idênticos. Classificação da diferença: **diferença de dados**; nenhuma igualdade foi forçada.
- **Execução 2 (paridade, unidades):** mesma comparação com o objetivo de unidades, com gap relativo de 0,1%. Na validação cruzada, CBC e HiGHS **não são idênticos**: diferem em 1.450 unidades (≈0,004%), dentro da tolerância de 0,1%; o relatório os marca como "concordam" por esse critério.
- **Execução 3 (operacional, unidades):** objetivo 39.329.886 unidades, cobertura 65.2% da demanda, 23 equipamentos programados, **1 iteração** do laço entre camadas, todos os planos cabem no calendário, 0 violações da linha do tempo. Setups contabilizados: {'setup_inicial': 23, 'troca_de_codigo': 71}.
- **Execução 4 (operacional, valor):** **bloqueada por desenho** (código de saída 2): a unidade do preço não está confirmada. Mensagem exibida: *"Estratégia de VALOR bloqueada: a unidade do preço (por caixa ou por unidade) NÃO foi confirmada. Informe price_unit='per_box' ou 'per_unit' no pedido …"*

**Alertas que o motor emitiu na execução 3** (lidos do JSON): campanha **não ativada** (sem duração validada); encartuchadeira de referência **não mapeada**; demanda herdada do V10 (líquida de WIP); "troca de lote" do V10 não aplicada no modo operacional; setup inicial conservador por equipamento (23 setups iniciais); resolvido com gap relativo de 0,1%.

---

## 3. Funcionalidades implementadas (código em `optiplan_engine/`)

| Módulo | O que faz | Observação |
|---|---|---|
| `io/v10_loader.py` | Lê o V10 (somente leitura, sem macros). Acha as tabelas **pelas colunas**, não pela posição; códigos de produto como texto; calendário completo | importador do Django **não foi alterado** |
| `data_normalization` | Políticas `as_is` e `normalized`; registra duplicatas, lotes em branco/divergentes, equipamentos sem capacidade, produtos sem rota, rotas de uma etapa | nunca altera preço, OEE ou lote divergente |
| `capacity_engine` | `Tempo Efetivo = (Horas Disp − Débito) × OEE`; calendário em janelas, reproduz as Horas Disponíveis dos 6 turnos do V10 | teste confirma 672 / 190 / 0 / 152 / 304 / 458 |
| `route_engine` | Todas as rotas por produto; elegibilidade com motivo | — |
| `setup_engine` | Fórmula fracionária do V10 (só paridade) e **sequenciador** (setup por troca de código, vencimento de campanha, retomada do mesmo lote, setup atravessando turnos) | sequência por código do produto (heurística) |
| `campaign_engine` | Relógio em dias corridos, reinício na retomada | só ativa com duração validada **e** equipamento mapeado |
| `flow_engine` | Buffer por produção/consumo acumulados (zero sem dados suficientes); reconciliação com a encartuchadeira como quantidade final e perda | ver limitação 9 |
| `material_engine` | Ordem estoque → compra confirmada → compra prevista (risco); sem BOM fica `PENDENTE_DADOS` | nenhum consumo inventado |
| `optimization_models` | MILP de paridade V10 e MILP operacional (OEE só no tempo produtivo, setup por binária, sem OEE) | objetivos `legacy`, `units`, `value` |
| `optimization_solvers` | Porta + adaptadores OR-Tools (CBC, SCIP, HiGHS) e HiGHS direto | troca de solver sem alterar regras |
| `scenario_engine` | Orquestra paridade lado a lado, operacional com laço entre camadas, relatórios Markdown | — |
| `validation_engine` | Verifica restrições e invariantes da linha do tempo de forma independente | — |
| `explanation_engine` | Gargalos, restrições ativas, rotas escolhidas/descartadas **derivadas dos dados** | — |
| `optimization_history` | Execuções em JSON imutáveis (modo `x`, nunca sobrescreve) | persistência em banco **não** implementada |
| `adapters/monitor.py` | Contrato de monitorador + adaptador **simulado**; duplicados e fora de ordem; indisponibilidade e dado velho sinalizados | **nenhuma integração real** (Cogtive/Traksys) |
| `contracts.py` | `EngineRequest → EngineResponse` versionados e serializáveis | — |

---

## 4. Resultados dos testes (executados, com log)

**Suítes do motor, por módulo** (`python -m unittest -v tests.engine.<módulo>`, com `OPTIPLAN_V10_XLSM` apontando para o V10):

| Módulo | Cobre | Testes | Resultado | Saída | Tempo |
|---|---|---|---|---|---|
| `test_loader_normalizer` | carregador V10 (cabeçalhos deslocados, códigos como texto, V10 real) e normalizador | 10 | OK | 0 | 16.7 s |
| `test_capacity_calendar` | OEE sobre o tempo, calendário (reprodução das Horas Disponíveis dos 6 turnos), paradas | 5 | OK | 0 | 0.06 s |
| `test_models` | MILP paridade e operacional, estratégias, bloqueio financeiro, solvers | 26 | OK | 0 | 0.49 s |
| `test_sequencer` | sequenciador: setup por troca de código, campanha, retomada de lote, turnos | 20 | OK | 0 | 0.08 s |
| `test_rules_flow_materials_adapters` | regras de campanha/papéis, buffer, perdas, materiais, monitorador | 18 | OK | 0 | 0.07 s |
| `test_orchestrator` | orquestração ponta a ponta, paridade lado a lado, histórico, V10 real | 19 | OK | 0 | 51.45 s |

**Suíte completa do motor:** `exit_code=0 duracao_s=69.81` → 98 testes, `OK` (log: `testes/suite_completa_com_v10.log`).
**Mesma suíte sem o arquivo V10:** `exit_code=0 duracao_s=0.49` → 98 testes, `OK (skipped=3)`. Os 3 ignorados são os testes que dependem do arquivo real (`test_v10_real`, `test_paridade_v10_real`, `test_operacional_v10_real`); sem a variável `OPTIPLAN_V10_XLSM` **eles não são executados**.
**Suíte do projeto (legado Django):** `python manage.py test planning core` → 42 testes, `OK`, `exit_code=0 duracao_s=17.191047643` (SQLite em memória; **não** foi executada em PostgreSQL nesta rodada).
**Ambiente limpo:** `pip install -r requirements.txt` em venv novo → `pip install (venv novo): exit_code=0 duracao_s=23.0`; o motor importa sem carregar Django e a suíte (sem V10) passa.

**O que NÃO tem teste automatizado** (informado explicitamente): a **CLI** (`__main__.py`) foi exercitada apenas pelas 4 execuções manuais; o **gerador de relatório** (`report.py`) idem; `explanation_engine` e `roundup_check` são exercitados só indiretamente (orquestração e execuções com o V10); a cobertura de código não foi medida.

**O que os testes de regra industrial comprovam (todos em dados SINTÉTICOS, salvo indicação)**
- Troca de código gera setup; mesmo código não gera; setup inicial conservador ou desligado; tempo fixo por equipamento.
- Campanha em dias corridos: vencimento no meio do lote → setup e **retomada do mesmo lote** com a quantidade restante (nenhum lote novo); contagem reinicia na retomada; vencimento exatamente no fim do lote exige setup antes do próximo; relógio corre durante paradas; troca de código antes do vencimento reinicia a campanha.
- Campanha desligada sem duração validada ou sem equipamento mapeado.
- Setup de 30 h atravessa o intervalo entre turnos sem ser truncado; produção só retoma com o equipamento disponível.
- Buffer zero sem dados e estimado por `inicial + produção − consumo` com dados; série inconsistente não gera buffer negativo.
- Encartuchadeira define a quantidade final; diferença para o envase é perda; sem mapeamento, indefinida.
- Materiais: sem BOM → pendente; ordem de uso; compra prevista como risco; compra futura não é material de hoje.
- Monitorador indisponível/lançando exceção não bloqueia; dado antigo sinalizado; duplicados e fora de ordem tratados.
- Orquestração: paridade lado a lado com divergência explicada, valor bloqueado e unidades funcionando, histórico imutável, laço entre camadas reduzindo capacidade, e **2 testes com o V10 real** (objetivos 121.189,88 e 128.015,48; operacional `ok`).

---

## 5. Banco de dados, migrations e arquivos

- **Alteração no banco: nenhuma.** O motor não acessa banco. Nenhum `migrate`, nenhum `makemigrations` gerando arquivos, nenhum volume tocado.
- **Migrations executadas: nenhuma.** Evidência: `docs/engine/etapa2/evidencias/migrations_e_legado/migrations_checksum.log` (0001–0003 com SHA-256 idêntico aos arquivos que você enviou) e `makemigrations_check.log` (`No changes detected`, saída 0).
- Bancos usados nesta etapa: SQLite **em memória** (testes do Django) e SQLite descartável **fora do projeto** (teste do importador antigo contra o V10, na fase de diagnóstico). O seu PostgreSQL não foi acessado.

**Criados:** `optiplan_engine/` (41 arquivos `.py`), `tests/` (9 arquivos `.py`), `docs/engine/etapa2/` (este relatório, `MANIFEST.sha256` e `evidencias/`).
**Modificados (5):** `requirements.txt` (+`ortools`, `highspy`), `README.md` (seção do motor), `CONTINUACAO.md` (estado da Etapa 2), `.gitignore` e `.dockerignore` (`engine_runs/`; `tests` no `.dockerignore`).
**Removidos:** nenhum. **Inalterados:** `planning/**` (inclusive `models.py`, importador e otimizador legado, preservado para regressão), `core/**`, `config/**`, `frontend/**`.

---

## 6. Como reproduzir

Pré-requisito: Python 3.12 e o arquivo V10 em `$V10` (caminho do `.xlsm`). Na raiz do projeto:

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m optiplan_engine import-check --xlsm "$V10"
python -m optiplan_engine parity      --xlsm "$V10" --objective legacy --out engine_runs/1
python -m optiplan_engine parity      --xlsm "$V10" --objective units  --out engine_runs/2
python -m optiplan_engine operational --xlsm "$V10" --objective units  --out engine_runs/3
python -m optiplan_engine operational --xlsm "$V10" --objective value  --out engine_runs/4   # saída 2 (bloqueada)
```
**Suíte completa do motor:** `OPTIPLAN_V10_XLSM="$V10" python -m unittest discover -s tests -t . -p "test_*.py"` (sem a variável, 3 testes são ignorados).
**Suíte do projeto (legado):** `python manage.py test planning core` (use `DEBUG=1`, ou defina `SECRET_KEY`).
Atenção: `python manage.py test` **sem** argumentos também descobre `tests/` do motor.

**Dependências** (testadas em Python 3.12.3, Linux): `ortools` 9.15.6755 (declarado `>=9.12,<10`), `highspy` 1.16.0 (`>=1.8,<2`), `openpyxl` 3.1.5, `numpy` 2.5.5 (transitiva); transitivas do OR-Tools: `absl-py`, `protobuf`. O motor **não** usa Django nem pandas. Os testes usam só a biblioteca padrão (`unittest`).

---

## 7. Limitações conhecidas e o que não foi validado

**Sobre os dados e a paridade**
1. **Não há resultado do Excel para comparar.** A paridade é com o modelo reconstruído. O produto **9074** (demanda de referência de apenas ~103 cx) não é produzido em nenhuma das políticas: no V10 "como está" o teto efetivo é 0 (linha duplicada); no normalizado **o motivo não foi investigado** (uma hipótese não verificada é o lote ser maior que a demanda, já que os lotes são inteiros).
2. **8 variáveis com lote em branco** foram resolvidas com o lote da rota (substituição registrada, premissa a validar). **110 lotes divergentes** foram mantidos como no V10.
3. **25 rotas de uma única etapa** (15 produtos, ex.: 900017, 900025) foram apenas **registradas**; não sabemos se são escopo parcial ou rota incompleta.
4. A demanda é a do V10 (**líquida de WIP**); a demanda integral de produto acabado exige dado bruto (pendente).
5. Estratégia de unidades: o V10 mede "Caixas" como unidades por caixa; maximizar unidades favorece produtos com mais unidades por caixa (comportamento esperado do objetivo, mas a equipe deve confirmar que é o desejado).

**Sobre as regras operacionais**
6. **Campanha de validação e encartuchadeira de referência NÃO foram ativadas nas execuções reais** (sem tabela de mapeamento e sem duração validada). Seu comportamento foi comprovado **só em dados sintéticos**.
7. Sequência dos lotes = **heurística determinística por código**, não ótima. **Sem precedência entre etapas** nem conexões entre equipamentos (cada equipamento é sequenciado de forma independente). Setup inicial é conservador (código inicial desconhecido).
8. "Troca de lote" (mesmo código) do V10 **não** é aplicada no modo operacional (regra não definida).
9. **Quantidade final pela encartuchadeira e perda** existem como função testada, mas **não estão ligadas ao plano gerado**; buffer idem (a execução real usa zero e diz o motivo). Não há ingestão de eventos reais de monitorador.
10. Calendário: o V10 não traz horários de início de turno; as janelas foram posicionadas no início do dia e as paradas planejadas (horas agregadas) foram retiradas do **fim** do período. Premissas declaradas.

**Sobre o solver e a execução**
11. Objetivos diferentes do legado usam **gap relativo de 0,1%**: resultado "ótimo dentro dessa tolerância". Com gap 0 foi observado limite de tempo no modo operacional (CBC, HiGHS e SCIP, mesmo valor 39.329.886) e, na paridade de unidades, tempo de execução muito acima (CBC); essa segunda observação veio do tempo total, não de um log do solver. A paridade legada usa gap 0.
12. O laço entre camadas foi exercitado com várias iterações apenas em dados sintéticos; na execução real, 1 iteração (sem campanha).
13. Tempos medidos neste ambiente; não foram avaliados em outra máquina, em **Windows** nem em **Docker**.
14. **Materiais** só foram testados com BOM sintético (nenhum BOM real existe). **Valor** foi testado com `per_box` e `per_unit` só em dados sintéticos; no V10 real permanece bloqueado.
15. O projeto Django **não foi iniciado** (`runserver`/Docker) nesta rodada; só suas suítes de teste rodaram.

## 8. Próximos passos (somente após a revisão técnica)
Decisões e dados que dependem de vocês: tabela de papéis de equipamentos (envasadora/encartuchadeira/conexões), duração validada da campanha, unidade do preço, regra de perda, validação das premissas dos itens 2 a 4 e 10, e uma cópia do V10 resolvida pelo OpenSolver. Só depois: contagens das tabelas e backup, e então integração com o Django (migrations `0004+` aditivas). **Nada disso foi iniciado.**
