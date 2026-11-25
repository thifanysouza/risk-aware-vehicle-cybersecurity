# Arquitetura de resposta ao risco — Fase 7

Implementação: `experimental/mitigation/`, `reproduction/phase7/`.
Política: `RESPONSE_POLICY.md`. Autoridade: `GRADED_AUTHORITY.md`.
Validação: `SHIELD_VALIDATION.md`. Resultados: `MITIGATION_RESULTS.md`.

## 1. Componentes

| Módulo | Responsabilidade |
|---|---|
| `reference.py` | referência nominal do planejador, status operacional/privilegiado/indisponível |
| `policies.py` | respostas, limiares e prioridade determinística |
| `authority.py` | autoridade graduada, rampas, limites e mistura linear |
| `shields.py` | comandos propostos de proteção lateral e longitudinal |
| `safety_constraints.py` | saturação, exclusividade de pedais, limites de taxa, validação e fail-safe |
| `response_manager.py` | estado, persistência, histerese, seleção e saída auditável |
| `reproduction/phase7/` | análise rCAN, avaliação shadow, S06, corrida M01–M06, análise e figuras |

## 2. Entradas do gerenciador

- indicadores individuais (`rCAN`, `rDEADLINE`, `rCURV`, `rTTC`);
- cobertura e disponibilidade;
- evidências por família (IDS, estrutura, autenticação, política, canal de serviço);
- status da referência de curvatura;
- comando nominal recebido e comando aplicado anterior;
- estado das defesas específicas (autenticação, IDS, sessões, manutenção autorizada).

Não entram: identificador da condição, rótulo de ataque, instante programado,
estado interno privilegiado, trajetória futura ou índice integrado como gatilho.

## 3. Fluxo por tick

```text
observações CAN/sensores até t
  → RiskMonitor (indicadores, cobertura, evidências)
  → ResponseManager (persistência, seleção, autoridade, shield)
  → SafetyConstraints (rate limit, exclusividade, validação independente)
  → comando aplicado (ou pass-through quando não há resposta física)
  → log: resposta, razão, autoridade, comando, qualidade
```

Sem resposta física ativa, o comando nominal é repassado **sem** limitação de
taxa, preservando o comportamento baseline. A camada de mitigação só altera o
comando quando `alpha > 0` ou em fail-safe.

## 4. Modos de operação

- **offline/shadow**: indicadores históricos; referência privilegiada;
  respostas físicas sugeridas com `alpha = 0`; nenhuma atuação;
- **fechado (simulador)**: referência operacional do planejador; atuação
  limitada ao CARLA; sem interface física.

## 5. Segurança

- validação independente do comando resultante;
- saturação em `[-1,1]`/`[0,1]`;
- exclusividade throttle/brake;
- limites de taxa (steer 0,15, throttle/brake 0,30 por tick);
- fail-safe experimental (throttle 0, brake 0,3) em comando inválido;
- limite de autoridade e rampas;
- nenhuma intervenção por rCAN isolado ou pelo índice integrado;
- nenhuma atuação em `vcan0` físico, veículo real ou GUI.

## 6. Custos

Monitor: 33–40 µs por tick no replay E01–E05; 28–40 µs nas médias por condição das 51 execuções (agregado 31,4 µs). Gerenciador: ~6,5 µs de média e ~8,6 µs
de P95 em 8.160 atualizações. Total abaixo de 0,1% do período de 50 ms.

## 7. Limitações

- política determinística, não aprendida; não é reprodução integral do RAIL;
- autoridade linear não garante segurança por si só;
- referência operacional só existe no executor fechado;
- avaliação offline não permite afirmação contrafactual de correção;
- fail-safe é experimental, não certificado.
