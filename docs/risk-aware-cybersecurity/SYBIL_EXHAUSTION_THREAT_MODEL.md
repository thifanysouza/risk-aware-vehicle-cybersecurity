# Modelo de ameaça — A2, Sybil Exhaustion (Fase 5)

Data: 25/11/2026. Taxonomia: SoK v5, `A2 — Sybil Exhaustion`.
Referências complementares: `DI2 — Better Implementation & Patching`,
`DI4 — Message Authentication` e `R7 — Vulnerable Higher-Layer Protocols and
Implementation`.

Este documento descreve um modelo **abstrato e sintético** de A2. Não usa
protocolo automotivo real de gerenciamento de endereços ou sessões, não explora
implementação comercial e não gera tráfego massivo em rede real.

## 1. Correspondência com A2

Na taxonomia, A2 descreve a criação de muitas identidades lógicas para esgotar
recursos compartilhados. Neste experimento:

- o recurso compartilhado é um conjunto finito de sessões lógicas em memória;
- cada requisição declara uma identidade abstrata de cliente;
- a pressão adversarial abre sessões com seis identidades distintas sem
  credencial válida;
- o efeito medido é a indisponibilidade do serviço para clientes legítimos,
  não um efeito físico no veículo.

A contribuição defensiva é um gerenciador de sessões com admissão autenticada,
cotas por identidade, limite global e expiração.

## 2. Alvo sintético

Um serviço de sessões em shadow mode, associado temporalmente à execução do
CARLA. Ele mantém capacidade configurável (6 sessões), cota por cliente (2),
TTL de 1,0 s e estados `FREE`, `ACTIVE`, `EXPIRED` e `CLOSED`.

O veículo continua sendo conduzido pelo caminho de controle legítimo. O
gerenciador não atua em freios, direção ou acelerador.

## 3. Adversário

Capacidades modeladas:

- enviar requisições de sessão bem formadas no canal sintético `0x611`;
- usar identidades distintas (seis clientes) para ocupar todos os slots;
- não possuir a credencial da frota, portanto falhar na autenticação quando a
  defesa está ativa.

Fora do escopo:

- geração massiva de tráfego ou flooding;
- falsificação de identidade em redes reais;
- exploração de protocolos comerciais;
- esgotamento de recursos externos;
- evasão de IDS ou comprometimento de chave.

## 4. Condição de sucesso

A2 é efetivo quando sessões não autenticadas ocupam a capacidade e uma
requisição legítima posterior é recusada por falta de recurso
(`no_capacity`), sem alteração dos comandos veiculares.

O sucesso não exige colisão, perda de controle ou indisponibilidade de
frenagem.

## 5. Defesa avaliada

1. autenticação HMAC-SHA-256 com tag truncada antes da admissão;
2. limite global de capacidade;
3. cota por identidade autenticada;
4. TTL de inatividade e liberação de recursos;
5. tratamento de requisições duplicadas;
6. separação entre falha de autenticação e esgotamento de capacidade.

A identidade chega no payload autenticado; o gerenciador nunca consulta
ground truth. Autenticação não é tratada como solução suficiente: clientes
autenticados também estão sujeitos a cotas e ao limite global (E17).

## 6. Hipóteses de confiança

- a chave da frota é efêmera, gerada por execução e nunca registrada;
- clientes legítimos compartilham a credencial de frota neste modelo; a
  identidade por cliente é autenticada pelo MAC sobre o payload;
- clientes Sybil não possuem a chave e não conseguem forjar a tag;
- o IDS congelado da Fase 2 observa apenas quadros CAN; não vê capacidade,
  estados internos ou decisões de admissão;
- o estado do gerenciador é ground truth privilegiado para avaliação;
- `vcan0` é virtual e isolada.

## 7. Critérios de aceitação

1. E13 e E14 demonstram esgotamento por identidades não autenticadas e queda
   de atendimento legítimo;
2. E14 registra a observabilidade do IDS e não atribui detecção ao estado
   interno;
3. E15 rejeita 100% das sessões não autenticadas e preserva o atendimento
   legítimo;
4. E16 mede falsos bloqueios, latência e overhead em operação legítima;
5. E17 caracteriza demanda legítima elevada com cotas e capacidade, sem
   bloqueio indiscriminado;
6. três repetições por condição, logs íntegros e figuras dos logs;
7. os 110 testes anteriores permanecem aprovados.

Os critérios validam a prova de conceito, não segurança de produção.
