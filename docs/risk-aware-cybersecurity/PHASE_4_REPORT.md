# Relatório da Fase 4 — A1 (ECU Functionality Disabling) e controle de acesso diagnóstico

Data de conclusão: 25/11/2026.
Taxonomia: SoK v5 — `A1 ECU Functionality Disabling`.
Defesa: autenticação + frescor + autorização + validação de estado + recuperação
controlada (`DI4`, com apoio conceitual de `DI2`).
Commit de código das execuções oficiais: `996a6fc` com árvore suja pela
extensão da Fase 4. O código do executor e as configurações foram consolidados
em `a9dcf2d`; o executor nesse commit é byte a byte igual ao usado na campanha
e os hashes de configuração coincidem com os manifestos. Resultados
detalhados: `ECU_DISABLING_RESULTS.md`.

## 1. Objetivo

Demonstrar, em ambiente exclusivamente simulado, que uma solicitação
diagnóstica não autorizada pode tornar indisponível um serviço sintético de
assistência longitudinal (A1) e que um controle de acesso diagnóstico impede a
alteração de estado sem bloquear manutenção legítima.

## 2. Escopo

Modelo experimental sintético. Não usa ECU comercial, comando real de
desabilitação, CAN físico, veículo real, ferramenta genérica de desabilitação
ou evasão de IDS. A assistência é shadow-only: sua disponibilidade é registrada
e comparada com a demanda, mas nunca aplicada ao CARLA.

## 3. Implementação

| Componente | Arquivo |
|---|---|
| protocolo diagnóstico fictício | `experimental/diagnostic.py` |
| ECU de quatro estados | `experimental/ecu.py` |
| política deny-by-default, grants e TTL | `experimental/access_control.py` |
| gateway autenticação→autorização→estado | `experimental/diagnostic_gateway.py` |
| executor S04 e condições E06–E11 | `reproduction/phase4/run_ecu_experiment.py` |
| campanha oficial | `reproduction/phase4/run_campaign.py` |
| análise e figuras | `analyze_ecu_results.py`, `plot_ecu_results.py` |

A primitiva HMAC da Fase 3 foi reutilizada com bases de autenticação separadas
para as credenciais de controle e manutenção. As permissões são independentes:
conhecer a credencial de controle não autoriza manutenção.

## 4. Execução

- cenário S04 (8 s, 20 Hz), derivado do S01 longitudinal;
- seis condições E06–E11;
- um smoke test por condição e 18 execuções oficiais (`r01–r03`);
- duas tentativas de smoke incompletas por falha de infraestrutura preservadas
  e excluídas das métricas;
- CARLA 0.9.15/Town10HD_Opt, Python 3.9.25, `vcan0` virtual; nenhuma interface
  física;
- 75 MiB de artefatos no HDD; raiz com 19 GiB livres ao final.

## 5. Resultados principais

| Condição | Disponibilidade | Resultado de segurança |
|---|---:|---|
| E06 | 100% | baseline legítimo |
| E07 | 75% (2,0 s indisponível) | A1 aceito sem defesa; 1 alteração indevida |
| E08 | 75% (2,0 s indisponível) | A1 aceito; IDS detecta a mensagem, não previne |
| E09 | 100% | 100% das solicitações não autenticadas rejeitadas |
| E10 | 68,75% (manutenção autorizada) | 4/4 operações legítimas aceitas, zero falso bloqueio |
| E11 | 100% | autenticada, mas não autorizada: rejeitada, estado preservado |

- recuperação controlada em 0,50 s;
- latência de autenticação: 32,6–42,0 µs; política: 4,6–7,1 µs;
- overhead de 1 a 4 quadros de 8 bytes por execução nas condições com
  autenticação;
- CPU 5,2–6,6% de um núcleo; RSS 67–69 MiB;
- comandos veiculares idênticos em todas as execuções; diferenças físicas são
  não determinismo do CARLA.

## 6. Distinções demonstradas

- **mensagem válida** ≠ **autenticada** ≠ **autorizada** ≠ **permitida no
  estado** ≠ **aplicada**;
- detecção (E08) ≠ prevenção (E09);
- indisponibilidade não autorizada (E07/E08) ≠ indisponibilidade autorizada
  (E10);
- autenticar uma identidade (E11) não concede autoridade.

## 7. Critérios de aceitação

Todos os critérios de `ECU_DISABLING_THREAT_MODEL.md` foram atendidos:
E09 rejeitou 100% das solicitações não autenticadas, E10 preservou a manutenção
legítima, E11 separou autenticação de autorização, o IDS foi avaliado sem
ground truth, as 18 execuções são íntegras e a regressão permanece aprovada.

## 8. Limitações

- modelo sintético, não validado contra ECU automotiva comercial;
- shadow mode: a indisponibilidade não atua no veículo;
- três repetições são validação funcional, não estatística;
- o CARLA não é fisicamente determinístico entre processos;
- o IDS não observa o estado da ECU;
- tag HMAC de 32 bits e ausência de gestão de chaves de produção;
- `vcan0` não modela barramento físico.

## 9. Recursos e encerramento

CARLA encerrado com SIGTERM em ~2 s; nenhum processo residual; porta 2000
liberada; GPU liberada; nenhum ator órfão. `vcan0` permanece ativa e virtual.

## 10. Estado

**Fase 4 concluída com limitações documentadas.** As Fases 0–3 permanecem
concluídas. A Fase 5 não foi iniciada e aguarda aprovação explícita.
