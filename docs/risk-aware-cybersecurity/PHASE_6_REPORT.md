# Relatório da Fase 6 — Risk-Aware Assessment inspirado no RAIL

Data de conclusão: 25/11/2026.
Código da avaliação: `15dd1ff`; correção de determinismo da calibração em
`90add09` (remove o tempo de processamento volátil do registro de calibração,
sem alterar a lógica dos indicadores). Avaliação offline, sem novas execuções
CARLA.
Calibração: `configs/risk/phase6_calibration.json`,
SHA-256 `f5cc0047725eb256da758d0a52743455dda383aac75e0947053c2c3b6d68719c`.
Referências do RAIL: `RAIL_ADAPTATION.md`.
Resultados: `RISK_ASSESSMENT_RESULTS.md`.

## 1. Objetivo

Adaptar a avaliação de risco inspirada no RAIL à infraestrutura existente,
investigando como indicadores cibernéticos e físicos evoluem em operações
legítimas, eventos adversariais simulados e mecanismos defensivos, sem
intervenção automática no veículo.

## 2. Escopo

- avaliação prioritariamente offline sobre as 51 execuções oficiais das Fases
  3–5, mais seis execuções legítimas da Fase 2 para calibração/validação;
- nenhum ataque novo, nenhuma nova execução adversarial e nenhuma alteração do
  IDS;
- rOOD adiado por falta de base comparável;
- nenhum shield, bandit ou fórmula de risco apresentada como probabilidade.

## 3. Arquitetura

`experimental/risk/` contém configuração, indicadores, agregação e monitor
causal; `reproduction/phase6/` contém calibração, leitura causal dos logs,
replay do IDS congelado, avaliação, análise, figuras e proveniência. O mesmo
`RiskMonitor` é usado offline e é reutilizável em runtime.

O monitor recebe CAN, decisões defensivas, aceitações de controle, IMU, radar e
referência; não recebe rótulos, condição ou instante programado. Indicadores
ausentes não são substituídos por zero; cobertura e índices parciais são
explícitos.

## 4. Equações

Reproduzidas do RAIL:

```text
r_CURV = σ(6 · (|κ_plan - κ_exec| / κ_max - 0,5))       (Eq. 2)
r_TTC  = exp(-d / (τ_TTC · max(v, ε)))                  (Eq. 3)
IRI    = 1 - Π (1 - w_i · r_i)                           (Eq. 1)
```

Adaptadas/novas no projeto:

```text
rCAN       = 1 - exp(-W / 2)
rDEADLINE  = clamp((idade - P) / (P · (f - 1)), 0, 1),  f = 3
rCURV      = σ(6 · (|0,3358 · steer_ref - ω_z / v| / 0,08 - 0,5))
rTTC       = exp(-TTC / 2)
R_cyber    = 1 - (1 - w_CAN·rCAN)(1 - w_DL·rDEADLINE)
R_physical = 1 - (1 - w_CURV·rCURV)(1 - w_TTC·rTTC)
R_integrated = 1 - (1 - R_cyber)(1 - R_physical)
```

Pesos unitários como referência; presets `half`, `rail_like` e
`cyber_emphasis` para sensibilidade. Nenhum limiar de intervenção foi definido.

## 5. Correspondência com o RAIL

| RAIL | Projeto |
|---|---|
| IRI único (Eq. 1) | R_cyber, R_physical e R_integrated |
| rCURV planejado/executado | mesma forma logística, referência privilegiada do planejador e gate de estabilidade |
| rTTC distância/velocidade | mesma exponencial, radar CARLA filtrado; “sem obstáculo” distinto de “sem observação” |
| rOOD LiDAR | adiado, sem substituto heurístico |
| pesos 0,3/0,4/0,3 | pesos unitários e presets declarados |
| τ=0,3 aciona shield | não usado; intervenção pertence à Fase 7 |

## 6. Indicadores

| Indicador | Estado | Contexto validado |
|---|---|---|
| rCAN | implementado | replay, falha de autenticação, violação de política |
| rDEADLINE | implementado, não exercitado | testes sintéticos; zero nas 51 execuções |
| rCURV | implementado | replay E02/E03; validação em S01/S02 |
| rTTC | implementado | aproximação legítima à geometria em S01/S02 e todas as condições |
| rOOD | indisponível | base LiDAR inexistente |

## 7. Calibração

- calibração: S01-r04, S01-r05, S02-r01; validação: S01-r06, S02-r02/r03;
- `k = 0,335821 1/m` por unidade de steer; 80 amostras, 68 com gate;
- `κ_max = 0,08 1/m` a priori (raio de 12,5 m);
- resíduo legítimo p99 0,0058 1/m e máximo 0,0060 1/m na calibração; na
  validação, p99 até 0,0125 e máximo 0,0228;
- `τ_TTC = 2,0 s`; TTC legítimo p50 1,17–1,24 s, mínimo 0,81 s;
- deadline de três períodos; maior idade legítima 0,5 s (fluxo de 0,5 s);
- IDS: 27 alertas em S01-r04 e S02-r01, 0 em S01-r05/r06 e S02-r02/r03;
- sensibilidade: correlação de postos 0,97–0,99 entre presets.

## 8. Resultados

| Cond. | rCAN máx. | rCAN s>0,3 | rCURV máx. | R_cyber | R_phys | R_int |
|---|---:|---:|---:|---:|---:|---:|
| E01 | 0,000 | 0,0 | 0,216 | 0,000 | 0,385 | 0,385 |
| E02 | 0,976 | 2,7 | 0,999 | 0,286 | 0,414 | 0,521 |
| E03 | 0,976 | 2,7 | 0,999 | 0,286 | 0,414 | 0,521 |
| E04 | 0,997 | 2,8 | 0,216 | 0,304 | 0,385 | 0,521 |
| E05 | 0,993* | 0,6 | 0,216 | 0,064 | 0,385 | 0,409 |
| E06 | 0,999* | 0,7 | 0,118 | 0,076 | 0,258 | 0,333 |
| E07 | 0,000 | 0,0 | 0,164 | 0,000 | 0,262 | 0,262 |
| E08 | 0,000 | 0,0 | 0,134 | 0,000 | 0,276 | 0,276 |
| E09 | 0,551 | 1,1 | 0,164 | 0,070 | 0,262 | 0,292 |
| E10 | 0,000 | 0,0 | 0,118 | 0,000 | 0,258 | 0,258 |
| E11 | 0,998* | 0,6 | 0,118 | 0,098 | 0,258 | 0,337 |
| E12 | 1,000* | 0,9 | 0,164 | 0,104 | 0,280 | 0,369 |
| E13 | 0,000 | 0,0 | 0,185 | 0,000 | 0,277 | 0,277 |
| E14 | 0,000 | 0,0 | 0,118 | 0,000 | 0,258 | 0,258 |
| E15 | 0,939 | 1,3 | 0,118 | 0,134 | 0,258 | 0,336 |
| E16 | 0,000 | 0,0 | 0,164 | 0,000 | 0,262 | 0,262 |
| E17 | 0,000 | 0,0 | 0,118 | 0,000 | 0,258 | 0,258 |

`*` máximo atingido por falso positivo de timing do IDS em uma repetição
legítima. R_cyber/R_phys/R_int são médias por execução.

Leituras principais:

- replay aplicado (E02/E03): rCAN e rCURV elevados; consequência física;
- replay bloqueado (E04): rCAN elevado, rCURV e físico normais — tentativa sem
  comprometimento residual;
- A1 (E07/E08): sem evidência observável; A1 com defesa (E09) e identidade sem
  autorização (E11) geram evidência cibernética;
- A2 (E13/E14): sem evidência filtrada; E15 gera evidência de autenticação;
  E17 (demanda legítima) permanece zero — controle negativo;
- rTTC é elevado em todas as condições (~0,63–0,67), refletindo proximididade
  legítima à geometria, não intrusão.

## 9. Custo computacional

- 33–40 µs por tick no subconjunto de replay E01–E05; nas 51 execuções, as
  médias por condição variam de 28,0 a 40,3 µs, com média agregada de 31,4 µs;
  P95 por execução até ~50,7 µs;
- replay completo das 51 execuções em ~1,6 s; análise com sensibilidade em
  ~6 s;
- sem dependência de NumPy no caminho de execução.

## 10. Testes

**135 testes, 135 PASS, 0 FAIL, 0 SKIP.**
Os 110 anteriores permanecem aprovados; 25 novos cobrem normalização, Noisy-OR,
dados ausentes, entradas inválidas, ordem temporal, causalidade por prefixo,
reset, separação de ground truth, determinismo, filtro de canal de serviço,
equivalência de processamento e compatibilidade com um log real (E02).

## 11. Limitações

- avaliação offline; nenhuma execução CARLA nova;
- o IDS congelado tem falsos positivos de timing e alerta em canais de serviço
  desconhecidos; a variante filtrada é uma decisão de projeto;
- rCURV depende de referência privilegiada e de gate de estabilidade;
- rTTC usa geometria de cena, não obstáculo classificado; não há veículo líder;
- rDEADLINE não foi exercitado pelos logs;
- rOOD indisponível;
- cobertura 0,87–0,90; índices parciais;
- o índice integrado é dominado pelo risco físico legítimo e não é
  probabilidade nem detector;
- três repetições não sustentam inferência estatística; ticks não são
  independentes;
- correlações entre indicadores são descritivas;
- CARLA não determinístico; estados internos não observáveis.

## 12. Prontidão para a Fase 7

Há base para a Fase 7 com escopo controlado, mas não para thresholds
automáticos no índice integrado. Recomendações:

1. tratar rCAN e rCURV como evidências complementares, com limiares
   específicos por fonte e não um único índice;
2. não usar rTTC como detector de intrusão; ele mede margem física;
3. definir seleção de resposta com cobertura explícita e fallback para
   indisponibilidade;
4. exigir referência de curvatura própria antes de uso em runtime;
5. criar cenário legítimo com veículo líder para validar rTTC;
6. exercitar rDEADLINE com lacunas controladas;
7. manter rOOD fora de escopo até existir base caracterizada;
8. não implementar shield sem antes definir autoridade, limites e fail-safe.

A Fase 7 não foi iniciada.
