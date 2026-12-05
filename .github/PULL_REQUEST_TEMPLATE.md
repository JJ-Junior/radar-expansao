# Resumo

<!-- O que este PR muda e por quê, em 2-3 frases. Cite a seção do prd.md/spec.md que está implementando. -->

## Mudanças

- <!-- lista curta, um item por assunto -->

## Checklist de conformidade (regras da casa — AGENTS.md)

- [ ] Li `prd.md` e `spec.md`; a mudança não os contradiz (ou os atualizei **no mesmo PR**)
- [ ] Mudou tabela, coluna, endpoint ou regra → `spec.md` atualizado
- [ ] Mudou critério ou peso do ranking → `prd.md` atualizado
- [ ] Nenhum segredo, `.env`, dado local ou artefato de build no diff (bronze continua só `INSERT`)
- [ ] Scripts Python novos com o cabeçalho SQUAD 21001 + bloco `CONFIG` (ASCII, sem acentos)
- [ ] `make lint` e `make test` passam localmente (ruff + pytest + contrato de qualidade)
- [ ] Prompt relevante registrado em `prompts/` e `README.md` atualizado se a etapa concluiu

## Como testar

<!-- Passos concretos para o revisor reproduzir: comandos, dados de entrada, resultado esperado. -->

1.