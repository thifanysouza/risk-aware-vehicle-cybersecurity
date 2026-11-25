# Controle de acesso diagnóstico — Fase 4

Implementação: `experimental/diagnostic.py`, `experimental/ecu.py`,
`experimental/access_control.py`, `experimental/diagnostic_gateway.py`.
Integração: `reproduction/phase4/run_ecu_experiment.py`.

Prova de conceito experimental; não é protocolo certificado, AUTOSAR SecOC ou
controle de acesso de produção.

## 1. Protocolo sintético

Quadro de dados `0x610`, 8 bytes:

```text
credencial:8 | operação:8 | fase:8 | request_id:16 | grant_id:24
```

- credenciais: `1=control`, `2=maintenance`;
- operações: `DISABLE_ASSIST`, `ENABLE_ASSIST`, `STATUS`;
- fases: `REQUEST` e `EXECUTE`.

O quadro acompanhante usa a primitiva da Fase 3 (sessão 16, contador 16, tag
HMAC truncada de 32 bits), com uma base de ID por credencial:

| Credencial | Base de autenticação | ID para `0x610` |
|---|---:|---:|
| control | `0x700` | `0x710` |
| maintenance | `0x720` | `0x730` |

A credencial é vinculada ao canal de autenticação e também declarada no
payload; o gateway exige que as duas coincidam. A tag cobre o payload inteiro,
portanto a declaração é autenticada. A identidade resulta da verificação
criptográfica com a chave daquela credencial, nunca do ground truth.

## 2. ECU sintética

Estados: `OPERATIONAL`, `MAINTENANCE`, `UNAVAILABLE`, `RECOVERING`.

| Transição | Origem | Destino | Significado |
|---|---|---|---|
| `enter_maintenance` | OPERATIONAL | MAINTENANCE | manutenção autorizada |
| `force_disable` | OPERATIONAL | UNAVAILABLE | A1 aceito sem controle de acesso |
| `exit_maintenance` | MAINTENANCE | RECOVERING | fim da manutenção autorizada |
| `begin_recovery/tick` | UNAVAILABLE | RECOVERING | timeout de indisponibilidade |
| `complete_recovery/tick` | RECOVERING | OPERATIONAL | recuperação concluída |
| `status` | qualquer | mesma | leitura sem transição |

Transições inválidas são rejeitadas e o estado é preservado. A assistência só
está disponível em `OPERATIONAL`. A recuperação é automática e temporizada
(1,5 s de indisponibilidade e 0,5 s de recuperação no cenário).

## 3. Política de acesso

Perfis:

| Perfil | Operações permitidas |
|---|---|
| control | `STATUS` |
| maintenance | `STATUS`, `DISABLE_ASSIST`, `ENABLE_ASSIST` |

Regras de estado:

| Operação | Perfil | Estados permitidos |
|---|---|---|
| `DISABLE_ASSIST` | maintenance | OPERATIONAL |
| `ENABLE_ASSIST` | maintenance | MAINTENANCE, UNAVAILABLE |
| `STATUS` | ambos | qualquer |

Deny-by-default: perfil ou operação ausente da tabela é negado. Autenticação
não concede autorização; a credencial de controle é válida e ainda assim não
pode desabilitar a assistência.

Fluxo em duas fases:

1. `REQUEST` autenticado e autorizado emite um `grant` com TTL de 0,5 s;
2. `EXECUTE` autenticado consome o grant e aplica a transição.

O grant é vinculado à credencial, à operação e ao estado no momento da
emissão; é de uso único e expira. `request_id` repetido é rejeitado. Um grant
emitido em `OPERATIONAL` não é aceito se o estado mudou antes da execução.

## 4. Ordem de verificação no gateway

```text
quadro de dados
  → decodifica payload
  → enfileira como pendente na credencial declarada
  → NADA é aplicado

quadro de autenticação
  → identifica a credencial pelo canal
  → verifica sessão, tamanho e tag sobre o payload pendente
  → exige credencial declarada == credencial do canal
  → política: perfil → operação → estado → grant/TTL/duplicata
  → somente então aplica a transição na ECU
```

Rejeições não alteram a ECU. Dados sem autenticação expiram e são registrados
como `authentication_timeout`.

## 5. Distinções registradas

| Conceito | Evidência no log |
|---|---|
| mensagem válida | payload decodificável; `diagnostic_request` |
| mensagem autenticada | `authenticated=true` na decisão |
| mensagem autorizada | `decision=granted/accepted` |
| operação permitida no estado | transição de estado válida |
| operação rejeitada | `rejection_reason` explícito |

Motivos de rejeição implementados: `unknown_credential`, `unknown_operation`,
`invalid_phase`, `missing_grant_id`, `invalid_authentication`,
`session_mismatch`, `authentication_timeout`, `credential_mismatch`,
`operation_not_permitted`, `state_not_allowed`, `duplicate_request`,
`unknown_grant`, `grant_already_used`, `grant_credential_mismatch`,
`grant_operation_mismatch`, `authorization_expired`, `invalid_transition`.

## 6. Estado, duplicatas e reinicialização

- contadores de frescor são independentes por credencial;
- grants são de uso único e limitados a 32 pendentes;
- `request_id` repetido por credencial é rejeitado;
- `reset()` limpa grants, duplicatas e devolve a ECU a `OPERATIONAL`;
- a sessão e as chaves são novas a cada execução; não há persistência entre
  processos.

## 7. Testes

`tests/test_ecu_diagnostic.py` cobre inicialização, transições válidas e
inválidas, preservação de estado após rejeição, operações legítimas, rejeição
sem autenticação, rejeição autenticada mas não autorizada, expiração de grant,
duplicata, uso único, grant desconhecido, invalidação por mudança de estado,
recuperação automática, separação entre credenciais, independência de ground
truth, ausência de segredos nos registros e integridade do protocolo.

## 8. Limitações

- o vínculo canal↔credencial é uma construção experimental; em SecOC real a
  identidade e o frescor são autenticados no próprio protocolo;
- tag de 32 bits é um compromisso de prova de conceito;
- não há troca, rotação ou revogação de chave;
- o estado da ECU é privilegiado e não é automaticamente observável por um IDS
  externo;
- o mecanismo não foi avaliado contra implementação automotiva comercial.
