# Validação do baseline original

Data: 24/11/2026. Commit base: `b59851eac20eb4f042e41c0ea0435cd02361da2e`. Branch: `feature/risk-aware-cybersecurity`.

Evidências brutas: `/mnt/yes-carla/risk-aware-cybersecurity/logs/baseline/phase1-20261124/` e `/mnt/yes-carla/risk-aware-cybersecurity/results/phase1-20261124/final/`.

## Matriz consolidada

| ID | Teste | Status | Evidência principal |
|---|---|---|---|
| V1 | armazenamento e redirecionamento | PASS com atenção | 6,08 GiB na raiz; HDD 155,55 GiB; escrita 83,1 MB/s |
| V2 | servidor/cliente CARLA | PASS | cliente/servidor 0.9.15; cinco ticks; RPC 2000 |
| V3 | mapa | PASS | `Carla/Maps/Town10HD_Opt` |
| V4 | veículo e controle legítimo direto | PASS | 69,122 m; 1,492 m/s; ator removido em consulta nova |
| V5 | GNSS, IMU e radar | PASS | 39/40 amostras, 20 Hz, frames/timestamps crescentes |
| V6 | RGB 320×180 | PASS | 37/40 amostras, ~19,46 Hz; 997/1000 no benchmark |
| V7 | colisão/lane invasion | PARTIAL | inicialização e teardown; colisão observada no run longo; lane invasion não foi provocada |
| V8 | execução síncrona | PASS | 40 ticks contíguos, `fixed_delta=0.05`; configuração restaurada |
| V9 | sessão gráfica local | PASS | X11, Tk 1920×1080, Pygame 320×180 |
| V10 | GUI completa do projeto | PARTIAL | janela Pygame e sockets iniciaram; bootstrap síncrono exigiu ticks externos; RGB validado separadamente |
| V11 | DBC/codec/payloads | PASS corrigido | 27 testes unitários/regressão; luzes 32 bits |
| V12 | agendas periódicas | PASS unitário | timers independentes de throttle/brake |
| V13 | SocketCAN/vcan entre processos | PASS | 4/4 testes reais; `vcan0` tipo 280, sockets independentes e timestamps do kernel |
| V14 | controle CAN–CARLA | PASS | envio, recepção, decode, aplicação e resposta física registrados |
| V15 | geradores de ataques originais | PASS com limitações | spoof handbrake/high beam, DoS e fuzzy executados ao vivo com carga limitada |
| V16 | IDS: carga e inicialização | PASS corrigido | IDs inteiros, reset e estado por ID |
| V17 | IDS: avaliação | PASS ao vivo com limitações | DoS 20/20, handbrake 11/12, high beam 0/3, fuzzy 0/7; FPR legítimo 33/104 |
| V18 | logs existentes | PASS | todas as linhas candump e DLCs validadas contra DBC |
| V19 | encerramento/limpeza | PASS com limitação | atores, porta e processos liberados; SIGSEGV 139 em runs anteriores; run final código 130/1 |
| V20 | regressão automatizada | PASS | 31 PASS, 0 FAIL, 0 SKIP |

## CARLA, veículo e sensores

O servidor foi iniciado com `-RenderOffScreen -quality-level=Low -nosound`, cache e temporários no HDD. O teste síncrono configurou temporariamente 20 Hz, criou um Tesla Model 3 e seis sensores sintéticos, e restaurou o mundo a `synchronous_mode=False`, `fixed_delta=None`. A consulta final encontrou zero veículos e zero sensores.

Sensores de evento não produzem amostras periódicas. Nenhuma invasão de faixa foi induzida. No benchmark de 50 s simulados, o veículo colidiu durante seu deslocamento e o sensor registrou 573 callbacks; o volume alto merece investigação futura, mas prova recepção do sensor.

O probe reproduzível está em `reproduction/phase1/carla_baseline_probe.py`.

## Testes automatizados

Executar:

```bash
.venv/bin/python -m unittest -v tests.test_baseline_characterization
```

Cobertura: contrato DBC, round-trip/DLC, rejeição segura, agenda, normalização, intervalos temporais, reset, logs e ataques existentes. `unittest discover -v tests` executa também quatro testes SocketCAN, com SKIP explícito quando `vcan0` está ausente.

## SocketCAN, ground truth e integração

O operador criou `vcan0`; `ip -details` confirmou `UP,LOWER_UP`, `link/can`, e `/sys/class/net/vcan0/type` retornou `280` (`ARPHRD_CAN`). Nenhuma interface CAN física, `vcan1` ou regra de encaminhamento foi usada.

O ground truth ao vivo usou janelas de cenário não sobrepostas. Durante spoofing de ID conhecido, o produtor legítimo daquele ID foi suspenso. O rótulo foi aplicado somente no cálculo posterior e nunca entregue ao IDS.

O probe `reproduction/phase1/integrated_baseline_probe.py` registrou 139 frames: 119 conhecidos recebidos/decodificados e 20 DoS `0x000` recebidos/rejeitados. O fluxo `gerador -> DBC -> vcan0 -> recepção -> decode -> CARLA -> resposta física` foi comprovado: 65,273 m sob tráfego legítimo; handbrake aplicado; HighBeam presente no ator; 59 frames RGB 320×180; 3,000 s simulados/3,062 s reais.

## Remoção administrativa pendente

Após esta entrega, remover somente a interface temporária:

```bash
sudo ip link set down vcan0
sudo ip link delete vcan0
```

Não descarregar o módulo `vcan` sem verificar outras dependências.

## Conclusão

O baseline corrigido passa nos testes independentes e integrados. A GUI original possui limitação de bootstrap síncrono, e o IDS apresenta FPR relevante quando 100 ms do DBC difere da calibração gravada (~111,93 ms).
