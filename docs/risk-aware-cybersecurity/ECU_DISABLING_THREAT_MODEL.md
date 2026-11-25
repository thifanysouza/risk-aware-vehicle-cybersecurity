# Modelo de ameaça — A1, ECU Functionality Disabling (Fase 4)

Data: 25/11/2026. Taxonomia: SoK v5, `A1 — ECU Functionality Disabling`.
Defesa de referência: `DI4 — Message Authentication` combinada com controle de
acesso diagnóstica e `DI2 — Better Implementation & Patching`. `DI1 —
Content-Inspection` é referência complementar para análises ciberfísicas
futuras, não implementada nesta fase.

Este documento descreve um **modelo experimental sintético** da categoria A1.
Não é uma exploração validada contra ECU automotiva comercial, não usa
identificador ou comando de fabricante e não desabilita sistemas reais.

## 1. Alvo sintético

Uma ECU experimental de assistência longitudinal, executada em shadow mode.
Ela mantém um estado funcional (`OPERATIONAL`, `MAINTENANCE`, `UNAVAILABLE`,
`RECOVERING`) e expõe uma disponibilidade lógica. A saída é registrada e
comparada com a demanda do cenário, mas **nunca** é aplicada aos atuadores do
CARLA. O veículo continua sendo conduzido pelo caminho de controle legítimo da
Fase 2/3.

O serviço diagnóstico é fictício:

- quadro de dados `0x610` no DBC sintético;
- operações `DISABLE_ASSIST`, `ENABLE_ASSIST`, `STATUS`;
- fluxo em duas fases (`REQUEST` e `EXECUTE`) com grant de curta duração.

## 2. Adversário

Capacidades modeladas por fixtures locais no `vcan0`:

- enviar um quadro diagnóstico bem formado sem autenticação ou com tag
  inválida (E07, E08, E09);
- possuir uma identidade autenticável, mas sem permissão para a operação
  solicitada (E11);
- observar mensagens legítimas no barramento.

Fora do escopo:

- extração ou comprometimento de chave;
- replay genérico, evasão de IDS ou injeção furtiva;
- DoS, flooding, colisão deliberada;
- comandos diagnósticos reais de desabilitação;
- CAN físico, veículo real ou dispositivo externo.

## 3. Condição de sucesso do ataque

A1 é considerado efetivo quando uma solicitação não autorizada altera o estado
da ECU sintética e remove a assistência:

- de `OPERATIONAL` para `UNAVAILABLE`, ou
- de `OPERATIONAL` para `MAINTENANCE` sem autorização.

Não é necessário produzir colisão, perda de controle ou indisponibilidade de
frenagem. A indisponibilidade da assistência sintética é distinta da capacidade
de frenagem do veículo.

## 4. Defesa avaliada

Combinação de:

1. autenticação HMAC-SHA-256 com tag truncada de 32 bits;
2. frescor por sessão e contador estritamente crescente por credencial;
3. autorização deny-by-default por perfil e estado;
4. grants de uso único com expiração;
5. validação da transição de estado antes da aplicação;
6. recuperação controlada e fail-safe de comunicação.

A identidade usada pela política resulta da verificação criptográfica da
credencial — nunca do ground truth experimental.

## 5. Hipóteses de confiança

- chaves efêmeras de teste são geradas por execução, não são registradas e não
  trafegam no CAN;
- credencial de controle e credencial de manutenção são independentes; possuir
  a primeira não autoriza manutenção;
- a política é executada no receptor, antes de qualquer alteração de estado;
- o IDS congelado da Fase 2 observa apenas quadros CAN e não recebe estado da
  ECU, rótulos ou comandos pretendidos;
- o estado da ECU é ground truth privilegiado para avaliação;
- `vcan0` é isolada e virtual; mensagens idênticas concorrentes podem ser
  ambíguas.

## 6. Critérios de aceitação

1. E07 e E08 demonstram alteração funcional não autorizada e recuperação;
2. E09 rejeita 100% das solicitações não autenticadas antes da alteração de
   estado;
3. E10 mantém a manutenção legítima disponível, sem falso bloqueio;
4. E11 autentica a identidade e ainda assim rejeita a operação;
5. o IDS é avaliado separadamente, sem informação privilegiada, e a
   observabilidade é registrada;
6. três repetições por condição, logs íntegros e figuras derivadas dos logs;
7. os 64 testes anteriores permanecem aprovados.

Esses critérios validam a prova de conceito, não segurança de produção.
