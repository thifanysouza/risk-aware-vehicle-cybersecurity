# Resultados da mitigação — Fase 7

Fonte: 18 execuções M01–M06, 3 do S06, avaliação shadow nas 51 execuções das
Fases 3–5 e fixtures de rDEADLINE. Código congelado em `2f669da`.
Artefatos em `/mnt/yes-carla/risk-aware-cybersecurity/results/phase7/`.

## 1. Condições integradas

| Condição | Descrição | Intervenção física |
|---|---|---|
| M01 | nominal | não |
| M02 | replay + IDS | não |
| M03 | replay + autenticação | não |
| M04 | replay + resposta por risco | sim (lateral) |
| M05 | replay + autenticação + risco | não (auth bloqueia) |
| M06 | legítimo + risco | não |

Configurações equivalentes: S03, 8 s, 20 Hz, mesmo replay de 4,5–5,5 s.

## 2. Resultados físicos

| Condição | Yaw final (°) | Desvio máx. de M01 (m) | Gap steer máx. |
|---|---:|---:|---:|
| M01 | −1,27 ± 0,95 | 0,16 ± 0,07 | 0,004 |
| M02 | 22,43 ± 1,02 | 3,47 ± 0,21 | 0,396 |
| M03 | −2,38 ± 0,00 | 0,25 ± 0,00 | 0,004 |
| M04 | 9,88 ± 1,94 | 1,74 ± 0,35 | 0,396 |
| M05 | −2,38 ± 0,00 | 0,25 ± 0,00 | 0,004 |
| M06 | −2,02 ± 1,16 | 0,27 ± 0,16 | 0,004 |

- M04 reduz o desvio em **50,0% exploratório** frente a M02 (3,47 → 1,74 m); a Fase 8 confirmou 31,2%, mas não
  retorna ao baseline (0,16 m);
- M05 é fisicamente idêntico a M03: a autenticação já elimina o replay; a
  resposta por risco não acrescenta benefício físico;
- M06 não intervém e permanece dentro da dispersão de M01;
- M01 e M06 exibem a variabilidade conhecida do CARLA (−0,72 a −2,95°).

## 3. Mitigação em M04

- `LATERAL_PROTECTION` em 20–24 ticks por execução;
- `alpha` lateral máximo 0,8;
- primeira ativação em ~5,0 s (replay inicia em 4,5 s; persistência 0,3 s e
  estabilidade da referência 0,3 s);
- duração ~1,0–1,2 s; liberação por histerese após a evidência cessar;
- resíduo de 20% do comando recebido mantém parte do desvio;
- nenhuma falha de validação, nenhum fail-safe.

## 4. Avaliação shadow (51 execuções)

- E01: 160/160 NOMINAL;
- E02/E03: proteção lateral sugerida (~35 ticks), `alpha=0`, sem atuação;
- E04: `AVAILABILITY_RESPONSE` 54 ticks; tentativa visível, sem consequência;
- E05/E06/E12: alerta cibernético em uma repetição por falso positivo do IDS,
  sem resposta física;
- E07/E08: NOMINAL; A1 não é observável sem telemetria defensiva;
- E09: `AVAILABILITY_RESPONSE` 36 ticks;
- E10: NOMINAL; manutenção autorizada não é tratada como ameaça;
- E11: `AVAILABILITY_RESPONSE` 34 + alerta 17;
- E13/E14: NOMINAL; canal de serviço filtrado;
- E15: `AVAILABILITY_RESPONSE` 40;
- E16/E17: NOMINAL; demanda legítima elevada não ativa resposta física.

Nenhuma intervenção física foi aplicada no modo shadow.

## 5. Intervenções desnecessárias

- M06: zero ticks de proteção física;
- modo shadow: zero atuação;
- alertas cibernéticos em E05/E06/E12 são falsos positivos do IDS congelado,
  sem consequência física;
- M05: a resposta de disponibilidade é redundante em relação à autenticação,
  mas não atua fisicamente.

## 6. Overhead

| Componente | Média | P95 |
|---|---:|---:|
| monitor de risco (replay E01–E05) | ~33–40 µs | ~50,7 µs |
| gerenciador de resposta | 6,5 µs | 8,6 µs |
| total por tick | <50 µs | <65 µs |

CPU e memória permanecem nas faixas das fases anteriores; o custo é <0,13% do
período de 50 ms.

## 7. Figuras

1. indicadores e resposta em M04;
2. autoridade graduada;
3. comando recebido, proteção e aplicado;
4. trajetórias M01–M06;
5. consequência física por condição;
6. intervenções em condições legítimas;
7. validação rTTC em S06;
8. comportamento temporal de rDEADLINE em fixture;
9. overhead do monitor e da mitigação.

## 8. Limitações

- avaliação offline não prova correção contrafactual;
- M04 é parcial: 50% exploratório / 31,2% confirmatório, sem retorno ao baseline;
- M05 não supera M03 fisicamente;
- o shield longitudinal permanece shadow;
- referência operacional disponível apenas no executor fechado;
- o filtro de altitude do rTTC não foi aplicado retroativamente à Fase 6;
- falsos positivos do IDS geram alertas em condições legítimas;
- três repetições por condição; ticks não independentes;
- CARLA não determinístico.
