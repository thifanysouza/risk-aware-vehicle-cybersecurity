# Arquitetura experimental — Fase 2

Data da decisão inicial: 24/11/2026. Baseline: `f14678d518740657d54289ef948a3f5e28d71f06`.

## Objetivo e limites

A infraestrutura será adicionada ao lado do baseline, sem reorganizar seus módulos. Ela deve executar comandos legítimos pelo DBC/SocketCAN, associar eventos a frames CARLA e produzir registros incrementais reproduzíveis. Não implementa ataque novo, defesa, risco ou decisão adaptativa.

## Componentes mínimos

| Componente | Responsabilidade | Não deve fazer |
|---|---|---|
| `experimental.config` | carregar/validar configuração JSON e gerar identidade canônica | iniciar CARLA ou alterar sistema |
| `experimental.clock` | capturar monotônico/calendário e associar CAN ao frame pela política declarada | converter relógios como se fossem equivalentes |
| `experimental.events` | criar envelopes comuns e validar campos/unidades | inferir proveniência |
| `experimental.logger` | JSONL incremental, manifestos, flush, hashes e detecção de duplicatas | armazenar grandes dados na raiz |
| `experimental.provenance` | registrar emissões conhecidas e associá-las conservadoramente a recepções | expor rótulos ao IDS ou alterar payload |
| `experimental.serializers` | serializar controles, estado CARLA e sensores com unidades explícitas | calcular indicadores de risco |
| `experimental.scenarios` | S01/S02 e sequências determinísticas de controle | usar autopilot ou contornar CAN |
| `experimental.calibration` | estatísticas temporais legítimas e validação independente | otimizar limiar com ataques/teste final |
| `reproduction/phase2/run_scenario.py` | ciclo de vida CARLA/CAN/sensores, teardown e evidências | incorporar lógica de ataque/defesa |

## Fluxo instrumentado

```text
configuração + seed
  -> controlador determinístico (intended_control + proveniência separada)
  -> encode DBC / emissão vcan0
  -> observação SocketCAN (timestamp do kernel)
  -> decode / received_control
  -> aplicação antes do próximo tick
  -> world.tick() / frame e tempo simulado
  -> applied_control + vehicle_state + sensores
  -> JSONL incremental no HDD + manifesto/hashes
```

## Política temporal inicial

O ciclo conhece o último snapshot concluído `F`. Eventos CAN recebidos depois de `F` e antes de `world.tick()` são associados ao frame-alvo `F+1` com política `next_tick_apply`. O registro mantém separadamente frame anterior, frame associado, tempo simulado anterior, monotônico de recepção e timestamp SocketCAN. O comando é aplicado antes do tick alvo. Sensores usam o frame/timestamp fornecido pelo CARLA; dados atrasados continuam com o frame original e recebem status `late` quando chegam depois de o ciclo avançar.

Essa associação é causal, não uma conversão entre relógios. Execuções temporais serão cadenciadas próximas do tempo real (`0,05 s` por tick).

## Proveniência e separação

Cada emissão controlada recebe `emission_id` fora do payload. A associação usa ID, payload e ordem/intervalo limitado. Resultado possível: `matched`, `ambiguous` ou `unknown`. Ground truth fica em `ground_truth.jsonl`, separado de `events.jsonl`; o adaptador do IDS recebe somente o frame CAN observado.

Em um único `vcan0`, mensagens idênticas concorrentes não possuem identidade de origem verificável. Nesses casos a infraestrutura registrará `ambiguous`, nunca escolherá uma origem arbitrariamente.

## Armazenamento por execução

```text
/mnt/yes-carla/risk-aware-cybersecurity/results/phase2/<run_id>/
  manifest.json
  events.jsonl
  ground_truth.jsonl
  sensors/{gnss,imu,radar,rgb,safety}.jsonl
  summary.json
  SHA256SUMS
```

Imagens RGB ficam desabilitadas por padrão. Quando habilitadas, apenas referências entram no JSONL e os arquivos ficam em subdiretório do run no HDD.

## Cenários iniciais

- S01: throttle determinístico, steering neutro e frenagem terminal.
- S02: mesma base longitudinal, com segmentos de steering reproduzíveis em sentidos opostos.

Ambos passam pelo DBC e `vcan0`; nenhum usa autopilot. Configuração, seed e spawn point são registrados.

## Sequência de implementação

1. contratos/configuração, tempo, eventos e logger;
2. proveniência e serializadores;
3. cenários e testes unitários;
4. runner CARLA/CAN e integração curta;
5. coleta legítima para calibração/validação;
6. três repetições S01/S02 e consolidação.

Cada etapa avança somente após seus testes passarem.
