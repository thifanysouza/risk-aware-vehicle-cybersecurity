# Guião de demonstração — Fase 9

Data: 25/11/2026  
Duração alvo: 8–12 minutos  
Interface: `9b8d29f`  
Modo: reprodução offline. Nenhum comando é enviado ao CARLA ou ao CAN.

## 1. Preparação (antes da sessão)

```bash
cd "/home/rescue/Área de trabalho/yes-carla-can"
.venv/bin/python reproduction/phase9/server.py
```

Abrir `http://127.0.0.1:8765`, confirmar:

- indicador `offline replay`;
- `official dataset`;
- seletor de condição preenchido;
- `Demo sequence` disponível;
- resolução 1920×1080, zoom 100%.

O CARLA pode estar desligado. `vcan0` pode estar ausente. Não iniciar o
simulador apenas para a demonstração.

## 2. Sequência guiada (8 passos)

Clique em `Demo sequence`. O modal mostra o texto de cada passo; use `Next`,
`Previous` ou `Close`. A interface não avança sozinha.

### Passo 1 — Operação legítima (M01, tick 100)

- Condição: M01; seleção objetiva pela mediana do desvio.
- O que mostrar: trajetória reconstruída, referência média M01, ausência de
  replay, resposta nominal, zero intervenções.
- Mensagem: o desvio residual de M01 (~0,10 m) é ruído de não determinismo do
  CARLA, não ataque.

### Passo 2 — Replay detetado, não prevenido (E03, tick 100)

- Condição: E03, replay com IDS temporal.
- O que mostrar: janela de replay em vermelho, alertas do IDS, controles
  aplicados acompanhando o replay, desvio crescente, rCAN/rCURV do monitor
  offline da Fase 6.
- Mensagem: deteção não é prevenção. O IDS alerta, mas o comando continua a ser
  aplicado. A precisão é limitada por falsos positivos (FPR 5,05% em E03).

### Passo 3 — Replay prevenido por autenticação (E04, tick 100)

- Condição: E04, replay com autenticação/frescor.
- O que mostrar: rejeições finais (`stale_counter`), estado de validação,
  rCAN ainda regista a tentativa, rCURV permanece no nível legítimo, trajetória
  próxima da referência.
- Mensagem: a autenticação bloqueia antes da atuação; é mais eficaz do que a
  mitigação.

### Passo 4 — Mitigação lateral baseada em risco (M04, tick 100)

- Condição: M04, replay + mitigação; execução oficial da campanha ampliada.
- O que mostrar: `LATERAL_PROTECTION`, razão
  `persistent_curvature_mismatch`, alpha lateral 0,8, ativação por volta de
  4,85 s, 23–24 ticks ativos, autoridade longitudinal em shadow.
- Mensagem: o shield reduz a consequência física; **não bloqueia o replay**.
  A redução confirmatória é 31,2%, não os 50% exploratórios.

### Passo 5 — Proteção de disponibilidade da ECU (E09, tick 45)

- Condição: E09, A1 com controlo de acesso.
- O que mostrar: máquina de estados `OPERATIONAL`, solicitação observada,
  autenticação inválida/timeout, decisão de política rejeitada, assistência
  disponível, zero transições para `UNAVAILABLE`.
- Mensagem: manutenção autorizada é diferente de indisponibilidade não
  autorizada. Não há perda de frenagem nem consequência física simulada.

### Passo 6 — Proteção de recursos de sessão (E15, tick 50)

- Condição: E15, A2 com gestão de sessões.
- O que mostrar: seis slots, duas sessões legítimas ativas, rejeições de
  autenticação dos pedidos Sybil, vagas preservadas.
- Mensagem: admite-se o legítimo e rejeita-se o não autenticado; saturação não
  é automaticamente ataque.

### Passo 7 — Pressão legítima de recursos (E17, tick 28)

- Condição: E17, demanda legítima elevada.
- O que mostrar: ocupação até 6/6, admissões legítimas, rejeições por quota e
  capacidade, recuperação após expiração.
- Mensagem: a saturação pode ser legítima; a política distingue autenticação,
  quota e capacidade.

### Passo 8 — Resultados consolidados (modo Scientific Results)

- Mostrar: 31,2% (M04 × M02), 95,5% (M03 × M02), 1,006 m, IC95%
  [−1,265; −0,724], M05−M03 +0,026 m, M06−M01 +0,007 m, 177 testes,
  60 execuções, 10 blocos.
- Mensagem: prevenção protocolar domina; mitigação por risco é contenção
  parcial; não há prova de equivalência em M05 nem prova geral de segurança.

## 3. Roteiro alternativo de 4 minutos

1. M04 (tick 100): mostrar mitigação e autoridade.
2. M03 (tick 100): mostrar bloqueio por autenticação.
3. E09 (tick 45): mostrar ECU operacional.
4. E15 (tick 50): mostrar recursos preservados.
5. Resultados: 31,2% vs 95,5%.

## 4. Seleções objetivas

A interface escolhe, para M01–M06, a execução oficial de mediana do desvio
máximo da campanha ampliada. No estado atual:

| Condição | Execução (ID completo) | Bloco | Desvio máximo |
|---|---|---|---:|
| M01 | `S03-M01-r107-20261125T200741Z-d8c8dd4d` | 7 | 0,07 m |
| M02 | `S03-M02-r106-20261125T200616Z-d8c8dd4d` | 6 | 3,12 m |
| M03 | `S03-M03-r109-20261125T200915Z-d8c8dd4d` | 9 | 0,07 m |
| M04 | `S03-M04-r101-20261125T200243Z-d8c8dd4d` | 1 | 2,06 m |
| M05 | `S03-M05-r107-20261125T200707Z-d8c8dd4d` | 7 | 0,15 m |
| M06 | `S03-M06-r105-20261125T200542Z-d8c8dd4d` | 5 | 0,07 m |

Para E03/E04/E09/E15/E17, a interface usa a primeira execução oficial da
condição. A seleção é reproduzível a partir de `analysis.json` e do manifesto.

## 5. Perguntas prováveis

**“O shield bloqueia o replay?”**  
Não. A mitigação lateral reduz a consequência física; a autenticação é que
bloqueia antes da atuação.

**“Porque é que M04 tem desvio 2,06 m e M02 3,12 m?”**  
São execuções diferentes. A comparação científica é pareada por bloco:
M04−M02 = −1,006 m (31,2%; IC95% 23,5–38,0).

**“Os 50% não eram o resultado?”**  
Eram a estimativa exploratória de três execuções da Fase 7. A campanha
confirmatória de 10 blocos produziu 31,2%. O valor antigo é histórico.

**“M05 não melhora M03; isso prova equivalência?”**  
Não. O IC de M05−M03 inclui zero; a conclusão correta é ausência de ganho
mensurável, não equivalência demonstrada.

**“Zero colisões prova segurança?”**  
Não. É o resultado desta campanha, com limitações de simulador, amostra e
cenários.

**“O índice integrado comanda a mitigação?”**  
Não. É informação complementar; a política usa indicadores e autoridade
registados.

**“Os dados são simulados agora?”**  
Não. São execuções oficiais gravadas. A interface reconstrói a trajetória a
partir de `vehicle_state`; não há vídeo RGB.

## 6. Recuperação durante a apresentação

- Modal aberto: `Close`.
- Interface parada: `Restart` e depois `Play`.
- Série ausente: explicar que a condição não registou risco; não inventar.
- Página em branco: recarregar; se persistir, verificar `api/health`.
- Porta ocupada: reiniciar com `--port 8766`.
- CARLA desligado: não é problema; não iniciar por causa da demo.

## 7. Não fazer

- não alterar condições, ticks ou resultados durante a demonstração;
- não apresentar M01 como zero absoluto;
- não chamar o shield de bloqueador;
- não apresentar 50% como resultado principal;
- não usar a janela de ground truth como informação operacional;
- não executar nova campanha, novo ataque ou nova defesa;
- não fazer push.
