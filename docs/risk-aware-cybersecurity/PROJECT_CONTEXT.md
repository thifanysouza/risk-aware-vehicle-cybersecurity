# Contexto do projeto

## Objetivo

Estender o Yes, CARLA CAN para estudar, exclusivamente em simulação, três classes de ataques CAN e respostas proporcionais ao risco ciberfísico. O trabalho usará CARLA, SocketCAN/vcan e ECUs sintéticas; interfaces ligadas a veículos ou dispositivos CAN físicos ficam fora do escopo.

## Experimentos previstos

1. **Replay:** reprodução de comandos legítimos antigos; autenticação e frescor como defesa primária; coerência de trajetória e proteção de direção como complemento.
2. **Desabilitação de funcionalidade de ECU:** serviço diagnóstico sintético; autenticação/autorização e monitoramento da resposta física, respeitando os atuadores do simulador.
3. **Sobrecarga de requisições:** ECU sintética com fila e tarefas críticas; rate limiting, gerenciamento de filas e resposta graduada por risco de deadline.

Indicadores candidatos: `rCURV`, `rTTC`, `rCAN` e `rDEADLINE`. Os dois últimos são extensões propostas, não componentes do RAIL.

## Controle de versão da taxonomia

**Decisão da Fase 1:** adotar oficialmente o SoK arXiv **v5, 25/09/2026**. Replay é **I4 Impersonation & Replay**; I5 é Frame Hijacking. Desabilitação direta de ECU e sobrecarga computacional por requisições são variantes de **A1 ECU Functionality Disabling**; A2 é **Sybil Exhaustion**.

As defesas de referência mantêm os nomes da v5: **DI2 Patching & Implementation** (descrito no texto como Better Implementation & Patching) e **DI4 Message Authentication**. Autenticação/frescor, ACL diagnóstica, rate limiting, filas, `rCAN`, `rDEADLINE` e shields propostos devem ser identificados como adaptações do projeto quando não forem mecanismos literais da taxonomia.

Os três cenários permanecem provisórios e distintos experimentalmente, embora dois pertençam à mesma categoria A1. Nenhum cenário será substituído antes da decisão acadêmica prevista para antes da implementação.

## Princípios metodológicos

- uma mudança complexa por vez, com teste unitário antes da integração;
- baseline original preservado e medido antes de qualquer ataque novo;
- configuração, seeds, versões, cenários e artefatos registrados;
- separação explícita entre detecção, estimativa de risco e mitigação;
- resultados negativos e falhas permanecem documentados.

## Referências

- [Yes, CARLA CAN](https://github.com/luigiluz/yes-carla-can)
- [SoK, arXiv v5](https://arxiv.org/abs/2510.02960v5)
- [RAIL, USENIX VehicleSec 2026](https://www.usenix.org/conference/vehiclesec26/presentation/wasif-rail)
- [RAIL, repositório oficial](https://github.com/dawoodwasif/RAIL)
- [CARLA 0.9.15](https://github.com/carla-simulator/carla/releases/tag/0.9.15)

## Estado após a conclusão da Fase 3

Foram executados limpeza controlada, testes do CARLA, integração
SocketCAN/CAN–CARLA, caracterização limitada dos ataques/IDS originais e
benchmark leve. As Fases 1 e 2 foram concluídas com limitações documentadas.

A Fase 3 implementou replay limitado de `STEER` e autenticação/frescor com gate
de controle. Nas 15 execuções oficiais, o replay alterou o comando e a
trajetória quando não havia prevenção, o IDS temporal detectou 6/6 eventos com
19 falsos positivos, e a autenticação bloqueou 18/18 replays sem bloquear
nenhuma das 376 mensagens legítimas por execução. Detalhes em
`REPLAY_RESULTS.md` e `PHASE_3_REPORT.md`.

Nenhum indicador de risco, shield, aprendizado por reforço ou Fase 4 foi
iniciado.
