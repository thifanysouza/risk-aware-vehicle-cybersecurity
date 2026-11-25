# Autenticação e frescor — Fase 3

Implementação experimental: `experimental/authentication.py` e
`experimental/control.py`. Integração: `reproduction/phase3/run_replay_experiment.py`.
Este mecanismo é uma **prova de conceito** de autenticação de mensagens em CAN
clássico; não é AUTOSAR SecOC, não é protocolo certificado e não deve ser
apresentado como solução de produção.

## 1. Objetivo

Impedir que um quadro de controle legítimo capturado e retransmitido seja
decodificado e aplicado. A defesa preserva o quadro de dados e o DBC originais
e adiciona um quadro acompanhante de autenticação com ID sintético dedicado.

## 2. Formato

Quadro de dados: inalterado (`0x600–0x60D`, payload DBC).

Quadro de autenticação (8 bytes, ID `0x700 + (data_id - 0x600)`):

```text
session_id:16 | counter:16 | HMAC-SHA-256 truncado:32
```

O MAC cobre, em ordem de bytes de rede:

```text
versão:8 | sessão:16 | contador:16 | CAN ID protegido:16 | DLC:8 | payload
```

A chave efêmera de teste é gerada por execução, mantida fora do CAN e nunca
registrada, versionada ou transmitida. O `session_id` é sorteado em `[1, 65535]`.

## 3. Estados e decisões

O receptor mantém uma fila de quadros pendentes por CAN ID de dados
(`max_pending_per_id=8`) e o maior contador aceito por ID.

Fluxo para um quadro de dados:

1. valida que o ID está no intervalo sintético protegido;
2. valida o tamanho do payload (1–8 bytes);
3. enfileira o dado como `pending`; nada é decodificado nem aplicado.

Fluxo para um quadro de autenticação, nesta ordem:

1. mapeia o ID acompanhante para o ID protegido;
2. exige payload de exatamente 8 bytes (`incomplete_authentication`);
3. exige sessão igual à ativa (`session_mismatch`);
4. procura dados pendentes cujo MAC, recalculado com o contador recebido,
   corresponda à tag (`invalid_authentication` se nenhum);
5. rejeita empate entre mais de um pendente (`ambiguous_pending_data`);
6. rejeita tempo negativo (`out_of_order_time`);
7. rejeita pendente acima do timeout (`authentication_timeout`);
8. exige contador estritamente maior que o maior já aceito para o ID
   (`stale_counter`);
9. somente então libera o payload para decode e aplicação.

Rejeições não alteram o comando atual. O dado correspondente é descartado da
fila quando uma tag válida com contador antigo chega; pendentes sem par
expiram por tempo.

Contadores são independentes por CAN ID, começam em zero e são estritamente
crescentes até `65535`; não há wrap (`OverflowError`).

`reset_session(chave, sessão)` limpa pendentes e contadores. Reinício de
processo implica nova sessão e nova chave; não há persistência de frescor entre
execuções.

## 4. Gate de controle e fail-safe

`decode_control_frame` recebe apenas quadros que já passaram pela validação e
devolve um **novo** snapshot de `carla.VehicleControl`; o snapshot anterior não
é mutado. Quadros desconhecidos, com tamanho incorreto ou não decodificáveis
são rejeitados com `ControlFrameRejected` e não alteram o comando.

Ordem por tick em E04/E05:

```text
recebe quadros → dados ficam pendentes → autenticação aceita libera o dado
→ decode → received_control → apply_control → tick → vehicle_state/sensores
```

Sem comando autenticado aceito por mais de `0,25 s`, o gate substitui o estado
mantido por controle neutro com frenagem limitada (`brake=0,5`, `throttle=0`,
`steer=0`) e registra `communication_failsafe`. O fail-safe é reafirmado a cada
0,25 s de silêncio, de modo que uma atuação anterior não é mantida
indefinidamente.

Em E01–E03 a autenticação está desligada: o estado anterior é mantido, como no
receptor do baseline. Essa diferença é parte da condição experimental, não uma
propriedade da defesa.

## 5. Propriedades verificadas por teste

`tests/test_replay_authentication.py` cobre:

- aceitação de mensagem legítima autenticada;
- rejeição de replay com contador antigo;
- rejeição de conteúdo adulterado e de autenticação incompleta;
- rejeição de pendentes duplicados como ambíguos;
- rejeição de ordem temporal invertida e de timeout;
- rejeição de sessão antiga e aceitação após nova sessão;
- limite de contador sem wrap;
- rejeição de IDs não protegidos e de autenticação não reconhecida sem
  exceção;
- gate sobre snapshot imutável, quadro desconhecido/malformado e mensagem não
  pertencente ao controle;
- formato do fail-safe de comunicação.

O comportamento integrado é medido em E04 (replay rejeitado) e E05 (tráfego
legítimo autenticado) e consolidado em `REPLAY_RESULTS.md`.

## 6. Limitações

- tag de 32 bits: compromisso para caber em CAN clássico; resistência a
  falsificação é limitada e não é analisada como segurança criptográfica de
  produção;
- não há troca, rotação ou revogação de chave; a chave é efêmera por execução;
- frescor é local ao processo e à sessão; não sobrevive a reinício;
- o quadro de dados permanece visível no barramento; a defesa atua no receptor
  antes do decode/aplicação;
- um único `vcan0` não distingue com certeza mensagens idênticas concorrentes;
  nesse caso a decisão é `ambiguous_pending_data`;
- o overhead em `vcan0` não representa ocupação de um barramento físico.
