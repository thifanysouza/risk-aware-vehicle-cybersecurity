# Comparação final com o baseline — Fase 8

## 1. Linha de base

| Referência | Definição | Evidência |
|---|---|---|
| Baseline Original | repositório antes de B1–B4 | Fase 1 |
| Baseline Corrigido | `f14678d`, apenas correções funcionais | 31 testes |
| Fase 2 | `4045598`, instrumentação | 46 testes; S01/S02 |
| Fases 3–5 | replay, A1, A2 | 51 execuções oficiais |
| Fase 6 | avaliação de risco offline | 51 execuções |
| Fase 7/8 | mitigação e campanha ampliada | 21 + 60 execuções |

## 2. Defesas específicas versus baseline

| Categoria | Sem defesa | Defesa específica | Efeito |
|---|---|---|---|
| Replay | E02: 6/6 aceitos, desvio ~3,2 m | E04: 18/18 bloqueados, desvio ~0,12–0,25 m | prevenção forte |
| A1 | E07/E08: 75% disponível, 1 alteração indevida | E09: 100%, 18/18 rejeitadas | prevenção forte |
| A2 | E13/E14: 50% atendimento legítimo | E15: 100%, 6/6 Sybil rejeitadas | prevenção forte |
| Demanda legítima | — | E17: 8/12 atendidas, 0 falso bloqueio | política explícita |

## 3. Mitigação versus defesas específicas

| Estratégia | Desvio máx. (m) | Conclusão |
|---|---:|---|
| Sem defesa (M02) | 3,16 | replay efetivo |
| Autenticação (M03) | 0,15 | melhor resultado físico |
| Mitigação por risco (M04) | 2,15 | redução parcial de 31,2% |
| Autenticação + risco (M05) | 0,17 | sem benefício adicional |
| Legítimo + risco (M06) | 0,11 | sem intervenção |
| Nominal (M01) | 0,10 | referência |

A mitigação baseada em risco **não** supera a defesa protocolar. Ela é útil
quando a prevenção específica está ausente e existe referência operacional.

## 4. Custo

| Mecanismo | Custo por tick | Observação |
|---|---:|---|
| IDS temporal | incluído no monitor | monitor: 33–40 µs no replay E01–E05; 28–40 µs nas médias das 51 execuções |
| Autenticação | 32–64 µs | 376 quadros/3.008 B |
| Controle de acesso | 33–42 µs | 1–4 quadros extras |
| Admissão de sessões | 36–43 µs | 2–12 quadros |
| Gerenciador de resposta | 6,5 µs média / 8,6 µs P95 | 8.160 atualizações |

## 5. Não comparações

As campanhas das Fases 3–5 usam cenários e infraestrutura diferentes da
campanha M; não há comparação quantitativa direta entre elas. As diferenças de
cenário, número de repetições e não determinismo são declaradas.
