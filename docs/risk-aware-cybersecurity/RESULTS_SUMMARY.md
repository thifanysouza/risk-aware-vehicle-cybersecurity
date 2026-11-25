# Resumo dos resultados — Fase 8

Campanha confirmatória: 60/60 execuções válidas (10 blocos × M01–M06).
Código de mitigação `2f669da`; protocolo e campanha `4d9b44e`.

## Métrica primária

Desvio lateral máximo em relação à média das trajetórias M01 da campanha, em
metros, alinhado por tick.

| Condição | Desvio (m) | Yaw final (°) | Intervenção |
|---|---:|---:|---|
| M01 nominal | 0,10 ± 0,06 | −2,58 ± 0,33 | — |
| M02 replay+IDS | 3,16 ± 0,38 | 18,77 ± 2,35 | — |
| M03 replay+auth | 0,15 ± 0,12 | −2,24 ± 0,73 | — |
| M04 replay+risco | 2,15 ± 0,34 | 10,39 ± 2,03 | lateral, 24 ticks |
| M05 auth+risco | 0,17 ± 0,12 | −2,36 ± 0,76 | nenhuma |
| M06 legítimo+risco | 0,11 ± 0,07 | −2,41 ± 0,49 | nenhuma |

## Contrastes

| Contraste | Absoluto (m) | Relativo | IC95% absoluto |
|---|---:|---:|---|
| M04 − M02 | −1,006 | 31,2% | [−1,265; −0,724] |
| M03 − M02 | −3,011 | 95,5% | [−3,212; −2,797] |
| M05 − M03 | +0,026 | instável | [−0,055; +0,116] |
| M06 − M01 | +0,007 | instável | [−0,050; +0,063] |

## Mensagens principais

1. A prevenção protocolar é forte: autenticação, controle de acesso e admissão
   bloqueiam os eventos avaliados e preservam operações legítimas.
2. O IDS detecta os eventos observáveis, mas com falsos positivos e sem
   especificidade de intenção.
3. A mitigação lateral por risco reduz o desvio em 31,2%, de forma parcial e
   inferior à autenticação.
4. A mitigação integrada não acrescenta benefício físico quando a autenticação
   já bloqueia o replay.
5. A operação legítima com mitigação não sofre intervenções físicas.

Limitações: 10 blocos; CARLA não determinístico; `vcan` virtual; componentes
sintéticos; referência de curvatura operacional apenas no executor fechado.
