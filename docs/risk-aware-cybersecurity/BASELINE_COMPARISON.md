# Baseline Original versus Baseline Corrigido

## Definições

- **Baseline Original:** commit `b59851eac20eb4f042e41c0ea0435cd02361da2e` mais as alterações locais preexistentes preservadas no backup `/mnt/yes-carla/project-backups/yes-carla-can_phase1_prebranch_20261124/`.
- **Baseline Corrigido:** mesmo estado, acrescido somente das correções B1–B4, testes e probes de validação. Não inclui ataques/defesas novos, risco ou RAIL.

## Diferenças funcionais

| Aspecto | Original | Corrigido | Natureza |
|---|---|---|---|
| ID desconhecido | exceção encerra recepção | rejeita, registra e continua | bug fix |
| DLC inválido | `DecodeError` propaga | rejeita especificamente e continua | bug fix |
| representação IDS | compara strings incompatíveis | inteiro canônico | bug fix |
| detector temporal | timestamps absolutos e duplicação | intervalos por ID, warm-up e reset | bug fix |
| luzes | bytes manuais/8 bits | codificação DBC de 32 bits | bug fix |
| novos ataques/defesas | ausentes | ausentes | inalterado |

## Evidência comparável

| Indicador | Original | Corrigido |
|---|---:|---:|
| testes automatizados de caracterização/integração | 16 PASS afirmando inclusive bugs | 31 PASS com expectativas corretas e `vcan0` real |
| ID legítimo `0x600` | marcado desconhecido | reconhecido |
| sequência periódica perfeita | falso positivo | sem alerta |
| payloads de luz corretos | 1/8 (`off`) | 8/8 |
| frame desconhecido seguido de conhecido | receptor interrompido | conhecido processado |

## IDS corrigido — avaliação offline

Calibração nos primeiros 60% do log legítimo e avaliação nos 40% finais. Unidade: mensagem. Rótulos não são entrada do detector.

| Cenário | Precision | Recall | F1 | FPR | Latência |
|---|---:|---:|---:|---:|---:|
| legítimo | n/a | n/a | n/a | 0 | n/a |
| DoS ID `0x000` | 1,000 | 1,000 | 1,000 | 0 | 0 s |
| spoof hand brake | 0,714 | 0,875 | 0,787 | 0,00528 | 0,10 s |
| spoof high beam | n/a | 0 | n/a | 0 | não detectado |

O resultado de high beam é limitação conhecida do IDS original: ID esporádico conhecido e ausência de inspeção de payload.

## IDS corrigido — avaliação ao vivo

Em `vcan0` real e CARLA síncrono: 31 TP, 71 TN, 33 FP e 11 FN; precision 0,4844, recall 0,7381 e F1 0,5849. DoS teve 20/20 detecções, handbrake 11/12, high beam 0/3 e fuzzy 0/7. Os 33 FP ocorreram nas mensagens formais de 100 ms, enquanto a calibração espera ~111,93 ms.

## Limitações comuns

- `vcan0` e CAN–CARLA validados; 31/31 testes passam.
- GUI original com bootstrap síncrono parcial; RGB e aplicação CAN validados pelo probe integrado.
- O servidor CARLA termina com SIGSEGV tanto via Ctrl-C quanto SIGTERM, inclusive vazio; recursos são liberados e não há core persistido.
