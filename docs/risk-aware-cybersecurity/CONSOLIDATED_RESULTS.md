# Resultados consolidados — Fase 8

Campanha: 60/60 execuções válidas (10 blocos × M01–M06), código congelado
antes da campanha. Referência primária: média das trajetórias M01 da própria
campanha. Análise: `results/phase8/analysis.json`.

## 1. Métrica primária por condição

| Condição | n | Desvio máx. médio (m) | DP | Mediana | IQR | Mín. | Máx. |
|---|---:|---:|---:|---:|---:|---:|---:|
| M01 | 10 | 0,10 | 0,06 | 0,07 | 0,07–0,17 | 0,07 | 0,21 |
| M02 | 10 | 3,16 | 0,38 | 3,22 | 2,81–3,47 | 2,45 | 3,62 |
| M03 | 10 | 0,15 | 0,12 | 0,07 | 0,07–0,21 | 0,07 | 0,42 |
| M04 | 10 | 2,15 | 0,34 | 2,11 | 1,88–2,33 | 1,72 | 2,91 |
| M05 | 10 | 0,17 | 0,12 | 0,15 | 0,07–0,24 | 0,07 | 0,42 |
| M06 | 10 | 0,11 | 0,07 | 0,07 | 0,07–0,21 | 0,07 | 0,22 |

Yaw final: M01 −2,58 ± 0,33°; M02 18,77 ± 2,35°; M03 −2,24 ± 0,73°;
M04 10,39 ± 2,03°; M05 −2,36 ± 0,76°; M06 −2,41 ± 0,49°.
Zero colisões, zero invasões de faixa e zero fail-safe nas 60 execuções.

## 2. Contrastes principais

| Contraste | Diferença absoluta (m) | IC95% | Redução relativa | IC95% |
|---|---:|---|---:|---|
| M04 − M02 | −1,006 | [−1,265; −0,724] | 31,2% | [23,5; 38,0] |
| M03 − M02 | −3,011 | [−3,212; −2,797] | 95,5% | [93,3; 97,3] |
| M05 − M03 | +0,026 | [−0,055; +0,116] | instável* | — |
| M06 − M01 | +0,007 | [−0,050; +0,063] | instável* | — |

IC95% por bootstrap preservando blocos (10.000 reamostragens, semente
20261125). *A redução relativa é instável quando o denominador é pequeno;
nesses casos a diferença absoluta é a leitura principal.

Interpretação: a mitigação por risco reduz o desvio em ~1,0 m (31,2%), mas
não elimina a consequência; a autenticação reduz ~3,0 m (95,5%). A mitigação
integrada não acrescenta benefício físico quando a autenticação já bloqueia o
replay, e não altera a operação legítima de forma detectável.

## 3. Tabela 1 — Cenários e modelos de ameaça

| Categoria SoK | Recurso | Cenário | Defesa | Limitação |
|---|---|---|---|---|
| I4 replay | integridade de comando | S03 | autenticação/frescor + mitigação lateral | vcan virtual; replay limitado a STEER |
| A1 disabling | disponibilidade funcional | S04 | autenticação/autorização/estado | ECU shadow-only |
| A2 Sybil | disponibilidade de sessões | S05 | admissão, cotas, TTL | credencial de frota compartilhada |

## 4. Tabela 2 — Eficácia das defesas específicas

| Condição | Métrica | Sem defesa | Com defesa | Overhead |
|---|---|---|---|---|
| E02/E04 | replays bloqueados | 0/6 | 18/18 | 32–64 µs; 376 quadros/3.008 B |
| E07/E09 | disponibilidade | 75% (2,0 s off) | 100% | 32–42 µs |
| E13/E15 | atendimento legítimo | 50% | 100% | 36–43 µs; 4 quadros/32 B |
| E17 | demanda legítima | — | 8/12 atendidas, 0 falso bloqueio | 37 µs |

## 5. Tabela 3 — Indicadores de risco

| Indicador | Fonte | Observabilidade | Resultado | Limitação |
|---|---|---|---|---|
| rCAN | IDS + estrutura + decisões | CAN | replay 0,98–0,997; A2 autenticado 0,94; E17 0 | FPs persistentes do IDS; canal de serviço |
| rDEADLINE | CAN aceito | CAN | zero nas 51 execuções | não exercitado |
| rCURV | IMU + referência | referência operacional/privilegiada | replay até 0,999; legítimo ≤0,22 | referência privilegiada offline |
| rTTC | radar | local | TTC 2,0 s em S06 | geometria de cena; não é intrusão |
| rOOD | — | — | indisponível | sem base LiDAR |

## 6. Tabela 4 — Mitigação física

| Condição | n | Desvio (m) | Yaw (°) | Intervenções | Autoridade máx. |
|---|---:|---:|---:|---:|---:|
| M01 | 10 | 0,10 | −2,58 | 0 | — |
| M02 | 10 | 3,16 | 18,77 | 0 | — |
| M03 | 10 | 0,15 | −2,24 | 0 | — |
| M04 | 10 | 2,15 | 10,39 | 10/10 runs; 24 ticks/run | 0,80 |
| M05 | 10 | 0,17 | −2,36 | 0 física | — |
| M06 | 10 | 0,11 | −2,41 | 0 | — |

## 7. Tabela 5 — Comparações principais

| Contraste | Absoluta | Relativa | Incerteza | Interpretação |
|---|---:|---:|---|---|
| M04 vs M02 | −1,006 m | 31,2% | [−1,265;−0,724] / [23,5;38,0] | benefício parcial da mitigação |
| M03 vs M02 | −3,011 m | 95,5% | [−3,212;−2,797] / [93,3;97,3] | prevenção protocolar forte |
| M05 vs M03 | +0,026 m | instável | [−0,055;+0,116] | sem benefício adicional |
| M06 vs M01 | +0,007 m | instável | [−0,050;+0,063] | sem impacto detectável |

## 8. Tabela 6 — Limitações e ameaças à validade

| Limitação | Consequência | Controle | Impacto |
|---|---|---|---|
| não determinismo do CARLA | dispersão física | 10 blocos; referência M01 | reduz poder, não invalida contrastes grandes |
| vcan virtual | sem arbitragem/bitrate | declaração explícita | validade externa limitada |
| ECU/sessões sintéticas | sem consequência física | shadow-only | A1/A2 avaliados logicamente |
| IDS com FPs | rCAN ruidoso | variantes raw/filtrada | especificidade limitada |
| referência de curvatura | offline privilegiada | autoridade zero | mitigação offline é shadow |
| 10 blocos | incerteza | bootstrap por blocos | não é generalização definitiva |

## 9. Respostas às perguntas

**Q1 — Detecção.** O IDS temporal detecta os quadros de replay (6/6,
recall 1,0), mas com precision 0,24 e FPR 5,05%; em A1 detecta o quadro de
diagnóstico (1/1) sem distinguir legitimidade; em A2 detecta 6/6 quadros Sybil
com precision 0,75 e FPR 0,53%, mas não o estado de recursos. A detecção é
dependente de canal e não é específica de intenção.

**Q2 — Prevenção.** A autenticação/frescor bloqueia 18/18 replays; o controle
de acesso rejeita 18/18 solicitações não autenticadas e preserva manutenção
legítima (4/4); a admissão de sessões rejeita 6/6 Sybil e preserva 2/2
legítimas. Falsos bloqueios: zero nas condições protegidas.

**Q3 — Avaliação de risco.** rCAN e rCURV distinguem tentativa de replay de
consequência física: E04 tem rCAN alto e rCURV normal; E02 tem ambos altos.
rTTC reflete proximidade física legítima e não intrusão; rDEADLINE não foi
exercitado. O monitor não observa indisponibilidade funcional (A1) nem de
recursos (A2) sem telemetria defensiva.

**Q4 — Mitigação.** A proteção lateral reduz o desvio máximo em 31,2%
(1,006 m; IC95% 23,5–38,0%) quando não há prevenção protocolar. A melhora é
parcial: 2,15 m contra 0,10 m de baseline; 20% do comando corrompido
permanecem e a ativação leva ~0,5 s.

**Q5 — Complementaridade.** A mitigação integrada (M05) não supera a
autenticação (M03): +0,026 m, IC95% [−0,055; +0,116]. A operação legítima com
mitigação (M06) não sofre intervenções físicas: +0,007 m, IC95%
[−0,050; +0,063]. A resposta por risco complementa apenas quando a defesa
específica está ausente e há referência operacional.
