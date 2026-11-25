# Guia do utilizador — demonstrador interativo

Data: 25/11/2026  
Interface: `9b8d29f`  
Público: apresentação académica, revisão interna e reprodução offline.

## 1. Requisitos

- Python 3.9.25 no ambiente `.venv` do projeto;
- navegador moderno (Chrome, Chromium ou Firefox recente);
- acesso de leitura ao diretório de resultados;
- **não** é necessário CARLA, `vcan0`, privilégios administrativos, internet,
  Node.js ou instalação de pacotes.

A interface consome os artefatos oficiais já produzidos. Não executa simulação,
não abre SocketCAN e não altera logs.

## 2. Iniciar

No diretório do repositório:

```bash
.venv/bin/python reproduction/phase9/server.py
```

Saída esperada:

```text
Demonstrator: http://127.0.0.1:8765
Results: /mnt/yes-carla/risk-aware-cybersecurity/results
```

Abrir `http://127.0.0.1:8765`.

### Diretório de resultados alternativo

```bash
.venv/bin/python reproduction/phase9/server.py \
  --results /caminho/para/results
```

Ou:

```bash
RA9_RESULTS=/caminho/para/results .venv/bin/python reproduction/phase9/server.py
```

O diretório deve conter `phase8/analysis.json`. As demais fases são indexadas
quando presentes.

### Porta alternativa

```bash
.venv/bin/python reproduction/phase9/server.py --port 8766
```

### Encerrar

`Ctrl+C` no terminal. O servidor não deixa processos do CARLA, atores ou
interfaces de rede.

## 3. Tela principal

A tela foi desenhada para 1920×1080, sem scrolling global. Também foi validada
em 1366×768.

1. **Cabeçalho** — título, modos, indicador `offline replay`, tipo de dataset e
   acesso à sequência guiada.
2. **Seleção** — cenário (Replay, ECU, Sybil), condição, execução, filtro de
   smoke/exploratório, metadados e proveniência.
3. **Visualização principal** — trajetória reconstruída, máquina de estados da
   ECU ou recursos de sessão.
4. **Indicadores de risco** — rCAN, rDEADLINE, rCURV, rTTC, índices cyber,
   físico e integrado, cobertura e perspectiva.
5. **Response manager** — estado selecionado, razão, ativação, autoridade
   lateral, longitudinal em shadow e restrições.
6. **Defense state** — IDS, autenticação, janela de replay, última validação,
   pipeline e contagens.
7. **Sinal CAN** — pretendido, recebido e aplicado (replay); disponibilidade
   (ECU); ocupação (sessões).
8. **Timeline** — janela de ataque, detecções, rejeições, mitigação e
   transições de estado/sessão.
9. **Transporte** — play/pause, reinício, tick anterior/próximo, barra de
   progresso, 0,5×/1×/2× e relógio.

Painéis detalhados usam rolagem interna quando necessário; a moldura principal
permanece fixa.

## 4. Modos

### Experiment Playback

Reprodução de uma execução oficial. O padrão é `M02` (replay com IDS). Para
ver o efeito da mitigação, selecione `M04`; para a autenticação, `M03`.

O botão `include smoke / exploratory runs` libera execuções não oficiais. Elas
são identificadas no seletor e no cabeçalho. Uma smoke preservada sem
`vehicle_state` não é reproduzível e não aparece na seleção normal.

### Strategy Comparison

Comparações lado a lado, com eixo temporal comum e escala x/y compartilhada:

- M02 × M04;
- M02 × M03;
- M03 × M05;
- E07 × E09;
- E13 × E15;
- E13 × E17.

O controle inferior move as duas reproduções pelo tempo simulado. As durações
são exibidas explicitamente; a execução mais curta não é extrapolada. Nenhuma
defesa é aplicada retroativamente.

### Scientific Results

Cartões com 31,2% (M04 × M02) e 95,5% (M03 × M02), tabela de condições,
contrastes com IC95%, detecção, auditoria de proveniência, Q1–Q5, limitações,
seleções de demonstração, desenho experimental, overhead e não alegações.
As figuras oficiais são servidas da pasta da Fase 8.

## 5. Controles de reprodução

| Ação | Controle | Teclado |
|---|---|---|
| Play/pause | botão ▶/⏸ | `Espaço` |
| Reiniciar | ⏮ | `Home` |
| Tick anterior | ◀ | `←` |
| Tick seguinte | ▶\| | `→` |
| Ir para instante | barra | — |
| Velocidade | 0,5×/1×/2× | — |

Tudo usa o mesmo tick. Não há relógios independentes. Ao mover a barra, o
veículo, o CAN, os indicadores, a resposta, a defesa e a timeline atualizam
juntos.

## 6. Sequência guiada

Clique em `Demo sequence` no cabeçalho. Também é possível abrir diretamente:

```text
http://127.0.0.1:8765/?demo=1
```

Passos:

1. M01 — operação legítima;
2. E03 — replay detetado, não prevenido;
3. E04 — replay prevenido por autenticação;
4. M04 — mitigação lateral baseada em risco;
5. E09 — proteção de disponibilidade da ECU;
6. E15 — proteção de recursos de sessão;
7. E17 — pressão legítima de recursos;
8. resultados consolidados.

O apresentador controla `Previous`, `Next` e `Close`. Não há avanço automático
que impeça a explicação.

## 7. Deep links úteis

```text
/?run={run_id}&tick=100
/?mode=compare
/?mode=results
/?demo=1
```

O `run_id` completo pode ser copiado do painel de proveniência ou do manifesto
da Fase 8. Não usar identificadores truncados como caminho.

## 8. Leitura correta dos painéis

- **Recorded / computed / not recorded** distinguem dado gravado, cálculo
  documentado e ausência.
- **Phase 6 offline monitor** significa reprocessamento offline, não risco
  operacional da execução.
- **Ground truth** aparece apenas como contexto retrospectivo (janela de replay
  e intenção), separado das evidências operacionais.
- **Shadow** indica sugestão; **executed** indica intervenção registada.
- A proteção longitudinal permanece shadow-only.
- O shield lateral reduz consequências; não bloqueia o replay.
- Ausência de colisão nesta campanha não é prova de segurança geral.
- M05 sem ganho mensurável não é prova de equivalência.

## 9. Resolução e legibilidade

- Prioridade: 1920×1080, sem scrolling global.
- Validação: 1366×768, sem scrolling global.
- Capturas reais em `screenshots/`.
- Se o navegador aplicar zoom, voltar a 100% antes da apresentação.
- Em projetores com escala diferente, usar `F11` e manter a janela maximizada.

## 10. Problemas e recuperação

### “Demonstrator could not load data”

Verificar:

```bash
ls /mnt/yes-carla/risk-aware-cybersecurity/results/phase8/analysis.json
```

Se o caminho estiver correto, iniciar com `--results`.

### Porta ocupada

```bash
.venv/bin/python reproduction/phase9/server.py --port 8766
```

Não é necessário `sudo`. Não matar processos do CARLA; o demonstrador não os usa.

### Figuras em branco

As miniaturas podem demorar a decodificar no primeiro carregamento. Recarregar
a página. As figuras também abrem em nova aba.

### Série de risco ausente

É esperado em M01–M03 e em condições sem monitor. A interface mostra a ausência;
não preencher manualmente e não interpretar como zero.

### Execução não reproduzível

Algumas smokes preservadas não têm `vehicle_state`. Escolher uma execução
oficial. O artefacto permanece no disco e no índice, mas não é reproduzível.

### Verificação rápida do servidor

```bash
curl -s http://127.0.0.1:8765/api/health
```

Deve retornar `ok: true`, `carla_required: false`, `socketcan_required: false`
e as contagens.

## 11. Testes

```bash
.venv/bin/python -m unittest discover -v
```

Resultado de referência: **189 testes, 189 PASS, 0 FAIL, 0 SKIP**.

Autoteste do relógio no navegador:

```text
http://127.0.0.1:8765/selftest.html
```

Deve terminar com `SUMMARY 19/19 PASS`.

## 12. Capturas

- `screenshots/01_playback_replay_mitigation_1920.png`
- `screenshots/02_playback_replay_ids_1920.png`
- `screenshots/03_playback_ecu_1920.png`
- `screenshots/04_playback_sybil_1920.png`
- `screenshots/05_playback_sybil_high_demand_1920.png`
- `screenshots/06_strategy_comparison_1920.png`
- `screenshots/07_scientific_results_1920.png`
- `screenshots/08_playback_1366x768.png`
- `screenshots/09_guided_demo_1920.png`
