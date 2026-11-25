# Relatório consolidado — Fase 1

Data: 24/11/2026. Resultado: **concluída com limitações residuais documentadas**.

## Resultado executivo

- CARLA 0.9.15/Python 3.9.25, Town10HD_Opt, modo síncrono a 20 Hz, low/off-screen.
- `vcan0` virtual validada; nenhuma interface CAN física, `vcan1` ou encaminhamento.
- Caminho CAN–CARLA completo validado por estado físico do ator.
- B1–B4 corrigidas; 31 testes PASS, 0 FAIL, 0 SKIP.
- Ataques originais (spoofing, DoS e fuzzy) caracterizados ao vivo com carga limitada.
- IDS corrigido avaliado por mensagem, sem rótulo como entrada.
- Raiz com 6,29 GiB livres; HDD com 155,55 GiB livres. Artefatos finais no HDD.

## Evidência CAN–CARLA

O probe integrado registrou separadamente transmissão, recepção, decode, aplicação e resposta. Foram 104 mensagens legítimas, 12 spoof handbrake, 3 spoof high beam e 20 DoS desconhecidas.

| Cenário | Evidência observada |
|---|---|
| legítimo | 65,273 m, 4,618 m/s; frames conhecidos recebidos/decodificados |
| handbrake | `hand_brake=True`; velocidade 3,963 m/s ao fim da janela |
| high beam | bit HighBeam presente no estado real do ator |
| DoS | 20 frames `0x000` recebidos, registrados e rejeitados sem interromper receptor |
| fuzzy | 7 frames originais em 5 s, IDs `0x60C/0x60D`, todos recebidos/decodificados; luz final Position |
| RGB | 59 frames 320×180, timestamps/frames crescentes |

Ground truth: janelas não sobrepostas; o emissor legítimo do ID atacado foi suspenso na janela correspondente. Os rótulos foram usados somente para métricas.

## IDS ao vivo

Unidade: mensagem.

| Cenário | TP | TN | FP | FN | Recall/FPR | Latência inicial |
|---|---:|---:|---:|---:|---:|---:|
| legítimo | 0 | 71 | 33 | 0 | FPR 31,73% | primeiro FP em 1,134 s |
| handbrake | 11 | 0 | 0 | 1 | recall 91,67% | 0,051 s |
| high beam | 0 | 0 | 0 | 3 | recall 0% | não detectado |
| DoS | 20 | 0 | 0 | 0 | recall 100% | 0 s |
| fuzzy | 0 | 0 | 0 | 7 | recall 0% | não detectado |
| agregado | 31 | 71 | 33 | 11 | precision 48,44%; recall 73,81%; F1 58,49% | — |

O high beam permanece invisível ao IDS por usar ID conhecido esporádico e não haver inspeção de payload. O FPR legítimo decorre da diferença entre 100 ms no DBC e ~111,93 ms no arquivo de calibração; nenhum limiar foi ajustado com o conjunto de avaliação.

## Tempo e sincronização

O run foi deliberadamente cadenciado: 3,000 s simulados em 3,062 s reais (razão 0,980). Frames CARLA usam tempo simulado; timestamps SocketCAN e agendas originais usam relógio de parede. Eles não devem ser comparados diretamente sem mapeamento por evento/frame.

## Interface e encerramento

A janela Pygame, Tk/X11 e sockets iniciaram. O cliente original em `--sync` revelou dependência de ticks externos durante o bootstrap de atores/sensores; por isso a GUI é classificada PARTIAL. O probe integrado confirmou RGB e resposta aos comandos independentemente dessa limitação.

Todos os atores, clientes, porta 2000 e processos foram liberados. O SIGSEGV 139 permanece limitação residual reproduzida anteriormente; o run final encerrou por Ctrl-C com código 130/1, sem SIGSEGV e sem perda de artefatos.

## Reprodutibilidade e prontidão

Evidência principal: `/mnt/yes-carla/risk-aware-cybersecurity/results/phase1-20261124/final/integrated-baseline.json`, SHA-256 `99b0d598f254e5693dabf16feb82aff309531af2752a91ffb96fb0689c32c0ff`.

Fuzzy ao vivo: `/mnt/yes-carla/risk-aware-cybersecurity/results/phase1-20261124/final/fuzzy-live.json`, SHA-256 `f24a38d3b72db9e27c0581504d9e0c33f844737c244fcc265c875c70c64ee079`.

Baseline Corrigido definitivo: commit `f14678d518740657d54289ef948a3f5e28d71f06`. Commit funcional B1–B4: `fbe6019ce5351b41915a64ec59d7bf96232af607`.

O ambiente está **pronto para iniciar a Fase 2**, condicionado à aprovação do responsável. B9 deve ser tratada se a GUI original for requisito da instrumentação; B10 deve ser resolvida antes de interpretar métricas temporais de IDS nos novos experimentos. Nenhuma atividade da Fase 2 foi iniciada.

## Teardown administrativo restante

O operador deve executar apenas:

```bash
sudo ip link set down vcan0
sudo ip link delete vcan0
```

Não descarregar o módulo `vcan` sem verificar outras interfaces ou processos dependentes.
