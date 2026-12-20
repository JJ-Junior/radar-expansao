# Histórico de versões do `spec.md`

Registro das mudanças da especificação técnica, da mais recente para a mais antiga. A especificação vigente está no
[`spec.md`](../spec.md); as marcas "(v0.15)" no texto dele indicam em que versão uma regra entrou.

- **v1.0**: estrutura final do repositório (SQL das camadas em `src/transformacao/sql/`, disparador do cenário A em `n8n/disparador/`, site de apoio em `site/` com os JSON da gold em `site/dados/`, que também são a cópia de contingência do dashboard — seção 9.4); modelos de infraestrutura e o estudo de bairros ficaram fora do repositório de entrega; pendências da seção 11 decididas (cenário A, limiares do semáforo, BCB desde 2015).
- **v0.15**: job diário leve do BCB (seções 5.1, 7, 8.1 e 8.3); alerta de falha e sentinela de idade da gold (seções 3.3, 8.1, 8.2 e 9.1); disparo assíncrono do cenário A e trava com heartbeat (seções 8.1 e 8.3); tolerância e carência no teste IPCA IBGE×BCB (seção 4); lacuna de academias sem winsorização (seção 5.4); classificação persistente × transitório por sinal macro (seções 3.3, 5.1 e 5.5).
- **v0.14**: dashboard com 6 páginas (simulador de região, simulador de pesos, dólar parcial e último fechamento, semáforo de `momento_atual`) — seção 9.1.
- **v0.13**: semáforo com janela móvel de 30 dias até o último fechamento (câmbio e juros), alerta de alta de curto prazo no câmbio, `gold.momento_atual` com datas de referência, último fechamento em `contexto_macro`, limiares em `parametro_ranking` (seção 5.1).
- **v0.12**: dashboard Streamlit implementado (seção 9.1): 5 páginas, camada de dados única com cache de 10 minutos e cópia de contingência.
- **v0.11**: simulador de região (P9): centroides dos municípios (API de Malhas v4), coordenadas na silver e na gold, estimativas de população projetada e lacuna de academias (seções 2.1, 3.2, 3.3, 5.4 e 9.4).
- **v0.10**: site publicado só no servidor autohospedado, atualizado a partir da branch `junior` a cada 10 minutos.
- **v0.9**: acesso público só ao site e à API de leitura (sem proxy de acesso); site servido do servidor autohospedado.
- **v0.8**: trava de renda mínima nas 5 recomendadas (`gold.parametro_ranking`, coluna `elegivel_recomendacao`, teste 14).
- **v0.7**: gold implementada (seção 3.3 reflete `sql/gold/`; posição na região; nota de riqueza agregada; `mes_parcial`).
- **v0.6**: regras da gold alinhadas ao prd v0.3 (redistribuição de peso, uma cidade por região imediata no top 5, limites P5/P95 no espaço competitivo, CAGR da tendência).
- **v0.5**: silver implementada (seções 3.2 e 4); `dim_indicador` com agregado/variável/série; `dim_municipio` com regiões imediata e intermediária.
- **v0.4**: bronze implementada (seção 3.1 reflete o DDL de `sql/bronze/`); lote do IPCA por ano; app envia a chave anônima + token de leitura.
- **v0.3**: container de ETL disparado pelo n8n (cenário A); trava contra execução simultânea; fuso America/Sao_Paulo; dashboard lendo a gold pela API REST do Supabase com fallback em snapshot; conexão com `DB_SSLMODE` configurável; stack do site definida.
- **v0.2**: Supabase e n8n autohospedados via Docker; ingestão descrita em dois cenários (Python e n8n) com o mesmo contrato da bronze.
