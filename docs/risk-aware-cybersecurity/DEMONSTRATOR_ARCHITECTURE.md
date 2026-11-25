# Arquitetura do demonstrador — Fase 9

Data: 25/11/2026  
Código da interface: `9b8d29f`  
Escopo: reprodução offline e interativa de artefatos registrados. Nenhum
mecanismo científico foi alterado, nenhuma campanha foi executada e nenhuma
interface CAN física é usada.

## 1. Decisão tecnológica

A aplicação é uma **aplicação web local** composta por:

- um servidor HTTP leve baseado exclusivamente na biblioteca padrão do Python 3.9
  (`http.server.ThreadingHTTPServer`);
- uma interface estática em HTML, CSS e JavaScript, sem frameworks, sem CDN,
  sem bundler e sem dependências externas;
- um módulo puro de relógio e escalas (`static/core.js`) compartilhado entre a
  interface e o autoteste no navegador.

Essa escolha foi feita porque:

- o ambiente já possui Python 3.9.25 e um navegador;
- não há necessidade de instalar Node.js, React, Flask ou FastAPI;
- a interface precisa funcionar sem CARLA, sem `vcan0`, sem privilégios e sem
  internet;
- os artefatos já estão em JSON/JSONL e PNG, que o navegador consome diretamente;
- o custo de manutenção e a superfície de falha são mínimos.

Não foi introduzida uma arquitetura de frontend/backend extensa. O servidor é
somente leitura e não conhece o simulador.

## 2. Componentes

```text
reproduction/phase9/
├── server.py              servidor HTTP + leitura e normalização dos artefatos
├── static/
│   ├── index.html         estrutura da tela única
│   ├── style.css          identidade visual azul, layout 1920×1080 e 1366×768
│   ├── core.js            relógio de reprodução, clamp, escalas comuns
│   ├── app.js             modos, gráficos, controles, comparação, resultados
│   └── selftest.html      autoteste de reprodução executado no navegador
└── README.md              início rápido (opcional)

tests/test_phase9_demonstrator.py
```

O servidor resolve o diretório de resultados por:

1. `--results /caminho`; ou
2. variável `RA9_RESULTS`; ou
3. padrão `/mnt/yes-carla/risk-aware-cybersecurity/results`.

Nenhum artefato é copiado, reescrito ou duplicado. O servidor lê os arquivos
originais e mantém cache em memória apenas durante a execução.

## 3. Endpoints

| Endpoint | Conteúdo | Observação |
|---|---|---|
| `GET /` | interface | estática |
| `GET /api/health` | estado, contagens, `carla_required=false`, `socketcan_required=false` | inicialização offline |
| `GET /api/index` | índice de execuções, tipo, fase, categoria, hashes, métricas da Fase 8 | não inclui caminhos absolutos na resposta |
| `GET /api/run/{run_id}` | série temporal normalizada | uma execução por resposta |
| `GET /api/reference` | média das 10 execuções oficiais M01 | referência offline, nunca operacional |
| `GET /api/results` | `analysis.json` da Fase 8 | métricas consolidadas |
| `GET /api/provenance` | `PROVENANCE.json` da Fase 8 | hashes e calibração |
| `GET /api/compare?left=&right=` | duas execuções | alinhamento por tempo simulado |
| `GET /figures/{name}.png` | figuras oficiais | restrito ao diretório da Fase 8 |

Erros de leitura são devolvidos como JSON com status HTTP; a interface mostra
uma mensagem em vez de encerrar.

## 4. Modelo temporal único

Cada execução é normalizada em uma única linha do tempo:

- `vehicle_state` fornece o relógio mestre e os frames;
- cada tick é indexado pelo `simulation_frame` do estado do veículo;
- todos os demais eventos são associados ao tick mais próximo pelo frame, não
  por relógios independentes;
- `simulation_time` é convertido para tempo relativo ao início da execução;
- eventos com `simulation_time` relativo ao cenário (por exemplo, decisões de
  sessão) são ancorados pelo frame para evitar deslocamentos negativos;
- controles `intended`, `received` e `applied` são alinhados ao mesmo índice;
- risco, resposta, autoridade, ECU e sessões usam exatamente o mesmo índice.

O frame é a âncora comum porque alguns artefatos registram `simulation_time`
absoluto do CARLA e outros registram tempo relativo ao cenário. O frame elimina
essa ambiguidade.

### Janela de replay

A janela é reconstruída de `ground_truth.jsonl` (`replay_event`), convertida por
frame para a linha do tempo. Ela é exibida como **ground truth retrospectivo**,
nunca como entrada operacional. O painel de defesa mostra a janela como contexto
e não a utiliza para decidir nada.

## 5. Normalização por cenário

### Replay

- posição, yaw, velocidade e aceleração do veículo;
- controles pretendido, recebido e aplicado;
- decisões de validação e rejeições finais;
- alertas do IDS (`ids_alert`);
- indicadores de risco quando registrados;
- resposta, razão, alphas, referência e sombra;
- janela de replay e verdade de base.

### ECU (A1)

- estado da ECU sintética (`OPERATIONAL`, `MAINTENANCE`, `UNAVAILABLE`,
  `RECOVERING`);
- disponibilidade da assistência, demanda, mismatch e tempo no estado;
- requisições, decisões de acesso, autenticação e autorização;
- transições registradas e recuperação.

### Sessões (A2)

- ocupação, vagas livres, capacidade e taxa de ocupação;
- sessões ativas por slot;
- decisões de admissão, expiração, quota e capacidade;
- transições `created`, `expired`, `closed`.

## 6. Risco e autoridade

Para execuções M04–M06, o servidor usa os indicadores registrados em
`risk_mitigation` e calcula os índices com a mesma agregação Noisy-OR congelada
da Fase 6 (pesos unitários). A interface rotula isso como **computed from
recorded indicators** e mostra a cobertura disponível.

Para E02/E03/E04, os indicadores vêm do monitor offline da Fase 6
(`results/phase6/risk/{run_id}.jsonl`) e são rotulados como **Phase 6 offline
monitor**. Não são dados operacionais da execução original.

M01–M03 e demais condições sem série de risco exibem “no risk series was
recorded”; nunca mostram zero como substituto de ausência.

O índice integrado é apresentado como informação complementar. A interface
declara explicitamente que ele não comanda a mitigação e não é probabilidade
calibrada.

## 7. Read-only e integridade

- O servidor só abre arquivos para leitura.
- Nenhum caminho de log é sobrescrito.
- Os hashes de manifesto e sumário são calculados na indexação.
- A interface exibe run ID, fase, fonte, tipo, bloco/repetição, code head e
  hashes no painel de proveniência.
- Execuções oficiais são o padrão; smoke e exploratórias exigem opção explícita.
- Um smoke preservado sem `vehicle_state` (S06) permanece indexado, mas é
  marcado como não reproduzível e não aparece na seleção normal.
- A comparação é lado a lado; nenhuma trajetória contrafactual é calculada.

## 8. Desempenho

- Carregamento inicial: leitura do índice e da referência (10 execuções M01).
- Carga de uma execução sob demanda; cache em memória por `run_id`.
- Gráficos são SVG gerados no cliente; não há biblioteca de plotting.
- Nenhuma imagem/vídeo do CARLA é necessária.
- Em 1920×1080 e 1366×768 a tela principal não exige scrolling; os painéis
  laterais usam rolagem interna apenas quando o conteúdo excede o painel.
- A reprodução usa `requestAnimationFrame` a 20 ticks/s simulados, com 0,5×,
  1× e 2×.

## 9. Testes

- 12 testes novos em `tests/test_phase9_demonstrator.py`.
- 177 testes anteriores preservados.
- Total: **189 testes, 189 PASS, 0 FAIL, 0 SKIP**.
- Inclui carregamento, manifesto, associação frame–tick, sincronização,
  proveniência, dados ausentes, comparação, métricas e inicialização HTTP sem
  CARLA/`vcan0`.
- O autoteste de `core.js` roda em Chrome headless e cobre play, pause, avanço,
  clamp, escalas e timeline vazia.

## 10. Limitações arquiteturais

- Não existem imagens RGB ou vídeos oficiais; a visão do veículo é reconstrução
  2D explícita.
- Risco não foi registrado em M01–M03; a interface não o inventa.
- A referência M01 é uma média offline das execuções confirmatórias, não um
  insumo operacional.
- A demonstração é reprodução de dados gravados, não simulação em tempo real.
- A fidelidade visual depende da qualidade dos logs e da janela de 160 ticks.
- A aplicação não substitui os relatórios científicos; ela os apresenta.
