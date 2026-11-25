# Relatório de hardware

Data: 24/11/2026. Estado: **verificado localmente**, salvo onde indicado.

| Recurso | Evidência |
|---|---|
| CPU | Intel Core i9-13900K, x86_64, 24 núcleos físicos (8P+16E), 32 processadores lógicos, até 5,8 GHz |
| RAM | 31 GiB total, 26 GiB disponíveis durante o diagnóstico; swap 4 GiB livre |
| GPU | NVIDIA GeForce RTX 3090 e iGPU Intel UHD 770 |
| VRAM | 24.576 MiB total; 287 MiB usados e ~24.289 MiB livres na medição |
| Driver NVIDIA | 595.99.02, carregado e funcional |
| CUDA | driver anuncia compatibilidade até 13.2; toolkit `nvcc` 12.0.140 instalado |
| Vulkan | `libvulkan.so.1` e ICD NVIDIA presentes; CARLA off-screen iniciou; versão da API não medida (`vulkaninfo` ausente) |
| OpenGL | bibliotecas GL/GLX NVIDIA presentes; versão não medida (`glxinfo` ausente) |
| NVMe | Kingston SNV2S1000G, partição ext4 ~386 GiB; **100% ocupada**, 0,4–1,4 GiB livres nas leituras |
| HDD | WDC WD40EZAZ SATA rotacional 3,6 TiB; partição `/mnt/yes-carla` 196 GiB, 157 GiB livres |
| Instalação | CARLA 19 GiB e venv 2,2 GiB no HDD; repositório no NVMe via diretório normal e links simbólicos |

## Comparação com CARLA 0.9.15

A documentação CARLA recomenda GPU dedicada com pelo menos 6 GiB (8 GiB ou RTX 2070+ na orientação atual), CPU i7 com 4+ núcleos e ~20 GiB para pacote binário. CPU, RAM e GPU excedem largamente esses patamares. Os 157 GiB do HDD são suficientes para o pacote existente e logs, mas a raiz cheia impede instalações seguras no NVMe. Os 130–170 GiB citados pela documentação destinam-se principalmente a **compilar** CARLA/Unreal; este projeto usa pacote binário.

## Processos relevantes

No instante medido, AnyDesk, Codex/ChatGPT, Xorg e GNOME eram os consumidores visíveis mais relevantes. AnyDesk usava ~428 MiB RAM; processos Codex/ChatGPT somavam aproximadamente 2 GiB. Nenhuma carga sustentada alta foi observada. A RTX 3090 mostrava 27% de utilização instantânea e 287 MiB de VRAM, atribuídos ao Xorg/GNOME/ChatGPT.

## Capacidade computacional

| Atividade | Classificação | Justificativa |
|---|---|---|
| CARLA gráfico | Viável com restrições | Hardware excede requisitos e X11 existe; modo interativo não foi testado e Ubuntu 24.04 não é oficialmente validado para 0.9.15. |
| Renderização reduzida | Viável | RTX 3090/24 GiB; servidor low/off-screen validado. |
| Off-screen | Viável | Cliente conectou ao servidor temporário e leu Town10HD_Opt. |
| Múltiplos sensores | Viável com restrições | GPU/RAM fortes; baseline cria câmera, colisão, faixa, GNSS e IMU, com radar opcional; throughput não medido. |
| CAN virtual | Viável com restrições | `vcan.ko` e can-utils presentes; requer privilégio e interface ainda não está ativa. |
| Logs | Viável com restrições | CPU/RAM suficientes; logs devem ir para `/mnt/yes-carla`, não para a raiz cheia. |
| IDS existente | Viável com restrições | Algoritmo estatístico é leve; imports passam, mas fluxo CAN completo não foi revalidado. |
| Indicadores em tempo real | Viável com restrições | `rCURV/rTTC/rCAN/rDEADLINE` são computacionalmente leves; disponibilidade e sincronização dos sinais ainda não foram demonstradas. |
| ML tradicional | Viável com restrições | CPU, 32 GiB e RTX 3090 são adequados; volume de dados e pipeline ainda desconhecidos. |
| Contextual bandits | Viável com restrições | Atualização vetorial é pequena; integração e critério de recompensa ainda não validados. |

Isto avalia execução e inferência; não afirma viabilidade/reprodutibilidade de treinar toda a pilha profunda do RAIL.
