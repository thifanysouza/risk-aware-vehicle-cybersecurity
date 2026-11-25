# Relatório da Fase 9 — demonstrador interativo

Data de conclusão: 25/11/2026  
Código da interface: `9b8d29f`  
Commit documental: `HEAD` desta entrega  
Branch: `feature/risk-aware-cybersecurity`  
Natureza: visualização e reprodução offline de evidências existentes.

## 1. Objetivo e escopo

A Fase 9 teve como objetivo construir uma interface científica, interativa e
autoexplicativa para apresentar os três cenários adversariais sintéticos, os
mecanismos de deteção e defesa, os indicadores de risco, a seleção de respostas,
a autoridade graduada, as consequências físicas/funcionais e a comparação entre
estratégias.

Não foram implementados novos ataques, IDSs, defesas, indicadores, thresholds,
autoridade ou campanhas. A proteção longitudinal permaneceu em shadow. A
interface não abre CAN físico e não executa push.

## 2. Tecnologia e justificativa

Foi escolhida uma aplicação web local sem dependências externas:

- servidor HTTP da biblioteca padrão do Python 3.9;
- HTML/CSS/JavaScript estáticos;
- SVG gerado no cliente;
- `core.js` puro para o relógio e escalas, reutilizado pelo autoteste.

Justificativa: funciona sem CARLA, `vcan0`, privilégios, internet ou instalação
de pacotes; consome diretamente os artefatos; tem baixo custo de manutenção e
não duplica os datasets.

## 3. Arquitetura

```text
reproduction/phase9/server.py       servidor e normalização read-only
reproduction/phase9/static/         interface (HTML, CSS, JS, selftest)
tests/test_phase9_demonstrator.py   12 testes novos
docs/risk-aware-cybersecurity/      arquitetura, guia, guião, relatório, capturas
```

Endpoints principais: `/api/health`, `/api/index`, `/api/run/{id}`,
`/api/reference`, `/api/results`, `/api/provenance`, `/api/compare` e
`/figures/*`.

O servidor indexa 168 artefatos (111 oficiais, 21 exploratórios, 36 smokes).
Uma smoke S06 sem `vehicle_state` permanece preservada e indexada, mas é marcada
como não reproduzível; 167 são reproduzíveis. O padrão da interface são as
execuções oficiais.

## 4. Sincronização

Há um único relógio por execução:

- `vehicle_state` define o tick e o tempo;
- todos os eventos são ancorados pelo `simulation_frame` mais próximo;
- controles, risco, resposta, ECU, sessões, autoridade e eventos usam o mesmo
  índice;
- `requestAnimationFrame` avança a 20 ticks/s simulados, com 0,5×, 1× e 2×;
- play, pause, restart, tick a tick e barra atualizam todos os painéis juntos;
- não há interpolação de estados discretos nem relógios independentes;
- a janela de replay vem do ground truth e é rotulada como retrospectiva.

A correção de um desvio encontrado na implementação está documentada: alguns
eventos de sessão guardam tempo relativo ao cenário, enquanto `vehicle_state`
guarda tempo absoluto do CARLA. A ancoragem por frame eliminou tempos negativos
e garantiu a timeline única.

## 5. Funcionalidades

### Experiment Playback

- três categorias: Replay (I4), ECU disabling (A1), Sybil exhaustion (A2);
- condições M01–M06, E01–E05, E07–E11 e E13–E17;
- seleção de bloco/repetição, com filtro de smoke/exploratório;
- trajetória 2D reconstruída de posições/orientações registadas;
- referência M01, desvio instantâneo, comandos CAN, indicadores, índices,
  cobertura e perspectiva;
- response manager com estado, razão, ativação, alphas e autoridade;
- pipeline de validação, IDS, autenticação e janela de replay;
- máquina de estados da ECU com salto para o primeiro tick de cada estado;
- seis recursos de sessão com ocupação, admissões e rejeições separadas;
- timeline com ataque, detecção, rejeição, mitigação e transições;
- proveniência e hashes por execução.

### Strategy Comparison

Pares prioritários M02×M04, M02×M03, M03×M05, E07×E09, E13×E15 e E13×E17.
Trajetórias partilham escala x/y; o controle comum percorre as duas execuções
por tempo simulado; durações diferentes são explícitas; não há contrafactual.

### Scientific Results

31,2% e 95,5%; 1,006 m com IC95% [−1,265; −0,724]; M05−M03 +0,026 m;
M06−M01 +0,007 m; tabela de condições, contrastes, deteção, auditoria,
Q1–Q5, limitações, seleções de demonstração, desenho, overhead e não alegações.
Figuras oficiais são servidas sem regeneração.

### Sequência guiada

Oito passos: M01, E03, E04, M04, E09, E15, E17 e resultados. A seleção M01–M06 é
a mediana objetiva do desvio na campanha ampliada; a interface não usa
identificadores truncados como caminho.

## 6. Identidade visual e layout

- azul-marinho estrutural, azul médio para informação/controle, azul claro para
  referência, vermelho reservado a eventos adversariais/alerta, neutros para
  secundário;
- sem gradientes excessivos, neon ou estética de “painel hacker”;
- tipografia profissional, unidades explícitas e legendas;
- tela única, sem scrolling global em 1920×1080 e 1366×768;
- painéis detalhados com rolagem interna;
- interface integralmente em inglês, como solicitado.

## 7. Evidências de sincronização e dados

- M04 tick 100: trajetória, CAN, rCAN/rCURV/rTTC, `LATERAL_PROTECTION`,
  alpha 0,8, primeira ativação 4,85 s, janela de replay e timeline no mesmo
  instante.
- M02: IDS com 20 alertas exibidos na timeline; validação
  `accepted_unprotected`; sem série de risco, mostrada como ausente.
- M03: rejeições finais por `stale_counter`, sem poluição das decisões
  `pending`.
- E09: três decisões de acesso, duas rejeições; ECU permanece operacional.
- E15: 2/6 sessões legítimas ativas; 20 eventos de rejeição de autenticação;
  zero rejeições por quota/capacidade.
- E17: 6/6 recursos; admissões legítimas e rejeições por quota/capacidade.
- S06 sem `vehicle_state`: preservada, indexada, não reproduzível.

## 8. Testes

- 177 testes anteriores preservados.
- 12 novos testes: carregamento do índice, manifesto/hashes, associação
  frame–tick, janela de replay, ausência de risco, cobertura parcial, referência,
  artefato sem `vehicle_state`, assets, HTTP sem CARLA/`vcan0`, comparação e
  autoteste de reprodução no navegador.
- Total: **189 testes, 189 PASS, 0 FAIL, 0 SKIP**.
- Autoteste `core.js`: **19/19 PASS**, cobrindo play, pause, 0,5×/1×/2×,
  clamp, seek, timeline vazia, escalas e formatação.
- Verificação visual em 1920×1080 e 1366×768; capturas reais em `screenshots/`.

## 9. Capturas

- `screenshots/01_playback_replay_mitigation_1920.png`
- `screenshots/02_playback_replay_ids_1920.png`
- `screenshots/03_playback_ecu_1920.png`
- `screenshots/04_playback_sybil_1920.png`
- `screenshots/05_playback_sybil_high_demand_1920.png`
- `screenshots/06_strategy_comparison_1920.png`
- `screenshots/07_scientific_results_1920.png`
- `screenshots/08_playback_1366x768.png`
- `screenshots/09_guided_demo_1920.png`

## 10. Limitações

- não há imagens RGB ou vídeos oficiais; a visão do veículo é reconstrução 2D;
- M01–M03 não têm série de risco; a ausência é mostrada, não preenchida;
- E02/E03/E04 usam o monitor offline da Fase 6, claramente rotulado;
- M04–M06 têm índices calculados dos indicadores registados, com cobertura;
- a referência M01 é offline e não operacional;
- a reprodução é de dados gravados, não simulação em tempo real;
- a campanha tem 10 blocos; não suporta generalização definitiva;
- a interface não altera nem reanalisa os resultados científicos;
- não há alegação de segurança geral por zero colisões.

## 11. Estado de versionamento e prontidão

- Interface commitada localmente em `9b8d29f`.
- Documentação e capturas no commit documental desta entrega (`HEAD`).
- Nenhum push; `origin` inalterado.
- CARLA não foi iniciado para a Fase 9.
- Artefatos científicos das Fases 3–8 preservados.

**Parecer:** a Fase 9 está concluída para o escopo de demonstração. A Fase 10
não foi iniciada e aguarda aprovação explícita. A interface está pronta para
apresentação académica, desde que as limitações e a distinção entre prevenção,
mitigação e shadow mode sejam mantidas no discurso.
