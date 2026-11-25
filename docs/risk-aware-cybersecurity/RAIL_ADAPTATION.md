# Adaptação do RAIL ao Yes, CARLA CAN — Fase 6

## 1. Referências consultadas

| Referência | Versão / identificação | Uso |
|---|---|---|
| RAIL, USENIX VehicleSec 2026 | página oficial consultada em 25/11/2026 | metodologia, IRI e cue set |
| RAIL, repositório GitHub | branch `main`, `scripts/utils/iri_calculator.py`, SHA-256 `1fe98bee85519f71b67b340c3b2597b94ec93fe01bc8b5d8f32f651ebf9252e1` | equações exatas |
| RAIL, preprint | `arxiv.org/html/2601.11781v1` | descrição metodológica |
| SoK | `arxiv.org/html/2510.02960v5` | taxonomia I4/A1/A2, DI2/DI4/DI1 |

Cópia do arquivo de referência em
`/mnt/yes-carla/risk-aware-cybersecurity/references/rail/iri_calculator.py`.

O RAIL **não** é dependência do projeto; nenhum código foi instalado. As
fórmulas foram reimplementadas em Python 3.9.25 sem NumPy no caminho de
execução.

## 2. Equações reproduzidas do RAIL

No `iri_calculator.py`, o IRI é:

```text
Eq.(1)  IRI_t = 1 - Π_i (1 - w_i · r_i)
Eq.(2)  r_CURV = σ(6 · (|κ_plan - κ_exec| / κ_max - 0.5))
Eq.(3)  r_TTC  = exp(-d_t / (τ_TTC · max(v_t, ε)))
Eq.(4)  r_OOD  = σ((√MD - μ_m) / δ_m)
```

com `σ(x)=1/(1+e^{-x})`, pesos padrão `w_CURV=0.3`, `w_TTC=0.4`, `w_OOD=0.3`,
`τ_TTC=2,0 s`, `κ_max=π/4` e limiar `τ=0,3`.

Reproduzimos:

- a forma logística de rCURV (Eq. 2);
- o decaimento exponencial de rTTC (Eq. 3), escrito em função do TTC;
- a fusão Noisy-OR ponderada (Eq. 1), aplicada a dois índices e à integração.

Não reproduzimos rOOD (Eq. 4): a infraestrutura não possui uma base LiDAR
caracterizada e comparável; a decisão está registrada em `RISK_INDICATORS.md`.

## 3. Adaptações necessárias ao Yes, CARLA CAN

| Elemento | RAIL | Yes, CARLA CAN |
|---|---|---|
| entrada de curvatura | trajetória planejada (`κ_plan`) | steer pretendido do controlador experimental convertido por `k=0,3358 1/m` |
| referência | plano de rota | referência privilegiada do planejador, com gate de estabilidade de 0,3 s |
| execução | yaw rate / velocidade | gyroscópio IMU (`rad/s`) / velocidade CARLA |
| obstáculo | distância/velocidade de fechamento | radar CARLA filtrado por azimute e deslocamento lateral |
| TTC ausente | não modelado | distinguir “sem obstáculo” (r=0, válido) de “sem observação” (indisponível) |
| fusão | IRI único | `R_cyber`, `R_physical`, `R_integrated` |
| novas evidências | não | rCAN e rDEADLINE |
| pesos | 0,3/0,4/0,3 | unitários como referência; presets declarados |
| limiar | `τ=0,3` aciona shield | não usado para intervenção nesta fase |

O índice integrado do projeto não substitui o IRI: ele separa risco cibernético
de risco físico e explicita a cobertura.

## 4. Indicadores novos do projeto

- **rCAN**: evidências observáveis de anormalidade CAN, normalizadas em janela
  causal de 1,0 s, com deduplicação e duas perspectivas (comum e enriquecida).
- **rDEADLINE**: preocupação com idade de informações periódicas aceitas,
  relativa ao período e ao deadline operacional.
- **R_cyber / R_physical / R_integrated**: agregação proposta, tratada como
  experimental, com cobertura explícita.

## 5. Equações do projeto

```text
rCAN       = 1 - exp(-W / 2),  W = Σ pesos das evidências deduplicadas na janela
rDEADLINE  = clamp((idade - P) / (P · (f - 1)), 0, 1),  f = 3
rCURV      = σ(6 · (|k · steer_ref - ω_z / v| / 0,08 - 0,5))
rTTC       = exp(-TTC / 2),  TTC = d / max(0, -v_radar)
R_cyber    = 1 - (1 - w_CAN · rCAN) · (1 - w_DL · rDEADLINE)
R_physical = 1 - (1 - w_CURV · rCURV) · (1 - w_TTC · rTTC)
R_integrated = 1 - (1 - R_cyber) · (1 - R_physical)
```

Pesos de evidência: IDS 0,5; estrutural 0,7; autenticação 0,8; política 0,6.
Pesos dos indicadores: 1,0 (referência unitária).

## 6. Rastreabilidade

| Formulação | Origem | Entradas disponíveis | Limitação | Estado |
|---|---|---|---|---|
| Noisy-OR ponderado | RAIL Eq. 1 | indicadores normalizados | não é probabilidade calibrada; assume termos disponíveis | implementado |
| rCURV logístico | RAIL Eq. 2 | IMU, velocidade, steer pretendido | referência privilegiada; gate de estabilidade | implementado |
| rTTC exponencial | RAIL Eq. 3 | radar CARLA | geometria de cena, não obstáculo classificado | implementado |
| rOOD | RAIL Eq. 4 | LiDAR não disponível/caracterizado | sem base comparável | adiado |
| rCAN | projeto | IDS congelado, estrutura CAN, decisões defensivas | FPs do IDS; alertas de canal de serviço não específicos | implementado |
| rDEADLINE | projeto | CAN periódico, aceitação, períodos DBC | sem lacunas nos logs atuais | implementado, não exercitado |
| R_cyber/R_physical/R_integrated | projeto | indicadores disponíveis | cobertura parcial; sem thresholds | implementado |
| Pesos e sensibilidade | projeto | presets declarados | não há seleção por desempenho | implementado |

## 7. O que não foi feito

- aprendizado por reforço, contextual bandits ou shields;
- thresholds de intervenção veicular;
- rOOD ou heurística substituta;
- novos ataques ou variantes;
- calibração do IDS;
- uso de ground truth como entrada do monitor.

## 8. Adaptação de resposta (Fase 7)

O RAIL usa seleção de proteção e *authority blending*. No projeto, o
contextual bandit foi substituído por regras determinísticas e interpretáveis:

- respostas `NOMINAL`, `CYBER_ALERT`, `AVAILABILITY_RESPONSE`,
  `LATERAL_PROTECTION`, `LONGITUDINAL_PROTECTION` e `FAIL_SAFE`;
- prioridade fixa e documentada, sem aprendizado;
- autoridade graduada `u_final = (1-alpha)·u_nominal + alpha·u_shield`, com
  limites 0,8 (lateral) e 0,6 (longitudinal);
- validação independente do comando, saturação, exclusividade de pedais e
  limites de taxa;
- o índice integrado não seleciona ações;
- proteção longitudinal em shadow após S06.

Não é reprodução integral do RAIL: não há bandit, OOD, threshold adaptativo ou
política aprendida. A mitigação é experimental e não certificada.
