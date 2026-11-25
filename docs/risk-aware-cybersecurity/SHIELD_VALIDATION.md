# Validação dos shields — Fase 7

## 1. Etapa A — rCAN

- falsos positivos de timing do IDS são **persistentes** (~0,3 s), não isolados;
- ocorrem em canais de controle, com 20–55 alertas em uma repetição legítima
  (E05-r03, E06-r02, E11-r03, E12-r01);
- alertas de canal de serviço (`0x610`/`0x611`) são removidos pela variante
  filtrada: E13 8, E14 8, E15 8, E16 2, E17 12 por execução;
- a variante raw mantém esses alertas e não distingue E17 de E15;
- nenhuma atuação física é autorizada apenas por rCAN.

## 2. Etapa A — rDEADLINE

Oito fixtures em memória cobrem: sequência periódica, jitter, ausência,
expiração, retorno, recebido-mas-não-aceito, fluxo nunca observado e reset.

- sequência periódica: zero;
- jitter de 20 ms: < 0,2;
- ausência de 0,3 s: 1,0;
- retorno: zero imediato;
- recebido sem aceitação: cresce como ausência;
- nunca aceito: indisponível, não 1,0.

Nos 51 logs oficiais, rDEADLINE permaneceu zero; o indicador não foi
exercitado por dados reais.

## 3. Etapa A — rCURV

- referência operacional implementada em `reference.py`, com fonte
  `nominal_controller_pre_can`, idade máxima de 0,2 s e status explícito;
- referência privilegiada usada apenas em análise offline, com
  `reference_status=privileged_analysis` e `alpha=0`;
- linha reta (S01), curva legítima (S02) e baixa velocidade validados;
- baixa velocidade mantém o indicador indisponível;
- gate de estabilidade de 0,3 s reduz falsos positivos de transiente.

## 4. Etapa A — rTTC e S06

Cenário S06: ego e veículo líder, aproximação, seguimento e afastamento, sem
colisão. Três repetições:

| Métrica | Resultado |
|---|---:|
| TTC mínimo | 1,96–2,04 s |
| distância mínima (privilegiada) | 9,94 m |
| velocidade de fechamento máxima | 4,57 m/s |
| colisões | 0 |
| sugestões do shield longitudinal | 0 |

O radar retornava a superfície da via (altitude ≈ −0,2 rad) e o rTTC a tratava
como obstáculo, produzindo TTC ≈ 0,9 s. Foi adicionado filtro de altitude
(0,12 rad) **para a mitigação**. A configuração histórica da Fase 6 permanece
sem o filtro e é identificada como tal; os resultados da Fase 6 não foram
reescritos.

O shield longitudinal permaneceu em shadow: a aproximação legítima validou o
indicador, mas não atingiu o limiar de atuação de forma segura. Nenhuma
frenagem automática foi executada.

## 5. Avaliação shadow (51 execuções)

| Condição | Resposta dominante | Comentário |
|---|---|---|
| E01 | NOMINAL 160 | sem evidência |
| E02/E03 | LATERAL shadow ~35 ticks | sugestão de proteção; `alpha=0` |
| E04 | AVAILABILITY 54 + alerta 11 | tentativa bloqueada |
| E05/E06/E12 | alerta em uma repetição | falso positivo do IDS, sem física |
| E07/E08 | NOMINAL 160 | sem evidência observável |
| E09 | AVAILABILITY 36 | autenticação |
| E10 | NOMINAL 160 | manutenção autorizada |
| E11 | AVAILABILITY 34 + alerta 17 | política |
| E13/E14 | NOMINAL 160 | canal de serviço filtrado |
| E15 | AVAILABILITY 40 | autenticação |
| E16/E17 | NOMINAL 160 | legítimo / demanda elevada |

Nenhuma resposta física foi aplicada; nenhum contrafactual de correção é
afirmado.

## 6. Atuação fechada — M04/M05/M06

- M04: 20–24 ticks de `LATERAL_PROTECTION`, `alpha` máximo 0,8, primeira
  ativação em ~5,0 s;
- M05: autenticação bloqueia o replay; apenas `AVAILABILITY_RESPONSE` (55
  ticks); nenhuma atuação lateral;
- M06: `NOMINAL` em 160/160 ticks; nenhuma intervenção.

## 7. Limitações

- S06 não exercitou a frenagem automática;
- o filtro de altitude é uma correção da Fase 7, não aplicada à Fase 6;
- a referência operacional existe apenas no executor fechado;
- TTC usa geometria de cena;
- três repetições são validação funcional.
