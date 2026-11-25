# Relatório da Fase 3 — Replay (I4) e autenticação de mensagens (DI4)

Data de conclusão: 25/11/2026.
Taxonomia: SoK v5 — `I4 Impersonation and Replay`; defesa DI4 `Message Authentication`.
Commit de código das execuções oficiais: `eb257a6` (árvore suja apenas por documentação).
Resultados detalhados: `REPLAY_RESULTS.md`. Protocolo: `REPLAY_EXPERIMENT.md`.
Mecanismo: `MESSAGE_AUTHENTICATION.md`. Ameaça: `REPLAY_THREAT_MODEL.md`.

## 1. Objetivo

Demonstrar, em ambiente exclusivamente simulado, que um replay limitado de
`STEER` altera o comando aplicado e a trajetória, e que autenticação com
frescor rejeita esse replay antes da atuação, sem bloquear tráfego legítimo.
Detecção (IDS temporal) e prevenção (autenticação) são avaliadas
separadamente.

## 2. Entregáveis

| Entregável | Estado |
|---|---|
| modelo de ameaça e escopo | `REPLAY_THREAT_MODEL.md` |
| cenário S03 e plano de replay limitado | `configs/experiments/S03*.json`, `experimental/replay.py` |
| autenticação/frescor | `experimental/authentication.py` |
| gate de decode/aplicação e fail-safe | `experimental/control.py` |
| executor E01–E05 | `reproduction/phase3/run_replay_experiment.py` |
| campanha oficial | `reproduction/phase3/run_campaign.py` |
| métricas e figuras | `analyze_replay_results.py`, `plot_replay_results.py` |
| resultados | `REPLAY_RESULTS.md`, 5 figuras no HDD |
| testes | `tests/test_replay_authentication.py` |

## 3. Desenho

S03: 8 s, 20 Hz, `next_tick_apply`, Town10HD_Opt, 376 quadros de dados por
execução. Captura de `STEER` em ~2,5 s; replay de 4,5 a 5,5 s, seis eventos a
cada 0,2 s. Condições: E01 legítimo; E02 replay sem defesa; E03 replay com IDS
temporal; E04 replay com autenticação; E05 legítimo com autenticação.

Ordem defensiva em E04/E05: o dado fica pendente; sessão, MAC, ambiguidade,
ordem, timeout e contador são verificados; somente então ocorre decode e
aplicação. Silêncio autenticado acima de 0,25 s substitui o estado mantido por
controle neutro com frenagem limitada.

## 4. Execução

- 15 execuções oficiais `r01–r03`, uma condição por vez, integridade
  verificada entre condições;
- cinco smoke runs `r00` preservados e excluídos das métricas;
- CARLA 0.9.15/Town10HD_Opt, Python 3.9.25, `vcan0` virtual verificada em
  sysfs; nenhuma interface física;
- nenhuma execução foi invalidada ou descartada;
- 62 MiB de artefatos no HDD; raiz com 15 GiB livres ao final.

## 5. Resultados principais

| Condição | Efeito físico | Defesa |
|---|---|---|
| E01 | referência legítima | — |
| E02 | replay aplicado; steer até 0,3957; desvio ~3 m; yaw ~+18° | nenhuma |
| E03 | mesmo efeito físico de E02 | detecta 6/6 com latência 0 s; 19 FP (FPR 5,05%); não previne |
| E04 | trajetória dentro do envelope de E01 | bloqueia 18/18 antes da atuação |
| E05 | trajetória dentro do envelope de E01 | 376/376 legítimas aceitas; zero falso bloqueio |

Convenção: os valores de E04 são 6 eventos por execução (18 no total de três
repetições); os de E05 são 376 por execução (1.128 no total). Detalhes em
`REPLAY_RESULTS.md`, seção 0.

Overhead da autenticação: 376 quadros e 3.008 bytes adicionais por execução
legítima; validação média de ~57–64 µs e P95 de ~81–101 µs; processamento
HMAC médio de ~11–12 µs. Nenhum timeout de segurança.

## 6. Critérios de aceitação

Todos os critérios de `REPLAY_THREAT_MODEL.md` foram atendidos, incluindo
E04 com 100% de prevenção, E05 com 100% de aceitação legítima, separação
detecção/prevenção, três repetições íntegras e regressão com os testes
anteriores aprovados.

## 7. Limitações

- três repetições são validação funcional, não estatística definitiva;
- o CARLA não foi fisicamente determinístico entre processos; a dispersão de
  E01 é o envelope de ruído;
- o IDS temporal tem FPR real de 5,05% em S03 e não foi retunado;
- a prevenção cobre os eventos configurados, não segurança geral;
- tag HMAC de 32 bits e ausência de gestão de chaves de produção;
- `vcan0` não modela barramento físico;
- os resultados não demonstram segurança de produção nem segurança física
  fora do simulador.

## 8. Recursos e encerramento

CARLA encerrado com SIGTERM em ~2 s; nenhum processo residual; porta 2000
liberada; GPU liberada; nenhum ator órfão. `vcan0` permanece ativa, virtual,
para uso do operador; não há interface CAN física.

## 9. Estado

**Fase 3 concluída com limitações documentadas.** As Fases 0–2 permanecem
concluídas. A Fase 4 (A1, ECU Functionality Disabling) não foi iniciada e
aguarda aprovação explícita.
