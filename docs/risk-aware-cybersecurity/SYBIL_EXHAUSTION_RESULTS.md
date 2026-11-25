# Resultados — exaustão de sessões e gerenciamento seguro (Fase 5)

Dados: 18 execuções oficiais `r01–r03` de E12–E17, em 25/11/2026 (UTC), sobre
o commit `001af47` com árvore limpa. Artefatos em
`/mnt/yes-carla/risk-aware-cybersecurity/results/phase5/`.

Consolidação: `reproduction/phase5/analyze_session_results.py`.
Figuras: `results/phase5/figures/fig1..fig6.png`, derivadas dos logs reais por
`reproduction/phase5/plot_session_results.py`.

Convenção: contagens por execução; agregados sobre três repetições são
indicados como tal.

## 1. Integridade

- 18/18 execuções com `status=complete` e `SHA256SUMS` verificado;
- 160 ticks, 160 `session_state`, 160 `control_applied` e 160 `vehicle_state`;
- `can_tx_count == can_rx_count == len(can_rx)`;
- proveniência `matched` em todos os quadros; zero `ambiguous`/`unknown`;
- nenhum `event_id` duplicado, colisão, invasão de faixa ou `sensor_missing`;
- 6 smoke tests preservados e excluídos das médias.

## 2. Disponibilidade de recursos

| Condição | Capacidade | Ocupação máx. | Tempo saturado | Tempo com capacidade disponível |
|---|---:|---:|---:|---:|
| E12 | 6 | 2 | 0,00 s | 100% |
| E13 | 6 | 6 | 0,75 s | 90,6% |
| E14 | 6 | 6 | 0,75 s | 90,6% |
| E15 | 6 | 2 | 0,00 s | 100% |
| E16 | 6 | 2 | 0,00 s | 100% |
| E17 | 6 | 6 | 4,65 s | 41,9% |

A coluna "tempo com capacidade disponível" é a fração dos ticks em que havia ao
menos um slot livre; não é a quantidade média de slots livres. Os valores de
90,6% e 41,9% correspondem a 7,25 s e 3,35 s de oito segundos,
respectivamente.

Em E13/E14, seis sessões Sybil ocupam toda a capacidade entre 1,0 e 2,25 s. Em
E15 as mesmas seis requisições são rejeitadas e a ocupação fica em 2/6. Em E17
a saturação é causada por demanda **legítima** e dura até o fechamento em 6,0 s.

## 3. Atendimento e eficácia defensiva

| Condição | Legítimas | Atendidas | Rejeitadas | Aceitação | Falsos bloqueios | Cota | Capacidade | Recuperação |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E12 | 2 | 2 | 0 | 100% | 0 | 0 | 0 | — |
| E13 | 2 | 1 | 1 | 50% | 0 | 0 | 1 | 0,80 s |
| E14 | 2 | 1 | 1 | 50% | 0 | 0 | 1 | 0,80 s |
| E15 | 2 | 2 | 0 | 100% | 0 | 0 | 0 | — |
| E16 | 2 | 2 | 0 | 100% | 0 | 0 | 0 | — |
| E17 | 12 | 8 | 4 | 66,7% | 0 | 2 | 2 | 4,80 s |

Sessões Sybil:

| Condição | Requisições | Admitidas | Rejeitadas |
|---|---:|---:|---:|
| E13 | 6 | **6** | 0 |
| E14 | 6 | **6** | 0 |
| E15 | 6 | **0** | **6** |

- E13/E14: a sessão legítima do cliente 1 é recusada por `no_capacity`; a do
  cliente 2 é admitida após a expiração, com recuperação de 0,80 s;
- E15: as seis sessões Sybil falham por `invalid_authentication`; nenhuma cota
  ou slot é consumido; as duas legítimas são admitidas;
- E16: zero falso bloqueio, aceitação 100%;
- E17: 8 atendidas, 2 rejeições por cota e 2 por capacidade; nenhuma rejeição
  indevida; após o fechamento, as duas retentativas são atendidas.

## 4. Detecção (E14)

| Execução | TP | FN | FP | TN |
|---|---:|---:|---:|---:|
| E14-r01..r03 | 6 | 0 | 2 | 376 |

- recall 1,0; precision 0,75; F1 0,857;
- FPR 2/378 = 0,53%;
- latência de detecção 0,0 s.

O IDS alerta em todos os quadros do canal `0x611` por ser um ID desconhecido
na calibração da Fase 2. Os dois falsos positivos são requisições **legítimas**
no mesmo canal. O IDS não observa a capacidade, as cotas ou a mudança de estado
do gerenciador: detecção da mensagem não é detecção do esgotamento, e o alerta
não impede a indisponibilidade em E14.

## 5. Latência e overhead

| Condição | Admissão (média) | Validação da autenticação | Quadros adicionais |
|---|---:|---:|---:|
| E12 | 10,9 µs | — | 2 |
| E13 | 10,5 µs | — | 8 |
| E14 | 10,0 µs | — | 8 |
| E15 | 11,6 µs | 35,9 µs | 8 |
| E16 | 10,4 µs | 38,6 µs | 2 |
| E17 | 9,7 µs | 36,9 µs | 12 |

CPU: 5,0–6,3% de um núcleo; RSS máximo 66–69 MiB. Cada quadro de autenticação
tem 8 bytes. O overhead é desprezível frente ao período de 100 ms das
mensagens de controle.

## 6. Métricas físicas

- comandos veiculares idênticos tick a tick em todas as 18 execuções;
- distância entre 14,948 e 16,107 m e velocidade máxima 5,14–5,15 m/s;
- diferenças são não determinismo do CARLA, não efeito das sessões em shadow
  mode;
- zero colisões, zero invasões de faixa e zero `sensor_missing`.

## 7. Interpretação

1. A2 é efetivo sem defesa: seis identidades não autenticadas esgotam a
   capacidade e reduzem o atendimento legítimo a 50% (E13/E14).
2. O IDS detecta os quadros Sybil (recall 1,0), mas também alerta em tráfego
   legítimo do mesmo canal e não previne a indisponibilidade (E14).
3. Admissão autenticada rejeita 100% das sessões Sybil e preserva 100% do
   atendimento legítimo (E15).
4. A defesa não introduz falsos bloqueios em operação legítima (E16).
5. Sob demanda legítima elevada, cotas e capacidade limitam o uso de forma
   explícita e recuperável, sem bloquear indiscriminadamente (E17).
6. Autenticação e limites de recurso são necessários e distintos: a primeira
   barra identidades não provisionadas; os segundos limitam clientes
   autenticados.

## 8. Limitações

- modelo abstrato de A2, não protocolo comercial;
- gerenciador em shadow mode;
- credencial de frota compartilhada; identidade por cliente autenticada pelo
  payload, não por chave exclusiva. A credencial compartilhada não garante
  identificação criptograficamente independente de cada cliente autorizado;
- tag HMAC de 32 bits;
- sem priorização entre clientes legítimos sob saturação;
- o IDS não observa o estado interno;
- três repetições são validação funcional, não estatística;
- o CARLA não é determinístico entre processos;
- `vcan0` não modela barramento físico.
