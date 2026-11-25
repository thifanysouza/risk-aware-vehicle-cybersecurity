# Benchmark computacional inicial

Data: 24/11/2026. CARLA 0.9.15, Town10HD_Opt, RTX 3090, driver 595.99.02, Python 3.9.25. Janelas de 10 s; benchmark leve, não teste de limite.

Artefatos: `/mnt/yes-carla/risk-aware-cybersecurity/benchmarks/phase1-20261124/`.

## Resultados

| Cenário | CPU CARLA média (máx.) | RSS CARLA | GPU média (máx.) | VRAM média (máx.) | Potência GPU média |
|---|---:|---:|---:|---:|---:|
| off-screen, sem atores, renderização ativa | 333,6% (341%) | 3.633 MiB | 88% (92%) | 5.353 MiB (5.359) | 321,1 W |
| `no_rendering_mode`, sem atores | 175,9% (189%) | 3.602 MiB | 33,9% (84% transição) | 5.352 MiB (5.359) | 115,5 W |
| síncrono, veículo + GNSS/IMU/radar/RGB/eventos | 233,2% (256%) | 3.609 MiB | 52% (89% transição) | 5.470 MiB (5.500) | 254,1 W |

Nos cinco últimos samples estabilizados de `no_rendering_mode`, a GPU consumiu em média 56,4 W e 33,4%, confirmando que as primeiras amostras mediram a transição. O RSS do processo permaneceu ~3,6 GiB. O sistema manteve cerca de 24 GiB de RAM disponível e swap sem uso nos probes registrados.

## Frequência

- Probe com sensores: 1.000 ticks de 0,05 s = 50 s simulados em 9,533 s de parede; ~104,9 ticks/s e 5,24× tempo real.
- GNSS/IMU/radar: 999 amostras, 20 Hz simulados.
- RGB 320×180: 997 amostras, ~19,98 Hz simulados.
- Teste assíncrono curto sem atores: cinco ticks em 18,1 ms (~276 ticks/s observados pelo cliente), sem garantia de FPS visual.

## Armazenamento e logs

Logs do baseline: 6.830 B. Diretório de benchmark: 21.627 B. A raiz perdeu menos de 2 MiB de espaço livre durante toda a validação CARLA; os artefatos foram confirmados no HDD.

## Limitações

- Percentuais de CPU de `pidstat` podem exceder 100% porque o processo usa vários núcleos.
- O benchmark com sensores percorreu o mapa sem controlador de trajetória e colidiu; serve para carga, não para desempenho dinâmico.
- O servidor com janela gráfica não foi benchmarkado. A sessão X11/Tk/Pygame foi validada separadamente.
- CAN, ataques e IDS não contribuíram para esta medição por falta de `vcan0`.

## Configuração inicial recomendada

- modo síncrono, `fixed_delta_seconds=0.05` (20 Hz);
- `-RenderOffScreen -quality-level=Low -nosound`;
- `no_rendering_mode=True` para experimentos sem câmera; mantê-lo `False` somente quando RGB/radar renderizado for necessário;
- RGB inicial 320×180 ou, no máximo, 640×360 até nova medição;
- GNSS, IMU e radar quando exigidos pelos indicadores; sensores de evento podem permanecer;
- todos os logs/datasets/gravações no HDD.
