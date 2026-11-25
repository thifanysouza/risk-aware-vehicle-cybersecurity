# Ameaças à validade — Fase 8

## 1. Validade interna

- **CARLA não determinístico**: trajetórias variam entre execuções com comandos
  idênticos (M01: 0,07–0,21 m de desvio da média). Controlado por 10 blocos e
  referência própria; reduz poder, não invalida efeitos grandes.
- **Jitter e agenda**: SocketCAN e o executor seguem tempo real; picos de
  jitter podem afetar o IDS e o momento de aplicação.
- **Proveniência**: associações ambíguas são excluídas; nenhuma ocorreu nos
  runs oficiais.
- **Hipóteses de confiança**: chaves efêmeras, credencial de frota
  compartilhada, referência do planejador confiável.
- **Referência operacional**: disponível apenas no executor fechado; offline é
  privilegiada e mantém autoridade zero.
- **Ground truth**: separado; não entra no IDS, no monitor ou na política.
- **Comparabilidade**: M02/M04 e M03/M05 diferem apenas na mitigação; M01/M06
  apenas na mitigação. Confirmado pela configuração e pelos manifestos.

## 2. Validade externa

- `vcan0` virtual não modela bitrate, arbitragem ou ocupação física;
- ECU e sessões são sintéticas, sem validação em veículo real;
- não há generalização para protocolos comerciais;
- um mapa e um spawn point; resultados dependem da cena;
- a referência de curvatura e o radar são específicos do CARLA.

## 3. Validade de construto

- os índices heurísticos não são probabilidades calibradas;
- evidência cibernética não é o mesmo que risco físico;
- disponibilidade lógica (ECU/sessões) não é segurança operacional do veículo;
- o desvio lateral máximo é uma métrica geométrica, não uma medida de
  segurança certificada;
- o IDS observa mensagens, não estados internos;
- o rTTC mede proximidade física, não intenção.

## 4. Validade estatística

- 10 blocos por condição; sem análise de poder prévia;
- ticks e mensagens não são independentes;
- IC95% por bootstrap de blocos refletem a campanha, não uma população;
- a estimativa exploratória de 50% (3 runs) caiu para 31,2% (10 runs): amostras
  pequenas podem superestimar efeitos;
- ausência de significância não é prova de equivalência;
- não há correção para múltiplos contrastes além dos quatro pré-definidos.

## 5. Impacto sobre as conclusões

As conclusões fortes — autenticação elimina o replay, controle de acesso
preserva disponibilidade, admissão preserva atendimento — são sustentadas por
efeitos grandes e consistentes. A conclusão sobre mitigação é deliberadamente
moderada: benefício parcial, dependente de referência operacional e inferior à
prevenção protocolar. Nenhum resultado é apresentado como generalização para
veículos ou protocolos reais.
