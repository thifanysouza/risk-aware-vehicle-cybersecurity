# Análise estatística — Fase 8

## 1. Unidade e desenho

Unidade experimental: execução independente (n=10 por condição). O desenho é
em blocos: cada bloco contém M01–M06 em ordem aleatória reproduzível. Ticks e
mensagens não são tratados como observações independentes.

## 2. Estimativas por condição

Média, desvio-padrão amostral, mediana, IQR, mínimo e máximo estão em
`condition_summary.csv` e na Tabela 4 de `CONSOLIDATED_RESULTS.md`.

## 3. Contrastes

| Contraste | Diferença absoluta | IC95% absoluto | Redução relativa | IC95% relativo |
|---|---:|---|---:|---|
| M04 − M02 | −1,006 m | [−1,265; −0,724] | 31,2% | [23,5; 38,0] |
| M03 − M02 | −3,011 m | [−3,212; −2,797] | 95,5% | [93,3; 97,3] |
| M05 − M03 | +0,026 m | [−0,055; +0,116] | instável | instável |
| M06 − M01 | +0,007 m | [−0,050; +0,063] | instável | instável |

- IC95% por bootstrap de blocos (10.000 reamostragens, semente `20261125`);
- a redução relativa de M04 é a média das reduções por bloco, não a razão
  entre médias;
- para M05/M03 e M06/M01, o denominador (desvio de referência) é pequeno e a
  redução relativa é instável; a diferença absoluta é a leitura principal.

## 4. Tamanhos de efeito

- M04 vs M02: −1,006 m; d ≈ −2,8 (diferença média / DP combinado aproximado).
- M03 vs M02: −3,011 m; d ≈ −10,7.
- M05 vs M03: +0,026 m; d ≈ +0,2.
- M06 vs M01: +0,007 m; d ≈ +0,1.

Os tamanhos de efeito são descritivos; não há análise de poder prévia.

## 5. Incerteza e generalização

Dez blocos permitem estimar a variabilidade entre execuções, mas não sustentam
generalização definitiva para outras máquinas, mapas, seeds ou versões do
CARLA. Os intervalos refletem a campanha, não uma população.

## 6. Resultados exploratórios versus confirmatórios

As três repetições da Fase 7 (r01–r03) são exploratórias e não foram
combinadas com os 60 runs. A estimativa exploratória de 50% de redução não se
confirmou: a campanha ampliada produziu 31,2%. Esse contraste é registrado como
evidência da limitação de amostras pequenas.

## 7. Testes

As funções de redução relativa, contraste pareado, bootstrap e sumário têm
testes unitários (`tests/test_phase8_stats.py`). A análise é determinística com
a semente registrada.
