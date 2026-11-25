# Calibração do IDS temporal

## Método

A configuração antiga foi preservada em `data/candump-2026-04-17_225932_parsed_statistics.json`. Ela estimava ~111,93 ms para IDs cujo DBC agenda 100 ms. A nova coleta usa o perfil experimental definitivo: 20 Hz, cadência real e logging sem `fsync` dentro do loop.

Calibração: S01-r04 e S01-r05. Validação independente: S01-r06. Intervalos nunca atravessam limites de runs. Não houve tráfego de ataque nem ajuste usando a validação.

## Parâmetros

| CAN ID | período médio (ms) | desvio (ms) | intervalos |
|---|---:|---:|---:|
| 600 | 100,194 | 0,206 | 118 |
| 601 | 100,194 | 0,223 | 118 |
| 602 | 100,194 | 0,230 | 118 |
| 603 | 200,387 | 0,155 | 58 |
| 604 | 200,388 | 0,165 | 58 |
| 606 | 500,949 | 0,278 | 22 |
| 607 | 200,380 | 0,185 | 58 |

O artefato versionado é `configs/ids/phase2_temporal_20hz.json`. A cópia bruta no HDD tem SHA-256 `071f10cdda8423ca625b3b46c487da2afafcbb31d35fb4309d286a69841c0d55`.

## Validação

Em 282 mensagens legítimas independentes: 0 falso positivo, FPR 0 por mensagem. Isso foi resultado observado, não meta de ajuste. Em S02, o mesmo baseline gerou 27 alertas em uma das três execuções e zero nas outras duas: 27/1.128 = 2,394% agregado. Os alertas ocorreram em 603/604/607 e mostram sensibilidade residual a jitter; não houve recalibração para eliminá-los.

A unidade é mensagem. O rótulo legítimo é usado somente para avaliação, nunca como entrada. B10 está resolvida para o perfil experimental validado, com essa limitação quantitativa documentada.
