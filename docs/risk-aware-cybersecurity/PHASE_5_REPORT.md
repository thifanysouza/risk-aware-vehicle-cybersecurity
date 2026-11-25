# Relatório da Fase 5 — A2 (Sybil Exhaustion) e gerenciamento de sessões

Data de conclusão: 25/11/2026.
Taxonomia: SoK v5 — `A2 Sybil Exhaustion`; referências complementares `DI2`,
`DI4` e `R7`.
Defesa: admissão autenticada, limite global, cotas por identidade, TTL,
duplicatas e liberação de recursos.
Commit das execuções oficiais: `001af47` (árvore limpa).
Resultados detalhados: `SYBIL_EXHAUSTION_RESULTS.md`.

## 1. Objetivo

Demonstrar, em ambiente exclusivamente simulado, que identidades lógicas não
autenticadas podem esgotar recursos de sessão e reduzir o atendimento legítimo,
e que um gerenciador de sessões com admissão autenticada e limites explícitos
preserva a disponibilidade sem bloquear operações legítimas.

## 2. Escopo

Modelo abstrato de A2. Não usa protocolo automotivo real de endereçamento ou
sessões, geração massiva de tráfego, identidades reais, exploração comercial ou
recursos externos. O gerenciador é shadow-only e não atua no veículo.

## 3. Implementação

| Componente | Arquivo |
|---|---|
| gerenciador de sessões, capacidade, cotas e TTL | `experimental/sessions.py` |
| gateway de autenticação e admissão | `experimental/session_gateway.py` |
| executor S05 e condições E12–E17 | `reproduction/phase5/run_session_experiment.py` |
| campanha oficial com hash do executor | `reproduction/phase5/run_campaign.py` |
| análise e figuras | `analyze_session_results.py`, `plot_session_results.py` |

Reutiliza a primitiva HMAC da Fase 3 com base de autenticação própria
(`0x740`). A identidade do cliente está no payload autenticado; o gerenciador
não consulta ground truth.

## 4. Execução

- cenário S05 (8 s, 20 Hz), derivado do S04, com o caminho de controle
  legítimo inalterado;
- seis condições, um smoke test por condição e 18 execuções oficiais;
- execuções sobre o commit `001af47`, árvore limpa, com hash do executor
  verificado pela campanha;
- 60 MiB de artefatos no HDD; raiz com 19 GiB livres.

## 5. Resultados principais

| Condição | Disponibilidade de slots | Atendimento legítimo | Sybil | Resultado |
|---|---:|---:|---:|---|
| E12 | 100% | 2/2 | — | baseline |
| E13 | 90,6% (0,75 s saturado) | 1/2 (50%) | 6/6 admitidas | A2 efetivo sem defesa |
| E14 | 90,6% (0,75 s saturado) | 1/2 (50%) | 6/6 admitidas | IDS detecta, não previne |
| E15 | 100% | 2/2 (100%) | 0/6 admitidas | defesa preserva o serviço |
| E16 | 100% | 2/2 (100%) | — | zero falso bloqueio |
| E17 | 41,9% (4,65 s saturado) | 8/12 (66,7%) | — | limites explícitos sob alta demanda |

- recuperação após expiração: 0,80 s em E13/E14;
- E14: TP 6, FN 0, FP 2, TN 376; precision 0,75, recall 1,0, F1 0,857,
  FPR 0,53%;
- admissão: 9,7–11,6 µs; autenticação: 35,9–38,6 µs; 2–12 quadros adicionais
  de 8 bytes;
- CPU 5,0–6,3%; RSS 66–69 MiB;
- comandos veiculares idênticos nas 18 execuções; diferenças físicas são não
  determinismo do CARLA.

## 6. Distinções demonstradas

- autenticação (identidade provisionada) ≠ limite de recurso (cota/capacidade);
- detecção da mensagem (E14) ≠ detecção do esgotamento e ≠ prevenção;
- rejeição por política sob alta demanda legítima (E17) ≠ falso bloqueio;
- indisponibilidade por ataque (E13/E14) ≠ saturação legítima (E17);
- estado interno do gerenciador é ground truth; o IDS vê apenas CAN.

## 7. Critérios de aceitação

Todos os critérios de `SYBIL_EXHAUSTION_THREAT_MODEL.md` foram atendidos:
E13/E14 demonstram o esgotamento, E15 rejeita 100% das sessões Sybil e preserva
o atendimento, E16 não apresenta falsos bloqueios, E17 caracteriza a alta
demanda legítima, as 18 execuções são íntegras e a regressão permanece
aprovada.

## 8. Limitações

- modelo abstrato de A2;
- shadow mode;
- credencial de frota compartilhada, sem chave exclusiva por cliente;
- tag HMAC de 32 bits;
- sem priorização entre clientes legítimos;
- IDS não observa capacidade ou estado interno;
- três repetições são validação funcional;
- CARLA não determinístico; `vcan0` não modela barramento físico.

## 9. Recursos e encerramento

CARLA encerrado com SIGTERM em ~2 s; nenhum processo residual; porta 2000
liberada; GPU liberada; nenhum ator órfão. `vcan0` permanece ativa e virtual.

## 10. Prontidão para a Fase 6

Os três cenários de ataque e defesa (I4, A1, A2) estão implementados, medidos e
documentados. Os logs das Fases 3, 4 e 5 fornecem comandos pretendidos e
aplicados, estado físico, alertas CAN, decisões defensivas e métricas de
disponibilidade. O inventário para a futura adaptação do RAIL está em
`RAIL_DATA_INVENTORY.md`.

Não há indicadores de risco, shields, contextual bandits ou fórmula de risco
implementados. A Fase 6 não foi iniciada e aguarda aprovação explícita.
