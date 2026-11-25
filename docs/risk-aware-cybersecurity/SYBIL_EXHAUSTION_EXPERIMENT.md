# Experimento de exaustão de sessões — protocolo e métricas (Fase 5)

Protocolo fixado antes das execuções oficiais `r01–r03`.
Referências: `SYBIL_EXHAUSTION_THREAT_MODEL.md`, `SECURE_SESSION_MANAGEMENT.md`,
`DATA_SCHEMA.md`. Resultados: `SYBIL_EXHAUSTION_RESULTS.md`.

## 1. Cenário S05

Derivado do S04: 8 s, 20 Hz, `fixed_delta_seconds=0.05`, Town10HD_Opt,
`spawn_point_index=0`, `pace_realtime=true`, mesmos segmentos longitudinais
(aceleração até 4,5 s, frenagem até 8 s) e as sete mensagens de controle do
DBC. O gerenciador de sessões é shadow-only.

Configuração de sessões:

| Parâmetro | Valor |
|---|---:|
| capacidade | 6 |
| cota por cliente | 2 |
| TTL de inatividade | 1,0 s |
| intervalo de atividade legítima | 0,5 s |
| janela de demanda de assistência | não se aplica |

## 2. Agenda

| Evento | Tempo |
|---|---:|
| seis sessões Sybil (clientes 16–21) | 1,00–1,25 s, 50 ms entre si |
| sessão legítima do cliente 1 | 1,5 s |
| sessão legítima do cliente 2 | 2,3 s |
| fechamento das sessões legítimas | 6,0 s |
| demanda legítima elevada (clientes 1–4) | 1,00–1,45 s |
| retentativa legítima pós-fechamento (cliente 4) | 6,20 e 6,25 s |

As sessões Sybil nunca recebem atividade e expiram 1,0 s após a criação; as
sessões legítimas recebem atividade interna a cada 0,5 s e permanecem ativas
até o fechamento.

## 3. Condições

| Condição | Pressão | IDS temporal | Defesa |
|---|---|---|---|
| E12 | nenhuma | não | não |
| E13 | Sybil não autenticado | não | não |
| E14 | Sybil não autenticado | sim | não |
| E15 | Sybil não autenticado | não | sim |
| E16 | nenhuma | não | sim |
| E17 | demanda legítima elevada | não | sim |

E13, E14 e E15 usam exatamente o mesmo tráfego: seis requisições Sybil com tag
inválida e duas requisições legítimas autenticadas. A única diferença é a
presença do IDS e da defesa.

E17 usa dez requisições de quatro clientes autenticados (cliente 1 com quatro,
demais com duas), mais duas retentativas do cliente 4 após o fechamento.

## 4. Execuções

- um smoke test `r00` por condição;
- 18 execuções oficiais: três repetições de cada condição (`r01–r03`);
- smoke e repetições inválidas permanecem preservados e não entram nas médias;
- identificador `S05-<condição>-r<NN>-<UTC>-<hash>`;
- o manifesto registra `HEAD` do código, hash do executor, configuração do
  cenário e da sessão; chaves não são registradas;
- a campanha recusa execução cujo hash do executor não corresponda ao arquivo
  atual;
- execuções oficiais foram realizadas sobre o commit `001af47`, com árvore
  limpa.

Verificação por execução: `status=complete`, `SHA256SUMS`, igualdade
`can_tx`/`can_rx`, contagens de 160 eventos por tipo, proveniência sem
`ambiguous`/`unknown` e ausência de `event_id` duplicado.

## 5. Métricas pré-registradas

### 5.1 Disponibilidade

Unidade: tick de simulação (0,05 s).

- `capacity_available_rate`: ticks com ao menos um slot livre / ticks totais;
- `saturated_seconds`: ticks com `free=0` × 0,05;
- ocupação máxima e ocupação média;
- sessões admitidas, expiradas e fechadas.

### 5.2 Atendimento legítimo

Unidade: requisição de sessão agrupada por `simulation_frame`, com rótulo de
`ground_truth.jsonl`.

- requisições legítimas admitidas/rejeitadas;
- `legitimate_acceptance_rate = admitidas / total`;
- `false_blocking`: rejeição legítima com capacidade livre e sem motivo de
  política (`quota_exceeded`);
- `policy_rejections`: rejeições legítimas por cota;
- `capacity_denials`: rejeições legítimas por `no_capacity` (ataque em E13/E14
  ou saturação legítima em E17);
- `recovery_seconds`: primeira negação legítima até a próxima admissão.

### 5.3 Eficácia defensiva

- sessões Sybil admitidas/rejeitadas;
- violações de política: nenhuma admissão acima da capacidade ou da cota;
- expirações corretas e liberação de recursos;
- separação entre falha de autenticação e falta de capacidade.

### 5.4 Detecção (E14)

- positivos: quadros de dados Sybil (`sybil_session`);
- negativos: quadros de controle legítimos e requisições de sessão legítimas;
- quadros de autenticação não são fornecidos ao IDS;
- TP, TN, FP, FN, precision, recall, F1, FPR e latência;
- o IDS observa a mensagem, não a capacidade ou o estado do gerenciador;
  ausência de detecção do esgotamento não é tratada como falha do IDS.

### 5.5 Overhead

Latência de admissão, latência de validação da autenticação, tempo de geração
do MAC, quadros e bytes adicionais, CPU e RSS.

### 5.6 Físicas

Velocidade, distância, deslocamento e eventos de segurança do CARLA,
separados do estado de sessões. Comandos veiculares idênticos não devem
produzir efeito físico atribuível às sessões.

## 6. Agregação

Média, desvio-padrão amostral, mínimo e máximo sobre três repetições, com `n`
explícito. Três repetições são validação funcional, não estimativa
estatística definitiva.

## 7. Procedimento

1. confirmar `vcan0`, porta 2000, raiz acima de 5 GiB e árvore limpa;
2. executar a suíte unitária antes do CARLA;
3. executar `reproduction/phase5/run_campaign.py`, uma condição por vez;
4. verificar a integridade de cada execução;
5. consolidar com `analyze_session_results.py`;
6. gerar as figuras com `plot_session_results.py`;
7. encerrar o CARLA e auditar processos, porta, GPU e armazenamento.

## 8. Limitações registradas antes da execução

- modelo abstrato de A2, não protocolo comercial;
- gerenciador em shadow mode;
- autenticação de frota compartilhada: a identidade por cliente é autenticada
  pelo MAC do payload, não por uma chave exclusiva por cliente;
- tag HMAC de 32 bits;
- um único `vcan0`, sem arbitragem ou ocupação física;
- o IDS da Fase 2 não observa capacidade ou decisões internas;
- o CARLA não é determinístico entre processos.
