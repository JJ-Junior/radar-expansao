# Etapa 8 · Consolidação da entrega: estrutura do enunciado, auditoria e README final

- **Data:** 20/12/2026
- **Responsável:** José Martins
- **Arquivos afetados:** estrutura do repositório (moves e remoções), `README.md`, `prd.md`, `spec.md` (v1.0),
  `agents.md`, `n8n/README.md`, `.github/workflows/quality-security.yml`, `prompts/`, `docs/img/`.

## Objetivo
Deixar o repositório da branch de entrega com a estrutura sugerida pelo enunciado e só o essencial para funcionar e ser
avaliado, e conferir item a item o enunciado (8 etapas, entregáveis, 6 dimensões e "erros comuns") contra o que existe.

## Contexto fornecido
Enunciado completo, `prd.md`, `spec.md`, `agents.md`, README da main e a decisão do squad sobre o escopo: raiz igual à
sugestão do enunciado + essenciais (testes, prints, config do Streamlit); site de apoio, infraestrutura do servidor e
estudo de bairros ficam fora do repositório de entrega.

## Entrada (prompt)
"Trabalhe numa branch própria a partir da main. (1) Mova o SQL das camadas para `src/transformacao/sql/` e ajuste
código, testes, CI e docs; (2) antes de remover qualquer pasta, confira quem depende dela — o app Streamlit não pode
quebrar: se ele lê a cópia do site como contingência, traga a cópia para dentro de `src/app/`; (3) atualize prd, spec,
agents e README sem pastas fantasma; (4) rode testes e uma fumaça do app sem chaves; (5) cruze cada item do enunciado
com evidência no repositório, dê nota por dimensão e corrija o que faltar; (6) commits pequenos e PR para a main, sem merge."

## Saída esperada
Árvore igual à do enunciado, testes e lint verdes, app abrindo com a cópia de contingência, README com problema,
cliente, arquitetura, prints atuais, link do app, como rodar e a seção de uso de IA, e um relatório de auditoria.

## O que a IA entregou
- Mapa de dependências antes da limpeza: o app lia `site/dados/` como contingência; o pipeline chamava o exportador do
  site; o n8n chamava um disparador que morava em `infra/`. Cada um ganhou lugar dentro da estrutura do enunciado
  (o disparador foi para `n8n/disparador/`).
- Remoções com justificativa (site, modelos do servidor, bairros, atalhos de raiz) e CI reduzido a segredos, lint,
  testes, contrato da gold e compilação.
- Fumaça das páginas do dashboard sem segredos (todas abrem com a cópia de contingência) e servidor local de teste.
- Auditoria por dimensão com evidência de arquivo e linha.

## O que foi ajustado
- A página **Bairros** não importa o código de bairros: lê views pela API e já mostra aviso quando o módulo não existe
  no banco. Ficou no app, documentada como extensão experimental fora do escopo, em vez de virar código copiado.
- O registro da revisão do spec citava nomes de ferramentas e caminhos de máquina; foi reescrito descrevendo o processo.
- Responsáveis em branco nos registros foram preenchidos; a etapa 2 (exploração das APIs), que não tinha registro,
  ganhou o seu a partir das anotações da exploração.
- A primeira proposta tirava o site de apoio do repositório e movia a contingência do app para dentro de `src/app/`. O
  squad decidiu manter o site na `main` (versão nova do Rodrigo Vincensi, com os dados da carga de 20/12): o site voltou
  para `site/`, o exportador para `src/exportacao/` e o app usa a mesma `site/dados/` como contingência — uma pasta de
  dados e um exportador só, sem cópia duplicada.

## Lições
Limpeza de repositório começa pelo grafo de dependências, não pela lista de pastas: três dependências invisíveis na
árvore (contingência do app, exportação no pipeline, disparador do n8n) quebrariam a entrega se as pastas fossem só
apagadas.
