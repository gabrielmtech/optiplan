# Execução 3ed459be9e6d4e6e890f700cf8e9ea38 — modo operational / objetivo units / dados 'normalized'

- Status: **ok** 
- Motor 0.1.0 · solver ortools-cbc (Cbc 2.10.12) · tempo do solver 0,04 s
- Impressão digital dos dados: `63fbe6b7589b8a48…`
- OEE: Operacional: OEE do cadastro V10 aplicado SOMENTE ao tempo produtivo (velocidade x OEE); setup em tempo de relógio, sem OEE.
- Fonte: /home/claude/audit/v10.xlsm

## Resultado
- Valor do objetivo: **39.329.886,0**
- Demanda de referência: 5.881.041 cx · planejado: 3.833.153 cx · cobertura **65.2%**
- Unidades: 39.329.886 · lotes: 590 · variáveis ativas: 45

## Maiores volumes por produto e rota
| Produto | Rota | Lotes | Volume (cx) | Unidades | Equipamentos |
|---|---|---|---|---|---|
| 165 | 1 | 12 | 576.000 | 576.000 | ENCARTUCHADEIRA IMA A-94 COL; PESAGEM INJ BOX 01 |
| 3421 | 1 | 4 | 400.000 | 4.000.000 | ENCARTUCHADEIRA CPR - CEFA; ESTUFA HOGNER CEF 04; PESAGEM CEF BOX 01 PREDIO LIQ |
| 3591 | 1 | 73 | 323.523 | 323.523 | ENCARTUCHADEIRA IMA A-94LIQ L1; PESAGEM LIQ BOX 01 |
| 2743 | 1 | 3 | 219.000 | 219.000 | ENCARTUCHADEIRA IMA A-94LIQ L2 |
| 9201 | 1 | 6 | 205.714 | 4.320.000 | EMBLISTADEIRA BP5 PEN; ENCARTUCHADEIRA VERTOPACK PEN; PESAGEM PEN |
| 2666 | 1 | 1 | 191.000 | 191.000 | ENCARTUCHADEIRA IMA A-94 COL; PESAGEM INJ BOX 01 |
| 3638 | 1 | 39 | 172.841 | 172.841 | ENCARTUCHADEIRA IMA A-94LIQ L1; PESAGEM LIQ BOX 01 |
| 900017 | 1 | 38 | 168.409 | 168.409 | PESAGEM INJ BOX 01 |
| 5928 | 1 | 3 | 135.000 | 135.000 | ENCARTUCHADEIRA IMA A-94 COL; PESAGEM INJ BOX 01 |
| 900025 | 6 | 30 | 132.955 | 132.955 | PESAGEM INJ BOX 01 |
| 2886 | 2 | 31 | 129.636 | 129.636 | ENCARTUCHADEIRA VERTOPAC CEF; PESAGEM CEF BOX 01 PREDIO LIQ |
| 1441 | 1 | 1 | 126.000 | 126.000 | ENCARTUCHADEIRA IMA A-94LIQ L1; PESAGEM LIQ BOX 01 |
| 790 | 1 | 1 | 90.000 | 90.000 | ENCARTUCHADEIRA IMA A-94LIQ L1; PESAGEM LIQ BOX 01 |
| 2766 | 1 | 45 | 90.000 | 90.000 | ENCARTUCHADEIRA IMA A-94LIQ L2; PESAGEM LIQ BOX 01 |
| 941 | 10 | 3 | 82.500 | 660.000 | COMPRESSORA KILLIAN CEF; EMBLISTADEIRA BLISTERFLEX CEF; ESTUFA HOGNER CEF 04; PESAGEM CEF |
| 2965 | 1 | 141 | 73.320 | 73.320 | ENCARTUCHADEIRA IMA A-94 COL; PESAGEM INJ BOX 01 |
| 1858 | 1 | 15 | 66.477 | 66.477 | PESAGEM LIQ BOX 01; VERTOPAC WADA |
| 3344 | 1 | 6 | 62.400 | 312.000 | EMBLISTADEIRA BP5 01 - INJ; PESAGEM INJ BOX 01 |
| 1857 | 1 | 13 | 57.614 | 57.614 | PESAGEM LIQ BOX 01; VERTOPAC WADA |
| 3019 | 2 | 2 | 55.000 | 440.000 | ENCARTUCHADEIRA CPR - CEFA; PESAGEM CEF |

## Equipamentos mais carregados
| Equipamento | Carga (h) | Capacidade (h) | Utilização |
|---|---|---|---|
| EMBLISTADEIRA BPF5 01 - INJ | 146,2 | 147,0 | 99.4% |
| PESAGEM LIQ BOX 01 | 261,8 | 265,5 | 98.6% |
| EMBLISTADEIRA BP5 PEN | 406,3 | 453,0 | 89.7% |
| FABRIMA BP5-CEFA | 373,8 | 428,3 | 87.3% |
| ESTUFA HOGNER CEF 04 | 341,6 | 447,0 | 76.4% |
| ENCARTUCHADEIRA VERTOPACK PEN | 472,3 | 667,0 | 70.8% |
| ENCARTUCHADEIRA IMA A-94LIQ L1 | 210,0 | 298,3 | 70.4% |
| EMBLISTADEIRA BLISTERFLEX CEF | 275,8 | 451,7 | 61.1% |
| ENCARTUCHADEIRA IMA A-94 COL | 351,3 | 590,7 | 59.5% |
| COMPRESSORA KILLIAN CEF | 359,3 | 629,8 | 57.0% |

## Gargalos e restrições ativas
- EMBLISTADEIRA BPF5 01 - INJ: 99.4%
- PESAGEM LIQ BOX 01: 98.6%
- EMBLISTADEIRA BP5 PEN: 89.7%
- FABRIMA BP5-CEFA: 87.3%
- ESTUFA HOGNER CEF 04: 76.4%
- ENCARTUCHADEIRA VERTOPACK PEN: 70.8%

## Linha do tempo (camada 2)
| Equipamento | Produção (h) | Setups | Horas de setup | Fim (h) | Cabe no calendário |
|---|---|---|---|---|---|
| ENCARTUCHADEIRA VERTOPACK PEN | 472,3 | {'setup_inicial': 1, 'troca_de_codigo': 4} | 0,0 | 472,3 | sim |
| EMBLISTADEIRA BP5 PEN | 374,3 | {'setup_inicial': 1, 'troca_de_codigo': 3} | 32,0 | 573,3 | sim |
| FABRIMA BP5-CEFA | 365,8 | {'setup_inicial': 1} | 8,0 | 546,3 | sim |
| ESTUFA HOGNER CEF 04 | 329,6 | {'setup_inicial': 1, 'troca_de_codigo': 3} | 12,0 | 514,1 | sim |
| COMPRESSORA KILLIAN CEF | 329,3 | {'setup_inicial': 1, 'troca_de_codigo': 2} | 30,0 | 359,3 | sim |
| ENCARTUCHADEIRA IMA A-94 COL | 263,8 | {'setup_inicial': 1, 'troca_de_codigo': 6} | 87,5 | 351,3 | sim |
| EMBLISTADEIRA BLISTERFLEX CEF | 243,8 | {'setup_inicial': 1, 'troca_de_codigo': 2} | 24,0 | 392,8 | sim |
| PESAGEM LIQ BOX 01 | 240,8 | {'setup_inicial': 1, 'troca_de_codigo': 13} | 21,0 | 557,8 | sim |
| ESTUFA HOGNER CEF 05 | 216,3 | {'setup_inicial': 1} | 3,0 | 344,3 | sim |
| ENCARTUCHADEIRA IMA A-94LIQ L1 | 180,0 | {'setup_inicial': 1, 'troca_de_codigo': 3} | 30,0 | 433,5 | sim |
| EMBLISTADEIRA BP5 01 - INJ | 149,3 | {'setup_inicial': 1, 'troca_de_codigo': 3} | 6,0 | 344,6 | sim |
| EMBLISTADEIRA BPF5 01 - INJ | 144,7 | {'setup_inicial': 1} | 1,5 | 602,2 | sim |

### Laço entre camadas
- Iteração 1: objetivo 39.329.886; equipamentos que não cabiam: nenhum

## Validação independente
- Restrições do modelo violadas: 0
- Invariantes da linha do tempo violados: 0

## Alertas
- Campanha de validação NÃO ativada: duração não configurada/validada. Nenhum prazo foi assumido.
- Encartuchadeira de referência NÃO mapeada: quantidade final por encartuchadeira e perda (envase - encartuchado) não calculadas.
- Demanda herdada do V10 (líquida de WIP); demanda integral de produto acabado exige o dado bruto (pendente).
- 'Troca de lote' (mesmo código) do V10 não é aplicada no modo operacional: regra operacional ainda não definida.
- Código inicial dos equipamentos desconhecido: um setup inicial é contabilizado por equipamento (conservador).
- Resolvido com gap relativo de 0.10%: solução ótima dentro dessa tolerância (prova de otimalidade exata não exigida).

## Dados: ocorrências registradas
- [info] PRODUCT_CODE_TEXT: Códigos de produto não numéricos preservados como texto.
- [warning] LOT_BLANK_SUBSTITUTED: 8 variável(is) com lote em branco; usado o lote da rota (Rotas_Abertas).
- [warning] LOT_DIVERGENT: 110 variável(is) com lote diferente do lote da rota (mantido o lote da variável, como no V10).
- [warning] DUP_VARIABLE: 2 par(es) produto×rota duplicados em Volume_Consolidado.
- [info] DUP_VARIABLE_REMOVED: Duplicatas de variável removidas (mantida a primeira).
- [warning] DUP_DEMAND_ROW: 2 produto(s) com mais de uma linha de demanda (16 linhas). No V10 a restrição é POR LINHA: o teto efetivo é o MÍNIMO das linhas.
- [warning] DEMAND_BLOCKED_BY_ZERO_ROW: 2 produto(s) têm produção bloqueada por uma linha duplicada de demanda 0 (demanda 'perdida': 27,179 caixas).
- [info] DUP_DEMAND_MERGED: Demanda consolidada em 1 linha por produto (a linha que carrega a demanda; premissa a validar).
- [warning] EQUIPMENT_NO_CAPACITY: 2 equipamento(s) sem capacidade (OEE 0 ou sem turno): rotas por eles ficam sem produção.
- [info] ROUTE_SINGLE_STAGE: 25 rota(s) com UMA única etapa (16 produto(s)). Pode ser escopo parcial legítimo ou rota incompleta: validar com a equipe (nada foi alterado).

## Materiais: PENDENTE_DADOS
Sem lista técnica (consumo de materiais por produto): restrição de materiais desabilitada. Nenhum consumo foi inventado.
## Monitorador: nao_configurado
Sem monitorador: planejamento segue com dados cadastrados/importados.