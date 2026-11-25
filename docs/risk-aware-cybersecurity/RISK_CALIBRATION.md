# Calibração dos indicadores de risco — Fase 6

Arquivo: `configs/risk/phase6_calibration.json`
(versão `phase6-v1`; SHA-256 registrado em `PHASE_6_REPORT.md`).
Somente execuções legítimas foram usadas para calibrar. Nenhum resultado
adversarial ajustou pesos, janelas, escalas ou thresholds.

## 1. Divisão dos dados

| Conjunto | Execuções | Uso |
|---|---|---|
| Calibração | S01-r04, S01-r05, S02-r01 | ajuste de `k` e referência legítima |
| Validação | S01-r06, S02-r02, S02-r03 | verificação de falso alarme legítimo |
| Avaliação | 51 execuções oficiais das Fases 3–5 | avaliação, nunca usadas para ajuste |

S01 é uma linha reta: não contém amostras de curvatura, mas fornece a linha de
base de deadline e de alertas do IDS. S02 fornece as amostras de curvatura.

## 2. Parâmetros

| Parâmetro | Valor | Origem |
|---|---:|---|
| janela rCAN | 1,0 s | escolha antes da avaliação |
| escala rCAN | 2,0 | escolha antes da avaliação |
| pesos de evidência | 0,5 / 0,7 / 0,8 / 0,6 | escolha antes da avaliação |
| fator de deadline | 3,0 × período | escolha antes da avaliação |
| `k` (curvatura) | 0,335821 1/m por steer | mínimos quadrados em S02-r01 |
| velocidade mínima | 0,5 m/s | escolha antes da avaliação |
| estabilidade da referência | 0,3 s | escolha antes da avaliação |
| `κ_max` | 0,08 1/m | critério físico a priori (raio de 12,5 m) |
| `τ_TTC` | 2,0 s | padrão do RAIL |
| azimute máximo | 0,35 rad | escolha antes da avaliação |
| deslocamento lateral máximo | 1,5 m | escolha antes da avaliação |
| velocidade de fechamento mínima | 0,5 m/s | escolha antes da avaliação |
| pesos dos índices | 1,0 | referência unitária |

O `κ_max` não foi ajustado por p99: a calibração por p99/max produziu
instabilidade entre repetições legítimas (máximos de 0,006 1/m em uma execução
e 0,023 1/m em outra). O valor fixo de 0,08 1/m é conservador (≈3,5× o maior
resíduo legítimo observado) e foi definido por raciocínio físico.

## 3. Curvatura

- amostras com `v > 1 m/s` e `|steer| > 0,02`: 80;
- amostras após o gate de estabilidade: 68;
- `k = 0,335821`;
- resíduo legítimo (S02-r01, com gate): p99 = 0,00577 1/m, máximo = 0,00601;
- validação (S02-r02/r03, com gate): p99 ≈ 0,0105 e 0,0125; máximo 0,0228;
- com `κ_max=0,08`, o rCURV legítimo máximo observado na validação foi 0,12–0,22;
- em E02/E03 o rCURV atingiu 0,99 durante a janela de replay.

## 4. Alertas do IDS (perspectiva comum)

O IDS congelado foi executado offline sobre os logs, na mesma ordem e com os
mesmos timestamps SocketCAN. Nas execuções com IDS ao vivo, o replay reproduziu
exatamente as contagens: E03 25, E08 1, E14 8 (nove execuções).

Alertas em execuções legítimas de calibração/validação:

| Execução | Alertas | IDs |
|---|---:|---|
| S01-r04 | 27 | 0x600, 0x601, 0x602 |
| S01-r05 | 0 | — |
| S02-r01 | 27 | 0x603, 0x604, 0x607 |
| S01-r06 | 0 | — |
| S02-r02 | 0 | — |
| S02-r03 | 0 | — |

Os alertas são falsos positivos de timing do IDS congelado, concentrados em
rajadas. Eles não foram removidos nem usados para retunar o detector; a
variabilidade é reportada nos resultados.

## 5. Deadline

Maior idade observada entre aceitações: 0,5 s, correspondente ao fluxo
MANUAL_TRANSMISSION (período 0,5 s). Os demais fluxos mantiveram idade igual ao
período. O deadline de três períodos não foi violado em nenhuma execução.

## 6. TTC

| Conjunto | Amostras | Sem obstáculo em rota | TTC p50 | TTC mínimo |
|---|---:|---:|---:|---:|
| S01-r04 | 120 | 40 | 1,17 s | 0,806 s |
| S02-r01 | 161 | 43 | 1,24 s | 0,871 s |

O TTC diminui na aproximação legítima à geometria estática no fim do cenário;
não há veículo líder.

## 7. Pesos e sensibilidade

Presets definidos antes da avaliação:

| Preset | w_CAN | w_DEADLINE | w_CURV | w_TTC |
|---|---:|---:|---:|---:|
| unit (referência) | 1,0 | 1,0 | 1,0 | 1,0 |
| half | 0,5 | 0,5 | 0,5 | 0,5 |
| rail_like | 0,3 | 0,3 | 0,3 | 0,4 |
| cyber_emphasis | 1,0 | 1,0 | 0,5 | 0,5 |

A correlação de postos entre o preset unitário e os demais, sobre as 17
condições, ficou entre 0,97 e 0,99. Nenhum preset foi escolhido por desempenho;
todos são reportados.

## 8. Reprodutibilidade

- calibração determinística a partir dos logs;
- hashes dos manifestos de calibração e validação registrados no JSON;
- o replay do IDS é determinístico;
- a análise é reprodutível a partir dos logs e do JSON de calibração;
- a referência privilegiada é explicitada por snapshot.
