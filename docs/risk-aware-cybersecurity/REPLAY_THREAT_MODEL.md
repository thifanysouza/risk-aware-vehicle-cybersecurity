# Modelo de ameaça — Replay (Fase 3)

Data da decisão: 25/11/2026. Taxonomia: SoK v5, I4 `Impersonation and Replay`; defesa de referência DI4 `Message Authentication`.

## Escopo e adversário

O adversário sintético observa uma mensagem de controle legítima produzida pelo próprio executor S03 e, em uma janela posterior limitada, retransmite a fixture capturada em `vcan0`. O alvo inicial é `STEER`: captura durante o primeiro segmento de curva e reprodução quando o comando legítimo possui sinal oposto. Quantidade, janela e CAN IDs permitidos são definidos em configuração. A função fica desabilitada por padrão.

Não estão no escopo: captura genérica, CAN físico, veículo real, evasão de IDS, injeção furtiva, descoberta de chaves, DoS, colisão como objetivo ou protocolos de fabricantes.

## Hipóteses de confiança

- controlador legítimo e receptor autenticado compartilham uma chave efêmera de teste fora do CAN;
- o receptor conhece a sessão ativa e mantém estado de contadores por CAN ID;
- HMAC da biblioteca padrão é confiável; o truncamento de 32 bits é apenas compromisso experimental;
- CARLA fornece ground truth privilegiado somente para avaliação, nunca como entrada da defesa;
- rótulos de replay e `emission_id` ficam em `ground_truth.jsonl`, fora do IDS e do autenticador;
- `vcan0` é isolada. O executor recusa interface cujo tipo Linux não seja `ARPHRD_CAN` virtual verificado em sysfs.

## Protocolo experimental

O quadro de dados original e seu DBC permanecem inalterados. Cada quadro protegido recebe um quadro acompanhante com ID sintético dedicado. Payload de autenticação, limitado a 8 bytes:

```text
session_id:16 | counter:16 | HMAC-SHA-256 truncado:32
```

O MAC cobre versão do protocolo, sessão, contador, CAN ID protegido, DLC e payload. O mapeamento entre ID de dados e ID acompanhante é fixo e sintético. A chave não é registrada, versionada ou transmitida. O receptor mantém o dado pendente até o quadro acompanhante; valida MAC, sessão e contador estritamente crescente antes de liberar o dado para decode/aplicação.

Ausência, timeout, MAC inválido, sessão incorreta, duplicata e contador antigo resultam em rejeição antes da atuação. Ausência prolongada de comando válido expira o estado aplicado e solicita controle neutro com frenagem limitada; isto é comportamento fail-safe do canal, não shield baseado em risco.

## Proveniência

O executor registra cada emissão controlada antes de enviá-la. A observação usa ID, payload e janela monotônica e pode resultar em `matched`, `ambiguous` ou `unknown`. Nenhuma mensagem ambígua recebe rótulo arbitrário. Métricas por evento usam a agenda controlada; métricas por mensagem usam somente associações verificáveis.

## Arquivos e integração previstos

- `experimental/replay.py`: plano limitado, fixture e guarda de interface virtual;
- `experimental/authentication.py`: quadros acompanhantes, sessão, HMAC, frescor e pendências;
- `configs/experiments/S03*.json`: controle e agenda do replay;
- `reproduction/phase3/`: executor e análise/gráficos;
- testes unitários sem CARLA, seguidos de integração curta em `vcan0` e CARLA.

O baseline original não será refatorado. A validação ocorrerá em uma camada experimental anterior à aplicação do comando.

## Critérios de aceitação

1. replay desatualizado altera comando/estado em E02, ou sua ausência de efeito é demonstrada sem inferência indevida;
2. E04 rejeita 100% dos eventos de replay configurados antes da atuação;
3. E05 aceita pelo menos 99% das mensagens legítimas e mede falsos bloqueios/latência;
4. autenticação, adulteracão, duplicata, ordem, timeout, sessão, contador e limite possuem testes;
5. IDS recebe apenas observações CAN e é avaliado separadamente de prevenção;
6. três repetições por E01–E05, logs íntegros no HDD e gráficos derivados desses logs;
7. todos os 46 testes anteriores permanecem aprovados.

Esses limiares validam a prova de conceito; não demonstram segurança de produção nem ganho de segurança física fora do simulador.
