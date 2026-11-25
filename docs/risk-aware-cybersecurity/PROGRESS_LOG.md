# Registro de progresso

## 24/11/2026 — Fase 0

### Decisões

- limitar a sessão a diagnóstico e documentação;
- preservar worktree suja e HEAD destacado;
- usar CARLA 0.9.15/Python 3.9 existentes como baseline recomendado;
- tratar RAIL como referência metodológica;
- não criar `vcan0`, instalar pacotes, criar branch ou executar ataques;
- registrar discrepância da taxonomia SoK v5 antes de congelar os experimentos.

### Comandos/consultas executados (resumo reproduzível)

- Git: `git status --short --branch`, `git rev-parse`, `git log -1`, `git remote -v`, `git diff --stat`, `rg --files`.
- Hardware/SO: `lscpu`, `free -h`, `lsblk`, `df -hT`, `lspci -nnk`, `nvidia-smi`, `modinfo`, `lsmod`, `ps`, `uname -a`, leitura de `/etc/os-release`.
- Gráficos/CUDA: `nvcc --version`, inventário de ICDs Vulkan e `ldconfig`; `glxinfo`/`vulkaninfo` não encontrados.
- Rede CAN: `ip -details link show`, consulta do módulo `vcan`, inventário de can-utils; primeira consulta falhou no sandbox e foi repetida, com autorização, somente leitura fora dele.
- Ambiente: versões/imports Python, `pip check`, comparação de `requirements.txt`, `compileall` e `load_and_validate('data/carla.dbc')`.
- CARLA: duas janelas controladas com `timeout`; 30 s não bastaram. Em 90 s, cliente 0.9.15 conectou na porta 2100, obteve Town10HD_Opt e configurações; servidor encerrado pelo timeout.
- RAIL: clone raso temporário em `/tmp/rail-inspection.h6CyKj/RAIL`, sem instalação; commit e código inspecionados.
- Fontes públicas: CARLA docs/release 0.9.15, SoK arXiv v5, USENIX RAIL e repositório RAIL.

### Resultados

- hardware amplamente suficiente; raiz criticamente cheia;
- ambiente Python completo e consistente;
- CARLA off-screen/RPC/mapa aprovados;
- vcan suportado, mas interface não criada/testada;
- nenhum teste automatizado no repositório;
- fluxo de controle e pontos de integração mapeados;
- RAIL completo incompatível como dependência direta.

### Falhas e limitações

- `nvidia-smi` e netlink falharam no sandbox; funcionaram fora dele, evidenciando limitação do sandbox.
- primeiro teste CARLA: RPC não pronta em 30 s; segundo teste concluiu dentro de 90 s.
- OpenGL/Vulkan não tiveram versão consultada por falta das ferramentas.
- nenhuma medição de FPS/latência/sensores/CAN completo foi feita.

### Arquivos criados

Somente `AGENTS.md` e `docs/risk-aware-cybersecurity/*.md`. Nenhum arquivo funcional alterado.

## 24/11/2026 — Fase 1, etapas 1.0–1.2

### Armazenamento

- Revalidado com `df`, `df -i`, `lsblk`, `findmnt`, `du`, `lsof`, `journalctl` e inventário Snap.
- Raiz: ~1,3 GiB disponíveis; HDD: ~157 GiB disponíveis e gravável; inodes normais.
- `du` visível (~47,7 GiB) diverge de `df` (~365 GiB usados). Cinco homes de outros usuários não são legíveis por `rescue`; `sudo -n` não está disponível. Arquivos apagados abertos visíveis são pequenos.
- Candidatos foram medidos e registrados em `STORAGE_REPORT.md`; nenhuma remoção/movimentação ocorreu.
- Gate: testes CARLA completos permanecem bloqueados até liberação aprovada de espaço.

### Preservação Git

- Commit base confirmado: `b59851eac20eb4f042e41c0ea0435cd02361da2e`.
- Mudanças anteriores: `.gitignore`, `1_up_environment.sh`, `2_down_environment.sh`, `reproduction/`. Mudanças Fase 0: `AGENTS.md` e `docs/`.
- Ignorados relevantes: `.run/`, `.venv`, `carla-0-9-15`, caches bytecode. Nenhum arquivo com nome indicativo de credencial/segredo no conjunto alterado.
- Backup verificável criado no HDD em `/mnt/yes-carla/project-backups/yes-carla-can_phase1_prebranch_20261124/`; quatro checksums SHA-256 aprovados.
- Branch `feature/risk-aware-cybersecurity` criada sem commit/stash; status antes/depois idêntico.

### Bibliografia

- SoK v5 adotado: replay I4; desabilitação direta e overwhelming sob A1; A2 Sybil Exhaustion; DI2 Patching & Implementation e DI4 Message Authentication.
- Três cenários mantidos provisoriamente; nenhuma implementação iniciada.

### Arquivos alterados nesta etapa

- Criado `STORAGE_REPORT.md`.
- Atualizados `PROJECT_CONTEXT.md`, `REPOSITORY_ANALYSIS.md`, `ENVIRONMENT_REPORT.md` e este log.
- Nenhum código funcional alterado.

## 24/11/2026 — Fase 1, retomada 1.0 e validação parcial 1.3–1.8

### Limpeza controlada

- Cache pip removido pelo mecanismo oficial: 465 arquivos, 2.235,8 MB.
- Quatro `.crdownload` antigos totalizando 1.517.125.632 B removidos após confirmação de ausência de descritores abertos.
- Instalador `chatgpt_amd64.deb` movido ao HDD; SHA-256 idêntico antes/depois.
- Clone RAIL limpo movido ao HDD, preservando commit `58363ad49f1dd65c9135ff7d733f24a5f474cd4c`.
- Miniconda incompleto de 799.480.325 B removido somente após verificar ausência de uso, serviços e configurações. `/home/rescue/miniconda3` e `/mnt/yes-carla/n4s_env` preservados.
- Journal e Snap ficaram pendentes: `sudo` exige senha; `snap list --all` não respondeu em 8 s.
- Raiz: 1,20 → 6,08 GiB livres. HDD: 155,55 GiB livres ao final.

### Organização do HDD

- Criada `/mnt/yes-carla/risk-aware-cybersecurity/` com backups, references, datasets, logs, results, recordings, benchmarks, cache e temp.
- Escrita de 128 MiB com `fdatasync`: 83,1 MB/s; arquivo temporário removido.
- Logs, caches e temporários dos testes CARLA foram direcionados ao HDD; crescimento da raiz durante o baseline <2 MiB.

### CARLA e GUI

- CARLA servidor/cliente 0.9.15, Town10HD_Opt e cinco ticks: PASS.
- Veículo: comando throttle, 69,122 m, 1,492 m/s; nova consulta confirmou zero atores.
- Sincronismo 20 Hz: 40 frames contíguos; configurações restauradas.
- GNSS/IMU/radar: 39 amostras a 20 Hz; RGB: 37 amostras a ~19,46 Hz; frames e timestamps consistentes.
- X11/Tk/Pygame: PASS, tela 1920×1080 e surface 320×180.
- Teardown limpou porta, processos, GPU e atores, mas o CARLA reportou SIGSEGV após Ctrl-C; nenhum core dump foi criado.

### Testes e falhas

- Criados `reproduction/phase1/carla_baseline_probe.py` e `tests/test_baseline_characterization.py`.
- 16 testes `unittest`, 0,028 s, todos executados com sucesso como caracterização.
- Reproduzidos: `KeyError` em ID desconhecido; formato incompatível de IDs no IDS; falso positivo temporal com tráfego regular; payloads de luz decodificam como zero.
- `vcan0` não criada: `sudo -n modprobe vcan` retornou `sudo: a password is required`. CAN integrado, ataques/IDS ao vivo e GUI completa ficaram bloqueados.

### Benchmark

- Off-screen renderizado: CPU CARLA 333,6%, GPU 88%, VRAM 5.353 MiB.
- No-rendering: CPU 175,9%; regime estabilizado ~56,4 W e 33,4% GPU.
- Veículo + sensores: CPU 233,2%, GPU 52%, VRAM 5.470 MiB; 1.000 ticks/50 s simulados em 9,533 s.
- Artefatos brutos em `/mnt/yes-carla/risk-aware-cybersecurity/{logs/baseline,benchmarks}/phase1-20261124/`.

### Decisão de gate

Fase 1 **parcialmente concluída**. Não avançar à Fase 2 antes de validar SocketCAN/CAN–CARLA ou obter aceitação formal dessa limitação e decidir sobre correções B1–B4.

## 24/11/2026 — Fase 1, correção do baseline

### Estado administrativo

- Confirmado por código e scripts: somente `vcan0`; nenhuma `vcan1` ou regra de encaminhamento.
- Nome livre, nenhum processo CAN e nenhuma interface CAN física.
- Operador recebeu bloco único para `modprobe vcan` e criação temporária de `vcan0`.
- `vcan0` continuou ausente durante esta execução; atividades ao vivo ficaram bloqueadas sem impedir trabalho independente.

### Correções sequenciais

- B1: 2 erros reproduzidos; validação de ID/DLC antes do decode; 3/3 específicos e 17/17 regressão.
- B2: ID legítimo reproduziu falha; normalização inteira; 6/6 detector e 19/19 regressão.
- B3: falso positivo periódico reproduzido; intervalos por ID e janela calibrada; 13/13 detector e 26/26 regressão.
- B4: 8 falhas de luz reproduzidas; DBC 32 bits e payloads formais; 5/5 ataques e 27/27 regressão.
- Descoberta final parcial: 31 testes, 27 PASS e 4 SKIP por ausência de `vcan0`.

### IDS offline

- Log dividido temporalmente: 4.106 mensagens de calibração (60%) e 2.650 legítimas de avaliação (40%).
- Legítimo: FPR 0; DoS desconhecido: F1 1,0; hand brake: F1 0,787/latência 0,10 s; high beam: recall 0.
- Unidade: mensagem. Rótulos usados apenas na métrica. Resultado não substitui teste ao vivo.

### Encerramento CARLA

- Servidor vazio/off-screen confirmado em 0.9.15/Town10HD_Opt.
- SIGTERM ao PID exato encerrou em ~1,8 s, mas UE4 retornou 139/SIGSEGV, igual ao Ctrl-C.
- Porta, processo e GPU foram liberados; nenhum core persistido. B5 classificada como limitação residual isolada.

### Reprodutibilidade

- Criados `BASELINE_FIXES.md` e `BASELINE_COMPARISON.md`.
- Patch funcional isolado no HDD: SHA-256 `9242a12d90f9b31cb47543222b1412888942f61cc9359eb2b8819fbeda6dafdb`.
- Status da identidade: `corrected-unit-tested-can-integration-pending`.

## 24/11/2026 — Fase 1, validação integrada final

- `vcan0` confirmada `UP,LOWER_UP`, `link/can`, tipo 280; nenhuma interface física.
- Quatro testes SocketCAN PASS: sockets independentes, tipo virtual, timestamp do kernel e continuidade após ID desconhecido.
- CARLA 0.9.15/Town10HD_Opt, síncrono 20 Hz, low/off-screen renderizado, RGB 320×180.
- Fluxo completo comprovado: 65,273 m sob comando legítimo; handbrake aplicado; high beam no ator.
- Ataques limitados: handbrake 12 frames, high beam 3, DoS 20. Ground truth por janelas não sobrepostas, nunca fornecido ao IDS.
- IDS após incluir fuzzy: 31 TP, 71 TN, 33 FP, 11 FN; precision 0,4844, recall 0,7381, F1 0,5849. High beam e fuzzy não detectados.
- Tempo: 3,000 s simulado/3,062 s real; SocketCAN usa relógio de parede e CARLA usa tempo simulado.
- GUI original abriu Pygame/X11 e sockets, mas bootstrap síncrono exigiu ticks externos; B9 documentada.
- Regressão final: 31 PASS, 0 FAIL, 0 SKIP; `compileall`, `pip check` e `git diff --check` aprovados.
- Atores, clientes, porta e processos liberados; run final código 130/1, sem perda de artefatos.
- Evidência JSON SHA-256 `99b0d598f254e5693dabf16feb82aff309531af2752a91ffb96fb0689c32c0ff`.
- Fuzzy original ao vivo: 7 frames em 5 s, IDs `0x60C/0x60D`, todos decodificados, zero alertas; SHA-256 `f24a38d3b72db9e27c0581504d9e0c33f844737c244fcc265c875c70c64ee079`.
- Commit funcional B1–B4: `fbe6019ce5351b41915a64ec59d7bf96232af607`.
- Baseline Corrigido definitivo (código, testes e probes): `f14678d518740657d54289ef948a3f5e28d71f06`.

## 25/11/2026 — Fase 2, instrumentação e reprodutibilidade

- Confirmados branch/HEAD, Baseline Corrigido, mudanças locais preservadas, `vcan0`, raiz e HDD; 31 testes herdados PASS.
- Implementados contratos JSON de S01/S02, associação `next_tick_apply`, eventos JSONL, hashes, proveniência separada, serializadores e calibração por runs.
- Instrumentado o caminho intended→DBC→vcan0→decode→apply→estado/sensores, sem autopilot e sem ataque novo.
- Ensaios diagnósticos mostraram que `fsync` periódico perturbava a agenda CAN; política final usa line buffering e `fsync` no fechamento.
- S01 r04–r06 e S02 r01–r03: integridade e tolerâncias aprovadas. S01-r07 validou drenagem final e ausências explícitas.
- IDS calibrado em S01 r04+r05 e validado em r06: 0/282 FP. Em S02: 27/1.128 FP, sem retuning.
- Evidência Fase 1 esclarecida: 65,273 m, 4,618 m/s e 3 s pertenciam a segmentos/métricas diferentes.
- Regressão final: 46 PASS, 0 FAIL, 0 SKIP; `pip check`, `compileall` e `git diff --check` PASS.
- CARLA encerrado com saída controlada 130; porta/processos/GPU liberados. `vcan0` permaneceu para remoção pelo operador.
- Armazenamento final: ~6,28 GiB livres na raiz, ~155,55 GiB no HDD, 22 MiB de artefatos Fase 2.
- Commits locais técnicos: `6ee4227` e `22e3817`; nenhuma publicação remota.

## 25/11/2026 — retomada e revisão do gate da Fase 3 após mudança de ambiente

- Estado preservado: branch `feature/risk-aware-cybersecurity`, HEAD `96cf8cd`, cinco smoke runs `r00` com `SHA256SUMS` verificados.
- Ambiente revalidado de forma direcionada, sem repetir a Fase 0: `.venv` Python 3.9.25; módulo carla 0.9.15 presente; can 4.6.1, numpy 2.0.2, pandas 2.2.3, matplotlib 3.9.2; DBC com 10 mensagens. Porta 2000 fechada e `vcan0` ausente no início da retomada.
- Armazenamento: inventário não destrutivo (raiz 4,1 GiB livres, HDD 156 GiB). Removidos apenas caches de usuário autorizados (Chrome 1,1 GiB, torch 222 MiB, panda3d 53 MiB), levando a raiz a 5,4 GiB. Proposta adicional aguardando execução administrativa: revisões snap desabilitadas 5,35 GiB, journal 1,2 GiB, apt 116 MiB, `anydesk.trace` 115 MiB.
- Backup verificável das alterações locais: `/mnt/yes-carla/risk-aware-cybersecurity/backups/pre-phase3-resume-20261125/local_changes_snapshot.tar.gz` com arquivo `.sha256`.
- Gate revisado: dados ficam pendentes; autenticação valida ID, tamanho, sessão, MAC, ambiguidade, ordem, timeout e contador antes do decode; snapshot de controle imutável; fail-safe após 0,25 s de silêncio autenticado; nenhuma dependência de ground truth.
- Correções defensivas mínimas: `ControlFrameRejected` para ID desconhecido, payload inválido e erro de decode; receptor devolve decisão de rejeição para ID não protegido e autenticação não reconhecida em vez de lançar exceção. Nenhum critério de teste foi afrouxado.
- Regressão: 64 testes, 60 PASS, 4 SKIP (`vcan0`), 0 FAIL. `git diff --check`, `compileall` e `pip check` aprovados.
- Análise e gráficos implementados (`analyze_replay_results.py`, `plot_replay_results.py`) e validados somente nos smoke runs.
- Achado registrado: o estado físico do CARLA divergiu entre smoke runs com comandos aplicados idênticos (até ~0,25 m antes da janela de replay); a dispersão de E01 será usada como referência de ruído e nenhuma diferença menor será atribuída ao ataque.
- Pré-registro do protocolo e das métricas em `REPLAY_EXPERIMENT.md`; mecanismo descrito em `MESSAGE_AUTHENTICATION.md`.
- Commit local seletivo `eb257a6` (gate, testes, executor, análise e gráficos). Alterações locais anteriores permanecem preservadas.
- Pendente: criação de `vcan0`, limpeza administrativa, CARLA e 15 execuções oficiais `r01–r03`.

## 25/11/2026 — Fase 3, campanha oficial e consolidação

- `vcan0` criada pelo operador, virtual (`/sys/devices/virtual/net/vcan0`, tipo 280), sem interface física; raiz com 15 GiB livres após limpeza administrativa autorizada (revisões snap 5,35 GiB, journal, apt e log do AnyDesk).
- CARLA 0.9.15 iniciado somente como servidor (Town10HD_Opt, off-screen, low, sem áudio); cliente interativo não foi iniciado para não competir por `vcan0`.
- 15 execuções oficiais `r01–r03` de E01–E05, uma condição por vez, com verificação de `SHA256SUMS`, contagens, proveniência e `status=complete` entre condições. Nenhuma execução invalidada.
- Identificadores `S03-E0X-rNN-20261125T17*`; commit de código `996a6fc` registrado em cada manifesto, com árvore suja pela extensão da Fase 4.
- E02/E03: replay aplicado, steer máximo 0,3957, desvio de ~3 m e yaw ~+18–19°.
- E03: 6 TP, 0 FN, 19 FP, 357 TN por execução; recall 1,0, precision 0,24, FPR 5,05%; detecta e não previne.
- E04: 18/18 replays rejeitados por `stale_counter` antes da atuação; comandos aplicados idênticos aos de E01 em todos os 160 ticks.
- E05: 376/376 legítimas aceitas; zero falso bloqueio. E04 idem para legítimas.
- Overhead: 376 quadros/3.008 bytes por execução legítima; validação média 57–64 µs, P95 81–101 µs; processamento HMAC 11–12 µs; zero fail-safe.
- Achado: CARLA não determinístico entre processos com comandos idênticos (E01 bimodal em −2,375°/−0,722°); E04/E05 coincidem com o modo majoritário. A dispersão de E01 (0,12–0,25 m) é o envelope de ruído.
- Regressão: 64 testes, 60 PASS, 4 SKIP (`vcan0`), 0 FAIL; `compileall` e `pip check` aprovados.
- 62 MiB em `results/phase3/` (20 execuções, `analysis.json/csv`, 5 figuras). CARLA encerrado com SIGTERM em ~2 s; sem processos residuais, porta 2000 liberada, GPU liberada, sem atores órfãos. `vcan0` permanece ativa para o operador.
- Documentos concluídos: `REPLAY_EXPERIMENT.md`, `MESSAGE_AUTHENTICATION.md`, `REPLAY_RESULTS.md`, `PHASE_3_REPORT.md`; atualizados `ROADMAP.md`, `PROJECT_CONTEXT.md`, `DATA_SCHEMA.md` e este guia.
- Consolidação documental da Fase 3 versionada em `a3fee92`; gate e integração em `eb257a6`.

## 25/11/2026 — Fase 4, ECU sintética e controle de acesso diagnóstico

- Verificação direcionada: branch e HEAD `996a6fc`, 64 testes PASS, `vcan0` virtual, raiz 15 GiB, HDD 156 GiB, artefatos das Fases 3 íntegros. Nenhuma fase anterior foi repetida.
- Convenção de contagens da Fase 3 esclarecida em `REPLAY_RESULTS.md` (por execução; agregados explícitos).
- Implementados `experimental/diagnostic.py`, `experimental/ecu.py`, `experimental/access_control.py` e `experimental/diagnostic_gateway.py`; a primitiva de autenticação da Fase 3 foi reutilizada com bases separadas por credencial.
- ECU sintética em shadow mode com estados `OPERATIONAL`, `MAINTENANCE`, `UNAVAILABLE` e `RECOVERING`; política deny-by-default, grants de uso único com TTL de 0,5 s, duplicatas, expiração e separação controle/manutenção.
- `tests/test_ecu_diagnostic.py`: 24 testes novos. Regressão total: 88 testes, 88 PASS, 0 SKIP, 0 FAIL.
- Cenário S04 e condições E06–E11; smoke por condição executado. Duas tentativas E07 incompletas por falha de schema de logging foram preservadas e excluídas das métricas.
- 18 execuções oficiais `r01–r03` com `SHA256SUMS` e proveniência verificados; nenhuma execução oficial invalidada.
- Resultados: E07/E08 com 75% de disponibilidade, 2,0 s indisponível e 1 alteração indevida; E08 detecta 1/1 mensagem mas não previne; E09 rejeita 6/6 por execução; E10 aceita 4/4 legítimas por execução; E11 autentica e nega; zero alterações indevidas com controle de acesso.
- Latência: autenticação 32,6–42,0 µs; política 4,6–7,1 µs. Overhead: 1–4 quadros de 8 bytes por execução. CPU 5,2–6,6% de um núcleo; RSS 67–69 MiB.
- Comandos veiculares idênticos nas 18 execuções; diferenças físicas são não determinismo do CARLA, não efeito da ECU em shadow.
- 75 MiB em `results/phase4/` (18 oficiais, 12 smoke válidos, 2 incompletos, análise e 6 figuras). CARLA encerrado em ~2 s, sem processos residuais, porta 2000 e GPU liberadas. `vcan0` permanece ativa.
- Documentos: `ECU_DISABLING_THREAT_MODEL.md`, `ECU_DISABLING_EXPERIMENT.md`, `DIAGNOSTIC_ACCESS_CONTROL.md`, `ECU_DISABLING_RESULTS.md`, `PHASE_4_REPORT.md`; atualizados `PROJECT_MASTER_GUIDE.md`, `PROJECT_CONTEXT.md`, `ROADMAP.md`, `DATA_SCHEMA.md` e este log.
- Fase 4 consolidada em `a9dcf2d` (código) e `376acd9` (documentação). Os manifestos das execuções registraram `996a6fc` com árvore suja; esses dois commits contêm o código e os documentos da fase. O executor em `a9dcf2d` é byte a byte igual ao usado na campanha.

## 25/11/2026 — Fase 5, Sybil Exhaustion e gerenciamento de sessões

- Verificação: HEAD `aaec86b`, 88 testes PASS, `vcan0` virtual, raiz 19 GiB, HDD 156 GiB, artefatos das Fases 3 e 4 íntegros.
- Reconstruibilidade da Fase 4 verificada: os manifestos registram `996a6fc` com árvore suja (não `eb257a6`); o executor em `a9dcf2d` é byte a byte igual ao usado e os hashes de configuração coincidem. A documentação da Fase 4 foi corrigida no commit `0d9bf76`.
- Implementados `experimental/sessions.py` (capacidade, cotas, TTL, duplicatas, estados) e `experimental/session_gateway.py` (autenticação de frota antes da admissão). A primitiva HMAC da Fase 3 foi reutilizada com base `0x740`.
- `tests/test_session_manager.py`: 22 testes novos. Regressão total: 110 testes, 110 PASS, 0 SKIP, 0 FAIL.
- Código experimental commitado antes da campanha: `001af47`, árvore limpa; o manifesto registra `HEAD`, hash do executor e hashes de configuração.
- Cenário S05, seis condições e smoke por condição. 18 execuções oficiais `r01–r03` com `SHA256SUMS`, contagens e proveniência verificados; o hash do executor foi validado pela campanha.
- Resultados: E13/E14 com 6/6 sessões Sybil admitidas, atendimento legítimo 1/2 e recuperação em 0,80 s; E14 detecta 6/6 quadros com precision 0,75 e FPR 0,53%, sem prevenir; E15 rejeita 6/6 Sybil e atende 2/2 legítimas; E16 sem falso bloqueio; E17 atende 8/12 com 2 rejeições por cota e 2 por capacidade.
- Latência de admissão 9,7–11,6 µs; autenticação 35,9–38,6 µs; 2–12 quadros adicionais de 8 bytes; CPU 5,0–6,3%; RSS 66–69 MiB.
- Comandos veiculares idênticos nas 18 execuções; diferenças de distância são não determinismo do CARLA.
- 60 MiB em `results/phase5/` (18 oficiais, 6 smoke, análise e 6 figuras). CARLA encerrado em ~2 s; porta 2000 e GPU liberadas; `vcan0` permanece ativa.
- Documentos: `SYBIL_EXHAUSTION_THREAT_MODEL.md`, `SYBIL_EXHAUSTION_EXPERIMENT.md`, `SECURE_SESSION_MANAGEMENT.md`, `SYBIL_EXHAUSTION_RESULTS.md`, `PHASE_5_REPORT.md`, `RAIL_DATA_INVENTORY.md`; atualizados `PROJECT_MASTER_GUIDE.md`, `PROJECT_CONTEXT.md`, `ROADMAP.md`, `DATA_SCHEMA.md` e este log.
- Fase 5 consolidada em `001af47` (código experimental), `a754755` (análise/figuras) e `df0536c` (documentação). As 18 execuções oficiais rodaram em árvore limpa sobre `001af47`.

## 25/11/2026 — Fase 6, avaliação de risco inspirada no RAIL

- Verificação: HEAD `0d6777c`, 110 testes PASS, `vcan0` virtual, raiz 19 GiB, HDD 156 GiB, artefatos das Fases 3–5 íntegros.
- Referências registradas: RAIL (USENIX VehicleSec 2026), preprint arXiv 2601.11781v1, repositório `main`, `scripts/utils/iri_calculator.py` SHA-256 `1fe98bee85519f71b67b340c3b2597b94ec93fe01bc8b5d8f32f651ebf9252e1`; SoK v5.
- Equações do RAIL reproduzidas: Noisy-OR, sigmoide de curvatura e exponencial de TTC; rOOD adiado por falta de base LiDAR.
- Implementados `experimental/risk/` (configuração, indicadores, agregação, monitor causal) e `reproduction/phase6/` (calibração, loader, avaliação, análise, figuras, proveniência).
- `tests/test_risk_monitor.py`: 25 testes novos. Regressão total: 135 testes, 135 PASS, 0 SKIP, 0 FAIL.
- Calibração exclusivamente legítima: S01-r04/r05 e S02-r01; validação S01-r06 e S02-r02/r03; avaliação nas 51 execuções oficiais. `k=0,335821`, `κ_max=0,08 1/m`, `τ_TTC=2,0 s`.
- Replay offline do IDS congelado idêntico ao vivo (E03 25, E08 1, E14 8; nove execuções).
- Resultados: rCAN e rCURV separam replay aplicado (E02/E03) de bloqueado (E04); rCAN enriquecido separa E15 (0,939) de E17 (0,000); rTTC é elevado em operação legítima (0,63–0,67); rDEADLINE zero nas 51 execuções.
- Resultados negativos registrados: falsos positivos de timing do IDS em E05/E06/E11/E12; alertas de canal de serviço não específicos (variante raw); rCURV depende de referência privilegiada; índice integrado dominado pelo físico legítimo.
- Nove figuras, `runs.json`, `analysis.json/csv` e `PROVENANCE.json` no HDD; 17 MiB.
- Nenhuma execução CARLA nova; nenhum ataque, shield, bandit ou threshold implementado.
- Código commitado antes da avaliação final: `15dd1ff`. A calibração foi tornada determinística em `90add09` (remoção do tempo de processamento volátil); a avaliação final foi reprocessada sobre esse commit. Documentação consolidada em `3ae5087` e `90add09`.

## 25/11/2026 — Fase 7, mitigação e autoridade graduada

- Verificação: HEAD `b1c2aa2`, 135 testes PASS, `vcan0` virtual, raiz 19 GiB, HDD 156 GiB.
- Etapa A: falsos positivos de timing do IDS caracterizados como persistentes (~0,3 s) em canais de controle; alertas de canal de serviço separados (filtrados: E13/E14 8, E15 8, E16 2, E17 12); variantes raw/comum/enriquecida documentadas.
- rDEADLINE validado com oito fixtures em memória; permaneceu zero nas 51 execuções.
- rCURV passou a usar referência operacional do planejador (`nominal_controller_pre_can`, idade máxima 0,2 s); referência privilegiada offline mantém autoridade zero.
- S06 com veículo líder: TTC mínimo 1,96–2,04 s, gap mínimo 9,94 m, zero colisões, zero sugestões de frenagem. Radar retornava a via; filtro de altitude 0,12 rad aplicado à mitigação, sem retroagir à Fase 6.
- Implementados `experimental/mitigation/` (referência, política, autoridade, shields, segurança, gerenciador) e `reproduction/phase7/`.
- Testes: 33 novos (25 mitigação + 8 deadline); total 168 PASS, 0 SKIP, 0 FAIL.
- Código congelado em `2f669da` antes da documentação; execuções M01–M06 rodaram sobre `b1c2aa2` com árvore suja (registrado nos manifestos).
- Avaliação shadow das 51 execuções: E02/E03 proteção lateral sugerida (~35 ticks, `alpha=0`); E04/E09/E11/E15 resposta de disponibilidade; E07/E08/E10/E13/E14/E16/E17 nominais; E05/E06/E12 alertas por FP do IDS, sem física.
- 18 execuções M01–M06: M02 desvio 3,47 m; M04 1,74 m (redução de 50,0%); M03/M05 0,25 m; M06 0,27 m e zero intervenções; M01 0,16 m.
- M04: 20–24 ticks de proteção lateral, alpha máximo 0,8, primeira ativação ~5,0 s. M05 não supera M03 fisicamente. Proteção longitudinal permanece shadow.
- Gerenciador de resposta: 6,5 µs de média e 8,6 µs P95 em 8.160 atualizações.
- Nove figuras, `analysis.json`, `offline_shadow.json` e `rcan_analysis.json` no HDD; 94 MiB.
- CARLA encerrado em ~2 s; sem processos residuais; porta e GPU liberadas; `vcan0` permanece ativa.

## 25/11/2026 — Fase 8, avaliação experimental consolidada

- Verificação inicial: HEAD `7e5e428`, 168 testes PASS, `vcan0` virtual, raiz 19 GiB, HDD 156 GiB, módulo CARLA disponível.
- Auditoria de proveniência: 15/18/18 runs oficiais válidos nas Fases 3/4/5; 2 smokes inválidas da Fase 4 preservadas; Fase 7 com 18 M + 3 S06 oficiais e smokes preservados; IDs únicos e checksums íntegros.
- Reconstrução da Fase 7: runs sobre `b1c2aa2` sujo; arquivos-chave byte a byte idênticos a `2f669da`; sem hash por arquivo nos manifestos, a reconstrução é de alta confiança, não criptograficamente provada; campanha anterior classificada como exploratória.
- Protocolo congelado em `4d9b44e` antes da campanha; IDS, indicadores, thresholds e autoridade inalterados; longitudinal desabilitado; índice integrado não atua.
- Campanha ampliada: 10 blocos × M01–M06, ordem aleatória reproduzível, 60/60 válidas, zero inválidas; cada bloco com seed registrada; 160 ticks e sensores completos.
- Resultados: M01 0,10 ± 0,06 m; M02 3,16 ± 0,38; M03 0,15 ± 0,12; M04 2,15 ± 0,34; M05 0,17 ± 0,12; M06 0,11 ± 0,07.
- Contrastes: M04−M02 −1,006 m (31,2%; IC95% 23,5–38,0); M03−M02 −3,011 m (95,5%); M05−M03 +0,026 m; M06−M01 +0,007 m. A estimativa exploratória de 50% não se confirmou.
- M04: 24 ticks de proteção lateral, autoridade 0,8; M05 sem atuação física; M06 zero intervenções; zero colisões, invasões e fail-safe.
- IDS: E03 precision 0,24, recall 1,0, FPR 5,05%; E08 1/1; E14 precision 0,75, FPR 0,53%.
- 12 figuras PNG/PDF, 6 tabelas, `analysis.json/csv`, `run_metrics.csv`, `condition_summary.csv`, `primary_contrasts.csv`, `PROVENANCE.json` e `FIGURE_INDEX.md`.
- Testes: 9 novos de estatística/agregação; total 177 PASS, 0 SKIP, 0 FAIL.
- CARLA encerrado em ~2 s; sem processos residuais; porta e GPU liberadas; `vcan0` permanece ativa. Artefatos: 184 MiB.

## 25/11/2026 — Fase 9, demonstrador interativo

- Verificação inicial: HEAD documental `8e29a7e`, 177 testes PASS, CARLA
  desligado, `vcan0` virtual, artefatos das Fases 3–8 presentes no HDD.
- Escopo: somente visualização e reprodução offline; nenhum ataque, IDS, defesa,
  indicador, threshold, autoridade ou campanha novo. Proteção longitudinal
  permaneceu em shadow.
- Tecnologia: servidor HTTP da biblioteca padrão do Python 3.9 + HTML/CSS/JS
  estáticos + SVG; sem frameworks, CDN, Node.js ou instalação de pacotes.
- Implementados `reproduction/phase9/server.py`, `static/index.html`,
  `static/style.css`, `static/core.js`, `static/app.js` e `static/selftest.html`.
- Endpoints: `/api/health`, `/api/index`, `/api/run/{id}`, `/api/reference`,
  `/api/results`, `/api/provenance`, `/api/compare` e `/figures/*`.
- Modelo temporal único: `vehicle_state` como relógio mestre; todos os eventos
  ancorados por frame. Corrigido um desvio em que decisões de sessão usavam
  tempo relativo ao cenário e produziam instantes negativos.
- Interface: três modos; três cenários; trajetória reconstruída; CAN
  pretendido/recebido/aplicado; rCAN/rDEADLINE/rCURV/rTTC e índices com
  cobertura; response manager com escada de estados; autoridade; pipeline de
  validação; timeline; proveniência; comparação; resultados; sequência guiada.
- Dados: 168 artefatos indexados (111 oficiais, 21 exploratórios, 36 smokes);
  167 reproduzíveis. A smoke `S06-r00-20261125T193547Z-ac47251c` não possui
  `vehicle_state`, permanece preservada e foi marcada como não reproduzível.
  Execuções oficiais são o padrão; smoke/exploratório exige opção explícita.
- Corrigida a janela de replay para vir de `ground_truth.jsonl` por frame;
  rejeições finais separadas de decisões `pending`; ausência de risco exibida
  como “not recorded”, nunca como zero.
- Validação visual: 1920×1080 e 1366×768 sem scrolling global; 9 capturas reais
  em `docs/risk-aware-cybersecurity/screenshots/`.
- Testes: 12 novos em `tests/test_phase9_demonstrator.py` (carregamento,
  manifesto/hashes, frame–tick, replay, risco ausente, cobertura parcial,
  referência, artefato sem `vehicle_state`, assets, HTTP sem CARLA/`vcan0`,
  comparação e autoteste de reprodução no navegador). Total: **189 testes,
  189 PASS, 0 FAIL, 0 SKIP**. Autoteste `core.js`: 19/19 PASS.
- Documentos: `DEMONSTRATOR_ARCHITECTURE.md`, `DEMONSTRATOR_USER_GUIDE.md`,
  `DEMO_SCRIPT.md`, `PHASE_9_REPORT.md`; atualizados este log, `ROADMAP.md` e
  `PROJECT_MASTER_GUIDE.md`.
- Versionamento: interface em `923eceb`; documentação/capturas no commit
  documental desta entrega. Nenhum push; `origin` inalterado.
- CARLA não foi iniciado. Nenhum processo, ator ou interface órfã foi criado.

## 25/11/2026 — Fase 10, consolidação final e entrega

- Verificação inicial: HEAD `70a60a9`, 189 testes PASS, 19/19 JS, CARLA
  desligado, 168 artefatos indexados, 167 reproduzíveis.
- Auditoria: commits `70a60a9`, `8e29a7e`, `4d9b44e`, `2f669da` e `923eceb`
  acessíveis; hashes de `analysis.json`, CSVs, manifesto e figuras conferem com
  `PROVENANCE.json`; servidor em loopback.
- Contagens confirmadas: 51 funcionais, 21 exploratórias, 60 confirmatórias;
  60/60 válidas; zero inválidas.
- Inconsistência corrigida: “33–40 µs” refere-se ao subconjunto replay E01–E05;
  nas 51 execuções, médias por condição de 28,0–40,3 µs e agregado de 31,4 µs;
  P95 por execução até 50,7 µs. Documentos afetados anotados sem alterar dados.
- Resultados históricos de 50% marcados explicitamente como exploratórios nos
  textos antigos; 31,2% permanece o resultado confirmatório.
- Documentos produzidos: `FINAL_TECHNICAL_REPORT.md`,
  `SCIENTIFIC_CONSOLIDATION.md`, `CONTRIBUTION_TRACEABILITY.md`,
  `REFERENCES.md`, `references.bib`, `FINAL_AUDIT.md`,
  `REPRODUCIBILITY_GUIDE.md`, `ARTIFACT_INDEX.md`, `QUICK_DEMO_GUIDE.md`,
  `PRESENTATION_OUTLINE.md`, `DEFENSE_QA.md`, `PHASE_10_REPORT.md`,
  `PROJECT_FINAL_REPORT.md`.
- README original preservado; seção de extensão acrescentada com créditos,
  licença, resultados, estrutura, testes, demonstrador e links relativos.
- Figuras-chave copiadas para `docs/risk-aware-cybersecurity/figures/` (9 PNG),
  além das 9 capturas da interface.
- Pacote portátil em
  `/mnt/yes-carla/risk-aware-cybersecurity/delivery/risk-aware-cybersecurity-demo-v1.0/`:
  10 M01 de referência, medianas M02–M06, E03/E04/E09/E15/E17, risco offline,
  12 PNG + 12 PDF, capturas, guias, manifesto e `SHA256SUMS`.
- Validação do pacote: `sha256sum -c` OK; servidor independente em
  `127.0.0.1:8770` com 20 runs oficiais, 10 referências M01, M04 com 160 ticks,
  replay e `LATERAL_PROTECTION`; HTTP 200 para interface e figura.
- Regressão final: 189 testes, 189 PASS, 0 FAIL, 0 SKIP; autoteste JS 19/19.
- Release local: tag anotada `risk-aware-cybersecurity-v1.0`; nenhum push,
  nenhum release remoto, `origin` inalterado.
- CARLA não foi iniciado; nenhuma campanha, ataque, defesa, indicador, threshold
  ou autoridade foi alterado.
- Alterações locais preexistentes preservadas: `.gitignore`,
  `1_up_environment.sh`, `2_down_environment.sh`, `reproduction/environment/`.
