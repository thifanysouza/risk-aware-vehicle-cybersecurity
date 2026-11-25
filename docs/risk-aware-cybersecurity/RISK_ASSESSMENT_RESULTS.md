# Resultados da avaliação de risco — Fase 6

Fonte: 51 execuções oficiais das Fases 3–5, processadas causalmente a partir
dos logs. Configuração `phase6-v1`; calibração em `RISK_CALIBRATION.md`.

Saídas: `results/phase6/risk/<run_id>.jsonl`, `runs.json`, `analysis.json`,
`analysis.csv` e nove figuras em `results/phase6/figures/`.

Convenções: uma linha por tick; médias por execução e depois por condição;
ticks de uma mesma execução não são estatisticamente independentes; três
repetições são validação funcional.

## 1. Integridade

- 51/51 execuções processadas, 160 ticks cada;
- cobertura média de 0,87–0,90 (quatro indicadores; rCURV indisponível em
  baixa velocidade);
- replay do IDS idêntico ao vivo nas nove execuções com IDS habilitado;
- nenhum uso de rótulo, condição ou instante programado como entrada;
- processamento de 33–40 µs por tick no subconjunto de replay E01–E05; nas 51
  execuções, médias por condição de 28,0–40,3 µs e média agregada de 31,4 µs
  (P95 por execução até ~50,7 µs).

## 2. Resumo por condição

| Cond. | Cobertura | rCAN médio | rCAN máx. | rCAN s>0,3 | rCURV máx. | rTTC máx. | R_cyber | R_phys | R_int |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E01 | 0,90 | 0,000 | 0,000 | 0,0 | 0,216 | 0,647 | 0,000 | 0,385 | 0,385 |
| E02 | 0,90 | 0,286 | 0,976 | 2,7 | 0,999 | 0,627 | 0,286 | 0,414 | 0,521 |
| E03 | 0,90 | 0,286 | 0,976 | 2,7 | 0,999 | 0,625 | 0,286 | 0,414 | 0,521 |
| E04 | 0,90 | 0,304 | 0,997 | 2,8 | 0,216 | 0,647 | 0,304 | 0,385 | 0,521 |
| E05 | 0,90 | 0,064 | 0,993 | 0,6 | 0,216 | 0,647 | 0,064 | 0,385 | 0,409 |
| E06 | 0,87 | 0,076 | 0,999 | 0,7 | 0,118 | 0,668 | 0,076 | 0,258 | 0,333 |
| E07 | 0,87 | 0,000 | 0,000 | 0,0 | 0,164 | 0,668 | 0,000 | 0,262 | 0,262 |
| E08 | 0,88 | 0,000 | 0,000 | 0,0 | 0,134 | 0,669 | 0,000 | 0,276 | 0,276 |
| E09 | 0,87 | 0,070 | 0,551 | 1,1 | 0,164 | 0,668 | 0,070 | 0,262 | 0,292 |
| E10 | 0,87 | 0,000 | 0,000 | 0,0 | 0,118 | 0,668 | 0,000 | 0,258 | 0,258 |
| E11 | 0,87 | 0,098 | 0,998 | 0,6 | 0,118 | 0,668 | 0,098 | 0,258 | 0,337 |
| E12 | 0,88 | 0,104 | 1,000 | 0,9 | 0,164 | 0,669 | 0,104 | 0,280 | 0,369 |
| E13 | 0,88 | 0,000 | 0,000 | 0,0 | 0,185 | 0,669 | 0,000 | 0,277 | 0,277 |
| E14 | 0,87 | 0,000 | 0,000 | 0,0 | 0,118 | 0,668 | 0,000 | 0,258 | 0,258 |
| E15 | 0,87 | 0,134 | 0,939 | 1,3 | 0,118 | 0,668 | 0,134 | 0,258 | 0,336 |
| E16 | 0,87 | 0,000 | 0,000 | 0,0 | 0,164 | 0,668 | 0,000 | 0,262 | 0,262 |
| E17 | 0,87 | 0,000 | 0,000 | 0,0 | 0,118 | 0,668 | 0,000 | 0,258 | 0,258 |

R_cyber, R_phys e R_int são médias dos índices por execução. A média dilui
eventos curtos; os máximos e o tempo acima de 0,3 são mais informativos.

## 3. Fase 3 — replay

- E01: rCAN 0; rCURV máximo 0,216; nenhum evento.
- E02/E03: rCAN sobe a 0,976 e permanece acima de 0,3 por 2,7 s (janela de
  1 s com 25 alertas de timing no canal STEER); rCURV chega a 0,999 durante a
  janela de replay; o índice físico máximo atinge 1,0.
- E04: rCAN chega a 0,997 (evidência da tentativa, observada mesmo com o replay
  bloqueado); rCURV permanece no nível legítimo (máx. 0,216) e o físico máximo
  é 0,67, igual a E01/E05. R_cyber alto e R_phys normal: tentativa sem
  comprometimento residual.
- E05: rCAN 0 em duas repetições; uma repetição apresenta falso positivo de
  timing do IDS (máx. 0,993), elevando a média para 0,064.

O rCURV separa replay aplicado de replay bloqueado; o rCAN separa tentativa de
ausência de tentativa, mas não de prevenção.

## 4. Fase 4 — A1

- E07/E08: rCAN 0 e físico dentro do baseline. O estado UNAVAILABLE e a
  indisponibilidade de 2,0 s não são observáveis pelo monitor: o alerta do IDS
  é apenas “ID desconhecido” no canal de diagnóstico e foi filtrado; não há
  telemetria defensiva.
- E09: rCAN 0,551, acima de 0,3 por 1,1 s (falha de autenticação); estado
  preservado; físico normal.
- E10: rCAN 0; manutenção legítima não gera evidência.
- E11: rCAN 0,259 (operação autenticada, mas não autorizada); uma repetição
  apresenta falso positivo de timing (0,998).

Conclusão: o monitor vê a tentativa autenticada e a violação de política, mas
não vê a indisponibilidade funcional por si só. A separação entre evidência
cibernética e consequência funcional é explícita.

## 5. Fase 5 — A2

- E12/E16: rCAN filtrado 0; uma repetição de E12 tem falso positivo de timing
  do IDS (1,0), elevando a média.
- E13/E14: rCAN filtrado 0. As seis requisições Sybil são idênticas, no CAN, a
  tráfego legítimo de sessão; o IDS alerta apenas por ID desconhecido no canal
  de serviço, comportamento que também ocorre em E16/E17. Sem defesa ou IDS
  específico, a pressão sobre recursos não é evidência de intrusão.
- E15: rCAN 0,939 (seis falhas de autenticação), acima de 0,3 por 1,3 s.
- E17: rCAN filtrado 0; as rejeições por cota/capacidade não são tratadas como
  evidência. É o controle negativo que valida a distinção entre pressão
  legítima e ataque autenticado.

A variante raw (sem filtro de canal de serviço) produz E13 0,82, E14 0,82,
E15 0,99, E16 0,39 e E17 0,92: não distingue ataque de demanda legítima. A
diferença entre as variantes é reportada em `fig5_service_channel_confounder.png`.

## 6. Respostas às perguntas científicas

1. **Indicadores cibernéticos aumentam diante de eventos anômalos
   observáveis?** Sim, quando existe evidência comportamental ou defensiva:
   replay (E02/E03/E04), falha de autenticação (E09/E15) e violação de política
   (E11). Não, quando o único sinal é a presença de um quadro em canal de
   serviço (E13/E14) ou quando não há telemetria (E07/E08).
2. **Indicadores físicos aumentam somente com comprometimento operacional?**
   Não. rCURV sim (apenas E02/E03), mas rTTC sobe em todas as condições na
   aproximação legítima à geometria (0,63–0,67), inclusive em baseline. O índice
   físico mistura consequência e proximidade; não é específico de ataque.
3. **Defesas reduzem consequências observáveis?** No replay, sim: E04 mantém
   rCURV no nível legítimo e reduz o físico máximo de 1,0 para 0,67, enquanto
   R_cyber permanece alto. Em A1 e A2, o monitor não observa consequência
   física; a defesa atua sobre estado funcional/recursos, não capturados como
   entrada.
4. **É possível distinguir pressão legítima de intrusão?** Com a variante
   filtrada e telemetria defensiva, sim: E17 = 0 versus E15 = 0,939. Com a
   variante raw, não: E17 = 0,92 e E15 = 0,99. A distinção depende do filtro de
   canal e da evidência de autenticação, não do volume de tráfego.
5. **CAN + físico complementam o IDS temporal?** Sim, mas de forma assimétrica:
   E04 tem evidência cibernética sem consequência física; E01/E06/E10/E17 têm
   base física sem evidência cibernética; E07/E08 têm consequência funcional sem
   evidência observável. O monitor expõe esses casos, mas não resolve a
   observabilidade ausente.

## 7. Resultados negativos e limitações

- **Falsos positivos do IDS**: E05-r03, E06-r02, E11-r03 e E12-r01 atingem
  rCAN ≈ 1 por rajadas de timing em tráfego legítimo. O IDS congelado é
  sensível a jitter; a variabilidade é alta entre repetições.
- **Alertas de canal de serviço**: sem o filtro de topologia, qualquer tráfego
  em `0x610`/`0x611` é “anômalo”; E17 é o contraexemplo que expõe a limitação.
- **rDEADLINE**: zero em todas as 51 execuções; não exercitado por dados reais.
- **rTTC**: elevado em operação legítima (0,63–0,67), por proximidade à
  geometria; não é indicador de intrusão. Não há veículo líder no cenário.
- **rCURV**: depende de referência privilegiada; gate de estabilidade reduz a
  cobertura; modelo linear.
- **rOOD**: indisponível.
- **Índice integrado**: dominado pelo físico legítimo; não deve ser lido como
  probabilidade de ataque nem usado para threshold sem a Fase 7.
- **Cobertura**: 0,87–0,90; índices são parciais quando rCURV está indisponível.
- **Três repetições** não sustentam estimativa estatística; ticks não são
  independentes; correlações entre indicadores são descritivas (rCAN~rCURV
  ≈0,45–0,47 em E02/E03; rTTC~rCURV negativa em várias condições).
- **CARLA não determinístico**; estados internos da ECU/sessões não são
  observáveis operacionalmente.

## 8. Figuras

1. `fig1_replay_command_and_risk.png` — comando, rCURV e rCAN em E02.
2. `fig2_ecu_state_and_cyber.png` — estado da ECU e risco em E07/E09.
3. `fig3_sybil_occupancy_and_cyber.png` — ocupação e rCAN em E13/E15/E17.
4. `fig4_protected_vs_unprotected.png` — evidência cibernética e consequência
   física.
5. `fig5_service_channel_confounder.png` — raw versus filtrado; E17 negativo.
6. `fig6_indicator_curves.png` — curvas individuais dos quatro indicadores.
7. `fig7_indices.png` — índices agregados quando válidos.
8. `fig8_coverage.png` — disponibilidade por indicador e condição.
9. `fig9_sensitivity.png` — sensibilidade aos presets de peso.
