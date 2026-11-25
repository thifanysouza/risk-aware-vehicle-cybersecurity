# Resultados — indisponibilidade de ECU e controle de acesso (Fase 4)

Dados: 18 execuções oficiais `r01–r03` de E06–E11, em 25/11/2026 (UTC),
commit de código `996a6fc` com árvore suja pela extensão da Fase 4 ainda não
commitada. O código do executor e as configurações foi depois consolidado em
`a9dcf2d`; o arquivo do executor nesse commit é byte a byte igual ao usado nas
execuções, e os hashes de configuração coincidem com os manifestos. Artefatos em
`/mnt/yes-carla/risk-aware-cybersecurity/results/phase4/`.

Consolidação: `reproduction/phase4/analyze_ecu_results.py`.
Figuras: `results/phase4/figures/fig1..fig6.png`, geradas dos logs reais por
`reproduction/phase4/plot_ecu_results.py`.

Convenção: todas as contagens são **por execução**; a agregação sobre três
repetições é indicada explicitamente.

## 1. Integridade

- 18/18 execuções oficiais com `status=complete` e `SHA256SUMS` verificado;
- 160 ticks, 160 `ecu_state`, 160 `control_applied` e 160 `vehicle_state` por
  execução;
- `can_tx_count == can_rx_count == len(can_rx)` em todas;
- proveniência `matched` em todos os quadros; zero `ambiguous`, zero `unknown`;
- nenhum `event_id` duplicado, nenhuma colisão, nenhuma invasão de faixa e
  nenhum `sensor_missing`;
- 12 smoke tests válidos (`r00`) e 2 tentativas incompletas de infraestrutura
  preservados e excluídos das métricas.

## 2. Disponibilidade

| Condição | Operacional | Indisponível | Perda de demanda | Alterações indevidas | Recuperação |
|---|---:|---:|---:|---:|---:|
| E06 | 100% | 0,00 s | 0% | 0 | — |
| E07 | 75% | 2,00 s | 30,8% | **1** | 0,50 s |
| E08 | 75% | 2,00 s | 30,8% | **1** | 0,50 s |
| E09 | 100% | 0,00 s | 0% | **0** | — |
| E10 | 68,75% | 2,50 s | 38,5% | 0 | 0,50 s |
| E11 | 100% | 0,00 s | 0% | **0** | — |

Leitura: E07 e E08 perdem a assistência por 2,0 s após a solicitação não
autorizada, com 40 ticks de demanda não atendida. E09 e E11 mantêm 100% de
disponibilidade. Em E10 a indisponibilidade é a manutenção **autorizada**
(2,5 s), não uma violação.

Janelas observadas (primeira repetição):

- E07/E08: `UNAVAILABLE` 2,0–3,5 s; `RECOVERING` 3,5–4,0 s;
- E10: `MAINTENANCE` 2,0–4,1 s; `RECOVERING` 4,1–4,6 s.

## 3. Segurança e autorização

| Condição | Requisições | Aceitas | Rejeitadas | Falsos bloqueios |
|---|---:|---:|---:|---:|
| E06 | 0 | 0 | 0 | — |
| E07 | 1 adversariais | **1** | 0 | — |
| E08 | 1 adversariais | **1** | 0 | — |
| E09 | 1 adversariais | 0 | **1** | — |
| E10 | 4 legítimas | **4** | 0 | **0%** |
| E11 | 1 autenticada | 0 | **1** | — |

- E09: rejeição por `invalid_authentication`, seguida de expiração do quadro
  pendente (`authentication_timeout`); nenhum estado alterado;
- E11: autenticação verificada com sucesso (`authenticated=true`) e rejeição
  por `operation_not_permitted`; nenhum estado alterado;
- E10: dois pares `REQUEST/EXECUTE` autorizados, quatro requisições aceitas,
  taxa de falso bloqueio zero.

Em todas as execuções com controle de acesso, o número de alterações de estado
não autorizadas foi **zero**.

## 4. Detecção (E08)

| Execução | TP | FN | FP | TN |
|---|---:|---:|---:|---:|
| E08-r01..r03 | 1 | 0 | 0 | 376 |

- recall 1,0; precision 1,0; F1 1,0; FPR 0,0;
- latência de detecção 0,0 s;
- o IDS alertou no primeiro quadro `0x610`, tratado como ID desconhecido na
  calibração da Fase 2.

Interpretação limitada: o IDS observa a **mensagem** de solicitação, não a
mudança de estado da ECU. Em E08 o alerta não impede a indisponibilidade; não
houve falsos positivos nesta execução curta, mas um único evento positivo não
permite generalização.

## 5. Autenticação, autorização e overhead

Por execução:

| Condição | Validação da autenticação | Política | Quadros adicionais |
|---|---:|---:|---:|
| E09 | 32,6 µs | — (rejeitado antes) | 1 (8 B) |
| E10 | 42,0 µs | 7,1 ± 0,5 µs | 4 (32 B) |
| E11 | 40,1 µs | 4,6 ± 1,4 µs | 1 (8 B) |

CPU: 5,2–6,6% de um núcleo; RSS máximo 67–69 MiB. O custo é desprezível frente
ao período de 100 ms das mensagens de controle.

## 6. Métricas físicas (shadow)

- distância percorrida: 14,948 m em E06, E10 e E11; 15,189 ± 0,417 m em E07 e
  E09; 15,867 ± 1,591 m em E08;
- velocidade máxima: 5,14–5,16 m/s;
- comandos aplicados ao veículo idênticos tick a tick em todas as 18 execuções.

As diferenças de distância **não** são efeito da ECU: ela opera em shadow mode
e não atua no veículo. Elas reproduzem o não determinismo do CARLA já
observado na Fase 3, com comandos idênticos. Nenhuma diferença física é
atribuída ao ataque ou à defesa.

## 7. Interpretação

1. A1 é efetivo quando não há controle de acesso: a assistência cai por 2 s e a
   demanda não é atendida (E07/E08).
2. Detecção não é prevenção: o IDS alerta no quadro de solicitação, mas a
   indisponibilidade ocorre (E08).
3. O controle de acesso impede a alteração não autorizada e preserva 100% da
   disponibilidade (E09).
4. Operações legítimas de manutenção continuam disponíveis, com zero falso
   bloqueio (E10).
5. Autenticação não é autorização: uma identidade válida sem permissão é
   rejeitada e não altera o estado (E11).

## 8. Limitações

- modelo sintético de A1, não uma ECU comercial;
- a ECU é shadow-only; a indisponibilidade não afeta a frenagem nem a
  trajetória;
- três repetições são validação funcional, não estatística;
- o CARLA não é determinístico entre processos;
- o IDS não observa o estado interno da ECU; E08 tem um único evento positivo;
- tag HMAC de 32 bits e ausência de gestão de chaves de produção;
- `vcan0` não modela arbitragem ou ocupação física;
- os resultados não demonstram segurança de produção.
