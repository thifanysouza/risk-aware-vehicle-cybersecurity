# Risk-Aware Cybersecurity — regras para agentes

Estas regras valem para todo o repositório.

## Segurança e escopo

- Trabalhar exclusivamente com CARLA, SocketCAN virtual e componentes sintéticos. Nunca usar interface CAN física, veículo ou dispositivo real.
- Não alterar drivers, kernel, firewall, rede permanente, serviços ou configuração global sem explicar impacto e obter autorização.
- Não instalar/atualizar dependências, usar `sudo`, apagar arquivos, limpar caches ou mover dados sem aprovação. A raiz esteve em 100% na Fase 0.
- Preservar alterações locais desconhecidas. Antes de editar, executar `git status`; não fazer reset, checkout destrutivo, stash ou overwrite automático.

## Processo

- Ler o código e os documentos em `docs/risk-aware-cybersecurity/` antes de mudar comportamento.
- Uma funcionalidade complexa por vez. Manter módulos simples, interfaces explícitas e mudanças pequenas.
- Validar baseline antes de extensão. Testes unitários precedem integração e CARLA completo.
- Não assumir que README, script ou log antigo prova funcionamento atual.
- Em erro, registrar evidência e investigar causa; não tentar correções aleatórias.
- Nunca inventar API, arquivo, dependência, métrica ou resultado. Distinguir fato verificado, inferência, estimativa e desconhecido.
- Não avançar de fase sem critérios de aceitação satisfeitos e aprovação do responsável.

## Reprodutibilidade

- Registrar em `PROGRESS_LOG.md` data, objetivo, comandos, versões, commit, configuração, seed, testes, falhas e artefatos.
- Resultados experimentais devem incluir baseline, cenário, ataque, defesa, repetições e limitações.
- Usar timeouts e teardown; verificar processos, atores e interfaces órfãs.
- Preferir logs em `/mnt/yes-carla` após aprovação; nunca gerar grandes artefatos na raiz cheia.
- Fixar explicitamente a revisão do SoK: a v5 classifica replay como I4 e request overwhelming como variante de A1.

## Arquitetura

- Preservar CARLA 0.9.15/Python 3.9 até evidência que justifique migração.
- RAIL é referência metodológica, não dependência. Não instalar sua pilha legada no ambiente do projeto.
- Separar produtor CAN, codec/protocolo, transporte, recepção/validação, risco, seleção, shield, atuação e logging.
- Shields adaptativos só depois de sinais e shields determinísticos validados.
