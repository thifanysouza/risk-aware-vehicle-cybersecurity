# Rastreabilidade das contribuições — C1 a C6

Data: 25/11/2026
Objetivo: ligar cada contribuição a referência científica, categoria do SoK,
código, testes, experimentos, resultados, limitações e commit. Distingue
código original, correções do baseline, implementações próprias e adaptações.

## 1. Visão geral

| ID | Contribuição | Referência principal | Categoria | Commit de referência |
|---|---|---|---|---|
| C1 | Replay e autenticação | SoK v5 I4/DI4; Yes, CARLA CAN | I4 | `96cf8cd`, `eb257a6` |
| C2 | ECU disabling e controle de acesso | SoK v5 A1/DI4/DI2 | A1 | `a9dcf2d` |
| C3 | Sybil exhaustion e sessões | SoK v5 A2/R7/DI4 | A2 | `001af47`, `a754755` |
| C4 | Monitor de risco ciberfísico | RAIL IRI; SoK | adaptação | `15dd1ff`, `90add09` |
| C5 | Mitigação e autoridade graduada | RAIL shields/blending | adaptação | `2f669da` |
| C6 | Infraestrutura, campanha e demonstrador | Yes, CARLA CAN; CARLA | infraestrutura | `f14678d`, `4d9b44e`, `923eceb` |

## 2. C1 — Replay e autenticação

| Campo | Conteúdo |
|---|---|
| Referência | SoK v5, I4 Impersonation & Replay; DI4 Message Authentication; Yes, CARLA CAN |
| Categoria SoK | I4; defesa DI4 |
| Código | `experimental/replay.py`, `experimental/authentication.py`, `experimental/control.py`, `reproduction/phase3/` |
| Testes | `tests/test_replay_authentication.py`, `tests/test_experimental_infrastructure.py` |
| Experimentos | E01–E05 (Fase 3), M01–M06 (Fases 7/8) |
| Resultados | autenticação bloqueia 18/18 replays; E05 aceita 376/376 legítimas; E03 precision 0,24/FPR 5,05%; M03 reduz 95,5% vs M02 |
| Limitações | replay limitado a STEER; HMAC/chaves sintéticas; `vcan0` virtual |
| Commit | `96cf8cd` (primitivas), `eb257a6` (gate/campanha) |
| Natureza | implementação própria sobre a base original; taxonomia e defesa adaptadas do SoK |

## 3. C2 — ECU Functionality Disabling e controle de acesso

| Campo | Conteúdo |
|---|---|
| Referência | SoK v5, A1 ECU Functionality Disabling; DI4; DI2 Better Implementation & Patching |
| Categoria SoK | A1 |
| Código | `experimental/ecu.py`, `experimental/diagnostic.py`, `experimental/diagnostic_gateway.py`, `experimental/access_control.py`, `reproduction/phase4/` |
| Testes | `tests/test_ecu_diagnostic.py`, `tests/test_experimental_infrastructure.py` |
| Experimentos | E06–E12 (Fase 4) |
| Resultados | E07/E08 indisponibilidade não autorizada de 2,0 s; E09 18/18 rejeições; E10 manutenção 4/4; E11 separa autenticação de autorização |
| Limitações | ECU sintética shadow-only; sem perda de frenagem ou consequência física |
| Commit | `a9dcf2d` |
| Natureza | modelo experimental próprio; categoria A1 e defesa DI4 adaptadas |

## 4. C3 — Sybil Exhaustion e gestão de sessões

| Campo | Conteúdo |
|---|---|
| Referência | SoK v5, A2 Sybil Exhaustion; R7 Vulnerable Higher-Layer Protocols; DI4 |
| Categoria SoK | A2 |
| Código | `experimental/sessions.py`, `experimental/session_gateway.py`, `reproduction/phase5/` |
| Testes | `tests/test_session_manager.py` |
| Experimentos | E13–E17 (Fase 5) |
| Resultados | E13/E14 esgotam recursos e reduzem atendimento legítimo a 50%; E15 rejeita 6/6 Sybil e preserva 2/2 legítimas; E16 zero falso bloqueio; E17 8/12 atendidas por quota/capacidade |
| Limitações | gerenciador abstrato; credencial de frota compartilhada; sem pilha automotiva real |
| Commit | `001af47` (implementação), `a754755` (análise) |
| Natureza | implementação própria; categoria A2 do SoK |

## 5. C4 — Monitoramento de risco ciberfísico

| Campo | Conteúdo |
|---|---|
| Referência | RAIL (IRI, Noisy-OR, rCURV, rTTC, rOOD); SoK |
| Categoria | adaptação metodológica; não é categoria de ataque |
| Código | `experimental/risk/` (`indicators.py`, `aggregation.py`, `monitor.py`, `configuration.py`), `reproduction/phase6/` |
| Testes | `tests/test_risk_monitor.py`, `tests/test_deadline_fixtures.py`, `tests/test_phase8_stats.py` |
| Experimentos | 51 execuções oficiais; calibração legítima; S06 para TTC |
| Resultados | rCAN/rCURV separam E02/E03 de E04; rTTC 0,63–0,67 em legítimo; rDEADLINE zero; rOOD indisponível; overhead 28–40 µs (médias por condição) |
| Limitações | FPs do IDS; referência de curvatura privilegiada; sem LiDAR caracterizado; índice integrado não é gatilho |
| Commit | `15dd1ff` (monitor), `90add09` (calibração determinística) |
| Natureza | adaptação própria das equações RAIL, sem instalar a pilha RAIL |

## 6. C5 — Mitigação seletiva e autoridade graduada

| Campo | Conteúdo |
|---|---|
| Referência | RAIL shields, seleção e blending; SoK DI4 |
| Categoria | adaptação de resposta; defesa DI4 + shield experimental |
| Código | `experimental/mitigation/` (`policies.py`, `authority.py`, `shields.py`, `response_manager.py`, `safety_constraints.py`, `reference.py`), `reproduction/phase7/`, `reproduction/phase8/` |
| Testes | `tests/test_mitigation.py`, `tests/test_phase8_stats.py` |
| Experimentos | 18 M + 3 S06 exploratórias; 60 confirmatórias M01–M06 |
| Resultados | M04−M02 = −1,006 m (31,2%; IC95% [−1,265; −0,724]); 24 ticks/run; alpha 0,8; M05−M03 +0,026 m; M06 zero intervenções; longitudinal shadow |
| Limitações | reativa; referência experimental; 10 blocos; não supera autenticação; sem validação veicular real |
| Commit | `2f669da` (código), `4d9b44e` (protocolo/campanha) |
| Natureza | adaptação própria; bandit contextual e aprendizado do RAIL **não** implementados |

## 7. C6 — Infraestrutura experimental e demonstrador

| Campo | Conteúdo |
|---|---|
| Referência | Yes, CARLA CAN; CARLA; SocketCAN |
| Categoria | infraestrutura |
| Código | `experimental/` (clock, config, events, logger, provenance, scenarios, serializers); `reproduction/phase1`–`phase9`; `reproduction/phase9/server.py` e `static/` |
| Testes | `tests/test_baseline_characterization.py`, `tests/test_experimental_infrastructure.py`, `tests/test_phase8_stats.py`, `tests/test_phase9_demonstrator.py` |
| Experimentos | 51 funcionais, 21 exploratórias, 60 confirmatórias; 168 artefatos indexados |
| Resultados | logs sincronizados, hashes, manifesto, análise reprodutível, demonstrador offline; 189 testes; 19/19 JS |
| Limitações | não determinismo; `vcan0` virtual; interface é reprodução, não tempo real |
| Commit | `f14678d` (baseline corrigido), `22e3817` (infra), `4d9b44e` (campanha), `923eceb` (demo) |
| Natureza | correções do baseline + infraestrutura e demonstrador próprios |

## 8. Separação por origem

| Origem | Exemplos |
|---|---|
| Código original Yes, CARLA CAN | módulos CARLA, DBC, GUI, ataques DoS/spoofing, IDS temporal original, testes originais |
| Correções do baseline | B1–B4, commit `fbe6019`, baseline `f14678d` |
| Implementações próprias | replay, autenticação, ECU, sessões, risco, mitigação, análise, demonstrador |
| Adaptações científicas | taxonomia SoK I4/A1/A2/DI4; equações RAIL (IRI, Noisy-OR, rCURV, rTTC) |
| Não utilizado | pilha RAIL, contextual bandits, aprendizado por reforço, rOOD, CAN físico |

## 9. Evidência de rastreabilidade

- commits acessíveis confirmados com `git cat-file -t`;
- `results/phase8/provenance/provenance_audit.json` liga runs a manifests;
- `results/phase8/PROVENANCE.json` liga análise, figuras e código;
- a interface mostra run ID, fase, tipo, bloco e hashes;
- `ARTIFACT_INDEX.md` mapeia os caminhos;
- `FINAL_TECHNICAL_REPORT.md` usa os mesmos valores.
