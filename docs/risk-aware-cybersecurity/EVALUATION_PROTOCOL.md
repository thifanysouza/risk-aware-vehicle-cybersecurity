# Protocolo de avaliação consolidada — Fase 8

Congelado em 25/11/2026, antes da campanha ampliada.
Código de mitigação: `2f669da`. Auditoria: `results/phase8/provenance/provenance_audit.json`.

## 1. Perguntas e métricas

| Pergunta | Métricas principais |
|---|---|
| Q1 detecção | TP, TN, FP, FN, precision, recall, F1, FPR, latência; somente onde há observabilidade |
| Q2 prevenção | replay aceito/rejeitado, disponibilidade funcional, atendimento legítimo, recuperação |
| Q3 risco | rCAN, rCURV, rTTC, rDEADLINE, cobertura, falsos positivos persistentes |
| Q4 mitigação | desvio lateral máximo/medio, yaw, autoridade, ativações |
| Q5 complementaridade | contrastes M05–M03, M06–M01, intervenções desnecessárias |

## 2. Métrica primária

**Desvio lateral máximo** em relação à trajetória legítima de referência,
em metros, no plano horizontal CARLA `x/y`, alinhado por índice de tick
(160 ticks, 0,05 s), janela 0–8 s.

Referência: média das trajetórias M01 da **nova campanha** (10 blocos), por
tick. É independente das condições protegidas e não é entrada operacional da
mitigação. M01 tem desvio não nulo porque cada execução difere da média por
não determinismo do CARLA; esse valor é a linha de base de ruído.

Métricas secundárias: desvio médio, erro lateral acumulado (soma das
distâncias por tick), yaw final, diferença de orientação, gap de steering,
velocidade, aceleração, eventos de segurança.

## 3. Campanha

- 10 blocos × 6 condições = **60 execuções**;
- cada bloco contém M01–M06 em ordem aleatória reproduzível;
- semente de ordem do bloco: `20261125 + block_id`;
- seed do cenário: `20261124` (fixa na configuração);
- repetição usada no executor: `100 + block_id` (r101–r110), separando das
  três repetições exploratórias r01–r03;
- código congelado antes da campanha; hash registrado em cada manifesto de
  campanha;
- configurações S03/S03_replay/calibração inalteradas;
- proteção longitudinal desabilitada; índice integrado não atua.

## 4. Validade de execução

Válida se: `status=complete`; `SHA256SUMS` íntegro; 160 ticks; 160
`vehicle_state`, `received_control`, `control_applied`; sensores GNSS/IMU/radar
sem `sensor_missing`; condição e hashes de configuração correspondentes;
replay/autenticação/IDS/mitigação conforme a condição; para M04–M06, 160
eventos `risk_mitigation` e referência operacional nas janelas com rCURV;
duração de parede entre 5 e 30 s; run_id único.

Execução inválida por falha técnica é preservada e substituída por uma nova
execução identificada. Resultado desfavorável não invalida a execução.

## 5. Análise estatística

- unidade: execução independente (n=10 por condição);
- média, desvio-padrão, mediana, IQR, mínimo e máximo;
- contrastes pareados por bloco: M04–M02, M03–M02, M05–M03, M06–M01;
- diferença absoluta em metros e redução relativa por bloco:
  `100 × (ref − protegido) / ref`;
- IC95% por bootstrap preservando blocos (10.000 reamostragens, semente
  `20261125`); sem testes de hipótese em excesso;
- resultados exploratórios r01–r03 são reportados à parte e não combinados
  com a campanha ampliada.

## 6. Comparações entre campanhas

As Fases 3–5 são usadas como evidência funcional das defesas específicas, não
como réplicas da campanha M. Diferenças de cenário, infraestrutura e número de
repetições são declaradas; não há comparação quantitativa direta entre
campanhas distintas.

## 7. Exclusões

Não são excluídas execuções por: mitigação ineficaz, desvio alto, falso
positivo do IDS, ausência de intervenção ou resultado contrário à hipótese.
Somente falhas técnicas previstas na seção 4 geram substituição.

## 8. Congelamento

- HEAD no momento do congelamento: registrado em `PHASE_8_REPORT.md`;
- hashes de código, configuração, DBC, calibração e dependências em
  `provenance/`;
- alterações locais preexistentes preservadas e documentadas;
- nenhuma alteração em mecanismos defensivos, thresholds, autoridade ou IDS.
