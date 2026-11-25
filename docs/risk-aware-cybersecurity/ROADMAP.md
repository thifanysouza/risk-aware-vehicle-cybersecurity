# Roadmap incremental

| Fase | Objetivo | Entregáveis | Aceitação |
|---|---|---|---|
| 0 | Diagnóstico e ambientação | dossiê atual | evidências registradas; nenhuma função alterada; aprovação do responsável |
| 1 | Validar baseline original | ambiente congelado, testes V1–V13, relatório de recursos | controle CAN e teardown repetíveis; falhas conhecidas triadas |
| 2 | Instrumentar sincronização/logging | clock/tick, schema de run, logger e testes | logs alinhados e reproduzíveis sem perda relevante |
| 3 | Replay | modelo de ameaça, gerador, freshness/auth, testes | ataque/defesa isolados e efeito ciberfísico mensurável |
| 4 | ECU disabling | ECU diagnóstica sintética, ACL/auth, testes | indisponibilidade e recuperação dentro das capacidades CARLA |
| 5 | Request overwhelming | ECU com fila/deadlines, rate limit/prioridades | carga controlada, deadlines medidos, tarefas críticas preservadas |
| 6 | Risco | `rCURV/rTTC/rCAN/rDEADLINE`, normalização/agregação | testes unitários, calibração sem vazamento e latência medida |
| 7 | Mitigação | shields, seletor determinístico; bandit opcional | passividade, limites de autoridade e fail-safe comprovados |
| 8 | Avaliação | matriz ataque×defesa, seeds, estatística | baseline/ataque/defesa comparáveis e artefatos completos |
| 9 | Demonstração | interface de estado, risco e resposta | não altera resultados; reproduz cenários aprovados |
| 10 | Consolidação | artigo, pacote reprodutível, limitações | revisão independente e execução a partir das instruções |

Gates: congelar a revisão do SoK antes da Fase 3; não iniciar dois experimentos complexos juntos; não introduzir bandit antes de shields determinísticos e risco validado.

## Estado atual da Fase 1

- 1.0 armazenamento: limpeza autorizada concluída onde não exigia senha; 6,08 GiB livres, faixa de atenção; journal depende do operador e revisões Snap serão preservadas.
- 1.1 repositório: backup verificado e branch criada; concluído.
- 1.2 bibliografia: SoK v5 e terminologia atualizadas; concluído.
- 1.3 CARLA: servidor/cliente, veículo, sensores contínuos e sincronismo concluídos; sensores de evento parcialmente verificados.
- 1.4 CAN virtual: concluída; `vcan0` e 4/4 integrações PASS.
- 1.5 baseline: CAN–CARLA, ataques originais e IDS avaliados ao vivo; GUI original parcial.
- 1.6 testes: 31 PASS, 0 FAIL, 0 SKIP.
- 1.7 falhas: B1–B4 corrigidas; B5 residual; B6 resolvida; B9/B10 documentadas.
- 1.8 benchmark: concluído para off-screen/no-rendering/sensores; servidor gráfico não medido.

Gate atual: **Fase 1 concluída com limitações**. A Fase 2 aguarda aprovação explícita.
