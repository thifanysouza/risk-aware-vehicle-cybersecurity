# Relatório da Fase 8 — avaliação experimental consolidada

Data de conclusão: 25/11/2026.
Código congelado: `4d9b44e` (protocolo e campanha); código de mitigação
`2f669da`. Campanha: 60/60 execuções válidas.
Documentos: `EVALUATION_PROTOCOL.md`, `CONSOLIDATED_RESULTS.md`,
`STATISTICAL_ANALYSIS.md`, `BASELINE_COMPARISON_FINAL.md`,
`THREATS_TO_VALIDITY.md`.

## 1. Hash definitivo

`HEAD` final registrado no commit desta documentação; código experimental
`4d9b44e`; mitigação `2f669da`; campanha `campaign_manifest.json`
SHA-256 `adc2e9d…`; análise `7c3e69c…`.

## 2. Auditoria de proveniência

- 15/18/18 execuções oficiais das Fases 3/4/5, todas válidas; 2 smokes
  inválidas da Fase 4 preservadas;
- Fase 7: 18 M oficiais + 3 S06 oficiais; 8 smokes M e 3 smokes S06 (uma
  inválida) preservadas;
- IDs únicos; checksums íntegros; smoke separado do oficial;
- Fase 7 rodou em `b1c2aa2` com árvore suja; os arquivos-chave são byte a byte
  idênticos a `2f669da`; como os manifestos não guardam hash por arquivo, a
  reconstrução é de alta confiança, mas **não criptograficamente provada**;
  a campanha anterior é classificada como exploratória;
- hashes de código, configuração, DBC, calibração e dependências registrados em
  `results/phase8/provenance/`.

## 3. Congelamento

Protocolo definido antes da campanha; configurações S03/S03_replay/DBC/
calibração inalteradas; IDS, indicadores, thresholds e autoridade não foram
modificados; proteção longitudinal desabilitada; índice integrado não atua.

## 4. Execuções

- 60 planejadas, 60 válidas, 0 inválidas;
- 10 blocos × 6 condições; ordem aleatória reproduzível; seeds registradas;
- 160 ticks, sensores completos, hashes íntegros, referência operacional
  presente em M04–M06.

## 5. Resultados M01–M06

| Condição | Desvio máx. (m) | Yaw (°) | Intervenções |
|---|---:|---:|---:|
| M01 | 0,10 ± 0,06 | −2,58 ± 0,33 | 0 |
| M02 | 3,16 ± 0,38 | 18,77 ± 2,35 | 0 |
| M03 | 0,15 ± 0,12 | −2,24 ± 0,73 | 0 |
| M04 | 2,15 ± 0,34 | 10,39 ± 2,03 | 24 ticks/run |
| M05 | 0,17 ± 0,12 | −2,36 ± 0,76 | 0 |
| M06 | 0,11 ± 0,07 | −2,41 ± 0,49 | 0 |

## 6. Estatística e tamanhos de efeito

- M04 vs M02: −1,006 m [−1,265; −0,724]; 31,2% [23,5; 38,0]; d ≈ −2,8;
- M03 vs M02: −3,011 m [−3,212; −2,797]; 95,5% [93,3; 97,3]; d ≈ −10,7;
- M05 vs M03: +0,026 m [−0,055; +0,116]; sem benefício adicional;
- M06 vs M01: +0,007 m [−0,050; +0,063]; sem impacto detectável.

## 7. Comparação entre mecanismos

| Estratégia | Detecção | Prevenção | Disponibilidade | Contenção | Custo |
|---|---|---|---|---|---|
| B0 nenhuma | — | — | — | — | — |
| B1 IDS | sim, FP 5,05% | não | não | não | baixo |
| B2 específica | — | sim (18/18) | sim | consequência evitada | ~32–64 µs |
| B3 risco | sim, dependente | não | não | parcial (31,2%) | 6,5 µs |
| B4 específica+risco | sim | sim | sim | sem ganho adicional | soma |

## 8. Respostas às perguntas

- **Q1**: o IDS detecta os eventos observáveis, mas com falsos positivos e sem
  especificidade de intenção.
- **Q2**: autenticação, controle de acesso e admissão previnem 18/18, 18/18 e
  6/6, preservando operações legítimas.
- **Q3**: rCAN/rCURV separam tentativa de consequência; rTTC é físico; rDEADLINE
  não exercitado; estados internos não observáveis.
- **Q4**: mitigação lateral reduz 31,2% (1,006 m), parcial e inferior à
  autenticação.
- **Q5**: integração não acrescenta benefício físico quando a prevenção já atua;
  operação legítima permanece sem intervenções.

## 9. Overhead

Monitor 33–40 µs no replay E01–E05 (28–40 µs nas médias por condição das 51 execuções; agregado 31,4 µs); gerenciador 6,5 µs (P95 8,6 µs); autenticação 32–64 µs;
sessões 36–43 µs; abaixo de 0,2% do período de 50 ms.

## 10. Figuras e tabelas

12 figuras (PNG/PDF) e 6 tabelas consolidadas; `FIGURE_INDEX.md`,
`analysis.json/csv`, `run_metrics.csv`, `condition_summary.csv`,
`primary_contrasts.csv`, todos regeneráveis a partir dos logs.

## 11. Testes

177 testes, 177 PASS, 0 FAIL, 0 SKIP (9 novos de estatística/agregação).

## 12. Limitações

Não determinismo do CARLA; `vcan` virtual; componentes sintéticos; IDS com FPs;
referência de curvatura privilegiada offline; 10 blocos; ausência de poder
estatístico; mitigação parcial. Ver `THREATS_TO_VALIDITY.md`.

## 13. Evidências para a demonstração

Seleção objetiva pela mediana do desvio máximo:

- M01 `S03-M01-r101-…`; M02 `S03-M02-r104-…`; M03 `S03-M03-r102-…`;
- M04 `S03-M04-r101-…`; M05 `S03-M05-r107-…`; M06 `S03-M06-r101-…`;
- A1: E07/E09 (disponibilidade); A2: E13/E15/E17 (recursos);
- replay: E02/E03/E04 (indicadores);
- autoridade: M04 (fig4).

Nenhum resultado foi simulado para a demonstração.

## 14. Parecer para a Fase 9

**Pronto para a Fase 9**, com escopo de demonstração e sem novas alegações
científicas. A base tem 60 execuções confirmatórias, 51 funcionais e 21 de
mitigação exploratória, com proveniência auditada e limitações explícitas.

A Fase 9 não foi iniciada.
