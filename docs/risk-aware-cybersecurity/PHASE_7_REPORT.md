# Relatório da Fase 7 — Risk-Aware Mitigation e Graded Authority

Data de conclusão: 25/11/2026.
Código congelado: `2f669da` (árvore limpa para o código; alterações locais
preexistentes preservadas).
Documentos: `RISK_RESPONSE_ARCHITECTURE.md`, `RESPONSE_POLICY.md`,
`GRADED_AUTHORITY.md`, `SHIELD_VALIDATION.md`, `MITIGATION_RESULTS.md`.

## 1. Objetivo

Selecionar respostas proporcionais às evidências observáveis, preservando a
operação nominal quando não há justificativa, e comparar a mitigação baseada em
risco com as defesas protocolares das Fases 3–5.

## 2. Arquitetura

Monitor causal da Fase 6 → `ResponseManager` (persistência, histerese,
seleção) → autoridade graduada → `SafetyConstraints` (saturação, pedais,
taxas, validação) → comando final. Sem resposta física, o comando nominal é
repassado sem alteração. O índice integrado não seleciona ações.

## 3. Política

Prioridade: `FAIL_SAFE` > `LATERAL_PROTECTION` > `LONGITUDINAL_PROTECTION` >
`AVAILABILITY_RESPONSE` > `CYBER_ALERT` > `NOMINAL`. Limiares: rCAN 0,3,
rCURV 0,5, rTTC 0,6, rDEADLINE 0,5; persistência 0,3 s; liberação 1,0 s.
rTTC só atua se o mecanismo longitudinal estiver habilitado.

## 4. Mecanismos

| Mecanismo | Estado |
|---|---|
| alerta cibernético | implementado, sem atuação |
| resposta de disponibilidade | implementada como coordenação lógica |
| proteção lateral | implementada e atuante em M04 |
| proteção longitudinal | implementada, **shadow** (S06 não atingiu limiar seguro) |
| fail-safe | implementado e validado |
| autoridade graduada | implementada (0,8 lateral; 0,6 longitudinal) |

## 5. Validações complementares

- **rCAN**: falsos positivos persistentes do IDS em canais de controle;
  filtro de canais de serviço remove 2–12 alertas por execução e evita que E17
  seja confundido com ataque; variantes raw/common/enriched documentadas.
- **rDEADLINE**: oito fixtures (periódico, jitter, ausência, expiração,
  retorno, recebido-não-aceito, nunca observado, reset); zero nos 51 logs.
- **rCURV**: referência operacional do planejador; status explícito;
  offline privilegiado permanece shadow; linha reta, curva e baixa velocidade
  validados.
- **rTTC**: S06 com veículo líder, TTC mínimo 1,96–2,04 s, gap mínimo 9,94 m,
  zero colisões; filtro de altitude 0,12 rad remove retornos da via.

## 6. Resultados offline

51 execuções em shadow: E02/E03 sugerem proteção lateral (~35 ticks) com
`alpha=0`; E04/E09/E11/E15 usam resposta de disponibilidade; E07/E08, E10,
E13/E14, E16/E17 permanecem nominais; E05/E06/E12 geram alertas por falsos
positivos do IDS. Nenhuma intervenção física.

## 7. Resultados integrados

| Condição | Desvio máx. de M01 | Comparação |
|---|---:|---|
| M01 | 0,16 m | baseline |
| M02 | 3,47 m | replay efetivo |
| M03 | 0,25 m | autenticação elimina o replay |
| M04 | 1,74 m | **50,0% de redução exploratória** vs M02 (não confirmada; Fase 8: 31,2%) |
| M05 | 0,25 m | igual a M03; sem benefício adicional |
| M06 | 0,27 m | sem intervenção |

M04 atua por 20–24 ticks, com autoridade máxima 0,8, primeira ativação em
~5,0 s. A mitigação é parcial: o resíduo de 20% e a latência de ~0,5 s mantêm
desvio acima do baseline.

## 8. Comparação com defesas específicas

- a autenticação (M03) é mais eficaz que a resposta por risco isolada (M04);
- a combinação (M05) não supera M03 fisicamente;
- a resposta por risco é útil quando não há defesa específica e existe
  referência operacional, reduzindo o desvio à metade;
- a resposta de disponibilidade complementa, mas não substitui, as defesas das
  Fases 4–5.

## 9. Intervenções desnecessárias e overhead

- M06: zero intervenções físicas;
- shadow: zero atuação;
- alertas cibernéticos legítimos: 4 runs com FP do IDS, sem física;
- gerenciador: 6,5 µs de média, 8,6 µs P95;
- monitor: 33–40 µs por tick no replay E01–E05; 28–40 µs nas médias por condição das 51 execuções (agregado 31,4 µs).

## 10. Testes

**168 testes, 168 PASS, 0 FAIL, 0 SKIP.**
33 novos: 25 de mitigação/autoridade/segurança e 8 de fixtures de deadline.

## 11. Limitações

- política determinística, não aprendida; não é o RAIL integral;
- autoridade linear não garante segurança;
- mitigação parcial (50% exploratório; 31,2% confirmatório) e latência de ativação;
- proteção longitudinal em shadow;
- referência operacional só no executor fechado;
- filtro de altitude não retroagiu à Fase 6;
- falsos positivos do IDS;
- três repetições; CARLA não determinístico;
- fail-safe experimental, não certificado.

## 12. Prontidão para a Fase 8

Parcial. A arquitetura, a política e a autoridade estão implementadas e
testadas; a mitigação lateral demonstrou benefício parcial e a longitudinal
permanece shadow. A Fase 8 pode comparar cenários, mas deve: manter o shield
longitudinal em shadow até validação segura; não usar o índice integrado como
gatilho; separar evidência de ameaça de consequência física; e não apresentar a
mitigação como superior às defesas específicas.

A Fase 8 não foi iniciada.
