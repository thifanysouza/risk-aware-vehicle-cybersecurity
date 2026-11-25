# Relatório consolidado da Fase 2

Data: 25/11/2026. Branch: `feature/risk-aware-cybersecurity`. Referência preservada: Baseline Corrigido `f14678d518740657d54289ef948a3f5e28d71f06`.

## Parecer

A Fase 2 está **concluída com limitações documentadas**. A infraestrutura registra separadamente comando pretendido, CAN transmitido/recebido, decode, aplicação e resposta física; associa CAN a frames por política causal; mantém ground truth fora do IDS; executa S01/S02 de modo reprodutível; e recalibra o IDS temporal com dados legítimos independentes. Não foram implementados ataques, defesas, risco ou bandits novos.

## Implementação

- `experimental/`: contratos de configuração, relógios, eventos, JSONL, proveniência, serialização, cenários e calibração.
- `configs/experiments/`: S01/S02 canônicos; `configs/ids/phase2_temporal_20hz.json`: baseline temporal recalibrado.
- `reproduction/phase2/run_scenario.py`: ciclo de vida CARLA/vcan0 e instrumentação ponta a ponta.
- `calibrate_ids.py` e `analyze_repetitions.py`: calibração separada e verificação de integridade/reprodutibilidade.
- Documentos especializados: arquitetura, sincronização, esquema, protocolo e calibração.

Commits técnicos locais: `6ee4227` (modelo experimental) e `22e3817` (runner sincronizado). O commit documental final é identificado no `git log` e na entrega da fase. Não existe remoto nem push.

## Resultados dos cenários

| Cenário | Runs principais | Frames/run | CAN RX/run | Distância total | Velocidade máxima | Simulado/real |
|---|---|---:|---:|---:|---:|---:|
| S01 | r04–r06 | 120 | 282 | 15,669981 m, variação 0% | 5,182281 m/s, 0% | 0,997925–0,998206 |
| S02 | r01–r03 | 160 | 376 | 20,864699–21,153828 m; 1,373% | 4,728055–4,744855 m/s; 0,355% | 0,998044–0,998158 |

Checksums, IDs de evento, proveniência, frames e contagens CAN passaram em todas as seis repetições. Sensores variaram no máximo um callback. S02 teve variação absoluta de yaw final de 1,656°, fonte de variabilidade residual a considerar em futuros testes laterais. S01-r07 validou a drenagem final e a marcação explícita de sensor ausente: nenhum frame ausente.

## IDS temporal

O desvio B10 decorreu da coleta antiga não representar a agenda experimental de 100 ms e, nos primeiros ensaios da Fase 2, de `fsync` periódico perturbar o loop. Com logging não bloqueante e runs distintos, os IDs 600–602 mediram ~100,194 ms.

- calibração: S01 r04+r05;
- validação independente: S01 r06, 282 mensagens, 0 FP, FPR 0;
- generalização S02: 27 FP em 1.128 mensagens, FPR agregado 2,394%; duas runs sem alertas, uma com alertas em 603/604/607.

Os resultados não foram usados para retunar o detector. A limitação de sensibilidade a jitter permanece explícita.

## Testes

| Verificação | Resultado |
|---|---|
| 31 testes herdados da Fase 1 | PASS |
| 15 testes da infraestrutura Fase 2 | PASS |
| Total final `unittest discover` | 46 PASS, 0 FAIL, 0 SKIP |
| 4 testes SocketCAN | PASS |
| `compileall`, `pip check`, `git diff --check` | PASS |
| S01/S02, 3 repetições cada | PASS nos critérios definidos |
| S01-r07 pós-marcação de ausência | PASS |

Uma tentativa com Python 3.12 do sistema falhou ao importar `carla`; a repetição correta no venv Python 3.9.25 passou. Isso confirma a necessidade de executar pelo `.venv` validado.

## Armazenamento e recursos

Artefatos brutos: `/mnt/yes-carla/risk-aware-cybersecurity/results/phase2/`, 22 MiB. Ao final: raiz 6.745.706.496 B livres (~6,28 GiB), HDD 166.982.987.776 B livres (~155,55 GiB). O limite de 5 GiB foi respeitado. Imagens/vídeos permaneceram desabilitados. O CARLA foi encerrado; porta 2000, processo e uso de GPU foram liberados. `vcan0` permaneceu ativa para remoção administrativa pelo operador.

## Revisão da evidência da Fase 1

Os 65,273 m reportados na Fase 1 eram deslocamento retilíneo medido no segmento legítimo, não distância acumulada da execução completa. Os 4,618 m/s eram velocidade instantânea ao final de 44 ticks legítimos (2,2 s simulados). A janela cadenciada total de 3 s incluía também handbrake, high beam e DoS. Portanto, os valores pertencem a recortes diferentes e não implicam 65,273 m percorridos em 3 s a 4,618 m/s. Resultados anteriores não foram alterados.

## Limitações restantes

- um único `vcan0` não identifica inequivocamente a origem de mensagens idênticas concorrentes; a proveniência pode ser `ambiguous`/`unknown`;
- o estado CARLA é ground truth privilegiado, não entrada defensiva automaticamente confiável;
- callbacks e escalonamento do SO introduzem jitter; execução acelerada não serve ao IDS temporal atual;
- S02 mostra variabilidade lateral pequena, mas mensurável;
- `fsync` ocorre no fechamento, logo queda abrupta de energia pode perder buffers;
- GUI original B9 não foi modificada e não bloqueia a infraestrutura;
- o SIGSEGV residual B5 não ocorreu neste encerramento (saída controlada 130), mas permanece monitorado.

## Gate para a Fase 3

O ambiente está pronto para planejar o primeiro experimento, desde que a Fase 3 preserve a separação de ground truth, use a configuração temporal validada, mantenha artefatos no HDD e defina previamente a política de proveniência quando tráfego legítimo e sintético coexistirem. A Fase 3 não foi iniciada.
