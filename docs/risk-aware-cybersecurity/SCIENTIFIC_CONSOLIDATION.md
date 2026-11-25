# Consolidação científica — cinco perguntas

Data: 25/11/2026
Fontes primárias: `results/phase8/analysis.json`,
`condition_summary.csv`, `primary_contrasts.csv`, relatórios das Fases 3–8.
Nenhum valor foi recalculado a partir de médias arredondadas.

## 0. Desenho e tipos de evidência

| Tipo | Conjunto | Uso nesta consolidação |
|---|---|---|
| Funcional | 51 execuções oficiais das Fases 3–5 | mecanismos de deteção, prevenção, disponibilidade e sessões |
| Exploratório | 21 execuções da Fase 7 | hipótese inicial de mitigação; **não confirmatória** |
| Confirmatório | 60 execuções da Fase 8, 10 blocos × M01–M06 | resultados físicos e contrastes principais |

A unidade experimental é a execução independente. Ticks e mensagens não são
tratados como observações independentes. A campanha confirmatória é a base para
discutir mitigação física.

## Q1 — O IDS deteta os ataques?

**Motivação.** Determinar se a deteção temporal de CAN é suficiente para
identificar replay, A1 e A2 e se a taxa de falsos positivos permite usá-la como
sinal operacional.

**Metodologia.** IDS temporal congelado, avaliação ao nível de mensagem, com
verdade de base separada. Métricas: TP, FP, FN, precision, recall, F1 e FPR.
A deteção é avaliada separadamente da prevenção.

**Experimentos.** E03 (replay com IDS), E08 (A1 com IDS), E14 (A2 com IDS).

**Métricas e resultados.**

| Condição | TP | FP | FN | Precision | Recall | F1 | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|
| E03 | 6 | 19 | 0 | 0,24 | 1,00 | 0,387 | 5,05% |
| E08 | 1 | 0 | 0 | 1,00 | 1,00 | 1,000 | 0,00% |
| E14 | 6 | 2 | 0 | 0,75 | 1,00 | 0,857 | 0,53% |

**Interpretação.** O IDS deteta os eventos observáveis, mas não é específico de
intenção e tem falsos positivos persistentes em canais de controle. E08 tem
apenas um evento positivo; a precisão de 1,00 não generaliza.

**Limitações.** Verdade de base sintética; janela temporal; `vcan0` virtual;
alertas de canal de serviço; o IDS não observa estado interno de A1/A2.

## Q2 — As defesas específicas previnem os ataques?

**Motivação.** Comparar autenticação/frescor, controle de acesso e gestão de
sessões com a deteção, separando bloqueio de consequência.

**Metodologia.** Execuções oficiais com e sem defesa; contagem por execução de
rejeições corretas, operações legítimas preservadas e falsos bloqueios.

**Experimentos.** E02/E04/E05 (replay); E07/E09/E10/E11 (A1); E13/E15/E16/E17
(A2).

**Métricas e resultados.**

| Cenário | Sem defesa | Com defesa | Operação legítima | Falsos bloqueios |
|---|---|---|---|---|
| Replay | 0/6 bloqueados | 18/18 bloqueados | E05 376/376 aceites | 0 |
| A1 | disponibilidade 75%; 2,0 s indisponível | 18/18 rejeições não autorizadas | manutenção 4/4 | 0 |
| A2 | atendimento legítimo 50% | 6/6 Sybil rejeitados | 2/2 legítimas; E16 0 falso bloqueio | 0 |

**Interpretação.** A prevenção protocolar é forte e consistente nas condições
testadas. A autenticação impede o replay antes da atuação; o controle de acesso
preserva a ECU; a admissão preserva recursos.

**Limitações.** Credenciais e ECU são sintéticas; a autoridade é shadow-only;
não há PKI real, hardware seguro ou protocolo automotivo real.

## Q3 — O monitor de risco distingue tentativa de consequência?

**Motivação.** Avaliar se indicadores ciberfísicos causais fornecem evidência
útil para seleção de resposta sem usar ground truth operacional.

**Metodologia.** Monitor offline causal com rCAN, rDEADLINE, rCURV e rTTC,
agregação Noisy-OR e cobertura explícita. Comparação entre condições com replay
aplicado, replay bloqueado, A1, A2 autenticado e demanda legítima.

**Experimentos.** E02/E03/E04; E07/E08/E09; E13/E14/E15/E17; S06 para TTC.

**Métricas e resultados.** E02/E03: rCAN e rCURV elevados com consequência
física; E04: rCAN elevado, rCURV normal; E15: rCAN filtrado alto; E17: rCAN
zero; rTTC elevado em operação legítima (0,63–0,67); rDEADLINE zero nas 51
execuções; rOOD indisponível.

**Interpretação.** rCAN/rCURV separam tentativa de consequência. rTTC é um
indicador físico legítimo, não um detector de intrusão. rDEADLINE não foi
exercitado. O monitor não observa estados internos de A1/A2 sem telemetria
defensiva.

**Limitações.** Falsos positivos do IDS; referência de curvatura privilegiada;
calibração limitada; índice integrado dominado pelo físico legítimo.

## Q4 — A mitigação por risco reduz a consequência física?

**Motivação.** Quantificar o benefício de um shield lateral quando a prevenção
protocolar está ausente.

**Metodologia.** Campanha confirmatória de 10 blocos; métrica primária = desvio
lateral máximo da trajetória M01 de referência, alinhado por tick, em metros.
Contraste pareado M04−M02 por bloco; bootstrap de blocos com 10.000
reamostragens e semente 20261125. Redução relativa = média das reduções por
bloco.

**Experimentos.** M01–M06, 60 execuções válidas.

**Métricas e resultados.**

| Condição | n | Desvio máximo (m) | Yaw final (°) | Intervenções |
|---|---:|---:|---:|---:|
| M01 | 10 | 0,10 ± 0,06 | −2,58 ± 0,33 | 0 |
| M02 | 10 | 3,16 ± 0,38 | 18,77 ± 2,35 | 0 |
| M03 | 10 | 0,15 ± 0,12 | −2,24 ± 0,73 | 0 |
| M04 | 10 | 2,15 ± 0,34 | 10,39 ± 2,03 | 24 ticks/run |
| M05 | 10 | 0,17 ± 0,12 | −2,36 ± 0,76 | 0 |
| M06 | 10 | 0,11 ± 0,07 | −2,41 ± 0,49 | 0 |

M04 − M02 = **−1,006 m** (31,2%; IC95% absoluto [−1,265; −0,724] m;
IC95% relativo [23,5; 38,0]%). Alpha lateral máximo 0,8; primeira ativação
~4,85 s; zero colisões, invasões e fail-safe.

**Interpretação.** A mitigação reduz o desvio em cerca de 1,0 m, mas não
elimina a consequência. A autenticação reduz 3,011 m (95,5%). O resultado
confirmatório substitui a estimativa exploratória de 50% (3 runs).

**Limitações.** 2,15 m permanece acima do baseline; a ativação é reativa;
referência e autoridade são experimentais; 10 blocos não generalizam.

## Q5 — A defesa integrada acrescenta benefício à prevenção?

**Motivação.** Testar complementaridade entre autenticação e mitigação por
risco, e verificar custo em operação legítima.

**Metodologia.** M05 (autenticação + risco) versus M03 (autenticação);
M06 (legítimo + risco) versus M01 (legítimo). Contrastes pareados por bloco,
mesma métrica e bootstrap.

**Experimentos.** M03, M05, M06, M01 na campanha de 10 blocos.

**Métricas e resultados.**

| Contraste | Absoluto | IC95% | Leitura |
|---|---:|---|---|
| M05 − M03 | +0,026 m | [−0,055; +0,116] | sem ganho mensurável |
| M06 − M01 | +0,007 m | [−0,050; +0,063] | sem intervenções físicas |

M06: zero intervenções laterais nas 10 execuções; alpha lateral zero.

**Interpretação.** Quando a autenticação já bloqueia o replay, a mitigação não
tem consequência física para reduzir. A mitigação complementa apenas a ausência
de prevenção específica. A ausência de diferença **não prova equivalência**.

**Limitações.** Denominador pequeno; poder estatístico limitado; o desenho não
testa defesa integrada sob falha da autenticação.

## 1. Resultados centrais

- mitigação por risco: **31,2%** de redução relativa; **1,006 m** absolutos;
- IC95% M04−M02: **[−1,265; −0,724] m**;
- autenticação: **95,5%**; M05−M03: **+0,026 m**; M06−M01: **+0,007 m**;
- **zero** intervenções físicas em M06;
- monitor: **33–40 µs** no subconjunto de replay E01–E05 e **28–40 µs** nas
  médias das 51 execuções; média agregada 31,4 µs;
- gerenciador de respostas: **6,5 µs** de média, **8,6 µs** P95;
- zero colisões/invasões/fail-safe na campanha, sem alegar segurança geral.

## 2. Não alegações

- 50% não é resultado principal; é estimativa exploratória histórica.
- M05 sem diferença mensurável não é prova de equivalência.
- Zero colisões não é garantia de segurança.
- `vcan0` virtual não prova comportamento em CAN físico.
- ECU/sessões sintéticas não provam consequências veiculares reais.
- O índice integrado não comanda a mitigação.
