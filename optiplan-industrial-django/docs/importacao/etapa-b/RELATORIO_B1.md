# OptiPlan · Importador — Incremento B1 (leitura, validação e rastreabilidade; **sem banco**)

**Status:** entrega parcial da Etapa B para a sua validação. **Nada foi gravado no banco, nenhuma migration foi criada ou executada, e o importador antigo (`importer.py`) está intacto.**
**Arquivo de aceite analisado (somente leitura):** `Cópia de Simulador Capacidade UPPII V10 Dezembro_26.xlsm` — SHA-256 `5a0f8a795764c90a5d215e7f7eed455ea80d00b3ef3ef878d9939bcdb26bd398`.

---

## 1. O que este incremento entrega e o que NÃO entrega

| Entregue | Não entregue (aguarda a sua validação) |
|---|---|
| Leitor que acha o cabeçalho de cada aba **pelo nome das colunas** (sem posição fixa) | Persistência no PostgreSQL |
| Códigos preservados como texto (inclusive `Lanç.27.04`) | Migration `0004` (proposta na seção 6; **não gerada**) |
| Duplicidade **idêntica** × **conflito** (nada escolhido automaticamente) | Modelagem de rotas no banco (proposta na seção 4) |
| Interpretação **explícita** da unidade do OEE; zero × vazio × inválido | API de upload e telas React |
| Relatório com aba, linha, campo, chave, ação e motivo; conciliação linha a linha | Proteção de registros manuais (precisa do banco) |
| Comando `analisar_planilha` (somente leitura, sem banco) | Rollback transacional (precisa do banco) |
| Correção do **403 do React** (defeito da minha Etapa 2A) | |

## 2. Resultado com a planilha de dezembro × referência do QA

| Item | QA | Encontrado | Situação |
|---|---|---|---|
| Linhas de Produtos (cabeçalho na linha 4) | 228 | 228 | ✅ |
| Códigos únicos / alfanuméricos | 226 / 3 | 226 / 3 (`Lanç.27.04`, `Lanç.27.14`, `Lanç.27.15`) | ✅ |
| Equipamentos | 61 | 61 lidos, 61 distintos | ✅ |
| Produtos distintos com rotas | 151 | 151 | ✅ |
| Linhas `Rota Oficial` Sim / Não | 645 / 124 | 645 / 124 | ✅ |
| Etapas | 769 | 769 lidas | ✅ |
| Equipamentos distintos nas etapas | 59 | 59 | ✅ |
| Registros de OEE (zeros) | 61 (2) | 61 (2) | ✅ |

**Reconhecer ≠ importar.** O que o sistema faria com cada linha (a soma sempre fecha com as linhas lidas):

| Aba | Lidas | Aproveitáveis | Duplicidade idêntica | Retidas p/ análise | Ignoradas |
|---|---|---|---|---|---|
| Produtos | 228 | 224 | 0 | 4 (2 códigos em conflito) | 0 |
| Equipamentos | 61 | 61 | 0 | 0 | 0 |
| Etapas | 769 | 726 | 1 | 42 | 0 |
| OEE | 61 | ok 56 + zero 2 (aproveitáveis) | — | acima de 100%: 3 | vazio 0 / inválido 0 |

Por que 151 produtos nas rotas mas 149 "com etapas aproveitáveis": os produtos **9069 e 9074** estão em conflito na aba Produtos, então as etapas deles ficam retidas junto.

## 3. Regras implementadas e o que aconteceu de verdade nos dados

**Duplicidade idêntica × conflito (as suas regras).**
- **Produtos em conflito: 2 códigos.** **9069** diverge em `family` (linhas [170, 171], famílias ['50', '52']); **9074** diverge em `family` (linhas [200, 201], famílias ['52', '51']). Nenhuma linha foi escolhida: as 4 ficam retidas, com os valores de cada uma no relatório.
- **Etapas:** 1 duplicidade idêntica (produto 4525, linhas iguais) e **10 conflitos**: o mesmo equipamento, na mesma posição do mesmo produto, marcado como `Sim` e como `Não` (em 2 deles a velocidade também difere).
- **Registros manuais existentes:** a regra "nunca sobrescrever silenciosamente" será aplicada na persistência (precisa do banco): **não implementada neste incremento**.

**OEE — unidade explícita.** As 61 células da coluna `OEE` têm formato percentual do Excel (`0%`) com valor digitado: o valor é guardado como **fração** (0,408 aparece como 41%). Unidade determinada **por evidência** (o formato), não por suposição. Representação interna: fração de 0 a 1.
- **Zero informado: 2** (ENCARTUCHADEIRA ECO 60, MANIPULAÇÃO SUSPENSÃO): aproveitáveis com alerta (zero é um valor, não ausência).
- **Vazio: 0; inválido: 0.**
- **Acima de 100%: 3** — BOX - PES - COL/INJ UPPII = 102.9%; HOGNER L 01 - ESTR - INJ UPPII = 127.3%; HOGNER L 06 - ESTR - INJ UPPII = 128.9%. **Nada foi reescalado nem descartado em silêncio**: ficam fora da base, listados com linha e valor, aguardando a sua validação. Observação: no V10, valores assim fazem o `Tempo Efetivo` ficar **maior** que as `Horas Disp`.
- Colunas sem formato `%` seriam classificadas por distribuição (fração, percentual ou ambígua → inconsistência), coberto por testes sintéticos.

**Outras ocorrências reais registradas** (59 no total: {'error': 12, 'warning': 45, 'info': 2}):
- 1 equipamento(s) com `Horas Disp` zero/ausente: 'BPF5 01 - EMB - INJ UPPII' (linha 16); 1 sem `Horas de Débito` (tratada como não informada, não como zero).
- 1 produto na rota sem cadastro em Produtos: 8300 (linha 511) — **nenhum cadastro é criado automaticamente**.
- 1 posição com etapas diferentes sob a mesma sequência: Produto 1985, sequência 1: a mesma posição tem etapas diferentes ['Manip. Principal', 'Pesagem']..
- **34 posições sem nenhuma opção oficial** (seção 4, exemplo C).

## 4. Modelagem de rotas — proposta para a sua revisão (**não implementada**)

**O que a estrutura real mostra.** Não existe identificador de rota na planilha. `Sequencia Interna Etapa` é a **posição** da etapa no produto; cada linha é uma opção de equipamento para aquela posição. Em dezembro há **616 posições** (produto × sequência): 522 com 1 opção, 78 com 2 e 16 com 3. Dessas, 59 têm opção oficial **e** alternativa, 34 têm **mais de um oficial** e 34 **nenhum oficial**.

**Proposta — uma rota por produto, opções por posição, nada combinado:**
- **Mantém `ProductRoute`** (uma por produto) e **`RouteStep`** (uma linha por linha da planilha, com `sequence`, `stage`, `equipment`, velocidade, lote).
- **Acrescenta a `RouteStep`** dois campos aditivos: `role` (`official` / `alternative` / `unknown`) e `considered` (`Rota Considerada`, guardado como veio, sem interpretar). A posição é o grupo (`rota`, `sequence`); as alternativas ficam na **mesma posição** do equipamento oficial.
- **Não cria** combinações de rotas, não junta nem descarta alternativas. A geração de combinações (que o V10 faz) continua sendo assunto do motor, não do cadastro.
- **Por que dois campos e não um:** `Rota Considerada` **não** equivale a `Rota Oficial`: nas etapas aproveitáveis, 434 oficiais são consideradas e 187 não; 19 alternativas são consideradas e 86 não.

**Exemplo concreto A — produto 9072 (limpo), como está na planilha:**

| Linha da planilha | Sequência | Etapa | Equipamento | Rota Oficial | Velocidade | Lote | Rota Considerada |
|---|---|---|---|---|---|---|---|
| 412 | 1 | Pesagem | BOX - PES - COL/INJ UPPII | Sim | 3.667 | 3.667 | False |
| 683 | 2 | Manip. Principal | TQ-1101 - MANI - INJ UPPII | Sim | 878 | 3.667 | False |
| 534 | 2 | Manip. Principal | TQ-1001 - MANI - INJ UPPII | Não | 878 | 3.667 | False |
| 537 | 3 | Envase | CORIMA 01 - ENV - INJ UPPII | Sim | 250 | 3.667 | False |
| 686 | 3 | Envase | CORIMA 02 - ENV - INJ UPPII | Sim | 250 | 3.667 | False |
| 538 | 4 | Autoclavação | HOGNER L 01 - ESTR - INJ UPPII | Sim | 380 | 3.667 | False |
| 688 | 4 | Autoclavação | HOGNER L 03 - ESTR - INJ UPPII | Sim | 380 | 3.667 | False |
| 685 | 5 | Revisão | REVISORA EISAI 2 - REV - INJ UPPII | Sim | 113 | 3.667 | False |
| 535 | 5 | Revisão | REVISORA BOSCH 01 - REV - INJ UPPII | Não | 400 | 3.667 | False |
| 536 | 6 | Rotulagem | ROTULADEIRA IMA AMP 02 - EMB - INJ UPPII | Sim | 350 | 3.667 | False |
| 539 | 7 | Acond. Primário | BP5 01 - EMB - INJ UPPII | Sim | 700 | 3.667 | False |
| 689 | 7 | Acond. Primário | BP5 02 - EMB - INJ UPPII | Sim | 700 | 3.667 | False |

**Estrutura resultante no OptiPlan:**

ProductRoute #1 — produto **9072**, nome "Rota principal" (uma por produto), origem `excel`

| Posição (sequência) | Etapa | Opções oficiais (`role=official`) | Alternativas (`role=alternative`) |
|---|---|---|---|
| 1 | Pesagem | BOX - PES - COL/INJ UPPII | — |
| 2 | Manip. Principal | TQ-1101 - MANI - INJ UPPII | TQ-1001 - MANI - INJ UPPII |
| 3 | Envase | CORIMA 01 - ENV - INJ UPPII; CORIMA 02 - ENV - INJ UPPII | — |
| 4 | Autoclavação | HOGNER L 01 - ESTR - INJ UPPII; HOGNER L 03 - ESTR - INJ UPPII | — |
| 5 | Revisão | REVISORA EISAI 2 - REV - INJ UPPII | REVISORA BOSCH 01 - REV - INJ UPPII |
| 6 | Rotulagem | ROTULADEIRA IMA AMP 02 - EMB - INJ UPPII | — |
| 7 | Acond. Primário | BP5 01 - EMB - INJ UPPII; BP5 02 - EMB - INJ UPPII | — |

→ 12 registros `RouteStep` (exatamente as 12 linhas da planilha) em 7 posições; `has_route=True` calculado a partir deles.

Note que a posição com **dois oficiais** (equipamentos paralelos) e a posição com **oficial + alternativa de velocidade diferente** ficam ambas preservadas, sem inventar qual combinação usar.

**Exemplo B — conflito (produto 3637, sequência 7, equipamento `BPF5 02 - EMB - INJ UPPII`):**

| Linha | Papel | Etapa | Velocidade | Lote | Considerada |
|---|---|---|---|---|---|
| 211 | alternative | Acond. Primário | 150 | 520 | False |
| 665 | official | Acond. Primário | 150 | 520 | True |

O mesmo equipamento aparece como oficial e como alternativo na mesma posição: a chave `(rota, sequência, equipamento)` não admite as duas. **Resultado: as duas linhas ficam retidas** e listadas no relatório, sem escolha automática. **Pista para a sua análise, não aplicada:** em 8 dos 10 conflitos, o próprio V10 marca como considerada a linha `Sim` e como não considerada a linha `Não`; nos outros 2, nenhuma das duas é considerada.

**Exemplo C — posições sem nenhuma opção oficial (34).** Ex.: Produto 1419, sequência 6 (Rotulagem); Produto 9269, sequência 1 (Envase); Produto 2658, sequência 6 (Rotulagem). Duas leituras são possíveis (etapa só existe como alternativa **ou** rota oficial incompleta) e **eu não decido**: a posição é preservada, marcada com alerta `POSICAO_SEM_EQUIPAMENTO_OFICIAL`, e cabe à equipe dizer o que significa.

## 5. Tabela de capacidade por período — **recomendo NÃO incluir nesta entrega**

Justificativa: `Horas Disp`, `Horas de Débito` e `Tempo Efetivo` são valores **derivados** (o V10 calcula `Tempo Efetivo = (Horas Disp − Débito) × OEE`). Guardá-los criaria uma **segunda fonte de verdade que fica errada assim que o usuário edita o OEE** na interface. O motor já recalcula a capacidade a partir do calendário e do OEE. O que cabe nos modelos existentes sem interpretar: `Site`, `Setor`, `Etapa` e `Turno` → campos de `Equipment`; o `Padrão Setup h` já tem campo (`setup_minutes`, conversão explícita h→min). `Horas Disp`/`Débito`/`Tempo Efetivo`/campanha/troca de lote continuam **na planilha e no relatório** (nenhuma informação é perdida). Se vocês quiserem persisti-los, entra como entrega separada.

## 6. Migration `0004` — escopo proposto (**ainda não gerada**)

Apenas colunas novas anuláveis ou com valor padrão (nada de `DROP`/`ALTER` destrutivo, migrations `0001`–`0003` intocadas):

| Modelo | Campos novos | Para quê |
|---|---|---|
| `RouteStep` | `role` (padrão `unknown`), `considered` (nulo) | oficial × alternativa; `Rota Considerada` |
| `OEERecord` | `raw_value`, `source_unit`, `created_by` (nulo) | valor original, unidade interpretada, autor da edição manual; **histórico = novo registro, nunca update** |
| `ImportBatch` | `report` (JSON), `file_sha256`, contadores, `status`, `uploaded_by` | relatório estruturado; o campo `errors` atual é mantido |

Antes de qualquer aplicação no banco existente apresento **backup validado, contagens, migration gerada, impacto e resultado dos testes de migração** (em PostgreSQL descartável). **Eu não tenho acesso ao seu banco**: o backup e as contagens precisam ser gerados por você (comandos na mensagem de entrega).

## 7. Testes executados (com log em `docs/importacao/etapa-b/evidencias/`)

| Suíte | Testes | Resultado |
|---|---|---|
| Análise da importação (`planning.test_import_analysis`, inclui **dezembro** e fevereiro) | 28 | OK — exit_code=0 duracao_s=35 |
| Regressão do CSRF (`core.tests.test_settings`) | 8 | OK — exit_code=0 duracao_s=1 |
| Projeto completo (`planning` + `core` + análise) | 74 | OK — exit_code=0 duracao_s=53 |
| Motor (inalterado; regressão) | 98 | OK — exit_code=0 duracao_s=69 |

Cobertura dos 28 testes novos: cabeçalho em linhas diferentes, aliases, códigos alfanuméricos/zeros à esquerda, duplicidade idêntica × conflito (produtos, equipamentos, etapas), linhas sem código/nome/equipamento/sequência, equipamentos incompletos, OEE (fração, percentual, ambíguo, zero/vazio/inválido, texto com `%`, >100%), alternativas preservadas sem combinação, conciliação e os números do QA com a planilha de dezembro.
**Não testado:** upload web, persistência, rollback, proteção de registros manuais, edição de OEE, React (nada disso existe ainda); Docker/Windows.

## 8. Arquivos

**Modificados (3):** `config/settings.py` (`env_list`: variável vazia usa o padrão), `.env.example` (`CSRF_TRUSTED_ORIGINS` com as origens do Vite + aviso para produção), `core/tests/test_settings.py` (+4 testes).
**Criados (6):** `planning/services/importing/{__init__,report,reader,analysis}.py`, `planning/management/commands/analisar_planilha.py`, `planning/test_import_analysis.py`, e `docs/importacao/etapa-b/` (relatórios e evidências).
**Banco:** nenhuma alteração. **Migrations:** nenhuma criada/executada; `makemigrations --check` = "No changes detected"; 0001–0003 idênticas aos arquivos originais que você enviou.

## 9. Decisões de que preciso para avançar

1. **Modelagem de rotas (seção 4):** aprova `role` + `considered` em `RouteStep`, uma rota por produto?
2. **Conflitos (2 produtos, 10 etapas):** ficam retidos até correção na planilha, ou quer uma ação "escolher linha" na interface (entrega futura)? O sinal `Rota Considerada` serve como critério sugerido, ou não?
3. **34 posições sem oficial:** preservar com alerta (padrão) ou outra leitura?
4. **OEE acima de 100% (3 equipamentos):** retidos até validação (padrão), ou esse valor é legítimo no método de vocês (então o limite de 0–1 do modelo precisa mudar)?
5. **Produto `8300`, que só existe em Rotas:** criar a partir da aba Rotas com origem marcada e alerta, ou reter as etapas até existir em Produtos? (O importador antigo criava em silêncio.)
6. **Capacidade por período:** concorda em **não** incluir (seção 5)?
7. **Migration 0004 (seção 6):** aprova o escopo para eu gerar e testar em PostgreSQL descartável?

## 10. Como reproduzir

```bash
export DEBUG=1
python manage.py analisar_planilha "CAMINHO/dezembro.xlsm" --json analise.json --md analise.md      # somente leitura, sem banco
OPTIPLAN_DEZ_XLSM="CAMINHO/dezembro.xlsm" python manage.py test planning.test_import_analysis       # inclui o teste de aceite de dezembro
python manage.py test planning core                                                                  # suíte do projeto
```
