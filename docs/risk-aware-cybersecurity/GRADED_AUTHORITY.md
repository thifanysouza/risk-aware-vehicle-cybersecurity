# Autoridade graduada — Fase 7

Implementação: `experimental/mitigation/authority.py` e
`safety_constraints.py`.

## 1. Fórmula

```text
u_final = (1 - alpha) · u_nominal + alpha · u_shield
```

- `alpha_lateral` aplica-se ao steering;
- `alpha_longitudinal` aplica-se a throttle e brake;
- `u_nominal` é o comando recebido pelo caminho normal;
- `u_shield` é o comando de proteção (referência lateral ou frenagem TTC);
- sem resposta física ativa, `u_final = u_nominal` sem limitação de taxa.

## 2. Parâmetros

| Parâmetro | Valor |
|---|---:|
| autoridade lateral máxima | 0,80 |
| autoridade longitudinal máxima | 0,60 |
| subida | 4,0 /s |
| descida | 0,5 /s |
| limite de steering por tick | 0,15 |
| limite de throttle/brake por tick | 0,30 |
| persistência de ativação | 0,3 s |
| liberação por histerese | 1,0 s |

A autoridade máxima lateral de 0,8 deixa 20% do comando recebido; não elimina
totalmente uma atuação corrompida. O valor foi definido antes da campanha.

## 3. Validação independente

Após a mistura:

1. saturação de ranges;
2. exclusividade throttle/brake (o pedal de frenagem libera o acelerador);
3. limites de taxa em relação ao comando aplicado anterior;
4. verificação de valores finitos;
5. em falha, `FAIL_SAFE` com throttle 0 e brake 0,3.

A liberação imediata de um pedal é tratada como override de segurança e não
conta como violação de taxa. O fail-safe também é validado; se inválido,
mantém-se o comando anterior.

## 4. Transições e recuperação

- `alpha` sobe em ~0,2 s até o máximo e desce em ~1,6 s;
- histerese mantém a resposta ativa por 1,0 s após a evidência cessar;
- `reset()` zera autoridade, contadores, tempos e comando anterior;
- o estado é limitado ao processo/execução; não persiste entre runs.

## 5. Testes

Cobrem rampa, limites, endpoints da mistura, saturação, exclusividade,
limites de taxa, fail-safe, dados ausentes, referência perdida, reset,
determinismo e pass-through nominal.

## 6. Limitações

- a mistura linear não é prova de segurança;
- a autoridade limitada deixa resíduo do comando corrompido;
- a validação é local ao comando, não ao estado do veículo;
- a política não é certificada;
- a latência de ativação (≈0,5 s no replay) reduz a eficácia.
