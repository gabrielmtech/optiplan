# Paridade V10 — modelo reconstruído, duas políticas de dados lado a lado

> **Referência: modelo do V10 RECONSTRUÍDO a partir dos valores salvos no arquivo; NÃO é um resultado resolvido pelo Excel/OpenSolver nem um resultado oficial da equipe.**

| | V10 'como está' | Normalizado |
|---|---|---|
| Objetivo (legado do V10) | 38.106.157,5 | 39.701.612,0 |
| Volume planejado (cx) | 3.812.091 | 3.838.682 |
| Unidades | 38.106.158 | 39.701.612 |
| Variáveis / restrições | 228 / 134 | 222 / 120 |

**DIVERGÊNCIA entre o V10 'como está' e o normalizado. Não é erro do motor: veja 'causas'. Nenhuma igualdade foi forçada.**

### Produtos com volume diferente
| Produto | V10 como está (cx) | Normalizado (cx) | Diferença |
|---|---|---|---|
| 9069 | 0 | 26.591 | 26.591 |

### Causas (classificação)
- **Diferença de dados**: linhas de demanda duplicadas (restrição por linha do V10 usa o mínimo, inclusive 0)
- **Diferença de dados**: variáveis x[p,r] duplicadas em Volume_Consolidado
- **Diferença de dados**: lotes em branco substituídos pelo lote da rota em AMBAS as políticas (não explica a diferença entre elas)

### Validação cruzada de solver
- as_is: ortools-cbc = 38.106.157,5 · highspy = 38.104.707,5 → concordam
- normalized: ortools-cbc = 39.701.612,0 · highspy = 39.700.162,0 → concordam

### Dados do V10 que o normalizador registrou
- [info] PRODUCT_CODE_TEXT: Códigos de produto não numéricos preservados como texto.
- [warning] LOT_BLANK_SUBSTITUTED: 8 variável(is) com lote em branco; usado o lote da rota (Rotas_Abertas).
- [warning] LOT_DIVERGENT: 110 variável(is) com lote diferente do lote da rota (mantido o lote da variável, como no V10).
- [warning] DUP_VARIABLE: 2 par(es) produto×rota duplicados em Volume_Consolidado.
- [warning] DUP_DEMAND_ROW: 2 produto(s) com mais de uma linha de demanda (16 linhas). No V10 a restrição é POR LINHA: o teto efetivo é o MÍNIMO das linhas.
- [warning] DEMAND_BLOCKED_BY_ZERO_ROW: 2 produto(s) têm produção bloqueada por uma linha duplicada de demanda 0 (demanda 'perdida': 27,179 caixas).
- [warning] EQUIPMENT_NO_CAPACITY: 2 equipamento(s) sem capacidade (OEE 0 ou sem turno): rotas por eles ficam sem produção.
- [info] ROUTE_SINGLE_STAGE: 25 rota(s) com UMA única etapa (16 produto(s)). Pode ser escopo parcial legítimo ou rota incompleta: validar com a equipe (nada foi alterado).