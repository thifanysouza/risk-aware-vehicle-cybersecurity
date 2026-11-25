# Análise do Yes, CARLA CAN

## Estado preservado

- caminho: `/home/rescue/Área de trabalho/yes-carla-can`;
- remoto: `https://github.com/luigiluz/yes-carla-can.git`;
- commit de referência `b59851eac20eb4f042e41c0ea0435cd02361da2e`;
- branch criada na Fase 1: `feature/risk-aware-cybersecurity`, sem commit ou publicação;
- alterações preexistentes: `.gitignore`, `1_up_environment.sh`, `2_down_environment.sh` e diretório não rastreado `reproduction/`;
- nenhuma dessas alterações foi modificada nesta fase.

Antes da branch, as mudanças locais foram arquivadas em `/mnt/yes-carla/project-backups/yes-carla-can_phase1_prebranch_20261124/`. O backup contém tar, patch binário, status, commit base e `SHA256SUMS`; todos os checksums foram verificados. O estado porcelain antes/depois da criação da branch foi idêntico.

## Componentes confirmados no código

- CARLA server/client 0.9.15; instalação em `/mnt/yes-carla/carla-0-9-15` (19 GiB).
- `data/carla.dbc`: 10 mensagens de um sinal, IDs 0x600–0x60D; throttle/brake/steer a 100 ms; reverse/handbrake/gear a 200 ms; manual transmission e autopilot a 500 ms; portas/luzes por evento. O sender de autopilot é `pass`, portanto a agenda existe mas não transmite.
- `vehicle_controls_module.py`: janela pygame captura teclado, mantém um `carla.VehicleControl` e publica mensagens conforme o ciclo DBC.
- `CAN_Network`: `python-can`/SocketCAN em `vcan0`, codifica/decodifica via cantools e mantém o último estado por sinal.
- `CARLA_client_module.py`: conecta ao servidor, define `no_rendering_mode=True`, cria mundo/veículo/sensores e consome CAN.
- sensores criados por padrão: colisão, invasão de faixa, GNSS, IMU e uma câmera; radar existe, mas só é ativado pela tecla G.
- ataques: spoofing de funções, fuzzy sobre payloads conhecidos e flood DoS ID 0x000. Não há replay, UDS/ECU diagnóstica nem request-response ECU.
- defesa: um IDS de IDs desconhecidos e variação estatística de timestamps, usando baseline JSON.
- logs: `.run/*.log`, `candump -l` manual, parser CSV, estatísticas JSON e recorder/câmera acionados manualmente. Não há logger experimental unificado nem rotulagem automática.
- testes automatizados originais: nenhum encontrado. A Fase 1 adicionou 27 testes unitários/regressão e 4 integrações SocketCAN; resultado final 31 PASS.

## Caminho de um comando legítimo

`teclado -> KeyboardSenderControl._parse_vehicle_keys -> carla.VehicleControl local -> _send_periodic_messages -> CAN_Network.send_* -> _build_msg/DBC -> python-can ThreadSafeBus -> vcan0 -> CAN_Network.recv_msg no cliente -> cantools.decode_message -> recvd_controls persistente -> gui.KeyboardControl.parse_events -> world.player.apply_control -> servidor CARLA/veículo`

Luzes e portas usam mensagens orientadas a evento; controles longitudinais/laterais usam periodicidade DBC. O cliente recebe as próprias mensagens porque `receive_own_messages=True`.

## Pontos futuros de integração

1. **Antes da codificação:** metadados de contador/frescor/MAC no produtor, com DBC/protocolo versionado.
2. **Após recepção e antes de atualizar `recvd_controls`:** autenticação, frescor, ACL diagnóstica, rate limit e fila.
3. **Entre `recv_msg` e `apply_control`:** monitor de risco, seleção determinística/adaptativa, shield e auditoria da ação nominal versus executada.
4. **Sensores/world tick:** coleta sincronizada de trajetória, TTC, colisão e deadlines.
5. **Observador paralelo ao barramento:** `rCAN`, IDS e logging sem bloquear controle.

## Problemas encontrados

| Gravidade | Evidência | Consequência |
|---|---|---|
| Resolvido | Sem testes automatizados originais | a Fase 1 adicionou 31 testes, incluindo 4 integrações reais em `vcan0`. |
| Alto | `recv_msg` chama `decode_message` antes de tratar ID desconhecido | um frame fora do DBC pode lançar exceção antes do caminho de `skip`; deve ser reproduzido por teste unitário antes de corrigir. |
| Alto | HEAD destacado e worktree suja | risco de perder contexto/atribuição de mudanças; criar branch somente após aprovação. |
| Médio | `no_rendering_mode=True` sempre, embora haja câmera/pygame | pode impedir dados visuais; precisa de teste isolado e modos explícitos. |
| Médio | `--res` é analisado, mas a janela usa metade da tela detectada | configuração de resolução não controla efetivamente a janela. |
| Médio | loop IDS usa `recv(timeout=0)` sem espera | pode consumir CPU em busy loop quando o barramento está ocioso. |
| Médio | controle aplica o último valor de cada sinal, sem timeout/fail-safe | perda de mensagens pode deixar comando antigo ativo. |
| Baixo | logs anteriores registram SocketCAN não encerrado corretamente | teardown deve ser coberto por teste. |

## Evidência nova da Fase 1

- `recv_msg` com ID `0x123` reproduz `KeyError(291)` antes do ramo de skip.
- O JSON do IDS usa IDs sem prefixo e com caixa variável, incompatíveis com `str(hex(id))`; um frame legítimo `0x600` é marcado desconhecido.
- O detector temporal compara timestamps absolutos com desvio de intervalos e insere a amostra de enchimento duas vezes; sequência regular reproduz falso positivo.
- Todos os payloads de spoofing de luzes decodificam como zero no DBC atual.
- Os probes em `reproduction/phase1/` validam veículo, sensores, frames, timestamps, CAN–CARLA e IDS. Baseline Corrigido: `f14678d518740657d54289ef948a3f5e28d71f06`.

Detalhes e severidades atualizados: `BASELINE_ISSUES.md`.

## Hipóteses a testar

O flood em `vcan` não modela arbitragem/bitrate físicos com fidelidade suficiente para inferir saturação de CAN real. O experimento de request overwhelming deve sobrecarregar uma ECU/serviço sintético com fila e deadlines, não apenas inundar `vcan`.
