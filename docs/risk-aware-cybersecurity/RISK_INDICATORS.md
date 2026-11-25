# Indicadores de risco — Fase 6

Implementação: `experimental/risk/indicators.py` e `monitor.py`.
Referências e adaptações: `RAIL_ADAPTATION.md`.

Todos os indicadores são normalizados em `[0,1]`. Valores maiores indicam maior
preocupação. Nenhum valor é tratado como probabilidade calibrada.

## 1. rCAN — evidências CAN

### Definição

```text
rCAN = 1 - exp(-W / 2)
```

`W` é a soma dos pesos das evidências deduplicadas na janela causal de 1,0 s.
Chaves repetidas não são contadas duas vezes. A janela só usa eventos com
instante menor ou igual ao instante avaliado.

### Evidências e pesos

| Família | Peso | Exemplos |
|---|---:|---|
| IDS | 0,5 | alerta do IDS congelado em canal de controle |
| Estrutura | 0,7 | ID desconhecido, DLC inválido, payload indecifrável |
| Autenticação | 0,8 | MAC inválido, sessão, frescor, timeout, ambiguidade |
| Política | 0,6 | operação não permitida, estado inválido, grant expirado |

Não são evidências: `quota_exceeded`, `no_capacity`, `duplicate_request`,
`no_active_session`, `awaiting_authentication` e decisões aceitas. Rejeição não
é sinônimo de ataque.

### Duas perspectivas

- **comum**: apenas alertas do IDS e anomalias estruturais;
- **enriquecida**: acrescenta falhas de autenticação e violações de política;
- o índice usa a perspectiva enriquecida quando há telemetria defensiva na
  execução; caso contrário, usa a comum; `rcan_basis` registra a escolha.

### Filtro de canal de serviço

O IDS congelado foi calibrado em `0x600–0x60D` e trata `0x610`/`0x611` como IDs
desconhecidos. Para não transformar a existência de um canal legítimo em
evidência de intrusão, alertas de ID desconhecido nesses canais configurados
são registrados na família `ids_service` e excluídos da variante filtrada.
As variantes **raw** (`rcan_common_raw`, `rcan_enriched_raw`) mantêm esses
alertas e são reportadas para transparência. Essa é uma decisão de projeto,
não um ajuste do IDS.

### Limitações

- o IDS produz falsos positivos de timing em execuções legítimas (observados em
  E05, E06, E11 e E12);
- alertas de ID desconhecido em canal de serviço não distinguem Sybil de
  tráfego legítimo;
- a janela e a escala (`2,0`) são escolhas experimentais; a sensibilidade não
  foi otimizada;
- rCAN mede evidência, não intenção nem comprometimento.

## 2. rDEADLINE — idade de informações periódicas

### Definição

Para cada fluxo periódico do DBC:

```text
idade = t - último instante de aceitação
r_fluxo = clamp((idade - P) / (P · (f - 1)), 0, 1)
rDEADLINE = max(r_fluxo)
```

com `P` = período DBC e `f = 3` (deadline em três períodos). O indicador usa a
última mensagem **aceita**, não a última recebida; as duas idades são
registradas na evidência.

Fluxos: THROTTLE, BRAKE, STEER (100 ms), REVERSE, HAND_BRAKE, GEAR (200 ms) e
MANUAL_TRANSMISSION (500 ms). Mensagens orientadas a evento (DOORS,
GENERAL_LIGHTS) não recebem deadline periódico.

### Disponibilidade

Indisponível antes da primeira aceitação de um fluxo. É o indicador com menor
cobertura no início da execução. Não é aplicado a estados internos da ECU ou do
gerenciador de sessões, que não são observáveis operacionalmente.

### Limitações

- todas as 51 execuções oficiais têm fluxos periódicos sem lacunas; rDEADLINE
  permaneceu zero e não foi exercitado pelos dados reais;
- a validação é feita por testes sintéticos com lacunas injetadas;
- atrasos de fila e deadlines de aplicação não são modelados.

## 3. rCURV — curvatura planejada versus executada

### Definição

```text
κ_obs = ω_z / v                      (rad/s ÷ m/s = 1/m)
κ_ref = k · steer_pretendido         (k = 0,3358 1/m por unidade de steer)
rCURV = σ(6 · (|κ_ref - κ_obs| / 0,08 - 0,5))
```

- `ω_z` é o gyroscópio da IMU (rad/s);
- `v` é a velocidade do estado do veículo (m/s);
- a referência é o steering pretendido pelo controlador experimental;
- `0,08 1/m` corresponde a uma diferença de raio de 12,5 m (cerca de 0,24
  unidades de steering);
- a referência só é usada após 0,3 s de estabilidade (sem mudança de steer);
- com `v < 0,5 m/s`, o indicador fica indisponível.

### Hipótese de referência

`intended_control` é ground truth experimental. Usá-lo como referência supõe
que o planejador do veículo possui uma referência confiável independente do
quadro CAN avaliado. A hipótese é explicitada em cada snapshot
(`reference_privileged=true`) e o indicador é apresentado como adaptação; em
uma implantação real, a referência precisaria de fonte própria e confiável.

### Limitações

- depende da referência privilegiada;
- o gate de estabilidade reduz a cobertura em curvas com mudança frequente;
- o modelo linear `κ = k·steer` ignora dinâmica de pneus e substerço;
- baixa velocidade torna a estimativa indisponível, não zero.

## 4. rTTC — margem temporal até obstáculo

### Definição

```text
TTC = d / max(0, -v_radar)
rTTC = exp(-TTC / 2,0)
```

Filtro de detecções: profundidade ≥ 0,5 m; `|azimute| ≤ 0,35 rad`;
deslocamento lateral `|d·tan(azimute)| ≤ 1,5 m`; velocidade de fechamento
≥ 0,5 m/s. Usa-se a detecção com menor TTC.

- radar presente sem detecção em rota e em aproximação: `rTTC = 0` e
  disponibilidade verdadeira (“sem obstáculo na observação”);
- radar ausente: indisponível;
- TTC nunca é codificado como zero para representar dado ausente.

### Limitações

- o radar do CARLA detecta geometria de cena, não obstáculos classificados;
- não há cenário complementar com veículo líder; a validação usa a aproximação
  legítima a geometria estática em S01/S02;
- TTC é uma medida física de proximidade, não de intrusão; valores altos
  ocorrem em operação legítima.

## 5. rOOD — adiado

A infraestrutura não possui LiDAR nem base caracterizada para estimar
deslocamento distribucional comparável à Eq. 4 do RAIL. Nenhuma heurística
substituta foi implementada. O indicador permanece indisponível e a lacuna é
registrada.

## 6. Índices

```text
R_cyber      = 1 - (1 - w_CAN·rCAN) · (1 - w_DL·rDEADLINE)
R_physical   = 1 - (1 - w_CURV·rCURV) · (1 - w_TTC·rTTC)
R_integrated = 1 - (1 - R_cyber) · (1 - R_physical)
```

- pesos unitários como referência;
- termos indisponíveis são omitidos, nunca substituídos por zero;
- cobertura registra quantos dos quatro indicadores estão disponíveis;
- índices com cobertura parcial são identificados como parciais;
- índices com coberturas diferentes não são comparados como equivalentes;
- a fusão não implica independência estatística das evidências.

## 7. Observações de qualidade de dados

- nos logs da Fase 2, o campo `gyroscope.unit` está rotulado como `degree/s`,
  mas os valores são rad/s (verificados contra `angular_velocity` do CARLA:
  0,0081 rad/s ≈ 0,46 graus/s). Os dados brutos não foram alterados; a análise
  usa os valores como rad/s e registra a inconsistência;
- os logs das Fases 3–5 rotulam corretamente `rad/s`;
- a referência de curvatura e o estado físico são ground truth experimental,
  não observações de uma ECU real.
