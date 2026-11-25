# Problemas do baseline

Data: 24/11/2026. B1–B4 foram corrigidas; B6 foi resolvida pelo operador; as demais permanecem rastreadas.

| ID | Gravidade | Componente | Evidência e impacto | Proposta mínima futura |
|---|---|---|---|---|
| B1 | corrigida (era alta) | `CAN_Network.recv_msg` | ID/DLC inválidos são registrados e descartados antes do decode; receptor continua | 3 testes específicos PASS |
| B2 | corrigida (era alta) | IDS ID-time | configuração/runtime agora usam inteiro canônico | equivalência/erros cobertos por testes |
| B3 | corrigida (era alta) | IDS temporal | intervalos por ID, janela/warm-up/reset e timestamps inválidos tratados | 13 testes do detector PASS |
| B4 | corrigida (era média) | spoofing de luzes | sinal DBC 32 bits e payloads gerados formalmente | 8 estados decodificam corretamente |
| B5 | média, residual | teardown CARLA | Ctrl-C e SIGTERM terminam o UE4 com SIGSEGV, inclusive sem atores/sensores; porta/GPU/processos são liberados e não há core persistido | usar teardown de cliente/atores antes do SIGTERM e registrar exit 139 como limitação |
| B6 | resolvida | ambiente CAN | operador criou `vcan0`; 4/4 testes SocketCAN PASS | remover interface temporária após a entrega |
| B7 | baixa | Pygame/setuptools | `pkg_resources` está deprecado e a mensagem menciona remoção futura | manter versões congeladas nesta fase; avaliar compatibilidade separadamente |
| B8 | baixa | observação de ator | `world.get_actor(id)` imediatamente após `destroy()` ainda retornou handle; nova consulta retornou zero atores | validar teardown após novo snapshot/consulta |
| B9 | média | GUI/sincronismo | cliente original ativa sincronismo antes de concluir atores/sensores; bootstrap exigiu ticks externos | corrigir separadamente com teste de inicialização; probes científicos não dependem da GUI |
| B10 | resolvida com limitação | calibração IDS | Fase 2 mediu ~100,194 ms para IDs 600–602 em perfil 20 Hz; validação independente S01 teve 0/282 FP | artefato `configs/ids/phase2_temporal_20hz.json`; S02 teve 27/1.128 FP (2,394%), sensibilidade residual a jitter documentada |

## Dependências entre problemas

B1–B4 passaram também ao vivo. B5 não comprometeu dados nem deixou recursos. B9 torna a GUI parcial. B10 precisa ser resolvida antes de usar o IDS temporal como instrumento quantitativo dos novos experimentos.

## Bloqueios versus defeitos

B6 era bloqueio de permissão, não incompatibilidade, e foi encerrada. A integração CAN está verificada; a GUI original é **parcial**. B10 está encerrada para o perfil experimental validado, sem ocultar sua FPR fora do conjunto de validação S01.
