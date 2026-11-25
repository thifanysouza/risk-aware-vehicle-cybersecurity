# Plano de preparação do ambiente

## Configuração recomendada

- preservar CARLA 0.9.15 e o venv Python 3.9.25 existentes;
- manter binários, ambiente e futuros logs em `/mnt/yes-carla`; não duplicar CARLA;
- iniciar com Town10HD_Opt, um ego vehicle, sensores baseline (colisão, faixa, GNSS, IMU) e uma câmera apenas quando renderização for necessária;
- modo síncrono, `fixed_delta_seconds=0.05` (20 Hz) como ponto inicial, com controle/indicadores explicitamente amostrados; comparar 10 Hz se a carga ou metodologia exigir;
- resolução inicial 1280×720 low; off-screen para lotes, GUI para demonstração; `no_rendering_mode` somente em ensaios sem sensores de imagem;
- uma única `vcan0`, criada e removida pelos scripts, sem interfaces físicas;
- logs sugeridos: `/mnt/yes-carla/experiments/<run_id>/{config,can,telemetry,events,metrics}`; run ID, commit, seed e hashes no manifesto;
- reservar pelo menos 40 GiB livres no HDD para logs/checkpoints e pelo menos 20 GiB livres na raiz antes de instalar ferramentas.

## Ordem proposta (não executada)

1. **Resolver espaço da raiz** por inventário e limpeza aprovada; não remover automaticamente.
2. Criar branch a partir do commit atual, preservando/stashando nada automaticamente; decidir como incorporar as mudanças locais.
3. Congelar o ambiente atual: `./.venv/bin/python -m pip freeze` e checksums de CARLA/DBC.
4. Validar OpenGL/Vulkan somente se necessário:

   ```bash
   sudo apt-get install mesa-utils vulkan-tools
   glxinfo -B
   vulkaninfo --summary
   ```

   Impacto: instala pacotes do sistema e consome espaço; requer aprovação. Não é bloqueador porque CARLA off-screen já funcionou.

5. Validar vcan isoladamente:

   ```bash
   sudo modprobe vcan
   sudo ip link add dev vcan0 type vcan
   sudo ip link set up vcan0
   ip -details link show vcan0
   ```

   Impacto: altera temporariamente módulo/interface de rede; não é persistente. Remoção planejada pelo script existente.

6. Executar a matriz de `VALIDATION_PLAN.md`, sem instalar RAIL.

## Dependências

Já atendidas: CARLA server/client 0.9.15, venv Python 3.9, todas as dependências Python pinadas, can-utils, vcan kernel module, Vulkan runtime, driver NVIDIA e ferramentas de build.

Ausentes mas opcionais: `vulkaninfo`/`glxinfo`; Conda e Docker. Não instalar Conda/Docker sem um caso de uso novo. Dependências futuras para testes devem ser pinadas e instaladas no ambiente dedicado somente após validação de compatibilidade.

## Redução de consumo

Low quality, off-screen, mapas pequenos, poucos atores, radar/câmeras sob demanda, sensores com `sensor_tick` definido, logs binários/colunares com rotação, processamento assíncrono limitado por fila e execução sequencial de cenários. Medir antes de otimizar.
