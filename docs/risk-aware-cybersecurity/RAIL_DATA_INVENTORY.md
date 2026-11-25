# Inventário de dados para a adaptação metodológica do RAIL (Fase 6)

Data: 25/11/2026. Este inventário é descritivo: nenhum indicador de risco,
shield, contextual bandit ou fórmula de agregação foi implementado.

## 1. Dados disponíveis por fase

| Dimensão | Fase 3 (replay) | Fase 4 (A1) | Fase 5 (A2) |
|---|---|---|---|
| comando pretendido | `intended_control` | `intended_control` | `intended_control` |
| comando recebido | `received_control` | `received_control` | `received_control` |
| comando aplicado | `control_applied` | `control_applied` | `control_applied` |
| integridade CAN | `validation_decision`, MAC, contador | `access_decision`, MAC, contador | `admission_decision`, MAC, contador |
| disponibilidade funcional | n/a | `ecu_state`, `ecu_transition` | `session_state`, `session_transition` |
| disponibilidade de recursos | n/a | capacidade fixa da ECU | `session.occupied/free/capacity` |
| alerta CAN | `can_rx.ids_alert` | `can_rx.ids_alert` | `can_rx.ids_alert` |
| decisão defensiva | `validation_decision` | `access_decision` | `admission_decision` |
| estado físico | `vehicle_state` | `vehicle_state` | `vehicle_state` |
| sensores | GNSS, IMU, radar | GNSS, IMU, radar | GNSS, IMU, radar |
| proveniência | `emission_truth` | `emission_truth` | `emission_truth` |
| rótulo do evento | `replay_event` | `diagnostic_truth` | `session_truth` |

## 2. Observável versus ground truth

| Campo | Observável por uma defesa externa? |
|---|---|
| `can_id`, `payload`, `dlc`, timestamps CAN | sim, via barramento |
| `ids_alert` | sim, produzido pelo IDS |
| `validation_decision` / `access_decision` / `admission_decision` | sim, se a defesa expõe a decisão |
| `received_control` / `control_applied` | sim dentro do veículo; não no CAN bruto |
| `vehicle_state` | privilegiado do CARLA; aproximável por sensores |
| `ecu_state` / `session_state` | privilegiado do componente sintético |
| `intended_control` | privilegiado do controlador; não visível no CAN |
| `experimental_label`, `emission_id`, `evento de ground truth` | não; somente avaliação |
| `rcan`, `rdeadline`, `rcurv`, `rttc`, índices e cobertura (Fase 6) | sim, se o monitor expõe o snapshot |
| contadores e sessões internas | não, salvo exposição explícita |

## 3. Idade da informação e temporalidade

- `monotonic_time` do processo, `socketcan_timestamp` do kernel e
  `simulation_time` do CARLA são bases distintas;
- a política `next_tick_apply` associa CAN ao próximo frame;
- frescor de autenticação é medido entre recepção do dado e do quadro
  autenticado;
- `ecu_state` e `session_state` usam tempo relativo ao cenário (0–8 s), enquanto
  eventos CAN usam tempo absoluto do CARLA; a associação é feita por
  `simulation_frame`.

## 4. Lacunas e limitações para a Fase 6

- não há distância de obstáculos além do radar (profundidade/velocidade
  relativa), insuficiente para um TTC confiável;
- não há curvatura de trajetória planejada; `rCURV` exigirá referência
  explícita;
- o IDS é temporal e por ID; não fornece evidência semântica de ataque;
- estados internos (ECU, sessões) não são automaticamente observáveis;
- o CARLA não é determinístico entre processos; métricas físicas exigem
  envelope de ruído;
- `vcan0` não modela arbitragem, bitrate ou ocupação;
- três repetições por condição não sustentam estimativa estatística robusta;
- o gerenciador de sessões e a ECU são shadow-only;
- rOOD não foi implementado (sem base LiDAR caracterizada);
- rDEADLINE não foi exercitado (sem lacunas nos logs);
- rTTC usa geometria de cena; falta cenário com veículo líder;
- o índice integrado não é probabilidade e não tem thresholds.

## 5. Recomendações para a Fase 6

1. definir `rCAN` apenas com sinais observáveis e latência mensurável;
2. tratar `rCURV`/`rTTC` como estimativas com referência explícita e unidade;
3. calibrar indicadores em tráfego legítimo e validar em condição separada;
4. normalizar risco por fonte e documentar ausência de dados;
5. manter separação entre detecção, disponibilidade funcional, disponibilidade
   de recursos e estado físico;
6. preservar o IDS congelado e não usar ground truth como entrada;
7. registrar explicitamente quando um indicador não é calculável.

Uma fórmula de risco, limites e seleção de resposta permanecem fora desta
fase e dependem de aprovação.
