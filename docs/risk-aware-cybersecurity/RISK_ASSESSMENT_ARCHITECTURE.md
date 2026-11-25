# Arquitetura da avaliação de risco — Fase 6

Implementação: `experimental/risk/` e `reproduction/phase6/`.
Referências metodológicas: `RAIL_ADAPTATION.md`.
Indicadores: `RISK_INDICATORS.md`. Calibração: `RISK_CALIBRATION.md`.
Resultados: `RISK_ASSESSMENT_RESULTS.md`.

## 1. Princípios

1. O monitor recebe apenas observações disponíveis até o instante corrente.
2. Nenhum rótulo de ataque, condição experimental ou instante programado é
   entrada do monitor.
3. Indicadores ausentes não são substituídos por zero; disponibilidade e
   cobertura são explícitas.
4. O mesmo código é usado em processamento incremental e offline.
5. Nenhuma intervenção automática sobre o veículo é implementada.

## 2. Módulos

| Módulo | Responsabilidade |
|---|---|
| `configuration.py` | versão, janelas, pesos, escalas, IDs de serviço e presets |
| `indicators.py` | rCAN, rDEADLINE, rCURV, rTTC, deduplicação e classificação de evidências |
| `aggregation.py` | Noisy-OR ponderado, cobertura e índices parciais |
| `monitor.py` | estado causal, atualização por tick e snapshot auditável |
| `reproduction/phase6/loader.py` | leitura dos logs, replay do IDS congelado e construção das observações |
| `reproduction/phase6/calibrate.py` | calibração em execuções legítimas |
| `reproduction/phase6/offline_analysis.py` | avaliação causal das 51 execuções oficiais |
| `reproduction/phase6/analyze_risk.py` | agregação, correlações e sensibilidade |
| `reproduction/phase6/figures.py` | nove figuras a partir dos dados reais |

## 3. Contrato de observação

Cada tick entrega:

```text
frame, time,
can:      [{can_id, ids_alert, ids_unknown_id, structural, key}],
defense:  [{reason, frame, can_id}],
accepts:  [{can_id, time}],
imu:      {gyro_z, speed} | None,
reference:{steer} | None,
radar:    {detections} | None.
```

O monitor mantém:

- janela causal de evidências CAN com chave de deduplicação;
- último instante de aceitação por fluxo periódico;
- instante da última mudança da referência de curvatura;
- tempo do último tick para validar ordem temporal.

`RiskMonitor.reset()` limpa todo o estado entre execuções.

## 4. Snapshot

Cada atualização produz:

- `rcan_common`, `rcan_common_raw`, `rcan_enriched`, `rcan_enriched_raw`,
  `rcan_used`, `rcan_used_raw` e `rcan_basis`;
- `rdeadline`, `rcurv`, `rttc`;
- `cyber_index`, `physical_index`, `integrated_index`;
- `availability` e `coverage` (contagem, razão, parcial);
- `evidence` (pesos, contagens, PDFs; PDF de curvatura; TTC, distância,
  velocidade de aproximação; idade e período do deadline);
- `reference_privileged`, `config_version` e `processing_seconds`.

## 5. Fluxo offline

```text
logs das fases 2–5
  → replay causal do IDS congelado (socketcan_timestamp)
  → aceitação de controle por emissão (decisões ou caminho desprotegido)
  → observações por tick (CAN, decisões, IMU, radar, referência)
  → RiskMonitor.update
  → risk/<run_id>.jsonl
  → analysis.json + figuras
```

O replay do IDS reproduziu exatamente as contagens ao vivo nas nove execuções
em que o IDS estava habilitado (E03: 25; E08: 1; E14: 8).

## 6. Causalidade e reprodutibilidade

- as observações são ordenadas por `simulation_frame`; tempo decrescente gera
  erro;
- aceitações com instante futuro são rejeitadas;
- a janela rCAN só usa eventos dentro de `[t - janela, t]`;
- um teste compara o snapshot de um prefixo com o snapshot da execução completa
  no mesmo instante;
- dois monitores alimentados com a mesma sequência produzem snapshots iguais,
  exceto pelo tempo de processamento.

## 7. Custo

O monitor processa um tick em aproximadamente 33–40 µs no subconjunto de replay
E01–E05 (média por condição); nas 51 execuções, as médias por condição são
28,0–40,3 µs, com média agregada de 31,4 µs.
muito abaixo do período de 50 ms. O replay do IDS e a leitura dos logs dominam
o custo offline.

## 8. Separação do ground truth

- o monitor não recebe `run_id` como entrada operacional obrigatória, rótulos,
  condição ou instante de evento;
- a análise junta snapshots e metadados (fase, condição, repetição) apenas para
  agregação;
- `intended_control` é usado como referência de curvatura sob hipótese
  explícita de referência privilegiada do planejador, registrada em cada
  snapshot (`reference_privileged=true`);
- estados da ECU e sessões não são usados como entrada de risco.
