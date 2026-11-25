# Guia mestre e estado consolidado do projeto

Data da consolidação: 25/11/2026
Projeto: **Risk-Aware Cybersecurity in Yes, CARLA CAN**
Repositório local: `/home/rescue/Área de trabalho/yes-carla-can`
Branch: `feature/risk-aware-cybersecurity`

Este documento é um ponto de entrada para compreender o projeto, sua arquitetura, terminologia, arquivos, decisões metodológicas, fases concluídas, resultados verificados e trabalho ainda pendente. Os relatórios especializados continuam sendo as fontes detalhadas de evidência.

## 1. Resumo executivo

O projeto estende o **Yes, CARLA CAN** para estudar ataques e defesas de cibersegurança veicular exclusivamente em ambiente simulado. O sistema combina CARLA 0.9.15, Python 3.9.25, SocketCAN virtual (`vcan0`), DBC sintético, sensores simulados e logging experimental sincronizado.

Até o momento:

- a máquina e o ambiente foram diagnosticados e considerados adequados;
- o baseline original foi reproduzido, corrigido, testado e versionado localmente;
- a integração completa CAN–CARLA foi validada;
- foi criada uma infraestrutura experimental sincronizada e reproduzível;
- os cenários legítimos S01 e S02 foram executados em três repetições;
- o IDS temporal foi recalibrado exclusivamente com tráfego legítimo;
- a Fase 3 implementou replay limitado, autenticação/frescor e um gate de controle testado;
- replay, autenticação, integridade, contador, sessão, timeout e bloqueio de CAN físico possuem testes isolados;
- a matriz oficial de três repetições por condição E01–E05 foi executada com logs íntegros;
- detecção e prevenção foram avaliadas separadamente: E04 bloqueou 18/18 replays antes da atuação, E05 aceitou 376/376 mensagens legítimas;
- métricas, cinco gráficos e a documentação conclusiva da Fase 3 foram produzidos;
- a Fase 4 implementou uma ECU sintética de assistência, um serviço diagnóstico fictício e controle de acesso deny-by-default;
- E07/E08 demonstraram indisponibilidade não autorizada de 2,0 s; E09 rejeitou 100% das solicitações não autenticadas;
- E10 preservou 4/4 operações legítimas de manutenção; E11 separou autenticação de autorização;
- 18 execuções oficiais, seis figuras e a documentação conclusiva da Fase 4 foram produzidos;
- a Fase 5 implementou um gerenciador de sessões com capacidade, cotas, TTL e admissão autenticada;
- E13/E14 demonstraram esgotamento por seis identidades Sybil e queda do atendimento legítimo a 50%;
- E15 rejeitou 6/6 sessões Sybil e preservou 100% do atendimento legítimo; E16 teve zero falso bloqueio;
- E17 caracterizou demanda legítima elevada com cotas e capacidade explícitas;
- 18 execuções oficiais, seis figuras e a documentação conclusiva da Fase 5 foram produzidos;
- a Fase 6 adaptou o RAIL em um monitor causal com rCAN, rDEADLINE, rCURV e rTTC;
- rCAN e rCURV separaram replay aplicado de replay bloqueado; rCAN enriquecido separou A2 autenticado de demanda legítima;
- rTTC elevou-se em operação legítima por proximidade física; rDEADLINE e rOOD permaneceram indisponíveis/não exercitados;
- 51 execuções oficiais foram analisadas offline, com nove figuras e calibração legítima documentada;
- a Fase 7 implementou seleção determinística de respostas, autoridade graduada e validação independente de comandos;
- a proteção lateral reduziu o desvio do replay em 50% na fase exploratória; a campanha confirmatória produziu 31,2%; a autenticação (M03) permaneceu mais eficaz;
- M05 não superou M03 fisicamente; M06 não teve intervenções; a proteção longitudinal permaneceu em shadow;
- 18 execuções M01–M06 e três S06 foram concluídas, com nove figuras e documentação;
- a Fase 8 auditou a proveniência, congelou o protocolo e executou 60/60 runs válidos em 10 blocos;
- a campanha ampliada corrigiu a estimativa exploratória: mitigação lateral reduz 31,2% (IC95% 23,5–38,0), inferior à autenticação (95,5%);
- M05 não acrescenta benefício físico a M03; M06 não sofre intervenções;
- 12 figuras, 6 tabelas e análise estatística por blocos foram produzidas;
- a Fase 9 construiu um demonstrador web local, offline e read-only, com reprodução
  sincronizada, comparação de estratégias, resultados consolidados e sequência guiada;
- a interface indexa 168 artefatos, dos quais 167 são reproduzíveis; uma smoke S06
  sem `vehicle_state` permanece preservada e é marcada como não reproduzível;
- 9 capturas reais documentam 1920×1080, 1366×768, ECU, Sybil, comparação,
  resultados e modo de apresentação;
- a regressão final da Fase 9 tem 189 testes, 189 PASS, 0 SKIP, 0 FAIL;
- a Fase 10 consolidou auditoria, referências, relatório técnico, reprodutibilidade,
  material de apresentação, índice de artefatos e pacote portátil validado;
- a release local é `risk-aware-cybersecurity-v1.0`; o desenvolvimento é encerrado.

O projeto **não usa CAN físico, veículo real, protocolos proprietários, RAIL como dependência, aprendizado por reforço ou shields adaptativos neste estágio**.

## 2. Estado de versionamento

| Referência | Hash | Finalidade |
|---|---|---|
| Commit original de referência | `b59851eac20eb4f042e41c0ea0435cd02361da2e` | base anterior às correções do projeto |
| Correções funcionais B1–B4 | `fbe6019ce5351b41915a64ec59d7bf96232af607` | correções mínimas do baseline |
| Baseline Corrigido definitivo | `f14678d518740657d54289ef948a3f5e28d71f06` | baseline científico principal |
| HEAD documental da Fase 1 | `047c9abcc862b0d1b4494f2665d32fce51690086` | conclusão da Fase 1 |
| Modelo experimental da Fase 2 | `6ee4227fd1cd3cfcd199192e9a8325d9c86225bf` | configuração, logging, tempo e proveniência |
| Executor sincronizado da Fase 2 | `22e3817cb6d3d316f38690ecea04a62d8cae8c50` | cenários CARLA–CAN e análises |
| HEAD definitivo da Fase 2 | `4045598a8b12673023c1e766000cfd5ea07189dd` | infraestrutura validada e documentada |
| Primitivas da Fase 3 | `96cf8cd` | replay limitado, autenticação/frescor e testes isolados |
| Gate, campanha e análise da Fase 3 | `eb257a6` | gate de controle, executor, campanha, métricas e gráficos |
| Código das execuções da Fase 4 | `996a6fc` + árvore suja | extensão da Fase 4 ainda não commitada durante a campanha |
| Consolidação da Fase 4 | `a9dcf2d` (código), `376acd9` (documentação) | ECU, controle de acesso, campanha, análise e documentação |
| Código das execuções da Fase 5 | `001af47` | gerenciador de sessões, gateway, S05, campanha e testes |
| Consolidação da Fase 5 | `a754755` (análise), `df0536c` (documentação) | protocolo, resultados, relatório e inventário RAIL |
| Monitor de risco da Fase 6 | `15dd1ff` | indicadores, agregação, calibração, análise e figuras |
| Documentação da Fase 6 | ver `PROGRESS_LOG.md` | arquitetura, adaptação RAIL, resultados e relatório |
| Mitigação da Fase 7 | `2f669da` | resposta, autoridade, shields, S06, M01–M06 e testes |
| Documentação da Fase 7 | ver `PROGRESS_LOG.md` | política, autoridade, validação, resultados e relatório |
| Protocolo e campanha da Fase 8 | `4d9b44e` | auditoria, protocolo e 60 execuções bloqueadas |
| Documentação da Fase 8 | ver `PROGRESS_LOG.md` | resultados consolidados, estatística e validade |
| Interface da Fase 9 | `923eceb` | servidor offline, UI, comparação, resultados e testes |
| Documentação da Fase 9 | ver `PROGRESS_LOG.md` | arquitetura, guia, guião, relatório e capturas |
| Consolidação da Fase 10 | ver `PROGRESS_LOG.md` | auditoria, referências, relatório final e entrega |
| Release local | tag `risk-aware-cybersecurity-v1.0` | versão final, sem push |

O desenvolvimento e o versionamento permanecem exclusivamente locais. Nenhum push foi executado. O remoto `origin` já existia no repositório original e não foi alterado.

### Mudanças locais preservadas

As seguintes mudanças existiam antes das extensões científicas e permanecem fora dos commits do projeto:

- `.gitignore`;
- `1_up_environment.sh`;
- `2_down_environment.sh`;
- `reproduction/environment/`.

Esses arquivos permanecem preservados e não foram incorporados aos commits
científicos.

A integração da Fase 3, antes não versionada, foi revisada, testada e
incorporada ao commit `eb257a6`: `experimental/control.py`,
`reproduction/phase3/run_replay_experiment.py`, análise/gráficos e a ampliação
de `tests/test_replay_authentication.py`.

## 3. Objetivo científico

O objetivo geral é implementar e avaliar ataques CAN e contramedidas no Yes, CARLA CAN, incorporando posteriormente avaliação de risco ciberfísico inspirada metodologicamente no RAIL.

### Experimentos planejados

1. **Fase 3 — I4, Impersonation and Replay (concluída)**
   Reprodução controlada de mensagens legítimas antigas e defesa DI4 baseada em autenticação e frescor. Resultados em `REPLAY_RESULTS.md`.

1a. **Fase 4 — A1, ECU Functionality Disabling (concluída)**
   Indisponibilidade de uma assistência sintética por solicitação diagnóstica não autorizada, com autenticação, autorização e validação de estado. Resultados em `ECU_DISABLING_RESULTS.md`.

2. **Fase 4 — A1, ECU Functionality Disabling**
   Indisponibilidade de funcionalidade crítica por uma ECU diagnóstica sintética, com autenticação e controle de acesso.

3. **Fase 5 — A2, Sybil Exhaustion**
   Proposta metodológica atual para substituir provisoriamente Request Overwhelming e cobrir uma terceira categoria taxonômica. A escolha deve ser confirmada antes da Fase 5.

### Indicadores futuros

- `rCURV`: inconsistências de curvatura/trajetória;
- `rTTC`: risco associado ao tempo até colisão;
- `rCAN`: evidências de anomalias CAN propostas pelo projeto;
- `rDEADLINE`: atrasos e perdas de deadlines propostas pelo projeto.

Nenhum desses indicadores foi implementado até o momento.

## 4. Referências e taxonomia

- Yes, CARLA CAN: repositório de base.
- **SoK v5**: referência taxonômica oficial.
- RAIL: referência metodológica para monitoramento de risco, seleção de resposta e mitigação.
- CARLA 0.9.15: simulador preservado por compatibilidade com o baseline.

Decisões taxonômicas verificadas na v5:

- Replay: `I4 — Impersonation and Replay`;
- ECU Functionality Disabling: `A1`;
- Request Overwhelming: variante de `A1`;
- Sybil Exhaustion: `A2`;
- DI2: Patching & Implementation;
- DI4: Message Authentication.

Autenticação/frescor, ACL diagnóstica, rate limiting, filas, indicadores e shields devem ser apresentados como adaptações do projeto quando não corresponderem literalmente a mecanismos da taxonomia.

## 5. Ambiente validado

| Componente | Estado |
|---|---|
| CPU | Intel Core i9-13900K |
| RAM | 32 GiB |
| GPU | NVIDIA RTX 3090, 24 GiB VRAM |
| CARLA | 0.9.15 operacional |
| Python | 3.9.25 no ambiente `.venv` |
| Mapa principal | Town10HD_Opt |
| SocketCAN | `vcan0` validada |
| Frequência simulada | 20 Hz, `fixed_delta_seconds=0.05` |
| Execução | low/off-screen; `no_rendering_mode` sem RGB |
| Sensores prioritários | GNSS, IMU e radar; RGB opcional 320×180 |
| Armazenamento de artefatos | HDD em `/mnt/yes-carla/risk-aware-cybersecurity/` |

O computador é adequado para executar o simulador, IDSs, logging, indicadores futuros e modelos tradicionais. Isso não deve ser confundido com uma conclusão sobre treinamento de modelos profundos ou aprendizado por reforço.

## 6. Arquitetura original do Yes, CARLA CAN

O fluxo original confirmado no código é:

```text
teclado
  → carla.VehicleControl local
  → agenda periódica
  → codificação DBC
  → python-can / vcan0
  → CAN_Network.recv_msg
  → decode DBC
  → estado de controle persistente
  → apply_control
  → veículo CARLA
```

### Componentes originais principais

- `vehicle_controls_module.py`: captura teclado e publica comandos.
- `CAN_Network` em `can_network/network.py`: transporte, encode/decode e estado recebido.
- `data/carla.dbc`: definição formal das mensagens.
- `CARLA_client_module.py`: mundo, veículo, sensores e aplicação do controle.
- `cyberattacks_module.py` e `attacks/`: ataques originais.
- `intrusion_detection_module.py` e `defense/`: IDS original.
- `gui/`: HUD, câmeras e controles da interface.
- `sensors/`: wrappers de sensores CARLA.

## 7. DBC e mensagens

O DBC sintético utiliza IDs no intervalo `0x600–0x60D`.

| Mensagem | ID | Período original |
|---|---:|---:|
| THROTTLE | `0x600` | 100 ms |
| BRAKE | `0x601` | 100 ms |
| STEER | `0x602` | 100 ms |
| REVERSE | `0x603` | 200 ms |
| HAND_BRAKE | `0x604` | 200 ms |
| AUTOPILOT | `0x605` | 500 ms, sender original não implementado |
| MANUAL_TRANSMISSION | `0x606` | 500 ms |
| GEAR | `0x607` | 200 ms |
| DOORS | `0x60C` | orientada a evento |
| GENERAL_LIGHTS | `0x60D` | orientada a evento |

O DBC é sintético e não representa identificadores de veículo comercial.

## 8. Arquitetura experimental adicionada

```text
configuração + seed
  → controlador determinístico
  → intended_control
  → encode DBC
  → can_tx / vcan0
  → can_rx + timestamp SocketCAN
  → associação causal ao frame
  → validação/decisão experimental
  → decode / received_control
  → control_applied antes do tick
  → vehicle_state e sensores depois do tick
  → JSONL + manifesto + checksums no HDD
```

A infraestrutura diferencia explicitamente:

1. comando pretendido pelo controlador;
2. mensagem CAN transmitida;
3. mensagem CAN recebida;
4. comando resultante do decode;
5. comando submetido ao veículo;
6. resposta física observada.

Essa separação evita considerar transmissão CAN como prova automática de sucesso de ataque.

## 9. Bases temporais

As seguintes bases não são tratadas como equivalentes:

- frame discreto do CARLA;
- tempo simulado do CARLA;
- timestamp fornecido pelos sensores;
- timestamp SocketCAN fornecido pelo kernel;
- relógio monotônico do processo;
- relógio civil UTC.

A política `next_tick_apply` associa uma mensagem recebida depois do snapshot `F` e antes do próximo tick ao frame `F+1`. O comando é submetido antes do tick alvo e o estado físico é observado depois dele.

Execução acelerada não é usada para avaliar o IDS temporal, pois SocketCAN e sua agenda seguem tempo real.

## 10. Ground truth e proveniência

Cada emissão controlada recebe um `emission_id` que não é inserido no payload. A associação usa ID, payload e janela monotônica e pode resultar em:

- `matched`: associação única;
- `ambiguous`: mais de uma emissão possível;
- `unknown`: nenhuma emissão controlada compatível.

Os rótulos ficam em `ground_truth.jsonl`. O IDS recebe somente dados observáveis do frame CAN. Em um único `vcan0`, mensagens idênticas concorrentes podem ser intrinsecamente ambíguas; o sistema não atribui origem arbitrária.

O estado obtido diretamente da API do CARLA é marcado como ground truth privilegiado. Ele não deve ser considerado automaticamente disponível para uma defesa real.

## 11. Logging experimental

Estrutura por run:

```text
<run_id>/
├── manifest.json
├── events.jsonl
├── ground_truth.jsonl
├── sensors/
│   ├── gnss.jsonl
│   ├── imu.jsonl
│   └── radar.jsonl
├── summary.json
└── SHA256SUMS
```

Campos comuns incluem:

- `schema_version`, `event_id`, `run_id`, `scenario_id`;
- `simulation_frame`, `simulation_time`;
- `monotonic_time`, `socketcan_timestamp`, `wall_time_utc`;
- `event_type`, `event_status`, `rejection_reason`;
- `can_id`, `dlc`, `payload`, `decoded_signals`;
- `intended_control`, `received_control`, `applied_control`;
- `vehicle_state`, `sensor_reference` e dados do sensor.

O logger usa JSONL line-buffered e realiza `flush/fsync` controlado no encerramento. `fsync` dentro do loop de 20 Hz foi rejeitado porque perturbava artificialmente os intervalos CAN.

## 12. Sensores e unidades

### Estado privilegiado do veículo

- posição: m;
- orientação: graus;
- velocidade: m/s;
- aceleração: m/s²;
- velocidade angular do ator: grau/s;
- coordenadas CARLA/Unreal: `x/y` horizontais e `z` para cima, sistema canhoto.

### Sensores

- GNSS: latitude/longitude em graus e altitude em m;
- IMU: acelerômetro em m/s², giroscópio em rad/s e bússola em rad;
- radar: azimute/altitude em rad, profundidade em m e velocidade relativa em m/s;
- RGB: frame, timestamp, dimensões e caminho opcional;
- colisão e invasão de faixa: eventos de segurança.

## 13. Cenários

### S01 — linha reta

- duração: 6 s;
- aceleração longitudinal seguida de frenagem;
- objetivo: validar controle longitudinal e sincronização.

### S02 — curva

- duração: 8 s;
- steering positivo seguido de steering negativo e frenagem;
- objetivo: validar controle lateral e criar referência de trajetória.

### S03 — replay em curva

- derivado do S02;
- captura de `STEER` legítimo em aproximadamente 2,5 s;
- reprodução entre 4,5 e 5,5 s, quando o comando legítimo possui sinal oposto;
- seis eventos, intervalo de 0,2 s;
- replay desabilitado por padrão;
- somente fixtures produzidas pelo executor sintético;
- recusa explícita de interface que não seja `vcanN` virtual.

## 14. Defesa experimental de replay

A defesa atual preserva o quadro de dados e envia um quadro acompanhante de autenticação CAN clássica.

```text
session_id:16 | counter:16 | HMAC-SHA-256 truncado:32
```

O MAC cobre:

- versão do protocolo;
- sessão;
- contador;
- CAN ID protegido;
- DLC;
- payload.

Características:

- chave efêmera de teste, nunca registrada ou transmitida;
- estado de contador independente por CAN ID;
- contador estritamente crescente;
- dado permanece pendente até a autenticação;
- MAC, sessão e frescor são verificados antes do decode/aplicação;
- duplicata, contador antigo, MAC inválido, sessão incorreta, timeout e ambiguidade são rejeitados;
- ausência prolongada de comando válido aciona comportamento de comunicação fail-safe limitado.

A tag de 32 bits é um compromisso de prova de conceito para caber no CAN clássico. O mecanismo não é apresentado como protocolo certificado, AUTOSAR SecOC ou solução comercial.

## 15. Condições da Fase 3

| Condição | Replay | IDS temporal | Autenticação/frescor |
|---|---|---|---|
| E01 | não | não | não |
| E02 | sim | não | não |
| E03 | sim | sim | não |
| E04 | sim | não | sim |
| E05 | não | não | sim |

E03 mede detecção, não prevenção. E04 mede prevenção antes da atuação. O IDS temporal não foi recalibrado usando resultados de replay.

## 16. Andamento por fase

### Fase 0 — diagnóstico e ambientação: concluída

Principais resultados:

- hardware e SO inventariados;
- CARLA 0.9.15 e Python 3.9.25 preservados;
- compatibilidade local off-screen confirmada;
- arquitetura do repositório analisada;
- RAIL avaliado como referência metodológica, não dependência;
- armazenamento cheio identificado como risco crítico;
- SoK v5 adotado e divergências taxonômicas registradas.

### Fase 1 — baseline: concluída com limitações documentadas

Principais resultados:

- limpeza controlada e estrutura no HDD;
- branch local e backup verificável;
- CARLA, sensores, GUI, modo síncrono e CAN virtual validados;
- fluxo CAN–CARLA comprovado por resposta física;
- ataques originais caracterizados;
- IDS original avaliado;
- 31 testes aprovados;
- B1–B4 corrigidas;
- Baseline Corrigido definido em `f14678d...`.

### Fase 2 — instrumentação e reprodutibilidade: concluída

Principais resultados:

- logger JSONL incremental e checksums;
- associação causal CAN→frame;
- intended/tx/rx/decode/applied/state separados;
- ground truth isolado do IDS;
- S01 e S02, três repetições cada;
- calibração e validação legítimas separadas;
- 46 testes aprovados;
- 22 MiB de artefatos no HDD;
- HEAD definitivo `4045598...`.

### Fase 3 — replay e autenticação: concluída com limitações documentadas

Principais resultados:

- modelo de ameaça, S03 e replay limitado validados;
- autenticação/frescor com HMAC, sessão, contador e pendências;
- gate de controle revisado: dado pendente até validação, decode somente após aceitação e fail-safe de 0,25 s;
- 15 execuções oficiais `r01–r03` com logs íntegros e checksums verificados;
- E02/E03: replay aplicado, steer até 0,3957 e desvio de ~3 m;
- E03: 6/6 replays detectados com latência 0 s, 19 FP (FPR 5,05%), sem prevenção;
- E04: 18/18 replays bloqueados antes da atuação; trajetória dentro do envelope de E01;
- E05: 376/376 mensagens legítimas aceitas, zero falso bloqueio;
- overhead de 376 quadros e 3.008 bytes por execução legítima; validação média de ~57–64 µs;
- cinco figuras e documentos conclusivos gerados a partir dos logs reais.

### Fase 4 — A1 e controle de acesso diagnóstico: concluída com limitações

Principais resultados:

- ECU sintética de quatro estados (`OPERATIONAL`, `MAINTENANCE`, `UNAVAILABLE`, `RECOVERING`) em shadow mode;
- serviço diagnóstico fictício em duas fases (REQUEST/EXECUTE) com grant de uso único e TTL de 0,5 s;
- política deny-by-default com perfis `control` e `maintenance` e regras por estado;
- E07/E08: A1 aceito sem defesa, 2,0 s de indisponibilidade e 1 alteração indevida por execução;
- E08: IDS detecta o quadro de solicitação, mas não previne a mudança de estado;
- E09: 6/6 solicitações não autenticadas rejeitadas por execução (18/18 agregado); disponibilidade 100%;
- E10: 4/4 operações legítimas aceitas por execução (12/12 agregado), zero falso bloqueio;
- E11: identidade autenticada e operação negada; estado preservado;
- latência de autenticação de 32,6–42,0 µs e de política de 4,6–7,1 µs;
- 18 execuções oficiais, seis figuras e documentos conclusivos.

### Fase 5 — A2 e gerenciamento de sessões: concluída com limitações

Principais resultados:

- gerenciador de sessões em memória com capacidade 6, cota 2 por cliente, TTL de 1,0 s e estados `FREE/ACTIVE/EXPIRED/CLOSED`;
- admissão autenticada por HMAC, limite global, cotas, duplicatas e liberação de recursos;
- E13/E14: seis identidades Sybil ocupam toda a capacidade; atendimento legítimo cai a 50%; recuperação em 0,80 s;
- E14: IDS detecta 6/6 quadros Sybil (recall 1,0, precision 0,75, FPR 0,53%), mas não previne;
- E15: 6/6 sessões Sybil rejeitadas e 2/2 legítimas atendidas;
- E16: zero falso bloqueio e aceitação 100%;
- E17: 8/12 requisições legítimas atendidas, 2 rejeições por cota e 2 por capacidade, sem bloqueio indiscriminado;
- admissão de 9,7–11,6 µs; autenticação de 35,9–38,6 µs; 2–12 quadros adicionais.

### Fase 6 — avaliação de risco inspirada no RAIL: concluída com limitações

Principais resultados:

- monitor causal com rCAN, rDEADLINE, rCURV e rTTC, disponibilidade e cobertura explícitas;
- rCAN e rCURV separaram replay aplicado (E02/E03) de replay bloqueado (E04);
- rCAN enriquecido separou A2 autenticado (E15, 0,939) de demanda legítima (E17, 0,000);
- rTTC elevou-se em operação legítima (0,63–0,67) por proximidade física, não intrusão;
- rDEADLINE permaneceu zero nas 51 execuções; rOOD adiado por falta de base;
- índice integrado dominado pelo risco físico legítimo e sem thresholds;
- 51 execuções processadas offline; nove figuras; calibração legítima documentada.

### Fase 7 — mitigação e autoridade graduada: concluída com limitações

Principais resultados:

- política determinística com seis respostas, persistência de 0,3 s e histerese de 1,0 s;
- autoridade lateral máxima 0,8 e longitudinal 0,6, com rampas e validação independente;
- proteção lateral atuante em M04: redução exploratória de 50%; confirmatória de 31,2%, sem retorno ao baseline;
- autenticação (M03) elimina o replay; M05 não acrescenta benefício físico;
- M06 sem intervenções; proteção longitudinal em shadow após S06;
- 18 execuções M01–M06 e três S06; 168 testes;
- gerenciador de resposta ~6,5 µs por tick.

### Fase 8 — avaliação consolidada: concluída com limitações

Principais resultados:

- 60/60 execuções válidas em 10 blocos × M01–M06;
- M04 vs M02: −1,006 m (31,2%; IC95% 23,5–38,0%);
- M03 vs M02: −3,011 m (95,5%; IC95% 93,3–97,3%);
- M05 vs M03: +0,026 m (sem benefício adicional);
- M06 vs M01: +0,007 m (sem intervenções);
- 12 figuras, 6 tabelas e análise por blocos;
- 177 testes.

### Fase 9 — demonstrador interativo: concluída

Principais resultados:

- aplicação web local sem dependências externas, servida pela biblioteca padrão;
- reprodução sincronizada de trajetória, CAN, risco, resposta, autoridade,
  defesa, ECU, sessões e timeline com um único relógio;
- três modos: Experiment Playback, Strategy Comparison e Scientific Results;
- três cenários: Replay (M01–M06), ECU disabling (E07–E11) e Sybil (E13–E17);
- comparação M02×M04, M02×M03, M03×M05, E07×E09, E13×E15 e E13×E17;
- sequência guiada de oito passos, sem avanço automático;
- 168 artefatos indexados, 167 reproduzíveis; uma smoke preservada sem
  `vehicle_state` é explicitamente não reproduzível;
- interface integralmente em inglês, identidade azul, sem estética de “painel
  hacker”;
- 1920×1080 e 1366×768 sem scrolling global; 9 capturas reais;
- 189 testes, 189 PASS, 0 SKIP, 0 FAIL;
- nenhuma campanha, ataque, defesa ou threshold novo; nenhum push.

### Fase 10 — consolidação final: concluída

- auditoria final de código, configurações, testes, dependências, documentação,
  artefatos, manifestos, proveniência, armazenamento e interface;
- hashes de `analysis.json`, CSVs, manifesto e figuras conferidos;
- 51 funcionais + 21 exploratórias + 60 confirmatórias preservadas;
- inconsistência de overhead corrigida: 33–40 µs é o subconjunto replay E01–E05;
  nas 51 execuções, 28–40 µs por condição e 31,4 µs agregado;
- referências bibliográficas verificadas nas fontes oficiais;
- relatório técnico em inglês, Q1–Q5, rastreabilidade C1–C6, guia de reprodução,
  índice de artefatos, guia rápido, outline de 16 slides e defesa Q&A;
- README original preservado e extensão documentada;
- pacote portátil validado em diretório independente (20 runs, 10 referências);
- regressão 189 PASS e 19/19 JS;
- release local `risk-aware-cybersecurity-v1.0`; nenhum push.

### Fases futuras

| Fase | Objetivo | Estado |
|---|---|---|
| 9 | interface de demonstração | concluída |
| 10 | documentação final e consolidação | concluída |

## 17. Resultados verificados das fases concluídas

### Baseline da Fase 1

- CAN–CARLA validado;
- handbrake e high beam efetivamente aplicados no ator;
- DoS desconhecido registrado e rejeitado sem interromper receptor;
- fuzzy original recebido/decodificado, sem detecção pelo IDS;
- IDS agregado original corrigido: precision 48,44%, recall 73,81%, F1 58,49%;
- high beam e fuzzy permaneceram limitações conhecidas do IDS.

### Reprodutibilidade da Fase 2

| Cenário | Frames | CAN RX | Resultado principal |
|---|---:|---:|---|
| S01 | 120/run | 282/run | distância e velocidade idênticas nas três runs |
| S02 | 160/run | 376/run | variação da distância 1,373%; velocidade 0,355% |

IDS temporal recalibrado:

- calibração: S01-r04 e r05;
- validação independente: S01-r06;
- FPR S01: 0/282;
- generalização S02: 27/1.128 falsos positivos, FPR 2,394%;
- nenhuma retunagem foi feita para eliminar o resultado desfavorável.

## 18. Resultados das Fases 3 a 8

### Fase 3 — replay e autenticação

Detalhes, denominadores e limitações em `REPLAY_RESULTS.md`; cinco figuras em
`/mnt/yes-carla/risk-aware-cybersecurity/results/phase3/figures/`.

| Condição | Resultado consolidado (3 repetições) |
|---|---|
| E01 | 376/376 legítimas; referência de trajetória; yaw bimodal por não determinismo do CARLA |
| E02 | 6/6 replays aplicados; steer até 0,3957; desvio ~2,98 ± 0,52 m da referência |
| E03 | 6 TP, 0 FN, 19 FP, 357 TN por execução; recall 1,0; precision 0,24; FPR 5,05%; detecta e não previne |
| E04 | 18/18 replays bloqueados; 376/376 legítimas; desvio 0,12 m, dentro do envelope de E01 |
| E05 | 376/376 legítimas autenticadas; zero falso bloqueio; desvio 0,12 m |

Overhead de autenticação:

- 376 quadros e 3.008 bytes adicionais por execução legítima;
- E04 acrescenta os 6 quadros de autenticação do replay (382 quadros, 3.056 bytes);
- validação média de 57–64 µs e P95 de 81–101 µs;
- processamento HMAC médio de 11–12 µs;
- nenhum timeout de segurança e nenhum evento de fail-safe.

Esses bytes e mensagens em `vcan0` não equivalem diretamente à ocupação de um barramento CAN físico.

### Fase 4 — A1 e controle de acesso

Detalhes, denominadores e limitações em `ECU_DISABLING_RESULTS.md`; seis
figuras em `/mnt/yes-carla/risk-aware-cybersecurity/results/phase4/figures/`.

| Condição | Resultado consolidado (3 repetições) |
|---|---|
| E06 | 100% operacional; nenhuma solicitação diagnóstica |
| E07 | 75% operacional; 2,0 s indisponível; 1 alteração indevida por execução |
| E08 | 75% operacional; 2,0 s indisponível; IDS detecta 1/1 mensagem, não previne |
| E09 | 100% operacional; 6/6 solicitações não autenticadas rejeitadas |
| E10 | 68,75% operacional (manutenção autorizada); 4/4 operações legítimas aceitas |
| E11 | 100% operacional; autenticada, mas não autorizada: 1/1 rejeitada |

Autenticação: 32,6–42,0 µs; política: 4,6–7,1 µs; 1 a 4 quadros adicionais de
8 bytes por execução; CPU 5,2–6,6% de um núcleo; RSS 67–69 MiB.

### Fase 5 — A2 e sessões

Detalhes e denominadores em `SYBIL_EXHAUSTION_RESULTS.md`; seis figuras em
`/mnt/yes-carla/risk-aware-cybersecurity/results/phase5/figures/`.

| Condição | Tempo com capacidade | Atendimento legítimo | Sybil |
|---|---:|---:|---:|
| E12 | 100% | 2/2 | — |
| E13 | 90,6% (0,75 s saturado) | 1/2 | 6/6 admitidas |
| E14 | 90,6% (0,75 s saturado) | 1/2 | 6/6 admitidas |
| E15 | 100% | 2/2 | 0/6 admitidas |
| E16 | 100% | 2/2 | — |
| E17 | 41,9% (4,65 s saturado) | 8/12 | — |

E14: TP 6, FN 0, FP 2, TN 376; precision 0,75; recall 1,0; FPR 0,53%.
Admissão de 9,7–11,6 µs; autenticação de 35,9–38,6 µs; CPU 5,0–6,3%;
RSS 66–69 MiB.

### Fase 6 — risco

Detalhes em `RISK_ASSESSMENT_RESULTS.md`; nove figuras em
`results/phase6/figures/`. Calibração em `RISK_CALIBRATION.md`.

| Cond. | rCAN máx. | rCAN s>0,3 | rCURV máx. | R_cyber | R_phys | R_int |
|---|---:|---:|---:|---:|---:|---:|
| E01 | 0,000 | 0,0 | 0,216 | 0,000 | 0,385 | 0,385 |
| E02 | 0,976 | 2,7 | 0,999 | 0,286 | 0,414 | 0,521 |
| E04 | 0,997 | 2,8 | 0,216 | 0,304 | 0,385 | 0,521 |
| E07 | 0,000 | 0,0 | 0,164 | 0,000 | 0,262 | 0,262 |
| E09 | 0,551 | 1,1 | 0,164 | 0,070 | 0,262 | 0,292 |
| E13 | 0,000 | 0,0 | 0,185 | 0,000 | 0,277 | 0,277 |
| E15 | 0,939 | 1,3 | 0,118 | 0,134 | 0,258 | 0,336 |
| E17 | 0,000 | 0,0 | 0,118 | 0,000 | 0,258 | 0,258 |

Falsos positivos de timing do IDS elevam rCAN em algumas repetições legítimas
(E05, E06, E11, E12). Processamento de 33–40 µs por tick no replay E01–E05; 28–40 µs nas médias por condição das 51 execuções (agregado 31,4 µs).

### Fase 7 — mitigação

| Condição | Yaw final (°) | Desvio máx. de M01 (m) |
|---|---:|---:|
| M01 | −1,27 ± 0,95 | 0,16 ± 0,07 |
| M02 | 22,43 ± 1,02 | 3,47 ± 0,21 |
| M03 | −2,38 ± 0,00 | 0,25 ± 0,00 |
| M04 | 9,88 ± 1,94 | 1,74 ± 0,35 |
| M05 | −2,38 ± 0,00 | 0,25 ± 0,00 |
| M06 | −2,02 ± 1,16 | 0,27 ± 0,16 |

M04 reduz 31,2% do desvio vs M02 na campanha confirmatória (50,0% exploratório). M05 não supera M03. M06 não intervém.
S06: TTC mínimo 1,96–2,04 s, gap 9,94 m, zero colisões, shield longitudinal em
shadow.

### Fase 8 — avaliação consolidada

| Condição | Desvio máx. (m) | Yaw final (°) |
|---|---:|---:|
| M01 | 0,10 ± 0,06 | −2,58 ± 0,33 |
| M02 | 3,16 ± 0,38 | 18,77 ± 2,35 |
| M03 | 0,15 ± 0,12 | −2,24 ± 0,73 |
| M04 | 2,15 ± 0,34 | 10,39 ± 2,03 |
| M05 | 0,17 ± 0,12 | −2,36 ± 0,76 |
| M06 | 0,11 ± 0,07 | −2,41 ± 0,49 |

M04 vs M02: −1,006 m (31,2%; IC95% 23,5–38,0%). M03 vs M02: −3,011 m
(95,5%). M05 vs M03: +0,026 m. M06 vs M01: +0,007 m.

## 19. Evolução dos testes

| Marco | Resultado |
|---|---:|
| Baseline Corrigido/Fase 1 | 31 PASS |
| Fase 2 concluída | 46 PASS |
| Primeira regressão completa da Fase 3 | 59 PASS |
| Gate revisado e concluído | 64 testes, 60 PASS, 4 SKIP (`vcan0`) |
| Fase 4 concluída | 88 testes, 88 PASS, 0 SKIP |
| Fase 5 concluída | 110 testes, 110 PASS, 0 SKIP |
| Fase 6 concluída | 135 testes, 135 PASS, 0 SKIP |
| Fase 7 concluída | 168 testes, 168 PASS, 0 SKIP |
| Fase 8 concluída | 177 testes, 177 PASS, 0 SKIP |
| Fase 9 concluída | 189 testes, 189 PASS, 0 SKIP |
| Fase 10 concluída | 189 testes, 189 PASS, 0 SKIP; 19/19 JS |

## 20. Guia de diretórios e arquivos

### Raiz do baseline

| Arquivo/diretório | Finalidade |
|---|---|
| `README.md` | instruções originais do repositório |
| `AGENTS.md` | regras permanentes de segurança, processo e reprodutibilidade |
| `requirements.txt` | dependências Python preservadas |
| `0_install_dependencies.sh` | instalação original; não executar indiscriminadamente |
| `1_up_environment.sh` | inicialização local preexistente, com mudanças não versionadas |
| `2_down_environment.sh` | teardown local preexistente, com mudanças não versionadas |
| `CARLA_client_module.py` | cliente CARLA original |
| `vehicle_controls_module.py` | controlador de teclado original |
| `cyberattacks_module.py` | interface dos ataques originais |
| `intrusion_detection_module.py` | inicialização do IDS original |

### Rede CAN e DBC

| Arquivo | Finalidade |
|---|---|
| `can_network/dbc.py` | carregamento e validação do DBC |
| `can_network/network.py` | encode, transporte e decode do baseline |
| `data/carla.dbc` | mensagens e agendas sintéticas |
| `data/candump_csv_parser.py` | parser dos logs antigos |
| `data/can_bus_data_analyzer.py` | estatísticas temporais antigas |
| `data/*statistics.json` | calibração original preservada |

### Ataques e defesa originais

| Arquivo | Finalidade |
|---|---|
| `attacks/denial_of_service.py` | flood DoS original |
| `attacks/reverse_engineering.py` | fuzzy/reverse engineering original |
| `defense/id_time_intrusion_detection.py` | IDS de ID e timing corrigido |

### Infraestrutura experimental

| Arquivo | Responsabilidade |
|---|---|
| `experimental/config.py` | configurações canônicas e hashes |
| `experimental/clock.py` | associação temporal CAN→frame |
| `experimental/events.py` | envelope e validação de eventos |
| `experimental/logger.py` | JSONL, flush, IDs únicos e checksums |
| `experimental/provenance.py` | associação conservadora de emissão/recepção |
| `experimental/serializers.py` | controles, estado e sensores com unidades |
| `experimental/scenarios.py` | sequências determinísticas de comandos |
| `experimental/calibration.py` | estatísticas temporais separadas por run |
| `experimental/replay.py` | plano limitado, fixture e guarda de `vcan` |
| `experimental/authentication.py` | HMAC, sessão, contador, frescor e pendências |
| `experimental/control.py` | gate de decode/aplicação, rejeição de quadros e fail-safe |
| `experimental/diagnostic.py` | protocolo diagnóstico fictício, requisições e decisões |
| `experimental/ecu.py` | ECU sintética de quatro estados e configuração diagnóstica |
| `experimental/access_control.py` | política deny-by-default, grants, TTL e duplicatas |
| `experimental/diagnostic_gateway.py` | autenticação → autorização → transição de estado |
| `experimental/sessions.py` | gerenciador de sessões, capacidade, cotas, TTL e protocolo |
| `experimental/session_gateway.py` | autenticação de frota → admissão de sessão |
| `experimental/risk/configuration.py` | parâmetros, presets e validação |
| `experimental/risk/indicators.py` | rCAN, rDEADLINE, rCURV, rTTC e deduplicação |
| `experimental/risk/aggregation.py` | Noisy-OR, cobertura e índices parciais |
| `experimental/risk/monitor.py` | monitor causal reutilizável offline/runtime |
| `experimental/mitigation/reference.py` | referência operacional do planejador |
| `experimental/mitigation/policies.py` | respostas, limiares e prioridade |
| `experimental/mitigation/authority.py` | autoridade graduada e mistura |
| `experimental/mitigation/shields.py` | proteção lateral e longitudinal |
| `experimental/mitigation/safety_constraints.py` | validação, taxas e fail-safe |
| `experimental/mitigation/response_manager.py` | seleção, persistência e histerese |

### Configurações

| Arquivo | Finalidade |
|---|---|
| `configs/experiments/S01.json` | cenário legítimo longitudinal |
| `configs/experiments/S02.json` | cenário legítimo com curva |
| `configs/experiments/S03.json` | base do cenário de replay |
| `configs/experiments/S03_replay.json` | captura, janela, intervalo e limite do replay |
| `configs/experiments/S04.json` | cenário de disponibilidade da ECU |
| `configs/experiments/S04_diagnostic.json` | agenda diagnóstica, TTL, timeout e recuperação |
| `configs/experiments/S05.json` | cenário de disponibilidade de sessões |
| `configs/experiments/S05_sessions.json` | capacidade, cotas, TTL e agenda de sessões |
| `configs/risk/phase6_calibration.json` | parâmetros calibrados e fontes |
| `configs/experiments/S06.json` | cenário legítimo com veículo líder |
| `configs/ids/phase2_temporal_20hz.json` | baseline temporal validado a 20 Hz |

### Reprodução e probes

| Diretório/arquivo | Finalidade |
|---|---|
| `reproduction/phase1/` | probes CARLA, GUI, baseline integrado e IDS |
| `reproduction/phase2/run_scenario.py` | executor legítimo sincronizado |
| `reproduction/phase2/calibrate_ids.py` | calibração/validação separadas |
| `reproduction/phase2/analyze_repetitions.py` | integridade e reprodutibilidade |
| `reproduction/phase3/run_replay_experiment.py` | executor E01–E05 |
| `reproduction/phase3/run_campaign.py` | 15 execuções oficiais com verificação entre condições |
| `reproduction/phase3/analyze_replay_results.py` | consolidação das métricas de replay |
| `reproduction/phase3/plot_replay_results.py` | cinco figuras derivadas dos logs |
| `reproduction/phase4/run_ecu_experiment.py` | executor S04 e condições E06–E11 |
| `reproduction/phase4/run_campaign.py` | 18 execuções oficiais com verificação entre condições |
| `reproduction/phase4/analyze_ecu_results.py` | métricas de disponibilidade, segurança, detecção e overhead |
| `reproduction/phase4/plot_ecu_results.py` | seis figuras derivadas dos logs |
| `reproduction/phase5/run_session_experiment.py` | executor S05 e condições E12–E17 |
| `reproduction/phase5/run_campaign.py` | 18 execuções oficiais com hash do executor |
| `reproduction/phase5/analyze_session_results.py` | disponibilidade, atendimento, detecção e overhead |
| `reproduction/phase5/plot_session_results.py` | seis figuras derivadas dos logs |
| `reproduction/phase6/loader.py` | leitura causal e replay do IDS congelado |
| `reproduction/phase6/calibrate.py` | calibração legítima |
| `reproduction/phase6/offline_analysis.py` | avaliação das 51 execuções |
| `reproduction/phase6/analyze_risk.py` | agregação, correlações e sensibilidade |
| `reproduction/phase6/figures.py` | nove figuras derivadas dos logs |
| `reproduction/phase6/provenance.py` | hashes de código, configuração e resultados |
| `reproduction/phase7/rcan_analysis.py` | caracterização de evidências e falsos positivos |
| `reproduction/phase7/offline_shadow.py` | avaliação shadow das 51 execuções |
| `reproduction/phase7/run_following_experiment.py` | cenário legítimo S06 com veículo líder |
| `reproduction/phase7/run_mitigation_experiment.py` | executor M01–M06 |
| `reproduction/phase7/analyze_mitigation.py` | agregação, comparação e custo |
| `reproduction/phase7/figures.py` | nove figuras derivadas dos logs |
| `reproduction/phase8/audit.py` | auditoria de proveniência das Fases 3–7 |
| `reproduction/phase8/run_campaign.py` | 10 blocos × M01–M06 com ordem reproduzível |
| `reproduction/phase8/analyze.py` | métricas, contrastes e bootstrap |
| `reproduction/phase8/figures.py` | 12 figuras consolidadas |
| `reproduction/phase8/stats.py` | utilitários estatísticos testáveis |

### Testes

| Arquivo | Cobertura |
|---|---|
| `tests/test_baseline_characterization.py` | DBC, receptor, IDS, ataques e agendas originais |
| `tests/integration/test_socketcan_integration.py` | quatro testes reais em `vcan0` |
| `tests/test_experimental_infrastructure.py` | configuração, tempo, logger, proveniência, calibração e unidades |
| `tests/test_replay_authentication.py` | replay, autenticação, frescor, timeout, contador, vcan e gate de controle |
| `tests/test_ecu_diagnostic.py` | ECU, transições, política, grants, protocolo, gateway e separação de credenciais |
| `tests/test_session_manager.py` | capacidade, cotas, TTL, duplicatas, gateway e alta demanda |
| `tests/test_risk_monitor.py` | indicadores, Noisy-OR, cobertura, causalidade, reset e sensibilidade |
| `tests/test_mitigation.py` | respostas, autoridade, validação, fail-safe, reset e determinismo |
| `tests/test_deadline_fixtures.py` | fixtures temporais de rDEADLINE |
| `tests/test_phase8_stats.py` | redução relativa, contraste pareado, bootstrap e sumário |

### Documentação especializada

| Documento | Conteúdo |
|---|---|
| `PROJECT_CONTEXT.md` | contexto acadêmico e referências |
| `HARDWARE_REPORT.md` | hardware e capacidade |
| `ENVIRONMENT_REPORT.md` | SO, ferramentas e compatibilidade |
| `STORAGE_REPORT.md` | armazenamento e limpeza controlada |
| `REPOSITORY_ANALYSIS.md` | arquitetura original e fluxo de controle |
| `RAIL_ANALYSIS.md` | metodologia RAIL e adaptações |
| `BASELINE_VALIDATION.md` | evidências dos testes do baseline |
| `BASELINE_ISSUES.md` | problemas B1–B10 e estado |
| `BASELINE_FIXES.md` | correções B1–B4 |
| `BASELINE_COMPARISON.md` | baseline original versus corrigido |
| `BENCHMARK_REPORT.md` | benchmark leve da Fase 1 |
| `EXPERIMENTAL_ARCHITECTURE.md` | arquitetura da Fase 2 |
| `TEMPORAL_SYNCHRONIZATION.md` | relógios e política temporal |
| `DATA_SCHEMA.md` | arquivos, campos, unidades e proveniência |
| `SCENARIO_PROTOCOL.md` | S01/S02 e critérios de execução |
| `IDS_CALIBRATION.md` | calibração temporal e FPR independente |
| `REPLAY_THREAT_MODEL.md` | ameaça, defesa e critérios da Fase 3 |
| `REPLAY_EXPERIMENT.md` | protocolo e métricas pré-registradas |
| `MESSAGE_AUTHENTICATION.md` | formato, verificação, estados e limitações da autenticação |
| `REPLAY_RESULTS.md` | resultados consolidados das 15 execuções oficiais |
| `ECU_DISABLING_THREAT_MODEL.md` | ameaça A1 e critérios da Fase 4 |
| `ECU_DISABLING_EXPERIMENT.md` | protocolo S04 e métricas pré-registradas |
| `DIAGNOSTIC_ACCESS_CONTROL.md` | protocolo, política, grants e limitações |
| `ECU_DISABLING_RESULTS.md` | resultados das 18 execuções oficiais |
| `PHASE_4_REPORT.md` | consolidação da Fase 4 |
| `SYBIL_EXHAUSTION_THREAT_MODEL.md` | ameaça A2 e critérios da Fase 5 |
| `SYBIL_EXHAUSTION_EXPERIMENT.md` | protocolo S05 e métricas pré-registradas |
| `SECURE_SESSION_MANAGEMENT.md` | modelo, admissão, cotas e limitações |
| `SYBIL_EXHAUSTION_RESULTS.md` | resultados das 18 execuções oficiais |
| `PHASE_5_REPORT.md` | consolidação da Fase 5 |
| `RAIL_DATA_INVENTORY.md` | inventário de dados para a futura adaptação do RAIL |
| `RISK_ASSESSMENT_ARCHITECTURE.md` | arquitetura do monitor |
| `RAIL_ADAPTATION.md` | equações reproduzidas, adaptações e rastreabilidade |
| `RISK_INDICATORS.md` | definição e limitações dos indicadores |
| `RISK_CALIBRATION.md` | calibração legítima, presets e sensibilidade |
| `RISK_ASSESSMENT_RESULTS.md` | resultados das 51 execuções |
| `PHASE_6_REPORT.md` | consolidação da Fase 6 |
| `RISK_RESPONSE_ARCHITECTURE.md` | arquitetura da resposta |
| `RESPONSE_POLICY.md` | política e prioridades |
| `GRADED_AUTHORITY.md` | autoridade, limites e validação |
| `SHIELD_VALIDATION.md` | validação complementar e shadow |
| `MITIGATION_RESULTS.md` | resultados M01–M06 e offline |
| `PHASE_7_REPORT.md` | consolidação da Fase 7 |
| `EVALUATION_PROTOCOL.md` | protocolo congelado da Fase 8 |
| `CONSOLIDATED_RESULTS.md` | resultados e respostas Q1–Q5 |
| `STATISTICAL_ANALYSIS.md` | contrastes, bootstrap e limitações |
| `BASELINE_COMPARISON_FINAL.md` | comparação final com baseline |
| `THREATS_TO_VALIDITY.md` | ameaças à validade |
| `PHASE_8_REPORT.md` | consolidação da Fase 8 |
| `DEMONSTRATOR_ARCHITECTURE.md` | arquitetura, endpoints e modelo temporal do demonstrador |
| `DEMONSTRATOR_USER_GUIDE.md` | início, controles, modos, recuperação e limitações |
| `DEMO_SCRIPT.md` | sequência de apresentação, seleções e perguntas prováveis |
| `PHASE_9_REPORT.md` | consolidação da Fase 9 |
| `FINAL_TECHNICAL_REPORT.md` | relatório técnico final em inglês |
| `PHASE_10_REPORT.md` | encerramento da Fase 10 |
| `PROJECT_FINAL_REPORT.md` | entrega executiva |
| `SCIENTIFIC_CONSOLIDATION.md` | Q1–Q5 |
| `CONTRIBUTION_TRACEABILITY.md` | C1–C6 |
| `FINAL_AUDIT.md` | auditoria e correções |
| `REPRODUCIBILITY_GUIDE.md` | reprodução |
| `REFERENCES.md` / `references.bib` | bibliografia verificada |
| `QUICK_DEMO_GUIDE.md` | demonstração 3/5/10 min |
| `PRESENTATION_OUTLINE.md` | 16 slides |
| `DEFENSE_QA.md` | perguntas de avaliação |
| `ARTIFACT_INDEX.md` | índice de artefatos |
| `screenshots/` | capturas reais da interface em 1920×1080 e 1366×768 |
| `RESULTS_SUMMARY.md` | resumo para demonstração |
| `PHASE_0_REPORT.md` a `PHASE_3_REPORT.md` | consolidação de cada fase concluída |
| `PROGRESS_LOG.md` | registro cronológico das atividades |
| `ROADMAP.md` | fases, gates e critérios |
| `PROJECT_MASTER_GUIDE.md` | este guia mestre |

## 21. Definições essenciais

| Termo | Definição neste projeto |
|---|---|
| Baseline Original | comportamento do repositório antes das correções B1–B4 |
| Baseline Corrigido | baseline com apenas correções necessárias ao funcionamento original |
| Ground truth | informação privilegiada usada somente para avaliar o experimento |
| Proveniência | associação entre emissão controlada e observação CAN |
| Detecção | geração de alerta; não impede necessariamente o comando |
| Prevenção | rejeição antes da aplicação no veículo |
| Frescor | garantia experimental de que o contador autenticado é novo na sessão |
| Frame CARLA | passo discreto da simulação |
| Frame CAN | mensagem transportada por SocketCAN; não confundir com frame CARLA |
| `vcan0` | interface SocketCAN exclusivamente virtual usada nos testes |
| Fixture de replay | mensagem legítima capturada pelo próprio executor e reproduzida de forma limitada |
| Shield | mecanismo futuro que restringe ações com base em segurança ciberfísica; ainda não implementado |
| Fail-safe de comunicação | estado limitado em caso de silêncio autenticado; não usa risco e não é apresentado como shield |
| FPR | falsos positivos divididos pelo total de exemplos negativos |
| Precision | TP/(TP+FP) |
| Recall | TP/(TP+FN) |
| F1 | média harmônica entre precision e recall |

## 22. Problemas e limitações conhecidos

- B1–B4 foram corrigidas e testadas.
- O encerramento do CARLA pode produzir SIGSEGV residual, embora recursos sejam liberados.
- A GUI original possui limitação de bootstrap em modo síncrono.
- O IDS temporal permanece sensível a jitter; em S03 o FPR foi de 5,05% e não foi retunado.
- Um único `vcan0` não identifica inequivocamente mensagens idênticas concorrentes.
- `vcan` não modela bitrate, arbitragem e ocupação física de um CAN real.
- O truncamento HMAC de 32 bits é uma limitação consciente da prova de conceito.
- Estado e sensores do CARLA não representam automaticamente dados disponíveis a uma ECU real.
- Três repetições são validação funcional inicial, não avaliação estatística definitiva.
- O CARLA não foi fisicamente determinístico entre processos com comandos idênticos; a dispersão de E01 é usada como envelope de ruído.
- A prevenção de E04 cobre os eventos de replay configurados, não segurança geral.
- A A1 da Fase 4 é um modelo sintético de uma assistência em shadow mode; não desabilita sistema automotivo real.
- A ECU sintética não atua no veículo: a indisponibilidade é lógica e registrada, não física.
- O IDS da Fase 2 não observa o estado interno da ECU; detecção de mensagem não é detecção de indisponibilidade.
- O vínculo canal↔credencial do controle de acesso é uma construção experimental, não SecOC.
- O gerenciador de sessões da Fase 5 é abstrato e shadow-only, não um protocolo automotivo de sessões.
- A Fase 5 usa credencial de frota compartilhada; a identidade por cliente é autenticada pelo payload, não por chave exclusiva.
- A saturação de E17 é demanda legítima elevada, não ataque; rejeições por cota/capacidade não são falsos bloqueios.
- O rCAN herda falsos positivos de timing do IDS congelado; alertas em canais de serviço são filtrados por topologia e reportados na variante raw.
- O rCURV depende de referência privilegiada do planejador e de gate de estabilidade.
- O rTTC mede proximidade física e é elevado em operação legítima; não é detector de intrusão.
- rDEADLINE não foi exercitado pelos logs; rOOD está indisponível.
- O índice integrado não é probabilidade e não possui thresholds de intervenção.
- A mitigação por risco reduz o desvio do replay em 31,2% (confirmatório; 50% exploratório), mas não supera a autenticação.
- A autoridade lateral limitada deixa 20% do comando corrompido; a latência de ativação é ~0,5 s.
- A proteção longitudinal permanece em shadow; S06 não atingiu limiar seguro de atuação.
- O filtro de altitude do rTTC foi aplicado na Fase 7 e não retroagiu à Fase 6.
- O fail-safe e a política são experimentais e não certificados.
- A campanha ampliada (10 blocos) reduziu a estimativa de eficácia da mitigação de 50% para 31,2%; a diferença é limitação de amostra pequena, não erro de cálculo.
- A mitigação integrada (M05) não acrescenta benefício físico à autenticação (M03).
- A referência primária é a média M01 da campanha; não é entrada operacional.
- Dez blocos não sustentam generalização para outras máquinas, mapas ou seeds.

## 23. Armazenamento e artefatos

Estrutura principal no HDD:

```text
/mnt/yes-carla/risk-aware-cybersecurity/
├── backups/
├── references/
├── datasets/
├── logs/
├── results/
│   ├── phase2/
│   └── phase3/
├── recordings/
├── benchmarks/
├── cache/
└── temp/
```

O limite operacional é interromper execuções que possam ampliar significativamente a raiz quando houver menos de 5 GiB livres. Dados brutos, imagens, vídeos, logs e resultados extensos não devem ser versionados.

Estado ao final da Fase 7: 62 MiB em `results/phase3/`, 75 MiB em
`results/phase4/`, 60 MiB em `results/phase5/`, 17 MiB em `results/phase6/` e
94 MiB em `results/phase7/` e 184 MiB em `results/phase8/`; raiz com 19 GiB livres e HDD com ~156 GiB livres.
CARLA e seus logs residem no HDD por symlink.

## 24. Procedimento de validação

Ordem recomendada para qualquer nova funcionalidade:

1. confirmar branch, HEAD, status Git, espaço e `vcan0`;
2. implementar contrato/configuração em módulo independente;
3. escrever testes unitários sem CARLA;
4. executar regressão independente do simulador;
5. validar SocketCAN real somente em `vcan`;
6. executar um probe CARLA curto;
7. verificar checksums, contagens, proveniência e teardown;
8. executar repetições oficiais;
9. analisar logs e gerar gráficos;
10. documentar limitações e somente então criar commit seletivo.

Comando de regressão no ambiente correto:

```bash
.venv/bin/python -m unittest discover -v
```

O Python 3.12 do sistema não possui o módulo CARLA e não deve ser usado para esta suíte.

## 25. Regras permanentes

- trabalhar somente com CARLA, componentes sintéticos e SocketCAN virtual;
- nunca usar interface CAN física;
- não instalar, atualizar ou remover componentes sem autorização;
- preservar as alterações locais anteriores;
- não executar reset destrutivo, clean, push ou publicação;
- não fornecer rótulos privilegiados ao IDS ou à defesa;
- não ajustar detectores usando o conjunto final de avaliação;
- registrar falhas e resultados negativos;
- distinguir detecção, prevenção, risco e mitigação;
- não iniciar uma nova fase sem aprovação.

## 26. Próximo gate

As Fases 0 a 10 estão concluídas com limitações documentadas; os gates foram
atendidos (regressão completa, 60 execuções confirmatórias, 51 funcionais, 21
exploratórias, auditoria, protocolo, métricas, gráficos, demonstrador offline,
capturas, relatório final, pacote portátil e commits locais).

A entrega é identificada pela tag local `risk-aware-cybersecurity-v1.0`. Não há
fase seguinte aprovada; qualquer continuação científica exige novo escopo e
aprovação explícita.
