# Auditoria final do projeto — Fase 10

Data: 25/11/2026
Branch: `feature/risk-aware-cybersecurity`
Base da Fase 9: `70a60a9`
Natureza: auditoria de consolidação. Nenhum mecanismo científico foi alterado,
nenhuma execução nova foi realizada e nenhum log oficial foi modificado.

## 1. Veredito

O projeto é **auditável e reproduzível dentro do escopo declarado**. Os commits
de referência estão acessíveis; os hashes dos artefatos consolidados conferem;
as contagens de execuções e testes conferem; a interface não altera dados; e as
limitações científicas estão explícitas.

Foram encontradas duas inconsistências documentais, corrigidas nesta fase sem
tocar nos dados brutos:

1. a faixa de overhead do monitor era apresentada como “33–40 µs” para as 51
   execuções. O valor de 33–40 µs corresponde ao subconjunto de replay
   E01–E05; nas 51 execuções, as médias por condição variam de 28,0 a 40,3 µs,
   com média agregada de 31,4 µs por tick. Ver §6.
2. alguns textos antigos ainda diziam “50%” sem a marca de exploratório. A
   campanha confirmatória produziu 31,2%; a anotação foi reforçada nos
   documentos históricos. Ver §7.

Nenhum resultado foi recalculado a partir de médias arredondadas. Todos os
números centrais foram conferidos em `analysis.json` e nos CSVs consolidados.

## 2. Commits de referência

| Referência | Hash | Estado |
|---|---|---|
| Fase 8 consolidada | `8e29a7e` | acessível |
| Protocolo e campanha congelados | `4d9b44e` | acessível |
| Código de mitigação | `2f669da` | acessível |
| Demonstrador da Fase 9 | `923eceb` | acessível |
| HEAD de entrada da Fase 10 | `70a60a9` | acessível |

`git cat-file -t` confirmou todos como commits. Não houve reset, checkout
destrutivo, stash, push ou alteração de `origin`.

## 3. Testes e ambiente

- Regressão: **189 testes, 189 PASS, 0 FAIL, 0 SKIP**.
- Autoteste JavaScript (`core.js`): **19/19 PASS**.
- Python: 3.9.25 no `.venv`; CARLA Python 0.9.15; `vcan0` virtual disponível.
- CARLA não foi iniciado nesta fase.
- Servidor da interface: loopback `127.0.0.1:8765`; não exposto à rede.
- Raiz: 19 GiB livres; HDD: ~156 GiB livres.

## 4. Contagens de execuções

| Conjunto | Contagem | Observação |
|---|---:|---|
| Funcionais oficiais (Fases 3–5) | 51 | 15 + 18 + 18 |
| Exploratórias (Fase 7) | 21 | 18 M + 3 S06 |
| Confirmatórias (Fase 8) | 60 | 10 blocos × M01–M06 |
| Artefatos indexados pela interface | 168 | 111 oficiais, 21 exploratórios, 36 smokes |
| Reproduzíveis na interface | 167 | uma smoke S06 sem `vehicle_state` |

A smoke preservada sem `vehicle_state` continua no disco e no índice, marcada
como não reproduzível. Não foi apagada nem promovida a oficial.

## 5. Integridade dos artefatos

Todos os hashes de `results/phase8/PROVENANCE.json` foram recalculados:

| Arquivo | SHA-256 confere |
|---|---|
| `analysis.json` | sim — `7c3e69c…` |
| `analysis.csv` | sim — `1a25cdd…` |
| `campaign_manifest.json` | sim — `adc2e9d…` |
| `condition_summary.csv` | sim — `f7d7cd0…` |
| `primary_contrasts.csv` | sim — `317ee98…` |
| `run_metrics.csv` | sim — `1a25cdd…` |

- 60/60 runs confirmatórios válidos, 0 inválidos.
- 12 figuras PNG e 12 PDF presentes.
- 6 tabelas consolidadas presentes.
- `provenance_audit.json` cobre Fases 3–7, com IDs únicos e 108 IDs auditados.
- Manifestos históricos não foram reescritos.

## 6. Consistência das métricas centrais

Conferido diretamente em `results/phase8/analysis.json`:

| Métrica | Valor no artefato | Valor apresentado |
|---|---:|---:|
| M04 − M02 absoluto | −1,005620 m | −1,006 m |
| M04 − M02 relativo | 31,1597% | 31,2% |
| IC95% absoluto M04−M02 | [−1,264554; −0,724017] | [−1,265; −0,724] |
| IC95% relativo M04−M02 | [23,4775; 38,0037] | [23,5; 38,0] |
| M03 − M02 absoluto | −3,011410 m | −3,011 m |
| M03 − M02 relativo | 95,4865% | 95,5% |
| M05 − M03 absoluto | +0,025823 m | +0,026 m |
| IC95% M05−M03 | [−0,054892; +0,115895] | [−0,055; +0,116] |
| M06 − M01 absoluto | +0,006547 m | +0,007 m |
| IC95% M06−M01 | [−0,050052; +0,062626] | [−0,050; +0,063] |
| M04 ticks laterais | 24,0 por run | 24 ticks/run |
| M06 intervenções laterais | 0 | 0 |
| Colisões / invasões / fail-safe | 0 / 0 / 0 | 0 / 0 / 0 |

A redução relativa é a **média das reduções por bloco**, não a razão entre
médias. O IC95% usa bootstrap preservando blocos (10.000 reamostragens, semente
`20261125`). M05/M06 têm denominador pequeno; a redução relativa é instável e
a diferença absoluta é a leitura principal.

### Overhead: definição corrigida

- monitor, subconjunto de replay E01–E05: **33,1–40,3 µs** por tick (média por
  condição);
- monitor, todas as 51 execuções: **28,0–40,3 µs** (média por condição);
- média agregada por tick: **31,4 µs**;
- média por execução: **27,3–56,7 µs**;
- P95 por execução: até **50,7 µs**;
- gerenciador de respostas: **6,5 µs** de média, **8,6 µs** P95, 8.160
  atualizações.

A formulação “33–40 µs” permanece correta apenas para o subconjunto de replay.
Não deve ser apresentada como faixa das 51 execuções.

## 7. Resultados exploratórios versus confirmatórios

- Fase 7: 18 M + 3 S06, **exploratória**; a estimativa de 50% não foi
  confirmada.
- Fase 8: 60 runs em 10 blocos, **confirmatória**; M04 reduz 31,2%.
- A interface usa a campanha ampliada para mitigação física e identifica o
  50% como histórico.
- A ausência de diferença em M05 não é prova de equivalência.
- Zero colisões na campanha não é garantia geral de segurança.

## 8. Documentação, interface e referências

- `FINAL_TECHNICAL_REPORT.md` em inglês, com figuras e tabelas reais.
- `REFERENCES.md` e `references.bib` com fontes oficiais verificadas.
- README original preservado; extensão acrescentada.
- `QUICK_DEMO_GUIDE.md`, `PRESENTATION_OUTLINE.md` e `DEFENSE_QA.md` usam
  apenas resultados dos artefatos.
- Interface: 168 artefatos, 167 reproduzíveis, três modos, capturas reais.
- Nenhuma figura ilustrativa foi apresentada como evidência.

## 9. Dependências e licenças

| Componente | Versão | Licença | Uso |
|---|---|---|---|
| Yes, CARLA CAN | base local | MIT | base original |
| CARLA | 0.9.15 | MIT | simulador |
| Python | 3.9.25 | PSF-2.0 | runtime |
| cantools | 40.7.1 | MIT | DBC |
| python-can | 4.6.1 | LGPL-3.0-only | SocketCAN |
| NumPy | 2.0.2 | BSD-3-Clause | análise |
| Matplotlib | 3.9.2 | Matplotlib/PSF | figuras |
| pygame | 2.6.1 | LGPL | GUI original |
| PyYAML | 6.0.2 | MIT | configuração |
| jsonschema | 4.23.0 | MIT | validação |
| can-utils | sistema | GPL-2.0 | `vcan0`/candump |
| RAIL | paper/código | MIT | referência metodológica, sem dependência |

O RAIL não foi instalado nem usado como dependência; apenas as equações foram
reimplementadas. Créditos e licenças originais foram preservados.

## 10. Armazenamento e preservação

- Artefatos científicos no HDD `/mnt/yes-carla`.
- Nenhum dataset completo duplicado no repositório.
- Figuras-chave e capturas leves foram copiadas para `docs/` para leitura.
- Pacote portátil seletivo em `/mnt/yes-carla/risk-aware-cybersecurity/delivery/`
  contém apenas o necessário para a demonstração.
- Alterações locais preexistentes continuam não versionadas:
  `.gitignore`, `1_up_environment.sh`, `2_down_environment.sh`,
  `reproduction/environment/`.

## 11. Riscos residuais

- Não determinismo do CARLA e 10 blocos limitam generalização.
- `vcan0` virtual não reproduz arbitragem/bitrate físicos.
- ECU e sessões são sintéticas e shadow-only.
- A referência de curvatura offline é privilegiada.
- O IDS tem falsos positivos.
- rOOD não foi implementado.
- A defesa integrada não supera a autenticação.
- O demonstrador é reprodução de dados gravados, não tempo real.

Estas limitações são assumidas no escopo e não impedem a entrega.
