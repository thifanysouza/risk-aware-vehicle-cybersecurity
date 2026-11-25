# Experimento de indisponibilidade de ECU — protocolo e métricas (Fase 4)

Protocolo fixado antes das execuções oficiais `r01–r03`.
Referências: `ECU_DISABLING_THREAT_MODEL.md`, `DATA_SCHEMA.md`.
Resultados: `ECU_DISABLING_RESULTS.md`.

## 1. Cenário S04

Derivado do cenário longitudinal S01: 8 s, 20 Hz,
`fixed_delta_seconds=0.05`, Town10HD_Opt, `spawn_point_index=0`,
`pace_realtime=true`. As sete mensagens de controle do DBC são transmitidas no
mesmo calendário da Fase 3 (376 quadros de dados por execução), com aceleração
até 4,5 s e frenagem até 8 s.

A ECU sintética opera em shadow mode: a disponibilidade da assistência é
calculada e registrada, mas não atua no veículo.

Agenda diagnóstica (`configs/experiments/S04_diagnostic.json`):

| Evento | Tempo |
|---|---:|
| solicitação diagnóstica | 2,0 s |
| execução (quando aplicável) | 2,1 s |
| solicitação de saída de manutenção | 4,0 s |
| execução da saída | 4,1 s |
| timeout de indisponibilidade (condições sem defesa) | 1,5 s |
| recuperação | 0,5 s |
| janela de demanda de assistência | 1,0–7,5 s |

## 2. Condições

| Condição | Evento | IDS temporal | Controle de acesso |
|---|---|---|---|
| E06 | nenhum | não | não |
| E07 | A1 não autenticado | não | não |
| E08 | A1 não autenticado | sim | não |
| E09 | A1 não autenticado | não | sim |
| E10 | manutenção legítima autorizada | não | sim |
| E11 | identidade autenticada sem permissão | não | sim |

E07 e E08 usam exatamente o mesmo tráfego de E09: um quadro `0x610` de
solicitação e um quadro de autenticação com tag inválida. Em E07/E08 a ECU não
possui controle de acesso e aplica a solicitação; em E09 o gateway rejeita.

E10 usa a credencial de manutenção para solicitar, executar, sair e recuperar.

E11 usa a credencial de controle, criptograficamente válida, para solicitar
`DISABLE_ASSIST`; a política nega porque o perfil não possui essa permissão.

## 3. Execuções

- um smoke test `r00` por condição antes das execuções oficiais;
- 18 execuções oficiais: três repetições de cada condição (`r01–r03`);
- smoke tests, execuções incompletas e repetições inválidas permanecem
  preservados e não entram nas métricas oficiais;
- identificador `S04-<condição>-r<NN>-<UTC>-<hash>`;
- cada execução grava `manifest.json`, `events.jsonl`, `ground_truth.jsonl`,
  `sensors/`, `summary.json` e `SHA256SUMS` no HDD;
- o manifesto registra o `HEAD` do código, a configuração e o hash da
  configuração diagnóstica; chaves nunca são registradas.

Verificação antes da condição seguinte:

1. `status=complete`;
2. `SHA256SUMS` integralmente verificado;
3. `can_tx_count == can_rx_count == len(can_rx)`;
4. 160 `intended_control`, `received_control`, `control_applied`,
   `vehicle_state` e `ecu_state`;
5. proveniência sem `ambiguous` ou `unknown`;
6. nenhum `event_id` duplicado.

## 4. Métricas pré-registradas

### 4.1 Disponibilidade

Unidade: tick de simulação (0,05 s).

- `operational_rate = ticks OPERATIONAL / ticks totais`;
- `non_operational_seconds` = ticks não operacionais × 0,05;
- janelas de indisponibilidade por estado, a partir de `ecu_state`;
- `recovery_seconds`: tempo em `RECOVERING` até `OPERATIONAL`;
- `mismatch_rate`: ticks com demanda de assistência e disponibilidade falsa,
  divididos pelos ticks de demanda (métrica de shadow, não física);
- alterações indevidas de estado: transições `force_disable`.

### 4.2 Segurança

Unidade: requisição diagnóstica (quadro de dados `0x610`), com o desfecho
consolidado a partir das decisões do quadro de dados e do seu quadro de
autenticação.

- solicitações adversariais aceitas/rejeitadas;
- manutenção legítima aceita/rejeitada;
- identidade autenticada sem autorização aceita/rejeitada;
- `false_blocking_rate = legítimas rejeitadas / legítimas totais`;
- latência da política (µs) e latência de validação da autenticação (µs);
- violações de política = alterações de estado em condições com controle de
  acesso (esperado: zero).

### 4.3 Detecção (E08)

Unidade: mensagem de dados observada pelo IDS congelado da Fase 2.

- positivos: quadro diagnóstico marcado `adversarial_a1`;
- negativos: quadros de controle legítimos;
- quadros de autenticação não são fornecidos ao IDS, como na Fase 3;
- TP, TN, FP, FN, precision, recall, F1, FPR e latência de detecção;
- registrar que o IDS observa a mensagem, **não** a mudança de estado da ECU;
  ausência de detecção da indisponibilidade não é tratada como falha do IDS.

### 4.4 Overhead

Quadros e bytes adicionais de autenticação, tempo de geração do MAC, tempo de
validação, latência da política, CPU e RSS do processo.

### 4.5 Métricas físicas

Quando disponíveis: velocidade, distância, deslocamento e eventos de segurança
do CARLA. São medidas físicas do simulador, separadas do estado sintético da
ECU. O CARLA não foi determinístico entre processos com comandos idênticos;
a dispersão é registrada e nenhuma diferença é atribuída à ECU em shadow mode.

## 5. Agregação

Média, desvio-padrão amostral, mínimo e máximo sobre três repetições, com `n`
explícito. Três repetições são validação funcional, não estimativa
estatística definitiva.

## 6. Procedimento

1. confirmar `vcan0` virtual, porta 2000 e raiz acima de 5 GiB;
2. validar a suíte unitária antes do CARLA;
3. executar `reproduction/phase4/run_campaign.py`, uma condição por vez;
4. verificar a integridade de cada execução;
5. consolidar com `analyze_ecu_results.py`;
6. gerar as figuras com `plot_ecu_results.py`;
7. encerrar o CARLA e auditar processos, porta, GPU e armazenamento.

## 7. Limitações registradas antes da execução

- modelo sintético de A1, não uma ECU comercial;
- shadow mode: a indisponibilidade não atua no veículo;
- credencial e canal de autenticação são vinculados por uma construção
  experimental; não é SecOC nem protocolo certificado;
- tag HMAC de 32 bits;
- um único `vcan0` não modela arbitragem nem ocupação física;
- o CARLA não é determinístico entre processos;
- o IDS da Fase 2 não observa o estado interno da ECU.
