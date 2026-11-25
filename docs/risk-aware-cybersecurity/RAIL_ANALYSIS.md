# Análise do RAIL

Fontes inspecionadas: artigo USENIX VehicleSec 2026 e repositório oficial `main` no commit `58363ad49f1dd65c9135ff7d733f24a5f474cd4c`.

## Arquitetura verificada

RAIL fecha o ciclo detectar → avaliar → mitigar → aprender. Em cada passo, calcula sinais de risco, agrega-os no Intrusion Risk Index (IRI), seleciona um shield por contextual bandit, produz uma ação protegida e mistura ação nominal/protegida com autoridade proporcional ao risco. Reward shaping e replay priorizado influenciam treinamento.

Indicadores originais:

- `rCURV`: diferença entre curvatura planejada e executada;
- `rTTC`: proximidade exponencial baseada em distância e velocidade de fechamento;
- `rOOD`: distância de Mahalanobis sobre observações LiDAR.

Agregação: `IRI = 1 - ∏(1 - w_i r_i)`, com pesos padrão 0,3/0,4/0,3 e limiar 0,3. A fonte dominante é `argmax(w_i r_i)`.

## Shields e seleção

- curvature shield: amortece steering e reduz levemente aceleração;
- TTC shield: frenagem proporcional, preservando steering;
- OOD shield: limita velocidade/aceleração e amortece steering.

O bandit usa softmax de `theta_k^T c_t`, feedback atrasado por ausência de takeover menos esforço da correção, e atualiza apenas o braço escolhido. A mistura executa `u=(1-alpha)a + alpha*a_protegida`; `alpha=0` abaixo do limiar, cresce monotonicamente e é suavizado/limitado por passo.

## Dependências e simuladores

- MetaDrive 0.2.4, Python 3.7, TensorFlow 2.4, TensorFlow Probability 0.11.1, Gym 0.19, Ray 1.0 e pygame 1.9.6;
- experimento CARLA declara CARLA 0.9.9.4, Python 3.7 e DI-Engine 0.2.0;
- treinamento principal: 30.000 passos, 50 mapas, 5 seeds, 10 Hz; script CARLA: 80.000 passos, 5 seeds e observação por imagem.

O repositório não publica um requisito mínimo de hardware. A RTX 3090 é plausivelmente suficiente para inferência/experimentos moderados, mas isso não demonstra reprodução do treinamento.

## Reuso recomendado

Reutilizar **conceitos e testes matemáticos**, não importar a pilha:

- interface de sinais normalizados `[0,1]`;
- Noisy-OR e decomposição por fonte;
- limiar, histerese/suavização e blending;
- biblioteca de shields simples e auditáveis;
- contextual bandit somente depois de baseline determinístico;
- métricas de risco, intervenção e sucesso de ataque.

Adaptar `rCURV`/`rTTC` aos sinais CARLA existentes; substituir `rOOD` por `rCAN` e `rDEADLINE` conforme o experimento, sem chamar esses sinais de componentes originais do RAIL.

## Incompatibilidades e riscos

| Gravidade | Constatação |
|---|---|
| Alto | CARLA 0.9.9.4/Python 3.7 do RAIL conflitam com CARLA 0.9.15/Python 3.9 do projeto. |
| Alto | TensorFlow/Ray/Gym antigos tornam a pilha completa frágil em Ubuntu 24.04/CUDA atual. |
| Alto | O script `train_rail_in_carla.py` instancia `HACOEnv`; a integração completa de `RAILEnv`/shields é clara no MetaDrive, mas não foi confirmada no caminho CARLA. |
| Médio | warm-up OOD aprende dados iniciais; contaminação e cenários não estacionários exigem protocolo próprio. |
| Médio | shields assumem ação `[steer, accel]`; Yes, CARLA CAN separa throttle, brake, steer e estados discretos. |

Conclusão: RAIL é referência metodológica. Não instalar nem adicionar como dependência na Fase 1.
