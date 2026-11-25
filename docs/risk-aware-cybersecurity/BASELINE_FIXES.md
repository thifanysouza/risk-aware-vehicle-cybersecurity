# Correções do Baseline Original

Data: 24/11/2026. Base histórica: `b59851eac20eb4f042e41c0ea0435cd02361da2e` mais as alterações locais preservadas e documentadas. As correções abaixo reparam mecanismos originais; não são contribuições defensivas do projeto acadêmico.

Evidências antes/depois: `/mnt/yes-carla/risk-aware-cybersecurity/logs/baseline/fixes-20261124/`.

## B1 — rejeição segura de frames

- **Causa:** `decode_message()` era chamado antes de verificar a existência do frame no DBC. DLC incorreto também propagava `DecodeError`.
- **Arquivos:** `can_network/network.py`, `tests/test_baseline_characterization.py`.
- **Antes:** ID `0x123` gerava `KeyError(291)`; ID `0x600` com 1 byte gerava `DecodeError`; a mensagem legítima seguinte não era processada.
- **Correção:** resolver o frame DBC antes de decodificar; validar DLC; capturar somente `cantools.DecodeError`; registrar ID/payload/rejeição e continuar o loop.
- **Depois:** 3/3 testes do receptor passam; frame posterior atualiza corretamente o controle.
- **Limitação:** logging ainda é textual. O IDS observa o barramento por socket independente; não foi criado novo canal de eventos.

## B2 — CAN IDs canônicos

- **Causa:** o JSON proveniente de candump usa hexadecimal sem prefixo (`600`, `60D`), enquanto runtime usava strings `0x600`/`0x60d`.
- **Arquivo:** `defense/id_time_intrusion_detection.py`.
- **Antes:** frame legítimo `0x600` era intrusão desconhecida.
- **Correção:** `normalize_can_id()` converte fronteiras para inteiro; strings do arquivo são explicitamente hexadecimais; tipos/formas inválidas, negativos e IDs acima de 29 bits são rejeitados.
- **Depois:** equivalência de prefixo/caixa e distinção numérica cobertas; frame legítimo é reconhecido.
- **Limitação:** arquivos com duas chaves que colidam após normalização são rejeitados, não mesclados.

## B3 — intervalos temporais

- **Causa:** desvio dos timestamps absolutos era comparado ao desvio dos intervalos calibrados; a amostra que completava a janela era adicionada duas vezes.
- **Arquivo:** `defense/id_time_intrusion_detection.py`.
- **Antes:** dez timestamps perfeitamente regulares produziam falso positivo.
- **Correção:** estado independente por ID com último timestamp e janela de 10 intervalos; comparação da média e do jitter com `3 × desvio-padrão` do conjunto legítimo; primeiro frame é warm-up; timestamps não finitos/fora de ordem são anomalias; mensagens esporádicas não usam janela; `reset()` limpa apenas runtime.
- **Depois:** 13/13 testes do detector passam, incluindo jitter, período incompatível, IDs intercalados e reinicialização.
- **Base temporal:** segundos do timestamp SocketCAN/python-can. A agenda original usa tempo de parede; não é tempo simulado CARLA.
- **Limitação:** limiar continua simples e dependente da calibração; não detecta anomalias de payload.

## B4 — iluminação

- **Causa:** `GENERAL_LIGHTS` ocupava frame de 4 bytes, mas o DBC declarava somente 8 bits; payloads manuais usavam ordem incompatível. `Interior=0x100` era mascarado.
- **Arquivos:** `data/carla.dbc`, `can_network/network.py`, `attacks/reverse_engineering.py`.
- **Antes:** sete funcionalidades decodificavam como zero; bit Interior era perdido.
- **Correção:** sinal little-endian de 32 bits no mesmo frame de 4 bytes; remoção da máscara; mapa original gerado por `cantools` a partir do DBC e dos valores `VehicleLightState`.
- **Depois:** high/low beam, interior, fog, position, blinkers e off decodificam para o estado CARLA documentado; 5/5 testes de ataques originais passam.
- **Limitação:** efeito visual ao vivo aguarda `vcan0` e CARLA integrado.

## Consolidação de testes

| Marco | Resultado |
|---|---|
| Baseline Original caracterizado | 16 testes; bugs afirmados como comportamento existente |
| após B1 | 17/17 |
| após B2 | 19/19 |
| após B3 | 26/26 |
| após B4 | 27/27 |
| descoberta consolidada final | 31 PASS, 0 FAIL, 0 SKIP com `vcan0` virtual |

## Identificação reproduzível

Diretório: `/mnt/yes-carla/risk-aware-cybersecurity/results/phase1-20261124/baseline-corrected/`.

- patch funcional SHA-256: `9242a12d90f9b31cb47543222b1412888942f61cc9359eb2b8819fbeda6dafdb`;
- manifesto de fontes SHA-256: `38bbc677688f0d3042fe55f26fed88a39771a53085836b64391e551f3a45c5de`;
- commit funcional B1–B4: `fbe6019ce5351b41915a64ec59d7bf96232af607`;
- **Baseline Corrigido definitivo:** `f14678d518740657d54289ef948a3f5e28d71f06`;
- status: `corrected-integrated-validated`.

O segundo commit inclui correções, testes e probes. A documentação posterior não altera o baseline executável.
