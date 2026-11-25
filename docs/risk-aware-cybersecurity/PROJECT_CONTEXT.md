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

A Fase 4 modelou A1 com uma ECU sintética de assistência longitudinal em shadow
mode. Nas 18 execuções oficiais, a solicitação não autorizada tornou a
assistência indisponível por 2,0 s sem controle de acesso, o IDS da Fase 2
detectou a mensagem mas não evitou a indisponibilidade, e a política
deny-by-default rejeitou 100% das solicitações não autenticadas. A manutenção
legítima permaneceu disponível e uma identidade autenticada sem permissão foi
corretamente negada. Detalhes em `ECU_DISABLING_RESULTS.md`.

A Fase 5 modelou A2 com um gerenciador abstrato de sessões em shadow mode. Nas
18 execuções oficiais, seis identidades Sybil esgotaram a capacidade e
reduziram o atendimento legítimo a 50% sem defesa; o IDS detectou os quadros,
mas não evitou a indisponibilidade. A admissão autenticada com cotas e TTL
rejeitou 100% das sessões Sybil e preservou 100% do atendimento legítimo, sem
falsos bloqueios. Sob demanda legítima elevada, os limites foram aplicados de
forma explícita e recuperável. Detalhes em `SYBIL_EXHAUSTION_RESULTS.md` e
`PHASE_5_REPORT.md`.

A Fase 6 adaptou a metodologia do RAIL a um monitor causal com indicadores
cibernéticos (rCAN, rDEADLINE) e físicos (rCURV, rTTC). A avaliação offline das
51 execuções oficiais mostrou que rCAN e rCURV separam replay aplicado de
replay bloqueado, que a variante filtrada de rCAN separa A2 autenticado de
demanda legítima, e que rTTC reflete proximidade física legítima, não intrusão.
O índice integrado é dominado pelo risco físico e não possui thresholds. rOOD
permanece indisponível. Detalhes em `RISK_ASSESSMENT_RESULTS.md` e
`PHASE_6_REPORT.md`.

A Fase 7 implementou seleção determinística de respostas e autoridade graduada.
No replay, a proteção lateral reduziu o desvio máximo em 50% na fase exploratória (3,47 m → 1,74 m; confirmatório: 31,2%),
mas não retornou ao baseline; a autenticação continuou mais eficaz (0,25 m) e a
combinação autenticação+risco não acrescentou benefício físico. A proteção
longitudinal permaneceu em shadow após validação segura em S06 (TTC mínimo
~2 s, sem colisões). Nenhuma intervenção ocorreu em operação legítima.

A Fase 8 consolidou a avaliação com 60 execuções em 10 blocos. A autenticação
eliminou o replay (95,5% de redução) e a mitigação lateral por risco reduziu o
desvio em 31,2%, sem retornar ao baseline; a mitigação integrada não acrescentou
benefício físico à autenticação e não houve intervenções em operação legítima.
A proveniência foi auditada e as limitações estatísticas documentadas.

A Fase 9 construiu um demonstrador web local, offline e read-only, com
reprodução sincronizada, comparação de estratégias, resultados científicos e
sequência guiada. A interface indexa 168 artefatos, dos quais 167 são
reproduzíveis; não abre CAN físico e não altera logs.

A Fase 10 consolidou a auditoria final, as referências, o relatório técnico em
inglês, a reprodutibilidade, o material de apresentação, o índice de artefatos e
o pacote portátil. A release local é `risk-aware-cybersecurity-v1.0`.

Nenhum aprendizado por reforço, CAN físico, rOOD ou validação veicular foi
implementado. As fases 0–10 estão concluídas com limitações documentadas.
