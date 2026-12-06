# Extra · EGM: instalação isolada, revisão Goldfish do spec e proposta persistência × transitório

- **Data:** 05/12/2026
- **Responsável:** squad (revisão pendente)
- **Arquivos afetados:** `docs/designs/revisao-spec-egm/*` (relatórios), `docs/designs/especificacao_sinal_persistente_transitorio.md` (proposta), este registro. Nenhum arquivo de `src/`, `sql/`, `output/`, `requirements.txt`, `spec.md` ou `prd.md` foi alterado.

## Objetivo
Avaliar o repositório `google/elephant-goldfish-model` (EGM) em ambiente isolado e aplicar o que ele realmente oferece ao projeto: revisão do `spec.md` por agentes de contexto fresco, mais uma proposta própria de enriquecimento estatístico inspirada na metáfora.

## Contexto fornecido
`prd.md` v0.6, `spec.md` v0.14, `agents.md`, `docs/instalacao.md`, `n8n/README.md`; clone do EGM em `D:\lab\_ref\elephant-goldfish-model` com venv dedicado (pytest 9.0.3, pyyaml 6.0.3).

## Entrada (prompt)
1) Clonar e validar o EGM isoladamente, sem alterar o projeto; resumir o funcionamento. 2) Cruzar com o domínio do Radar e propor aplicação. Após o relatório, o usuário aprovou "ambos": instalar o plugin no Codex e rodar `egm-review` sobre o `spec.md`, e redigir a spec da extensão persistência × transitório.

## Saída esperada
Instalação funcional com smoke test; revisão Goldfish real (subagentes frescos, read-only) com relatórios em arquivo; proposta de extensão sem implementação, aguardando aprovação.

## O que a IA entregou
- Correção de premissa: EGM é plugin de processo (spec-driven development), NÃO modelo estatístico/ML; smoke test verde (422 testes no núcleo; 18 falhas da suíte completa = privilégio de symlink do Windows, WinError 1314).
- Plugin instalado via CLI embutido: `codex.exe plugin marketplace add google/elephant-goldfish-model` + `plugin add egm@egm` (raiz: `~/.codex/plugins/cache/egm/egm/0.2.0`).
- Revisão `egm-review` em fluxo ininterrupto, estágios 5→9, revisores com `fork_context: false`; relatórios em `docs/designs/revisao-spec-egm/`.
- Proposta própria (não derivada do repositório) em `docs/designs/especificacao_sinal_persistente_transitorio.md`: classificação persistente/transitório + escore de persistência para Selic/dólar/IPCA, SQL puro na gold, sem dependências novas, com regras de DQ e checklist de aprovação.

## O que foi ajustado
Pendente de revisão do squad: findings da revisão (nenhum aplicado ao `spec.md`) e a proposta de extensão (nenhum código escrito). A premissa original do pedido (aplicar EGM como modelo de dados) foi corrigida antes de qualquer integração.

## Lições
Verificar a natureza real de um repositório antes de planejar integração; a metáfora elefante/peixe-dourado já existia no prd v0.6 (CAGR 5 anos × janela de 30 dias). Revisão por contexto fresco expôs drift documental que revisões no mesmo contexto não pegariam.
