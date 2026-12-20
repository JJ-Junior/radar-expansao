# Etapa 2 · Exploração das APIs do IBGE e do Banco Central

- **Data:** 26/11/2026
- **Responsável:** José Martins
- **Arquivos afetados:** `spec.md` (seção 2 — endpoints, armadilhas e estratégia de lotes), `prd.md` (critérios que
  dependem do que existe na API), este registro.

## Objetivo
Entender o formato real das respostas antes de pensar em tabelas: quais agregados e séries existem, quais períodos
estão disponíveis, quanto cabe numa chamada e como a API reage a erro.

## Contexto fornecido
Enunciado do desafio (dados mínimos: 6579/9324, 5938/37, 7060/63, BCB 432 e 10813), `prd.md` v0.1 com as perguntas de
negócio da rede de academias e a documentação pública das duas APIs.

## Entrada (prompt)
"Antes de qualquer código, explore as APIs com chamadas reais e pequenas: (1) liste os períodos disponíveis de cada
agregado obrigatório e dos candidatos para academias (Censo 2022, renda, Cadastro Central de Empresas por CNAE);
(2) descubra o limite prático de valores por chamada do IBGE e o que acontece quando passa; (3) teste o SGS do BCB com
e sem datas, janelas longas e `/ultimos`; (4) anote cada armadilha com o exemplo que a provou. Não grave nada no banco.
Entregue uma tabela por fonte e uma proposta de lotes para carga inicial e incremental."

## Saída esperada
Tabela de agregados (variáveis, períodos, armadilhas), tabela de séries do BCB, limite medido do IBGE e estratégia de
lote/incremental justificada — tudo verificável por quem repetir as chamadas.

## O que a IA entregou
- Períodos reais: a estimativa de população (6579) **não tem 2007, 2010, 2022 e 2023**; 2022 vem do Censo (4714).
  O PIB municipal (5938) vai só até **2023** e, em 2022–2023, só a variável 37 vem preenchida.
- Limite prático do IBGE ≈ **100 mil valores por chamada** (períodos × variáveis × localidades × categorias); acima
  disso, HTTP 500 genérico. `periodos/all` também devolve 500.
- Valores sempre como texto; `"..."` (não disponível), `"X"` (sigilo) e `"-"` (zero absoluto) no lugar de número.
- BCB: séries diárias exigem datas e janela de até 10 anos (sem datas → 406); período sem dado → 404, que significa
  "nada novo", não erro; a série 432 traz datas futuras (meta vale até o próximo Copom); `/ultimos/N` é instável.
- Proposta de lotes: IBGE por **ano × todos os municípios** (divide por UF só se passar do limite); incremental pela
  data de `modificacao` de `/periodos`; BCB em janelas de até 10 anos e incremental a partir da última data salva − 30 dias.

## O que foi ajustado
- O squad trocou a base do crescimento populacional de 2021 para o **Censo 2022** (a estimativa de 2021 é maior que o
  Censo — quebra metodológica) e decidiu interpolar 2023 só para o PIB per capita.
- A variável de pessoal ocupado por CNAE (707) foi descartada: "X" em cerca de 2.500 municípios.
- O código CNAE das academias (93.13-1) foi conferido numa chamada separada antes de entrar no `prd.md`
  ([`../etapa-1-planejamento/02-validacao-cnae-academias.md`](../etapa-1-planejamento/02-validacao-cnae-academias.md)).

## Lições
Medir o limite da API com chamadas reais vale mais que a documentação. As regras "nunca `periodos/all`" e "nunca
`/ultimos/N`" entraram no `agents.md` (seção 6).
