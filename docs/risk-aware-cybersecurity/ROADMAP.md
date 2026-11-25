# Roadmap incremental

| Fase | Objetivo | Entregáveis | Aceitação |
|---|---|---|---|
| 0 | Diagnóstico e ambientação | dossiê atual | evidências registradas; nenhuma função alterada; aprovação do responsável |
| 1 | Validar baseline original | ambiente congelado, testes V1–V13, relatório de recursos | controle CAN e teardown repetíveis; falhas conhecidas triadas |
| 2 | Instrumentar sincronização/logging | clock/tick, schema de run, logger e testes | logs alinhados e reproduzíveis sem perda relevante |
| 3 | Replay | modelo de ameaça, gerador, freshness/auth, testes | ataque/defesa isolados e efeito ciberfísico mensurável |
| 4 | ECU disabling | ECU diagnóstica sintética, ACL/auth, testes | indisponibilidade e recuperação dentro das capacidades CARLA |
| 5 | Request overwhelming | ECU com fila/deadlines, rate limit/prioridades | carga controlada, deadlines medidos, tarefas críticas preservadas |
| 6 | Risco | `rCURV/rTTC/rCAN/rDEADLINE`, normalização/agregação | testes unitários, calibração sem vazamento e latência medida |
| 7 | Mitigação | shields, seletor determinístico; bandit opcional | passividade, limites de autoridade e fail-safe comprovados |
| 8 | Avaliação | matriz ataque×defesa, seeds, estatística | baseline/ataque/defesa comparáveis e artefatos completos |
| 9 | Demonstração | interface de estado, risco e resposta | não altera resultados; reproduz cenários aprovados |
| 10 | Consolidação | artigo, pacote reprodutível, limitações | revisão independente e execução a partir das instruções |

Gates: congelar a revisão do SoK antes da Fase 3; não iniciar dois experimentos complexos juntos; não introduzir bandit antes de shields determinísticos e risco validado.

## Estado atual da Fase 2

- contratos de execução, eventos, proveniência, logging incremental e integridade: concluídos;
- associação causal CAN→frame e cadência síncrona 20 Hz: concluídas;
- fluxo intended→tx→rx→decode→apply→estado: instrumentado;
- sensores GNSS/IMU/radar e eventos de ausência: instrumentados; RGB opcional e desabilitado nos ensaios;
- S01/S02: três repetições independentes e critérios de integridade aprovados;
- IDS temporal: calibração/validação separadas; B10 resolvida com FPR residual S02 documentada;
- regressão: 46 PASS, 0 FAIL, 0 SKIP;
- artefatos: 22 MiB no HDD; raiz permaneceu acima de 5 GiB.

Gate atual: **Fase 2 concluída com limitações documentadas**. A Fase 3 aguarda aprovação explícita.

## Estado atual da Fase 3

- modelo de ameaça I4, cenário S03 e replay limitado: concluídos;
- autenticação/frescor com HMAC, sessão e contador: concluída e testada;
- gate de decode/aplicação e fail-safe de comunicação: concluídos;
- E01–E05 com três repetições oficiais e logs íntegros: concluídos;
- detecção (E03) e prevenção (E04) avaliadas separadamente: concluídas;
- métricas consolidadas e cinco figuras derivadas dos logs reais: concluídas;
- regressão: 64 testes, 60 PASS, 4 SKIP (`vcan0`);
- artefatos: 62 MiB no HDD; raiz com 15 GiB livres; CARLA encerrado e auditado.

Gate atual: **Fase 3 concluída com limitações documentadas**. A Fase 4
(A1, ECU Functionality Disabling) aguarda aprovação explícita.

## Estado atual da Fase 4

- ECU sintética de quatro estados e serviço diagnóstico fictício: concluídos;
- autenticação, frescor, autorização, grants e validação de estado: concluídos;
- cenário S04 e seis condições E06–E11: validados;
- 18 execuções oficiais com logs íntegros: concluídas;
- E09 rejeitou 100% das solicitações não autenticadas; E10 preservou a manutenção legítima;
- E11 separou autenticação de autorização;
- métricas e seis figuras derivadas dos logs reais: concluídas;
- regressão: 88 testes, 88 PASS, 0 SKIP;
- artefatos: 75 MiB no HDD; raiz com 19 GiB livres; CARLA encerrado e auditado.

Gate atual: **Fase 4 concluída com limitações documentadas**. A Fase 5
(Sybil Exhaustion, A2, sujeita a confirmação) aguarda aprovação explícita.

## Estado atual da Fase 5

- gerenciador de sessões com capacidade, cotas, TTL e estados: concluído;
- admissão autenticada e gateway de sessão: concluídos e testados;
- cenário S05 e condições E12–E17: validados;
- 18 execuções oficiais sobre o commit `001af47`: concluídas com logs íntegros;
- E13/E14: A2 efetivo, atendimento legítimo em 50%, recuperação em 0,80 s;
- disponibilidade de capacidade expressa como fração temporal, não como média de slots livres;
- E14: IDS detecta 6/6, precision 0,75, FPR 0,53%, sem prevenção;
- E15/E16: 100% do atendimento legítimo, zero falso bloqueio;
- E17: 8/12 atendidas, 2 rejeições por cota e 2 por capacidade;
- métricas e seis figuras derivadas dos logs reais: concluídas;
- regressão: 110 testes, 110 PASS, 0 SKIP;
- artefatos: 60 MiB no HDD; raiz com 19 GiB livres; CARLA encerrado e auditado;
- inventário de dados para o RAIL: `RAIL_DATA_INVENTORY.md`.

Gate atual: **Fase 5 concluída com limitações documentadas**. A Fase 6
(indicadores de risco) não foi iniciada e aguarda aprovação explícita.

## Estado atual da Fase 6

- monitor causal com rCAN, rDEADLINE, rCURV e rTTC: concluído;
- Noisy-OR com cobertura, índices parciais e presets de peso: concluído;
- calibração em execuções legítimas (S01/S02) e validação separada: concluída;
- 51 execuções oficiais analisadas offline: concluídas;
- replay aplicado versus bloqueado separado por rCAN e rCURV;
- A2 autenticado separado de demanda legítima pela variante filtrada de rCAN;
- rTTC elevado em operação legítima; rDEADLINE não exercitado; rOOD adiado;
- nove figuras e proveniência dos resultados: concluídas;
- regressão: 135 testes, 135 PASS, 0 SKIP;
- artefatos: 17 MiB no HDD; nenhuma nova execução CARLA necessária.

Gate atual: **Fase 6 concluída com limitações documentadas**. A Fase 7
(shields e seleção de resposta) não foi iniciada e aguarda aprovação explícita.

## Estado atual da Fase 7

- política de respostas, persistência e histerese: concluídas;
- autoridade graduada e validação independente: concluídas;
- proteção lateral atuante em M04: redução de 50% do desvio;
- proteção longitudinal validada em S06 e mantida em shadow;
- 18 execuções M01–M06 e três S06: concluídas com logs íntegros;
- avaliação shadow das 51 execuções: concluída;
- intervenções em M06: zero;
- comparação com defesas específicas: documentada (M03 > M04; M05 = M03);
- regressão: 168 testes, 168 PASS, 0 SKIP;
- artefatos: 94 MiB no HDD; CARLA encerrado e auditado.

Gate atual: **Fase 7 concluída com limitações documentadas**. A Fase 8 não foi
iniciada e aguarda aprovação explícita.

## Estado atual da Fase 8

- auditoria de proveniência das Fases 3–7: concluída;
- protocolo experimental congelado antes da campanha: concluído;
- 60/60 execuções válidas (10 blocos × M01–M06): concluídas;
- M04 vs M02: −1,006 m (31,2%; IC95% 23,5–38,0%);
- M03 vs M02: −3,011 m (95,5%);
- M05 vs M03: +0,026 m (sem benefício adicional);
- M06 vs M01: +0,007 m (sem intervenções);
- 12 figuras, 6 tabelas e análise por blocos: concluídas;
- regressão: 177 testes, 177 PASS, 0 SKIP;
- artefatos: 184 MiB no HDD; CARLA encerrado e auditado.

Gate atual: **Fase 8 concluída com limitações documentadas**. A Fase 9 foi
aprovada e concluída no escopo de demonstração.

## Estado atual da Fase 9

- aplicação web local offline, sem dependências externas: concluída;
- reprodução sincronizada de replay, ECU e sessões: concluída;
- indicadores, resposta, autoridade e timeline no mesmo relógio: concluídos;
- comparação de estratégias com escala comum e tempo simulado: concluída;
- resultados consolidados, Q1–Q5, proveniência e limitações: concluídos;
- sequência guiada de oito passos: concluída;
- interface em inglês, identidade azul, 1920×1080 e 1366×768 sem scrolling global: validada;
- 168 artefatos indexados, 167 reproduzíveis; uma smoke preservada sem
  `vehicle_state` é explicitamente não reproduzível;
- 9 capturas reais: produzidas;
- regressão: 189 testes, 189 PASS, 0 SKIP;
- nenhuma campanha, ataque, defesa ou threshold novo; nenhum push.

Gate atual: **Fase 9 concluída com limitações documentadas**. A Fase 10 foi
aprovada e concluída no escopo de consolidação e entrega.

## Estado atual da Fase 10

- auditoria final de código, configurações, testes, dependências, documentação,
  artefatos, manifestos, proveniência, armazenamento e interface: concluída;
- hashes dos artefatos consolidados: conferidos;
- 51 funcionais + 21 exploratórias + 60 confirmatórias: preservadas;
- inconsistência de overhead corrigida (33–40 µs = replay E01–E05; 28–40 µs nas
  51 execuções; agregado 31,4 µs);
- referências oficiais e licenças: verificadas;
- relatório técnico em inglês; Q1–Q5; C1–C6; auditoria; reprodução; índice de
  artefatos; guia rápido; outline de apresentação; defesa Q&A: produzidos;
- README original preservado e extensão documentada;
- pacote portátil validado em diretório independente: 20 runs, 10 referências;
- regressão: 189 testes, 189 PASS, 0 SKIP; 19/19 JS;
- release local: `risk-aware-cybersecurity-v1.0`; nenhum push.

Gate final: **Fases 0–10 concluídas**. Não há fase seguinte aprovada. O
desenvolvimento é encerrado formalmente; continuação científica exige novo
escopo e aprovação explícita.
