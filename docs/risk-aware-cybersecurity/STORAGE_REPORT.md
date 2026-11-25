# Relatório de armazenamento — Fase 1.0

Data: 24/11/2026. Estado: **operacional com atenção**.

## Resultado

| Momento | Raiz disponível | HDD disponível | Política operacional |
|---|---:|---:|---|
| início da Fase 1 | 1.288.142.848 B (1,20 GiB) | ~157 GiB | crítico, testes bloqueados |
| conclusão da Fase 1 | 6.751.383.552 B (6,29 GiB) | 167.005.757.440 B (155,55 GiB) | atenção, testes curtos permitidos |

O ganho observado por `df` foi 5.240.397.824 bytes (4,88 GiB). A meta desejável de 20 GiB e o patamar aceitável de 10 GiB não foram atingidos, mas o limite de interrupção de 5 GiB foi superado. Inodes permanecem normais; o problema é espaço em blocos.

## Operações realizadas e verificadas

| Operação | Caminho | Tamanho lógico | Verificação/impacto |
|---|---|---:|---|
| purge oficial pip | `/home/rescue/.cache/pip` | 2.235,8 MB, 465 arquivos | `python -m pip cache purge`; residual 230 B |
| quatro downloads parciais | `/home/rescue/Área de trabalho/Não confirmado {951535,849360,114584,725606}.crdownload` | 1.517.125.632 B | antigos, sem descritores abertos; removidos por nomes exatos; novo download seria necessário para recuperar |
| instalador movido | `/home/rescue/Downloads/chatgpt_amd64.deb` → HDD `references/installers/` | 502.087.434 B | SHA-256 antes/depois `3ca59e7f...df3a1d7` idêntico |
| clone RAIL movido | `/tmp/rail-inspection.h6CyKj/RAIL` → HDD `references/RAIL` | 99.731.182 B | worktree limpa, commit `58363ad49f1dd65c9135ff7d733f24a5f474cd4c` preservado |
| Miniconda incompleto removido | `/home/rescue/miniconda3_incomplete_20260910_153614` | 799.480.325 B | sem `bin/conda`, processo, descritor, serviço, configuração ou PATH; ambiente do projeto no HDD continuou funcional |

O outro diretório `/home/rescue/miniconda3` foi preservado. Nenhum arquivo de outro usuário foi lido, movido ou removido.

## Estrutura no HDD

Raiz: `/mnt/yes-carla/risk-aware-cybersecurity/`

```text
backups/
references/
  installers/
  RAIL/
datasets/
logs/
  baseline/
  experiments/
results/
recordings/
benchmarks/
cache/
temp/
```

Teste controlado de escrita: 128 MiB com `fdatasync`, 83,1 MB/s. O arquivo de teste foi removido. Logs, resultados, cache e `TMPDIR` do CARLA foram efetivamente gravados no HDD. Durante o baseline, a raiz variou menos de 2 MiB; logs e benchmark ocuparam apenas ~28 KiB.

## Pendências administrativas

- Journal: 1,2 GiB. `sudo` não interativo indisponível. A redução continua autorizada, mas depende do operador: `sudo journalctl --vacuum-size=200M`; verificar depois com `journalctl --disk-usage`.
- Snap: nenhuma revisão será removida. A decisão vigente preserva as revisões locais de recuperação.

Essas pendências não impedem testes curtos. Continuam proibidas alterações da reserva ext4, partições e montagens permanentes.

## Política durante experimentos

- manter saídas grandes no HDD e fonte/documentos pequenos no NVMe;
- medir `df -B1 / /mnt/yes-carla` antes e depois de cada execução relevante;
- interromper geração de dados se a raiz cair abaixo de 5 GiB;
- não usar a instalação CARLA para armazenar datasets ou gravações.
