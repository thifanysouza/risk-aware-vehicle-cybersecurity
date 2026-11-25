# Esquema de dados experimental

Versão do esquema: `1.0`. Os dados extensos ficam em `/mnt/yes-carla/risk-aware-cybersecurity/results/phase2/<run_id>/` e `/mnt/yes-carla/risk-aware-cybersecurity/results/phase3/<run_id>/`.

## Arquivos

- `manifest.json`: configuração canônica, hash, seed, repetição, baseline, política temporal, condição experimental, `HEAD` do código e parâmetros de autenticação (sem chave).
- `events.jsonl`: controles, CAN, estados, decisões de validação, rejeições e ausências; não contém rótulo de ataque.
- `ground_truth.jsonl`: proveniência das emissões controladas, eventos de replay e comando pretendido, separado da entrada do IDS.
- `sensors/*.jsonl`: GNSS, IMU, radar, RGB e eventos de segurança habilitados.
- `summary.json`: contagens, durações e métricas claramente definidas.
- `SHA256SUMS`: integridade de todos os arquivos anteriores.

Todo registro possui `schema_version`, UUID `event_id`, `run_id`, `scenario_id`, `event_type`, `monotonic_time` e `wall_time_utc`. Campos condicionais incluem `simulation_frame`, `simulation_time`, `socketcan_timestamp`, `can_id` inteiro, `dlc`, payload hexadecimal, sinais decodificados, controles, estado, referência de sensor, status e motivo de rejeição. IDs duplicados e timestamps não finitos são rejeitados.

## Tipos principais

| Tipo | Evidência |
|---|---|
| `intended_control` | referência legítima antes da rede |
| `can_tx` / `can_rx` | transmissão e observação SocketCAN distintas |
| `received_control` | comando produzido pelo decode DBC |
| `control_applied` | comando submetido ao ator antes do tick |
| `vehicle_state` | resposta privilegiada observada após o tick |
| `sensor` / `sensor_missing` | dado do callback ou ausência explícita |
| `emission_truth` | proveniência fora do conjunto fornecido ao IDS |
| `validation_decision` | decisão do gate (pendente, autenticado, rejeitado ou expirado), com motivo e latência |
| `communication_failsafe` | controle neutro com frenagem limitada por silêncio autenticado |
| `replay_event` | evento de replay configurado, apenas em `ground_truth.jsonl` |
| `diagnostic_request` | quadro diagnóstico recebido e decodificado |
| `access_decision` | decisão de autenticação/autorização, com motivo e latência |
| `ecu_transition` | transição de estado da ECU sintética |
| `ecu_state` | observação por tick do estado, disponibilidade e demanda em shadow mode |
| `diagnostic_truth` | evento adversarial ou legítimo agendado, apenas em `ground_truth.jsonl` |
| `session_request` | requisição de sessão recebida e decodificada |
| `admission_decision` | decisão de admissão de sessão, com motivo, capacidade e latência |
| `session_transition` | criação, expiração ou fechamento de sessão |
| `session_state` | observação por tick de capacidade, ocupação e slots livres |
| `session_truth` | requisição Sybil ou legítima agendada, apenas em `ground_truth.jsonl` |

Quadros de autenticação usam o campo `frame_role=authentication`; quadros de dados usam `frame_role=data`. `event_status` distingue `transmitted`, `pending`, `authenticated`, `rejected`, `expired` e `submitted_before_tick`.

Convenção temporal: eventos CAN e decisões usam o tempo absoluto de simulação do CARLA e devem ser associados por `simulation_frame`; `ecu_state`, `ecu_transition`, `session_state`, `session_request`, `admission_decision` e `session_transition` usam tempo relativo ao cenário (0–8 s). O tempo monotônico do processo é sempre absoluto. A normalização é feita na análise e nas figuras.

Canal de sessão: dados em `0x611`, autenticação em `0x751` (base `0x740`). Capacidade, cotas, TTL e estados internos são ground truth privilegiado; o IDS recebe apenas quadros CAN observáveis, sem quadros de autenticação.

## Risco (Fase 6)

- `results/phase6/risk/<run_id>.jsonl`: um snapshot por tick, sem rótulos de
  ataque, com indicadores, índices, disponibilidade, cobertura, evidências e
  tempo de processamento;
- `results/phase6/runs.json`: metadados por execução, auditoria do replay do
  IDS e sumário de risco;
- `results/phase6/analysis.json`/`.csv`: agregação por condição, correlações e
  sensibilidade;
- `results/phase6/PROVENANCE.json`: hashes de código, configuração, entradas e
  saídas;
- `configs/risk/phase6_calibration.json`: parâmetros calibrados e fontes.

## Mitigação (Fase 7)

- `risk_mitigation`: resposta selecionada, razão, indicador, shadow, autoridades
  lateral/longitudinal, comando de proteção, comando final, indicadores,
  cobertura e status da referência;
- `ego_control`/`lead_control` e `risk_snapshot` em S06;
- `lead_state` em `ground_truth.jsonl` (posição privilegiada do veículo líder);
- `results/phase7/analysis.json`: agregação, comparação e custo;
- `results/phase7/offline_shadow.json`: respostas sugeridas nas 51 execuções.

A referência operacional é marcada por `reference_status`; em análise offline é
`privileged_analysis` e a autoridade é zero.

O monitor não recebe rótulos, condição ou instante programado. A referência de
curvatura é marcada como privilegiada em cada snapshot.

Inconsistência registrada: nos logs da Fase 2, `gyroscope.unit` aparece como
`degree/s`, mas os valores são rad/s; as Fases 3–5 rotulam corretamente. Os
dados brutos não foram alterados.


## Unidades e coordenadas

- CARLA world: `x/y` horizontais, `z` para cima, sistema Unreal canhoto; posição em m e orientação em graus.
- Velocidade em m/s, aceleração em m/s² e velocidade angular do ator em grau/s.
- GNSS: latitude/longitude em graus, altitude em m.
- IMU: acelerômetro em m/s², giroscópio em rad/s, bússola em rad.
- Radar: azimute/altitude em rad, profundidade em m, velocidade relativa em m/s.
- RGB: frame, timestamp, 320×180 por padrão e caminho somente quando gravado.

`vehicle_state` é marcado `carla_privileged_ground_truth`; não representa necessariamente informação observável por uma defesa real.

## Proveniência e IDS

Cada emissão controlada recebe `emission_id` fora do payload. A recepção é associada por CAN ID, payload e janela monotônica, com status `matched`, `ambiguous` ou `unknown`. Mensagens idênticas concorrentes em um único `vcan0` podem ser ambíguas. O adaptador `ids_view` expõe somente tempo, frame e dados CAN observáveis, nunca origem, rótulo ou comando pretendido.

## Definições de métrica

`distance_total_m` soma distâncias entre posições consecutivas. `displacement_m` é a distância reta entre primeira e última posição. `maximum_speed_mps` é o máximo da norma da velocidade; `final_speed_mps` é instantânea no encerramento. `simulated_seconds` e `wall_seconds` são distintos.
