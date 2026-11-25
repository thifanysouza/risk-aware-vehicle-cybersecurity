# Plano de validação do baseline

Regra: executar na ordem; falha bloqueia o teste dependente. Cada execução registra comando, commit, configuração, timestamps e recursos.

| Teste | Objetivo / pré-requisito | Procedimento | Aprovação | Falhas prováveis |
|---|---|---|---|---|
| V0 estático | imports, sintaxe e DBC / venv | `pip check`, `compileall`, `load_and_validate` | zero erro; 10 mensagens e ciclos esperados | pacote divergente, DBC inválido |
| V1 servidor | servidor CARLA / GPU+Vulkan | iniciar low/off-screen em porta dedicada com timeout | porta abre, processo estável e shutdown controlado | driver, Vulkan, disco, porta |
| V2 cliente/mapa | RPC e mapa / V1 | conectar, `get_world`, `get_map` | mapa obtido dentro do timeout | mismatch client/server, aquecimento |
| V3 veículo | spawn/destroy / V2 | escolher blueprint/seed e spawn point fixos | ator válido e destruído sem órfãos | mapa/blueprint, colisão no spawn |
| V4 controle direto | física / V3 | aplicar throttle, steer e brake limitados por ticks | estado muda no sentido esperado, sem exceção | modo sync, controle sobrescrito |
| V5 sensores | callbacks / V3 | testar cada sensor isolado, depois conjunto baseline | frames/timestamps monotônicos; eventos sintéticos observáveis | no-rendering, fila, teardown |
| V6 vcan | canal virtual / sudo aprovado | criar `vcan0`; `cansend` + `candump`; remover | frame idêntico recebido; nenhuma interface física | módulo/permissão, interface existente |
| V7 DBC | codec / venv | round-trip de limites e valores nominais por mensagem | encode/decode preserva valor/tolerância | range, signedness, DLC |
| V8 controle via CAN | fluxo completo / V3,V6,V7 | sender determinístico → vcan → receiver → veículo | comando e estado físico correlacionados no deadline | janela pygame, perdas, valor antigo |
| V9 ataques originais | baseline ofensivo isolado / V8 | um ataque por vez, duração limitada e seed | apenas efeito documentado; teardown limpo | payload/DLC, ataque infinito |
| V10 IDS | detector / V6 e baseline | reproduzir log benigno e ataques controlados | contagens/alertas registrados; FP/FN calculáveis | baseline temporal, busy loop, exceção ID |
| V11 logs | rastreabilidade / V8 | capturar CAN, telemetria, eventos, config e relógio | manifesto completo; arquivos parseáveis e alinhados | disco cheio, timestamps desalinhados |
| V12 testes | regressão / testes futuros | executar suite unitária e integração curta | todos passam com evidência | hoje não existe suite |
| V13 recursos | baseline de capacidade / V8 | amostrar CPU/RAM/GPU/VRAM/disco sem benchmark pesado | sem OOM, swap sustentada ou deadlines perdidos | sensores excessivos, HDD, render |

## Testes realizados nesta Fase 0

- V0: **aprovado** (`pip check`, imports, compileall e DBC).
- V1/V2 parcial seguro: **aprovado** para servidor low/off-screen e cliente/mapa. O primeiro limite de 30 s foi insuficiente; na janela de 90 s a conexão concluiu. O encerramento 124 foi provocado por `timeout`, não crash.
- V3–V13: **ainda não verificados** nesta sessão. Logs antigos indicam execução anterior do ambiente, mas não substituem os testes controlados.

## Critérios transversais

Nenhum processo/ator/interface órfão; nenhum traceback não explicado; timeout explícito; repetibilidade em três execuções para integração; métricas e artefatos com hashes; falha registrada antes de qualquer correção.
