# Protocolo dos cenários legítimos

## Configuração comum

CARLA 0.9.15, Python 3.9.25, Town10HD_Opt, Tesla Model 3, spawn point 0, seed 20261124, ClearNoon, modo síncrono 20 Hz, cadência real, qualidade baixa/off-screen, sem RGB. GNSS, IMU, radar, colisão e invasão de faixa ficam habilitados. Os comandos passam por DBC → `vcan0` → receptor → CARLA; autopilot não é usado.

## S01 — linha reta

Durante 0–4,5 s: throttle 0,35, steer 0 e brake 0. Durante 4,5–6,0 s: throttle 0, steer 0 e brake 0,55. São esperados 120 frames. Critérios de três repetições: frames/CAN idênticos, diferença de no máximo um callback por sensor, razão simulado/real em [0,95; 1,05], variação relativa da distância ≤5% e da velocidade máxima ≤2%.

## S02 — curva controlada

0–2 s: throttle 0,30, steer 0; 2–4 s: throttle 0,28, steer 0,22; 4–6 s: throttle 0,28, steer -0,18; 6–8 s: brake 0,50. São esperados 160 frames. Aplicam-se os mesmos critérios; yaw final é reportado, mas não possui tolerância relativa porque valores pequenos e com sinal tornam essa razão enganosa.

## Execução e encerramento

1. Confirmar CARLA, `vcan0`, raiz acima de 5 GiB e diretório no HDD.
2. Executar `run_scenario.py --config ... --repetition N` no venv 3.9.
3. Verificar `SHA256SUMS`, IDs únicos, proveniência e contagens de intended/received/applied/state.
4. Encerrar callbacks, sensores, veículo, sockets, restaurar settings e encerrar servidor.

Uma execução é inválida para comparação se houver checksum incorreto, proveniência não resolvida no cenário legítimo, perda CAN, contagens de controle diferentes dos ticks ou cadência fora da tolerância.

Três repetições validam a infraestrutura inicial, não constituem inferência estatística dos futuros experimentos.
