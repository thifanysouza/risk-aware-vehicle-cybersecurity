# Esquema de dados experimental

Versão do esquema: `1.0`. Os dados extensos ficam em `/mnt/yes-carla/risk-aware-cybersecurity/results/phase2/<run_id>/`.

## Arquivos

- `manifest.json`: configuração canônica, hash, seed, repetição, baseline e política temporal.
- `events.jsonl`: controles, CAN, estados, rejeições e ausências; não contém rótulo de ataque.
- `ground_truth.jsonl`: proveniência das emissões controladas e comando pretendido, separado da entrada do IDS.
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
