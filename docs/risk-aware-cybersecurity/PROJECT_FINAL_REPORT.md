# Relatório final do projeto

Data: 25/11/2026
Projeto: **Risk-Aware Cybersecurity in Yes, CARLA CAN**
Release local: `risk-aware-cybersecurity-v1.0`
Hash definitivo: commit apontado pela tag (consultar
`git rev-parse risk-aware-cybersecurity-v1.0`).

## 1. Veredito

O projeto está concluído no escopo declarado: as fases 0–10 foram executadas,
os resultados foram auditados, o demonstrador funciona offline, a documentação
final está disponível e o versionamento local está encerrado. Não há pendência
experimental bloqueante; as limitações restantes são científicas e de validade
externa.

## 2. Problema e abordagem

O trabalho estuda segurança ciberfísica em CAN usando um testbed sintético
CARLA–SocketCAN. Três classes do SoK são implementadas: replay (I4), ECU
functionality disabling (A1) e Sybil exhaustion (A2). Para cada uma, o projeto
avalia deteção, prevenção protocolar, risco e mitigação seletiva, separando
claramente o que cada camada faz.

## 3. Contribuições

- C1: replay limitado, autenticação/frescor e gate de controle.
- C2: ECU sintética, diagnóstico e controle de acesso deny-by-default.
- C3: gerenciador de sessões com capacidade, cotas e TTL.
- C4: monitor de risco com rCAN, rDEADLINE, rCURV e rTTC.
- C5: mitigação lateral e autoridade graduada, longitudinal em shadow.
- C6: infraestrutura experimental, campanha, análise e demonstrador offline.

## 4. Resultados principais

| Resultado | Valor |
|---|---|
| Autenticação vs replay | 18/18 bloqueados; 95,5% de redução |
| Mitigação por risco | 31,2%; −1,006 m; IC95% [−1,265; −0,724] m |
| M05 vs M03 | +0,026 m; sem ganho mensurável |
| M06 vs M01 | +0,007 m; zero intervenções |
| IDS E03 | precision 0,24; FPR 5,05% |
| IDS E14 | precision 0,75; FPR 0,53% |
| Campanha | 60/60 válidas; 10 blocos |
| Testes | 189 Python PASS; 19/19 JS PASS |
| Monitor | 33–40 µs no replay E01–E05; 28–40 µs nas 51 execuções |
| Gerenciador de resposta | 6,5 µs média; 8,6 µs P95 |

A estimativa exploratória de 50% não é resultado principal. M05 não demonstra
equivalência. Zero colisões não é garantia de segurança.

## 5. Documentos produzidos

- `FINAL_TECHNICAL_REPORT.md`
- `PHASE_10_REPORT.md`
- `PROJECT_FINAL_REPORT.md`
- `SCIENTIFIC_CONSOLIDATION.md`
- `CONTRIBUTION_TRACEABILITY.md`
- `REFERENCES.md` / `references.bib`
- `FINAL_AUDIT.md`
- `REPRODUCIBILITY_GUIDE.md`
- `ARTIFACT_INDEX.md`
- `QUICK_DEMO_GUIDE.md`
- `PRESENTATION_OUTLINE.md`
- `DEFENSE_QA.md`

Atualizados: `PROJECT_MASTER_GUIDE.md`, `PROJECT_CONTEXT.md`, `ROADMAP.md`,
`PROGRESS_LOG.md` e o README principal.

## 6. Artefatos

- resultados completos no HDD:
  `/mnt/yes-carla/risk-aware-cybersecurity/results/`;
- análise autoritativa:
  `results/phase8/analysis.json`;
- figuras:
  `results/phase8/figures/` (12 PNG + 12 PDF);
- capturas:
  `docs/risk-aware-cybersecurity/screenshots/` (9);
- figuras do relatório:
  `docs/risk-aware-cybersecurity/figures/` (9);
- pacote portátil:
  `/mnt/yes-carla/risk-aware-cybersecurity/delivery/risk-aware-cybersecurity-demo-v1.0/`.

O índice completo está em `ARTIFACT_INDEX.md`.

## 7. Reprodução

```bash
cd "/home/rescue/Área de trabalho/yes-carla-can"
.venv/bin/python -m unittest discover -v
```

Resultado: 189 PASS.

Análise e figuras em diretório temporário:

```bash
.venv/bin/python reproduction/phase8/analyze.py --output /tmp/ra10-analysis
.venv/bin/python reproduction/phase8/figures.py --output /tmp/ra10-figures
```

O guia completo está em `REPRODUCIBILITY_GUIDE.md`.

## 8. Demonstração

```bash
.venv/bin/python reproduction/phase9/server.py
# http://127.0.0.1:8765
```

Não requer CARLA, `vcan0`, root ou internet. O servidor liga-se apenas a
loopback. Guia rápido em `QUICK_DEMO_GUIDE.md`; narrativas de 3, 5 e 10 minutos.

## 9. Apresentação

`PRESENTATION_OUTLINE.md` contém 16 slides com objetivo, conteúdo, figura/tabela
real, mensagem e sugestão de fala. `DEFENSE_QA.md` contém 22 respostas
fundamentadas. Nenhum resultado ilustrativo é apresentado como evidência.

## 10. Pacote portátil

Local:

```text
/mnt/yes-carla/risk-aware-cybersecurity/delivery/risk-aware-cybersecurity-demo-v1.0/
```

Validação: checksums OK; servidor em `127.0.0.1:8770`; 20 runs oficiais; 10
referências M01; M04 com replay e `LATERAL_PROTECTION`.

## 11. Limitações

CARLA não determinístico; 10 blocos; `vcan0` virtual; ECU/sessões sintéticas;
referência de curvatura privilegiada; IDS com FPs; rDEADLINE não exercitado;
rOOD ausente; replay limitado a steering; demonstrador offline; sem veículo
real. Detalhes em `THREATS_TO_VALIDITY.md` e `FINAL_AUDIT.md`.

## 12. Estado final

| Fase | Estado |
|---|---|
| 0–9 | concluídas |
| 10 | concluída |

Tag local: `risk-aware-cybersecurity-v1.0`. Nenhum push, release remoto ou
publicação externa foi executado.

## 13. Pendências humanas

Nenhuma pendência bloqueante. Para continuidade científica seria necessária
aprovação explícita de um novo escopo (por exemplo, CAN físico, PKI real,
rOOD com LiDAR ou validação veicular). Isso não faz parte desta release.
