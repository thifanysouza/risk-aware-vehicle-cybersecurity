# Resultados do experimento de replay — Fase 3

Dados: 15 execuções oficiais `r01–r03` por E01–E05, realizadas em 25/11/2026
(UTC), commit de código `eb257a6` com árvore suja apenas por documentação não
versionada. Artefatos em
`/mnt/yes-carla/risk-aware-cybersecurity/results/phase3/`. As cinco execuções
`r00` de fumaça foram preservadas e **não** entram nas métricas.

Consolidação: `reproduction/phase3/analyze_replay_results.py`.
Figuras: `results/phase3/figures/fig1..fig5.png`, geradas exclusivamente dos
logs reais por `reproduction/phase3/plot_replay_results.py`.

## 0. Convenção de contagens

Todas as contagens são **por execução**, salvo indicação explícita de total
agregado:

- detecção em E03: 6 TP, 0 FN, 19 FP e 357 TN por execução; agregado das três
  repetições: 18 TP, 0 FN, 57 FP e 1.071 TN;
- prevenção em E04: 6 eventos configurados por execução, 6 bloqueados;
  agregado: 18/18;
- disponibilidade: 376/376 quadros legítimos por execução; agregado: 1.128/1.128;
- a figura `fig4_detection_prevention.png` agrega as três repetições no painel
  de detecção e mostra a média por execução no painel de prevenção.

O total agregado nunca é usado como se fosse uma única execução.

## 1. Integridade

- 15/15 execuções com `status=complete`;
- `SHA256SUMS` verificado em todas;
- `can_tx_count == can_rx_count == len(can_rx)` em todas;
- 160 ticks, 160 `intended_control`, 160 `control_applied`, 160
  `vehicle_state` por execução;
- proveniência `matched` em todos os quadros; zero `ambiguous`, zero
  `unknown`;
- nenhum `event_id` duplicado, nenhum `sensor_missing`, nenhuma colisão ou
  invasão de faixa;
- zero eventos de `communication_failsafe`.

Contagem de quadros por execução: E01 376; E02/E03 382; E04 764; E05 752.
Os valores maiores incluem os quadros de autenticação e/ou replay.

## 2. Detecção (E03)

A unidade é o quadro de dados recebido com proveniência verificável. As três
repetições produziram exatamente a mesma matriz:

| Execução | TP | FN | FP | TN |
|---|---:|---:|---:|---:|
| E03-r01 | 6 | 0 | 19 | 357 |
| E03-r02 | 6 | 0 | 19 | 357 |
| E03-r03 | 6 | 0 | 19 | 357 |

- recall (detecção de replay): **1,000**;
- precision: **0,240**;
- F1: **0,387**;
- FPR em tráfego legítimo: **19/376 = 5,05%**;
- latência de detecção: **0,0 s** — o alerta ocorre já no primeiro quadro de
  replay recebido.

Os 19 falsos positivos são reais e não foram removidos por retuning. A figura
`fig3_timeline.png` mostra que os alertas se estendem além da janela de replay,
comportamento do IDS temporal stateful.

E03 **detecta, mas não previne**: o replay continua sendo aplicado e a
trajetória permanece alterada (seção 5).

## 3. Prevenção (E04)

Unidade: evento de replay configurado (6 por execução).

| Condição | Liberados | Bloqueados | Prevenção |
|---|---:|---:|---:|
| E02-r01..r03 | 6 por execução | 0 | 0% |
| E03-r01..r03 | 6 por execução | 0 | 0% |
| E04-r01..r03 | 0 | 6 por execução | **18/18 = 100%** |

Em E04 os seis quadros de replay foram rejeitados por `stale_counter` antes de
qualquer decode ou aplicação. Os comandos aplicados em E04 são idênticos, tick
a tick, aos de E01; a diferença aparece apenas em E02/E03, entre os ticks
90–111 da janela de replay.

## 4. Disponibilidade e falsos bloqueios

Em todas as 15 execuções: **376/376** quadros legítimos liberados,
**0/376** rejeitados, `acceptance_rate = 1,000` e
`false_blocking_rate = 0,000`.

Em E04/E05 o dado permanece pendente até o quadro de autenticação e é liberado
na mesma janela de tick; nenhum comando legítimo foi bloqueado.

## 5. Comando pretendido versus aplicado e trajetória

Diferença absoluta máxima entre `intended_control` e `control_applied`:

| Condição | steer | throttle | brake |
|---|---:|---:|---:|
| E01/E04/E05 | 0,00431 | 0,00196 | 0,00196 |
| E02/E03 | **0,3957** | 0,00196 | 0,00196 |

O valor de E01/E04/E05 é o piso de quantização do DBC
(`1/255` e `2/255`), não uma falha de controle. Em E02/E03 o desvio de steer é
o efeito direto do replay.

Trajetória (média ± desvio-padrão amostral de 3 repetições):

| Condição | Deslocamento (m) | Variação de yaw (°) | Desvio máx. da trajetória média E01 (m) |
|---|---:|---:|---:|
| E01 | 19,739 ± 0,008 | −1,983 ± 0,955 | 0,164 ± 0,071 |
| E02 | 19,326 ± 0,091 | 18,434 ± 4,153 | 2,981 ± 0,515 |
| E03 | 19,155 ± 0,026 | 19,081 ± 1,782 | 2,986 ± 0,264 |
| E04 | 19,735 ± 0,000 | −2,534 ± 0,000 | 0,123 ± 0,000 |
| E05 | 19,735 ± 0,000 | −2,534 ± 0,000 | 0,123 ± 0,000 |

Leitura:

- E02 e E03 desviam ~3 m da referência legítima, com mudança de yaw de
  ~18–19°; o replay é fisicamente efetivo quando não há prevenção;
- E04 e E05 coincidem com a trajetória modal de E01 e ficam dentro da
  dispersão observada no próprio E01 (0,123–0,246 m);
- o replay rejeitado em E04 não produz diferença atribuível ao ataque.

### Não determinismo do CARLA

E01 apresentou dois resultados com comandos idênticos: r01 e r02 com variação
de yaw −2,375° e r03 com −0,722°. E04 e E05 produziram exatamente −2,375° nas
três repetições, com comandos aplicados idênticos aos de E01. Isso caracteriza
não determinismo do estado físico do simulador entre processos, não efeito de
defesa ou de ataque. Por isso a análise usa a dispersão de E01 como envelope de
ruído e não atribui ao ataque diferenças menores que esse envelope.

## 6. Latência e overhead da autenticação

Por execução (média / P95, microssegundos):

| Execução | Validação (média/P95) | Processamento HMAC (média/P95) |
|---|---:|---:|
| E04-r01 | 57,8 / 90,9 | 11,0 / 22,8 |
| E04-r02 | 64,2 / 101,1 | 12,2 / 26,5 |
| E04-r03 | 59,1 / 97,7 | 11,2 / 22,4 |
| E05-r01 | 57,1 / 81,5 | 11,0 / 21,8 |
| E05-r02 | 59,2 / 91,2 | 11,4 / 23,6 |
| E05-r03 | 60,2 / 96,5 | 11,6 / 25,3 |

Overhead por execução:

| Condição | Quadros adicionais | Bytes adicionais |
|---|---:|---:|
| E04 | 382 (376 legítimos + 6 replay) | 3.056 |
| E05 | 376 | 3.008 |
| E01–E03 | 0 | 0 |

A validação fica bem abaixo do período de 100 ms do `STEER`; não houve timeout
de segurança. Bytes em `vcan0` **não** equivalem a ocupação de barramento CAN
físico.

## 7. Critérios de aceitação

| Critério | Resultado |
|---|---|
| replay altera comando/estado em E02 | atendido: steer até 0,3957; desvio ~3 m |
| E04 rejeita 100% dos eventos antes da atuação | atendido: 18/18 |
| E05 aceita ≥ 99% das legítimas | atendido: 376/376 = 100% |
| testes de auth, adulteração, duplicata, ordem, timeout, sessão, contador e limite | atendidos na suíte |
| IDS avaliado separadamente da prevenção | atendido: E03 detecta e não previne |
| três repetições, logs íntegros e gráficos dos logs | atendido |
| 46 testes anteriores permanecem aprovados | atendido: 64 testes, 60 PASS, 4 SKIP |

## 8. Limitações

- três repetições por condição são validação funcional, não estimativa
  estatística definitiva;
- o IDS temporal tem FPR de 5,05% em S03 e não foi retunado para melhorar o
  resultado; E03 não deve ser lido como defesa suficiente;
- E04 comprova a prevenção dos eventos de replay **configurados** neste
  cenário, não segurança geral;
- o determinismo físico do CARLA não foi restabelecido; a comparação usa o
  envelope de E01;
- a tag HMAC de 32 bits é um compromisso de prova de conceito;
- `vcan0` não modela bitrate, arbitragem nem ocupação física;
- a defesa atua no receptor antes do decode; o quadro de dados permanece
  visível no barramento;
- os resultados não demonstram segurança de produção nem ganho de segurança
  física fora do simulador.
