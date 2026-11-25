# Relatório consolidado da Fase 0

## Parecer

A máquina tem capacidade forte para o projeto: i9-13900K, 32 GiB de RAM e RTX 3090/24 GiB. CARLA 0.9.15 off-screen e cliente Python foram validados. A Fase 1 é tecnicamente viável, mas deve aguardar aprovação e a resolução do risco crítico de armazenamento.

## Requisitos atendidos

CARLA 0.9.15 binário, Python 3.9 dedicado, dependências pinadas consistentes, driver NVIDIA/Vulkan funcional, Git/build tools, can-utils e suporte kernel vcan. CPU/GPU/RAM excedem os requisitos oficiais de execução.

## Ausências e incompatibilidades

- **Crítico:** raiz/NVMe em 100%; instalações/logs nela são inseguros.
- **Alto:** Ubuntu 24.04 não é plataforma oficialmente testada pelo CARLA 0.9.15, embora o teste local tenha passado.
- **Alto:** HEAD destacado com mudanças locais; estratégia de branch depende de aprovação.
- **Alto:** SoK v5 diverge das classes fornecidas (replay I4; request overwhelming sob A1).
- **Alto:** não existem testes automatizados; há risco de exceção para CAN ID desconhecido.
- **Alto:** pilha RAIL (CARLA 0.9.9.4/Python 3.7/TensorFlow-Ray antigos) é incompatível como dependência direta.
- **Médio:** vcan ainda não foi ativado; GUI, sensores, CAN fim a fim, IDS e consumo completo ainda não foram verificados.
- **Baixo:** ferramentas de relatório OpenGL/Vulkan ausentes e avisos de depreciação/cache.

Conda e Docker estão ausentes, mas não são requisitos porque o venv existente funciona.

## Arquitetura existente

O controle segue teclado → `VehicleControl` → codec DBC → `vcan0` → decodificação → `apply_control`. Há spoofing/fuzzy/DoS, IDS temporal simples, sensores CARLA e logging fragmentado. Não há as três novas ECUs/defesas nem monitor de risco.

## Configuração recomendada

Preservar CARLA 0.9.15 e Python 3.9.25; usar HDD `/mnt/yes-carla` para CARLA/venv/logs; começar low/off-screen, 1280×720, um veículo, sensores mínimos, modo síncrono a 20 Hz e `vcan0` temporária. Não instalar RAIL.

## Instalação e validação

O plano completo está em `SETUP_PLAN.md`; nenhuma instalação foi feita. A validação ordenada está em `VALIDATION_PLAN.md`. Nesta fase passaram ambiente/DBC/sintaxe e servidor off-screen + cliente/mapa; os demais testes aguardam Fase 1.

## Riscos técnicos principais

Disco cheio, sincronização e deadlines, fidelidade de vcan para sobrecarga, ausência de testes, baseline temporal do IDS, dados visuais versus `no_rendering_mode`, divergência bibliográfica e integração de ações RAIL `[steer, accel]` com controles CARLA separados.

## Decisões que exigem aprovação

1. Autorizar inventário/limpeza controlada para deixar pelo menos 20 GiB livres na raiz, ou aceitar operar somente no HDD.
2. Definir como preservar/incorporar as mudanças locais e autorizar criação de branch `codex/...` a partir do HEAD destacado.
3. Congelar o SoK v5 e corrigir a nomenclatura experimental, ou indicar a revisão anterior que deve ser usada.
4. Autorizar os testes Fase 1 que criam temporariamente `vcan0` e executam o baseline completo.
5. Decidir se `mesa-utils`/`vulkan-tools` devem ser instalados; são opcionais.

**Gate:** Fase 0 concluída documentalmente. Não iniciar Fase 1 sem aprovação explícita.
