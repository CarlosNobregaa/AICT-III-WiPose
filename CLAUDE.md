# AICT-III-WiPose

Projeto de faculdade (AICT III, UFC): recriar o CSI-Former (estimativa de pose por Wi-Fi) no dataset Wi-Pose.

**Antes de qualquer coisa, leia `HANDOFF.md`**: estado atual, bugs já corrigidos, decisões e próximos passos.

## Convenções
- Responder em português (pt-BR).
- `CSI_Former3_v3.ipynb` é a fonte de verdade do código (sem saídas). `scripts/teste_rapido.py` duplica a lógica da Célula 5 para testes curtos na CPU; ao mudar um, mude o outro (exceto o modo CUDA Graph, que só existe no notebook).
- `CSI_Former3_v3_executado.ipynb` é o mesmo notebook com as saídas do treino completo de 13/11/2026. Não editar à mão; regenerar com nbconvert (ver HANDOFF).
- `legado/CSI_Former3_v2.ipynb` é a versão do Gemini (com saídas do treino que falhou), mantida só como referência. Não editar.
- O dataset `Wi-Pose/` (2,6 GB + caches .npz) e `Modelos_CSIFormer/` não vão para o git.
- Commits em pt-br no formato `tipo(escopo): descrição`.

## Ambientes
- **PC Linux (sem GPU):** Python com torch em `~/Documentos/AICT-I-WiPose/.venv/bin/python` (venv de outro projeto, só reutilizado). RAR: usar `unrar`, o `7z` de lá não abre o Wi-Pose.rar.
- **PC Windows (RTX 5060):** Python com torch CUDA em `C:\Users\cwna8\OneDrive\Documents\Projetos Pessoais\AICT-I-WiPose\.venv\Scripts\python.exe` (também reutilizado). RAR: `C:\Program Files\WinRAR\UnRAR.exe`. Dataset e caches já extraídos em `Wi-Pose/`.
