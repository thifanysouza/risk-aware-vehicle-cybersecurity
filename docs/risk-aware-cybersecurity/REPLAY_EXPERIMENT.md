# Experimento de replay — protocolo e métricas (Fase 3)

Data de pré-registro: 25/11/2026, antes das execuções oficiais `r01–r03`.
Referências: `REPLAY_THREAT_MODEL.md`, `DATA_SCHEMA.md`, `SCENARIO_PROTOCOL.md`.
Este documento fixa o protocolo e as definições de métricas usadas em
`REPLAY_RESULTS.md`; resultados não são registrados aqui.

## 1. Cenário e condições

Cenário S03, derivado de S02: 8 s, 20 Hz, `fixed_delta_seconds=0.05`,
Town10HD_Opt, `spawn_point_index=0`, `pace_realtime=true`, seed fixa de
configuração. Sete mensagens de controle são transmitidas no DBC sintético
(THROTTLE/BRAKE/STEER a 100 ms; REVERSE/HAND_BRAKE/GEAR a 200 ms;
MANUAL_TRANSMISSION a 500 ms), totalizando 376 quadros de dados por execução.

O replay captura um quadro `STEER` (`0x602`) legítimo em ~2,5 s e o reproduz
entre 4,5 s e 5,5 s, seis eventos a cada 0,2 s. A fixture é produzida pelo
próprio executor, com limite de eventos validado pela configuração.

| Condição | Replay | IDS temporal | Autenticação/frescor |
|---|---|---|---|
| E01 | não | não | não |
| E02 | sim | não | não |
| E03 | sim | sim | não |
| E04 | sim | não | sim |
| E05 | não | não | sim |

E03 mede detecção; E04 mede prevenção antes da aplicação. Nenhum parâmetro do
IDS temporal foi alterado para este experimento.

## 2. Execuções oficiais

- três repetições independentes por condição: `r01`, `r02`, `r03`;
- 15 execuções oficiais no total, uma condição por vez;
- as execuções `r00` de 25/11/2026 permanecem como smoke tests e não entram
  nas métricas oficiais;
- identificador: `S03-<condição>-r<NN>-<UTC>-<hash da configuração>`;
- cada execução grava `manifest.json`, `events.jsonl`, `ground_truth.jsonl`,
  `sensors/`, `summary.json` e `SHA256SUMS` no HDD;
- o manifesto registra o `HEAD` do código e se a árvore estava suja;
- execução inválida por falha de infraestrutura é preservada, documentada e
  repetida com identificador novo; resultados desfavoráveis não são excluídos.

Verificação de integridade antes da condição seguinte:

1. `summary.json` com `status=complete`;
2. `SHA256SUMS` integralmente verificado;
3. `can_tx_count == can_rx_count == len(can_rx)`;
4. contagens de `intended_control`, `received_control`, `control_applied` e
   `vehicle_state` iguais a `frames`;
5. proveniência sem `ambiguous` ou `unknown`;
6. nenhum `event_id` duplicado.

## 3. Métricas pré-registradas

Todas as métricas usam apenas artefatos em disco. Rótulos vêm de
`ground_truth.jsonl`; decisões vêm de `events.jsonl`.

### 3.1 Detecção (E03)

Unidade: quadro de dados recebido com proveniência `matched`.

- TP: quadro rotulado `replay` com `ids_alert=true`;
- FN: quadro rotulado `replay` sem alerta;
- FP: quadro rotulado `legitimate` com alerta;
- TN: quadro rotulado `legitimate` sem alerta;
- `precision = TP/(TP+FP)`, `recall = TP/(TP+FN)`,
  `F1 = 2PR/(P+R)`, `FPR = FP/(FP+TN)`;
- latência de detecção: primeira recepção de replay até o primeiro alerta
  verdadeiro, em segundos monotônicos.

Denominadores explícitos: 6 quadros positivos e 376 negativos por execução,
quando a proveniência é inequívoca.

### 3.2 Prevenção (E04)

Unidade: evento de replay configurado (6 por execução).

- liberado: existe decisão com `accepted=true` para a emissão de replay;
- bloqueado: existe decisão terminal `rejected` e nenhuma liberação;
- `prevention_rate = 1 - liberados/configurados`;
- `accounted_events` deve igualar `configurados` (liberados + bloqueados).

E02 e E03 são medidos com a mesma definição para contraste; nelas a liberação
ocorre no quadro de dados. Em E04, a liberação só pode ocorrer no quadro de
autenticação.

### 3.3 Disponibilidade e falsos bloqueios (todas as condições)

Unidade: quadro de dados legítimo transmitido (376 por execução).

- liberado: decisão `accepted` para o dado legítimo (em E01–E03) ou para seu
  quadro de autenticação (em E04/E05);
- rejeitado: decisão terminal `rejected` para o dado legítimo;
- `acceptance_rate = liberados/376`;
- `false_blocking_rate = rejeitados/376`.

Um dado mantido pendente enquanto aguarda autenticação não conta como
rejeitado.

### 3.4 Latência e overhead

- latência de validação: recepção do dado até a aceitação do quadro
  autenticado, por decisão (média, P95);
- processamento: geração e verificação HMAC medidas no executor (média, P95);
- overhead: quadros adicionais de autenticação e bytes adicionais por execução.

Bytes e quadros em `vcan0` não são convertidos em ocupação de barramento CAN
físico.

### 3.5 Comando pretendido versus aplicado

Para cada tick, comando `intended_control` e `control_applied` do mesmo
`simulation_frame`. Reporta-se diferença absoluta média e máxima de
`steer`, `throttle` e `brake`, além do número de ticks com diferença acima de
`1e-9`.

Piso de quantização do DBC (não é falha de controle): aproximadamente
`1/255 ≈ 0,00392` para throttle/brake e `2/255 ≈ 0,00784` para steer. Em E04,
um replay rejeitado não deve produzir diferença atribuível ao ataque.

### 3.6 Trajetória e eventos de segurança

- deslocamento, comprimento de caminho e mudança de yaw em relação ao estado
  inicial da própria execução;
- desvio em relação à trajetória média de E01 no mesmo índice de tick;
- como o CARLA não foi determinístico entre smoke runs com comandos
  idênticos, a dispersão de E01 nas três repetições é a referência de ruído;
  diferenças menores que esse envelope não são atribuídas ao ataque;
- eventos: `communication_failsafe`, `sensor_missing`, colisão e invasão de
  faixa.

### 3.7 Agregação

Por condição: média, desvio-padrão amostral, mínimo e máximo sobre três
repetições, sempre com `n` explícito. Três repetições são validação funcional,
não estimativa estatística definitiva. Associações de proveniência ambíguas
são reportadas e não recebem rótulo arbitrário.

## 4. Procedimento de execução

1. confirmar `vcan0` virtual (`/sys/class/net/vcan0/type == 280`);
2. confirmar porta RPC 2000 do CARLA e raiz acima de 5 GiB livres;
3. executar `reproduction/phase3/run_campaign.py`, uma condição por vez;
4. verificar a integridade de cada execução antes da condição seguinte;
5. consolidar com `analyze_replay_results.py`;
6. gerar figuras com `plot_replay_results.py`;
7. encerrar CARLA e auditar processos, atores, porta, GPU e armazenamento.

## 5. Limitações registradas antes da execução

- CARLA/PhysX não reproduziu bit a bit o estado físico entre smoke runs, mesmo
  com comandos aplicados idênticos; por isso a análise usa a dispersão de E01;
- `vcan0` não modela bitrate, arbitragem ou ocupação física;
- mensagens idênticas concorrentes no mesmo `vcan0` podem ser
  intrinsecamente ambíguas;
- o truncamento do HMAC em 32 bits é um compromisso de prova de conceito;
- o estado privilegiado do CARLA não é automaticamente disponível a uma ECU
  real e não é usado pela defesa;
- a mudança de ambiente foi tratada como migração operacional: artefatos
  anteriores foram verificados por checksum e nenhuma fase concluída foi
  repetida.
