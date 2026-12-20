# Extra · Revisão do spec por revisores de contexto limpo e proposta persistência × transitório

- **Data:** 05/12/2026
- **Responsável:** Marco Pereira (revisão do squad)
- **Arquivos afetados:** relatórios da revisão e proposta de design (guardados no histórico do PR #3, fora da estrutura
  final do repositório) e este registro. Nenhum arquivo de código, SQL, `requirements.txt`, `spec.md` ou `prd.md` foi
  alterado nesta rodada.

## Objetivo
Submeter o `spec.md` a uma revisão independente — revisores que não participaram da escrita e só leem o documento — e
avaliar se o momento econômico poderia distinguir movimento **persistente** de pico **transitório** nos sinais macro.

## Contexto fornecido
`prd.md` v0.6, `spec.md` v0.14, `agents.md`, guia de instalação e `n8n/README.md`. A ferramenta de revisão rodou num
ambiente isolado, sem acesso de escrita ao projeto.

## Entrada (prompt)
1) Instalar e validar a ferramenta de revisão em ambiente isolado, sem alterar o projeto; resumir como funciona.
2) Cruzar com o domínio do Radar e propor uma aplicação. Depois do relatório, o squad aprovou as duas frentes: rodar a
revisão do `spec.md` em fluxo contínuo e redigir a especificação da extensão persistência × transitório.

## Saída esperada
Revisão real, com relatórios em arquivo (compreensão, visão geral, críticas, consolidado), e uma proposta de extensão
sem implementação, aguardando aprovação.

## O que a IA entregou
- Correção de premissa: a ferramenta é um **processo de revisão de especificação**, não um modelo estatístico; o pedido
  original (usá-la "como modelo de dados") foi corrigido antes de qualquer integração.
- Revisão em estágios (compreensão → visão geral → críticos → consolidado), com revisores em contexto limpo e só leitura.
- Proposta própria: classificação persistente/transitório + escore de persistência para Selic, dólar e IPCA, em SQL
  puro na gold, sem dependência nova, com regras de qualidade de dados e checklist de aprovação.

## O que foi ajustado
Os achados da revisão viraram cinco tarefas (T1 a T5) e a proposta foi aprovada para implementação — ambas no registro
seguinte, [`02-implementacao-revisao-v015.md`](02-implementacao-revisao-v015.md). Nada foi aplicado ao `spec.md` sem
passar pelo squad.

## Lições
Verificar a natureza real de uma ferramenta antes de planejar a integração. Uma revisão feita por quem não escreveu o
documento expôs inconsistências entre seções que a revisão no mesmo contexto não pegava.
