# Relatório da Fase 10 — consolidação final e entrega

Data: 25/11/2026
Branch: `feature/risk-aware-cybersecurity`
Base da Fase 9: `70a60a9`
Tag local: `risk-aware-cybersecurity-v1.0`
Hash definitivo: commit apontado pela tag local, registrado no relatório de
entrega e em `git rev-parse risk-aware-cybersecurity-v1.0`.

## 1. Escopo

A Fase 10 foi exclusivamente de consolidação, auditoria, documentação,
reprodutibilidade e entrega. Não houve novo ataque, defesa, indicador,
calibração, threshold, autoridade, campanha, log oficial ou funcionalidade de
interface. O CARLA não foi iniciado. Nenhum push ou release remoto foi criado.

## 2. Auditoria final

- 189 testes Python: 189 PASS, 0 FAIL, 0 SKIP.
- 19 autotestes JavaScript: 19/19 PASS.
- 168 artefatos indexados; 167 reproduzíveis.
- 51 execuções funcionais, 21 exploratórias e 60 confirmatórias.
- Commits `70a60a9`, `4d9b44e`, `2f669da`, `923eceb` e `8e29a7e` acessíveis.
- Hashes de `analysis.json`, CSVs, manifesto e figuras conferem com
  `PROVENANCE.json`.
- Servidor em loopback; nenhuma exposição de rede.
- Alterações locais preexistentes preservadas.

Detalhes e correções: `FINAL_AUDIT.md`.

## 3. Inconsistências documentais corrigidas

1. **Overhead do monitor.** A formulação “33–40 µs” era usada como se cobrisse
   as 51 execuções. O valor corresponde ao subconjunto de replay E01–E05. Nas 51
   execuções, as médias por condição são 28,0–40,3 µs, com média agregada de
   31,4 µs; o P95 por execução chega a 50,7 µs. Os documentos afetados foram
   corrigidos sem alterar dados.
2. **Estimativa exploratória de 50%.** Alguns textos antigos não a marcavam como
   exploratória. A Fase 8 confirmou 31,2%; os documentos históricos agora
   identificam explicitamente o valor de 50% como exploratório e não principal.

Os dados brutos e os resultados oficiais não foram reescritos.

## 4. Produtos da fase

### Documentação científica e de entrega

- `FINAL_TECHNICAL_REPORT.md` (inglês, 20 seções, figuras e tabelas reais);
- `SCIENTIFIC_CONSOLIDATION.md` (Q1–Q5 com motivação, método, experimentos,
  métricas, resultados, interpretação e limitações);
- `CONTRIBUTION_TRACEABILITY.md` (C1–C6);
- `REFERENCES.md` e `references.bib`;
- `FINAL_AUDIT.md`;
- `REPRODUCIBILITY_GUIDE.md`;
- `ARTIFACT_INDEX.md`;
- `QUICK_DEMO_GUIDE.md`;
- `PRESENTATION_OUTLINE.md`;
- `DEFENSE_QA.md`;
- `PROJECT_FINAL_REPORT.md`;
- este relatório.

### README

O README original foi preservado. Uma chamada e uma seção final descrevem a
extensão, arquitetura, cenários, resultados, testes, demonstrador, limitações,
referências, créditos e licença.

### Pacote portátil

Local:

```text
/mnt/yes-carla/risk-aware-cybersecurity/delivery/risk-aware-cybersecurity-demo-v1.0/
```

Conteúdo: código do demonstrador, 10 runs M01 de referência, medianas M02–M06,
E03/E04/E09/E15/E17, risco offline selecionado, figuras, capturas, guia rápido,
manifesto e `SHA256SUMS`.

Validação independente:

- `sha256sum -c SHA256SUMS`: todos os arquivos OK;
- servidor em `127.0.0.1:8770`: `ok: true`, 20 runs oficiais, 10 referências M01;
- M04: 160 ticks, janela de replay e `LATERAL_PROTECTION` presentes;
- interface e figura servidas com HTTP 200.

Tamanho: ~64 MB. Não inclui CARLA, `.venv`, dataset completo, caches ou
credenciais.

## 5. Resultados científicos mantidos

- M04−M02: **−1,006 m**, **31,2%**, IC95% **[−1,265; −0,724] m**;
- M03−M02: **−3,011 m**, **95,5%**;
- M05−M03: **+0,026 m**, IC95% [−0,055; +0,116];
- M06−M01: **+0,007 m**, IC95% [−0,050; +0,063];
- zero intervenções físicas em M06;
- monitor: 33–40 µs no replay E01–E05; 28–40 µs nas médias por condição das 51
  execuções; 31,4 µs agregado;
- gerenciador de respostas: 6,5 µs média / 8,6 µs P95;
- zero colisões, invasões e fail-safe na campanha, sem alegação de segurança
  geral.

## 6. Estado das fases

| Fase | Estado | Evidência principal |
|---|---|---|
| 0 | concluída | ambiente e baseline diagnosticados |
| 1 | concluída | baseline corrigido e validado |
| 2 | concluída | infraestrutura experimental |
| 3 | concluída | replay e autenticação |
| 4 | concluída | ECU e controle de acesso |
| 5 | concluída | sessões e Sybil |
| 6 | concluída | monitor de risco |
| 7 | concluída | mitigação exploratória e autoridade |
| 8 | concluída | campanha confirmatória |
| 9 | concluída | demonstrador |
| 10 | concluída | consolidação, auditoria e entrega |

Limitações residuais são declaradas como limitações e trabalhos futuros, não
como funcionalidades implementadas.

## 7. Limitações residuais

- CARLA não determinístico; 10 blocos;
- `vcan0` virtual, sem arbitragem/bitrate físicos;
- ECU e sessões sintéticas e shadow-only;
- referência de curvatura privilegiada offline;
- IDS com falsos positivos; rDEADLINE não exercitado; rOOD ausente;
- replay limitado a steering;
- demonstrador é reprodução, não tempo real;
- uma smoke S06 sem `vehicle_state` não é reproduzível;
- nenhuma validação em veículo real.

## 8. Encerramento

O projeto está concluído no escopo definido. A tag local
`risk-aware-cybersecurity-v1.0` identifica a entrega. Não há pendência
experimental bloqueante; as limitações são científicas e de validade externa.
O desenvolvimento é encerrado formalmente nesta fase.
