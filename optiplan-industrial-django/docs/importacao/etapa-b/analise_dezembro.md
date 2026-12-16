# Relatório de análise — dez.xlsm

SHA-256 do arquivo: `5a0f8a795764c90a5d215e7f7eed455ea80d00b3ef3ef878d9939bcdb26bd398`

## Contagens por entidade
| Entidade | Situação | Quantidade |
|---|---|---|
| produtos | linhas_lidas | 228 |
| produtos | linhas_em_branco | 0 |
| produtos | codigos_distintos | 226 |
| produtos | aproveitadas | 224 |
| produtos | duplicidades_identicas_(linhas_extras) | 0 |
| produtos | retidas_por_conflito_(linhas) | 4 |
| produtos | codigos_em_conflito | 2 |
| produtos | ignoradas | 0 |
| produtos | codigos_alfanumericos_preservados | 3 |
| equipamentos | linhas_lidas | 61 |
| equipamentos | nomes_distintos | 61 |
| equipamentos | aproveitados | 61 |
| equipamentos | duplicidades_identicas_(linhas_extras) | 0 |
| equipamentos | retidos_por_conflito_(linhas) | 0 |
| equipamentos | ignoradas | 0 |
| oee | registros_identificados_(coluna_OEE) | 61 |
| oee | ok | 56 |
| oee | zero | 2 |
| oee | empty | 0 |
| oee | invalid | 0 |
| oee | above_100 | 3 |
| oee | ambiguous_unit | 0 |
| oee | linhas_de_equipamento_retidas_sem_leitura | 0 |
| etapas | produtos_distintos_nas_linhas_lidas | 151 |
| etapas | equipamentos_distintos_nas_linhas_lidas | 59 |
| etapas | linhas_com_Rota_Oficial_Sim | 645 |
| etapas | linhas_com_Rota_Oficial_Nao | 124 |
| etapas | linhas_lidas | 769 |
| etapas | aproveitadas | 726 |
| etapas | duplicidades_identicas_(linhas_extras) | 1 |
| etapas | retidas_(conflito_ou_produto_retido) | 42 |
| etapas | ignoradas | 0 |
| etapas | papel_oficial | 621 |
| etapas | papel_alternativo | 105 |
| etapas | produtos_com_etapas | 149 |
| etapas | posicoes_(produto,sequencia) | 616 |
| etapas | posicoes_com_alternativas | 94 |
| etapas | equipamentos_distintos | 58 |

## Conciliação (nenhuma linha some)
- produtos: {'lidas': 228, 'aproveitadas': 224, 'duplicadas': 0, 'retidas': 4, 'ignoradas': 0, 'conciliado': True}
- equipamentos: {'lidas': 61, 'aproveitadas': 61, 'duplicadas': 0, 'retidas': 0, 'ignoradas': 0, 'conciliado': True}
- etapas: {'lidas': 769, 'aproveitadas': 726, 'duplicadas': 1, 'retidas': 42, 'ignoradas': 0, 'conciliado': True}

## Ocorrências (59): por código
- `POSICAO_SEM_EQUIPAMENTO_OFICIAL`: 34
- `ETAPA_CONFLITO`: 10
- `OEE_ACIMA_DE_100`: 3
- `PRODUTO_CONFLITO`: 2
- `OEE_ZERO`: 2
- `ETAPA_DE_PRODUTO_RETIDO`: 2
- `EQUIPAMENTO_SEM_HORAS_DISPONIVEIS`: 1
- `EQUIPAMENTO_SEM_HORAS_DE_DEBITO`: 1
- `OEE_UNIDADE_DETECTADA`: 1
- `ETAPA_DUPLICIDADE_IDENTICA`: 1
- `POSICAO_COM_ETAPAS_DIFERENTES`: 1
- `PRODUTO_DA_ROTA_NAO_CADASTRADO`: 1

## Exemplos (aba · linha · campo · chave · ação)
### POSICAO_SEM_EQUIPAMENTO_OFICIAL (34)
- [warning] Rotas · linha 41 · Rota Oficial · `1419` · **importavel_com_alerta** — Produto 1419, sequência 6 (Rotulagem): nenhuma opção marcada como oficial (1 alternativa(s)). Rota oficial incompleta.
- [warning] Rotas · linha 48 · Rota Oficial · `9269` · **importavel_com_alerta** — Produto 9269, sequência 1 (Envase): nenhuma opção marcada como oficial (1 alternativa(s)). Rota oficial incompleta.
- [warning] Rotas · linha 90 · Rota Oficial · `2658` · **importavel_com_alerta** — Produto 2658, sequência 6 (Rotulagem): nenhuma opção marcada como oficial (2 alternativa(s)). Rota oficial incompleta.
- [warning] Rotas · linha 93 · Rota Oficial · `2658` · **importavel_com_alerta** — Produto 2658, sequência 7 (Acond. Primário): nenhuma opção marcada como oficial (2 alternativa(s)). Rota oficial incompleta.
- [warning] Rotas · linha 98 · Rota Oficial · `2659` · **importavel_com_alerta** — Produto 2659, sequência 6 (Rotulagem): nenhuma opção marcada como oficial (2 alternativa(s)). Rota oficial incompleta.
- [warning] Rotas · linha 101 · Rota Oficial · `2659` · **importavel_com_alerta** — Produto 2659, sequência 7 (Acond. Primário): nenhuma opção marcada como oficial (1 alternativa(s)). Rota oficial incompleta.
- … e mais 28 no JSON.
### ETAPA_CONFLITO (10)
- [error] Rotas · linha 211 · role, considered · `3637` · **retido_para_analise** — Produto 3637, sequência 7, equipamento 'BPF5 02 - EMB - INJ UPPII': 2 linhas divergentes (papel oficial × alternativo). Nenhuma foi escolhida: retidas para análise.
- [error] Rotas · linha 513 · role, speed, considered · `9069` · **retido_para_analise** — Produto 9069, sequência 5, equipamento 'REVISORA EISAI 1 - REV - INJ UPPII': 2 linhas divergentes (papel oficial × alternativo). Nenhuma foi escolhida: retidas para análise.
- [error] Rotas · linha 520 · role, considered · `9070` · **retido_para_analise** — Produto 9070, sequência 5, equipamento 'REVISORA BOSCH 01 - REV - INJ UPPII': 2 linhas divergentes (papel oficial × alternativo). Nenhuma foi escolhida: retidas para análise.
- [error] Rotas · linha 599 · role, speed, considered · `900017` · **retido_para_analise** — Produto 900017, sequência 3, equipamento 'REVISORA EISAI 1 - REV - INJ UPPII': 2 linhas divergentes (papel oficial × alternativo). Nenhuma foi escolhida: retidas para análise.
- [error] Rotas · linha 638 · role · `2658` · **retido_para_analise** — Produto 2658, sequência 7, equipamento 'BP5 02 - EMB - INJ UPPII': 2 linhas divergentes (papel oficial × alternativo). Nenhuma foi escolhida: retidas para análise.
- [error] Rotas · linha 644 · role, considered · `2659` · **retido_para_analise** — Produto 2659, sequência 7, equipamento 'BPF5 02 - EMB - INJ UPPII': 2 linhas divergentes (papel oficial × alternativo). Nenhuma foi escolhida: retidas para análise.
- … e mais 4 no JSON.
### OEE_ACIMA_DE_100 (3)
- [warning] Equipamentos · linha 12 · OEE · `BOX - PES - COL/INJ UPPII` · **retido_para_analise** — OEE de 'BOX - PES - COL/INJ UPPII' = 102.9% (acima de 100%). Unidade da coluna: fraction. Valor mantido FORA da base até validação; nada foi reescalado.
- [warning] Equipamentos · linha 42 · OEE · `HOGNER L 01 - ESTR - INJ UPPII` · **retido_para_analise** — OEE de 'HOGNER L 01 - ESTR - INJ UPPII' = 127.3% (acima de 100%). Unidade da coluna: fraction. Valor mantido FORA da base até validação; nada foi reescalado.
- [warning] Equipamentos · linha 44 · OEE · `HOGNER L 06 - ESTR - INJ UPPII` · **retido_para_analise** — OEE de 'HOGNER L 06 - ESTR - INJ UPPII' = 128.9% (acima de 100%). Unidade da coluna: fraction. Valor mantido FORA da base até validação; nada foi reescalado.
### PRODUTO_CONFLITO (2)
- [error] Produtos · linha 170 · family · `9069` · **retido_para_analise** — Código 9069 aparece 2× com informações DIVERGENTES em: family. Nenhuma linha foi escolhida: retido para análise.
- [error] Produtos · linha 200 · family · `9074` · **retido_para_analise** — Código 9074 aparece 2× com informações DIVERGENTES em: family. Nenhuma linha foi escolhida: retido para análise.
### OEE_ZERO (2)
- [warning] Equipamentos · linha 8 · OEE · `ENCARTUCHADEIRA ECO 60` · **importavel_com_alerta** — OEE de 'ENCARTUCHADEIRA ECO 60' é ZERO informado: importável (não é valor ausente) e deve ser confirmado.
- [warning] Equipamentos · linha 10 · OEE · `MANIPULAÇÃO SUSPENSÃO` · **importavel_com_alerta** — OEE de 'MANIPULAÇÃO SUSPENSÃO' é ZERO informado: importável (não é valor ausente) e deve ser confirmado.
### ETAPA_DE_PRODUTO_RETIDO (2)
- [warning] Rotas · linha 510 · Codigo PA · `9069` · **retido_para_analise** — 13 etapa(s) do produto 9069 retidas porque o produto está em conflito na aba Produtos.
- [warning] Rotas · linha 549 · Codigo PA · `9074` · **retido_para_analise** — 9 etapa(s) do produto 9074 retidas porque o produto está em conflito na aba Produtos.
### EQUIPAMENTO_SEM_HORAS_DISPONIVEIS (1)
- [warning] Equipamentos · linha 16 · Horas Disp · `BPF5 01 - EMB - INJ UPPII` · **importavel_com_alerta** — Equipamento 'BPF5 01 - EMB - INJ UPPII' com horas disponíveis zero (sem capacidade no período).
### EQUIPAMENTO_SEM_HORAS_DE_DEBITO (1)
- [info] Equipamentos · linha 16 · Horas de Debito · `BPF5 01 - EMB - INJ UPPII` · **informativo** — Equipamento 'BPF5 01 - EMB - INJ UPPII' sem 'Horas de Débito' preenchida (tratada como não informada, não como zero).
### OEE_UNIDADE_DETECTADA (1)
- [info] Equipamentos · linha None · OEE · `` · **informativo** — Coluna OEE: unidade de origem = fraction (formato percentual do Excel (o valor é guardado como fração: 0,41 aparece como 41%)). Representação interna: fração de 0 a 1.
### ETAPA_DUPLICIDADE_IDENTICA (1)
- [warning] Rotas · linha 299 · Etapa · `4525` · **duplicidade_registrada** — Produto 4525, sequência 7, equipamento 'BP5 01 - EMB - INJ UPPII': 2 linhas idênticas. Aproveitada a linha 297.
### POSICAO_COM_ETAPAS_DIFERENTES (1)
- [warning] Rotas · linha 57 · Etapa · `1985` · **importavel_com_alerta** — Produto 1985, sequência 1: a mesma posição tem etapas diferentes ['Manip. Principal', 'Pesagem'].
### PRODUTO_DA_ROTA_NAO_CADASTRADO (1)
- [warning] Rotas · linha 511 · Codigo PA · `8300` · **importavel_com_alerta** — Produto 8300 ('HOSNIL 150MCG/ML SOL INJ  1ML  C/30 AMP') tem rota mas não está na aba Produtos. Nenhum cadastro foi criado automaticamente.