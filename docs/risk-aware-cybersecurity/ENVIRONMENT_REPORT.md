# Relatório do ambiente

## Sistema e ferramentas verificadas

- Ubuntu 24.04.5 LTS, kernel 7.0.0-43-generic, x86_64, sessão X11 local (`DISPLAY=:1`).
- AnyDesk ativo; não há sessão SSH. Renderização remota dependerá do encaminhamento gráfico/desktop remoto.
- Git 2.43.0; GCC/G++ 9.5.0; Make 4.3; CMake 3.28.3; Ninja instalado.
- Python do sistema 3.12.3 e pip 24.0. O comando `python` global não existe.
- Ambiente dedicado existente em `.venv -> /mnt/yes-carla/n4s_env`: Python 3.9.25, pip 26.0.1.
- CARLA Python 0.9.15, python-can 4.6.1, cantools 40.7.1, pygame 2.6.1, Dash 2.18.1 e NumPy 2.0.2; todas as versões do `requirements.txt` coincidem. `pip check`: sem requisitos quebrados.
- Conda/Mamba/Micromamba e Docker: ausentes. Não são necessários para usar o venv existente.
- `can-utils` 2023.03-1, `candump` e `cansend`: instalados.
- SocketCAN/vcan: módulo do kernel disponível e assinado; não carregado no momento; nenhuma `vcan0` ativa.
- `libvulkan1`, Mesa Vulkan e ICD NVIDIA presentes. `vulkaninfo`/`glxinfo` ausentes, portanto as versões formais de Vulkan/OpenGL permanecem desconhecidas.
- CUDA não é requisito para executar CARLA; driver e toolkit estão presentes para trabalhos ML futuros.

## Compatibilidade

**Alto:** CARLA 0.9.15 documenta Ubuntu 20.04/22.04; Ubuntu 24.04 não é oficialmente testado. Mitigação: preservar o binário/venv funcionais, congelar versões e evitar recompilação. Evidência local reduz o risco: o servidor off-screen e o cliente Python funcionaram.

**Médio/operacional:** após a limpeza autorizada, a raiz possui 6,08 GiB livres. Está acima do limite de interrupção de 5 GiB, mas abaixo do patamar aceitável de 10 GiB. Logs, caches e temporários do projeto devem permanecer no HDD.

**Fase 1.0:** o HDD foi validado a 83,1 MB/s e possui 155,55 GiB livres. Estrutura e operações realizadas estão em `STORAGE_REPORT.md`.

**Médio:** criar/remover `vcan0` requer `sudo`; a operação está autorizada, mas `sudo -n` exige senha. A validação integrada aguarda execução manual dos comandos específicos.

**Baixo:** pygame emite aviso de `pkg_resources` obsoleto e pip alerta que `~/.cache/pip` não é gravável no sandbox. Não houve falha funcional.

## Diagnósticos seguros executados

- imports e `compileall`: aprovados;
- validação DBC: 10 mensagens; oito agendas periódicas carregadas;
- servidor CARLA low/off-screen temporário: aprovado após aquecimento;
- cliente: aprovado, mapa `Carla/Maps/Town10HD_Opt`, 23 atores de mapa, modo assíncrono;
- nenhum ator, interface CAN ou pacote foi criado/instalado.

## Revalidações da Fase 1

- X11/Tk/Pygame local: aprovado em 1920×1080; GUI integrada continua bloqueada por `vcan0`.
- Sensores contínuos e sincronismo CARLA a 20 Hz: aprovados.
- Benchmark off-screen/no-rendering/sensores: concluído em `BENCHMARK_REPORT.md`.
- SocketCAN fim a fim, CAN–CARLA e comportamento por AnyDesk: ainda não verificados.
- Versões formais OpenGL/Vulkan: ainda desconhecidas, sem impacto observado no CARLA off-screen.
