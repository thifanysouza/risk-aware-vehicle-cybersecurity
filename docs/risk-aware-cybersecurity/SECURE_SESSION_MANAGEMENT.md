# Gerenciamento seguro de sessões — Fase 5

Implementação: `experimental/sessions.py`, `experimental/session_gateway.py`.
Integração: `reproduction/phase5/run_session_experiment.py`.

Prova de conceito experimental; não é protocolo automotivo de gerenciamento de
endereços ou sessões, nem implementação certificada.

## 1. Modelo

Capacidade configurável e finita (`capacity=6`), cota por identidade
(`quota_per_client=2`), TTL de inatividade (`1,0 s`) e estados:

| Estado | Significado |
|---|---|
| `FREE` | slot disponível (representado pela ausência de sessão ativa) |
| `ACTIVE` | sessão admitida e válida |
| `EXPIRED` | sessão encerrada por inatividade |
| `CLOSED` | sessão encerrada por solicitação |

Cada sessão registra `session_id`, `client_id`, criação, última atividade e
expiração. `tick()` expira sessões inativas e libera o slot. `close_client()`
encerra as sessões ativas de um cliente. `touch_client()` renova o TTL.

## 2. Protocolo de sessão

Canal sintético `0x611`, 8 bytes:

```text
client_id:8 | action:8 | request_id:8 | reservado:40
```

- `OPEN` solicita uma sessão;
- `CLOSE` encerra as sessões do cliente;
- o quadro acompanhante de autenticação usa a primitiva HMAC da Fase 3, com
  base `0x740` (ID `0x751` para o dado `0x611`), sessão e contador de frescor.

A identidade do cliente está no payload e é coberta pelo MAC; a credencial da
frota prova que a requisição veio de um cliente provisionado. Clientes Sybil
não possuem a chave.

## 3. Fluxo de admissão

```text
quadro de dados
  → decodifica client_id/action/request_id
  → mantém pendente; nenhum recurso é alocado

quadro de autenticação
  → verifica sessão, tag e frescor
  → política: autenticado? → duplicata? → cota? → capacidade?
  → somente então aloca a sessão
```

Ordem das verificações no `SessionManager`:

1. autenticação (quando exigida);
2. duplicata de `request_id` por cliente;
3. cota por cliente;
4. capacidade global.

A ordem é significativa: uma requisição não autenticada não consome cota nem
capacidade; uma duplicata não consome recurso; uma requisição acima da cota é
rejeitada mesmo com slots livres; a capacidade é o último limite.

## 4. Defesa e distinções

| Situação | Resultado |
|---|---|
| requisição válida sem autenticação | `unauthenticated` (defesa ativa) |
| tag inválida | `invalid_authentication` |
| dado sem quadro de autenticação | `authentication_timeout` |
| `request_id` repetido | `duplicate` |
| cliente acima da cota | `quota_exceeded` |
| sem slots livres | `no_capacity` |
| fechamento de cliente sem sessão | `no_active_session` |

Autenticação, autorização e capacidade são etapas distintas. A política é
deny-by-default para admissão: sem autenticação válida não há sessão.

## 5. Cotas e demanda legítima elevada

O limite é global e por identidade. Em E17, quatro clientes autenticados
disputam seis slots; o cliente 1 excede a cota e é limitado, e dois clientes
adicionais são recusados por capacidade. Após o fechamento, os slots são
liberados e as retentativas são atendidas.

Rejeições por cota ou capacidade sob demanda legítima **não** são classificadas
como falsos bloqueios: são o comportamento projetado do limite. Falso bloqueio
é definido como rejeição legítima com capacidade livre e sem motivo de
política.

## 6. Duplicatas, expiração e reinicialização

- `request_id` é rastreado por cliente (limite de 256 entradas, sem vazamento
  ilimitado);
- TTL é renovado apenas por atividade legítima;
- sessões Sybil, sem atividade, expiram e liberam capacidade;
- `reset()` limpa sessões, contadores, duplicatas e histórico;
- cada execução usa chave, sessão e gerenciador novos.

## 7. Testes

`tests/test_session_manager.py` cobre inicialização, capacidade, cota,
duplicata, fechamento, expiração, renovação, recuperação, admissão sem
autenticação, alta demanda legítima, ausência de ground truth na API,
protocolo, autenticação válida/forjada, timeout, replay, fechamento autenticado
e ausência de segredos nos registros.

## 8. Limitações

- identidade por cliente autenticada dentro de uma credencial de frota
  compartilhada; não há chave exclusiva por cliente;
- tag HMAC de 32 bits;
- sem troca, rotação ou revogação de chave;
- gerenciador em memória e shadow mode;
- não modela endereçamento, sessão de transporte ou protocolo comercial;
- não há priorização entre clientes legítimos sob saturação; a ordem de
  chegada prevalece.
