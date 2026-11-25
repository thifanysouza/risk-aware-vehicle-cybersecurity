# Sincronização temporal

Data: 25/11/2026. Configuração validada: CARLA síncrono, `fixed_delta_seconds=0.05`, 20 Hz e cadência próxima do tempo real.

## Bases temporais

| Campo | Origem | Uso |
|---|---|---|
| `simulation_frame` | snapshot/sensor CARLA | ordem discreta e associação causal |
| `simulation_time` | `elapsed_seconds` do CARLA | tempo simulado do episódio |
| timestamp do sensor | callback CARLA | frame e instante de aquisição do sensor |
| `socketcan_timestamp` | kernel SocketCAN | recepção no barramento virtual; relógio de calendário |
| `monotonic_time` | `time.monotonic()` | durações e ordenação dentro do processo |
| `wall_time_utc` | relógio civil UTC | auditoria, não cálculo de intervalos internos |

Esses valores são registrados juntos, mas não convertidos como se compartilhassem origem ou escala.

## Política causal

A política `next_tick_apply` associa mensagens observadas depois do snapshot `F` e antes do próximo `world.tick()` ao frame `F+1`. O comando decodificado é submetido antes desse tick; `control_applied` registra a submissão e `vehicle_state` registra a observação após o tick. Múltiplas mensagens podem pertencer ao mesmo frame. Eventos fora de ordem recebem status explícito.

Sensores mantêm o frame entregue pelo CARLA. Callback recebido depois do avanço do loop recebe `late`; não é relabelado. Depois do último tick existe uma espera limitada de um delta, seguida de drenagem da fila. Frames contínuos ausentes geram `sensor_missing`.

## Validação

- S01: razão tempo simulado/real entre 0,997925 e 0,998206 nas três repetições principais.
- S02: razão entre 0,998044 e 0,998158.
- S01-r07, após a marcação explícita de ausência: 120 frames, 121 callbacks por sensor contínuo, nenhuma ausência e razão 0,989712.
- O IDS temporal usa somente intervalos SocketCAN; não compara timestamps SocketCAN com tempo CARLA.

`fsync` dentro do loop produziu pares artificiais de intervalos longos/curtos e foi rejeitado. JSONL permanece line-buffered; `flush` e `fsync` físicos ocorrem no encerramento controlado/interrupção. Essa decisão evita perturbar 20 Hz, mas uma queda abrupta de energia pode perder buffers ainda não persistidos.

## Limitações

O timestamp SocketCAN identifica a observação do frame no `vcan0`, não o instante físico de uma ECU. Latência de callback e agendamento do sistema continuam fontes de jitter. Execução acelerada permanece inadequada para avaliar o IDS temporal atual.
