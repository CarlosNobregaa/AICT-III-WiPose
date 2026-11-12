# AICT-III-WiPose

Projeto de faculdade (AICT III, UFC): recriar o CSI-Former (estimativa de pose por Wi-Fi) no dataset Wi-Pose.

**Antes de qualquer coisa, leia `HANDOFF.md`**: estado atual, bugs já corrigidos, decisões e próximos passos.

## Convenções
- Responder em português (pt-BR).
- `CSI_Former3_v3.ipynb` é a fonte de verdade do código. `scripts/teste_rapido.py` duplica a lógica da Célula 5 para testes curtos na CPU; ao mudar um, mude o outro.
- `legado/CSI_Former3_v2.ipynb` é a versão do Gemini (com saídas do treino que falhou), mantida só como referência. Não editar.
- O dataset `Wi-Pose/` (2,6 GB + caches .npz) e `Modelos_CSIFormer/` não vão para o git.
- Commits em pt-br no formato `tipo(escopo): descrição`.

## Ambiente nesta máquina
- Sem GPU. Python com torch: `~/Documentos/AICT-I-WiPose/.venv/bin/python` (venv de outro projeto, só reutilizado).
- RAR: usar `unrar`, o `7z` daqui não abre o Wi-Pose.rar.
