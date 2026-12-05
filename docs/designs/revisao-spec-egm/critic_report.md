# Estágio 7 — Revisão dos Críticos · spec.md L1–808 (EGM Goldfish)

Revisores: `egm-design` (Design Critic) + `egm-structural` + `egm-style` · contextos frescos, read-only.

## Design Critic (5 Major, 3 Nit)

1. **[Major]** §4 regra 1, §6 item 4, §8.5 (L427–433, 549–551, 699–721): convivência A/B sem precedência para lotes sobrepostos (`2023` nacional vs `2023-SP`); modo `ORIGEM_CARGA_SILVER='qualquer'` mistura origens; desempate por `ingerido_em` só existe no código. Declarar precedência e restringir `'qualquer'` à comparação.
2. **[Major]** §5.4 (L526–538): winsorização P5–P95 transplantada da nota para a `lacuna_academias` (estimativa física) sem justificativa: cidade com 0 academias tem lacuna subestimada — exatamente a oportunidade que P9 quer detectar. Usar densidade bruta na lacuna ou documentar o viés.
3. **[Major]** §1, §9.3 + instalacao §6: servidor único = ponto único de falha (banco, API, n8n, ETL, site, dump no mesmo host); sem RTO/RPO nem alternativas avaliadas (autohospedar vs gerenciado). Documentar alternativas ou aceitação explícita do risco.
4. **[Major]** §9.2 (L768–786) vs instalacao §5.2: "não há proxy" contradiz nginx real com rate limit 10 rps; 429 atribuído ao disparador interno. O design não define onde mora a proteção anti-abuso do endpoint público.
5. **[Major]** §8.1–8.2, §9.1: nenhum caminho de falha gera alerta; gold velha servida como atual no caminho ao vivo. Notificação de falha + indicador de idade (`calculado_em`) no caminho principal.
6. **[Nit]** §3.1, §8.5: `md5(payload::text)` "igual nos dois cenários" não demonstrado para floats (Python repr vs JS Number: `5.7440` vs `5.744`; centroides v4). Validar com pares reais.
7. **[Nit]** §3.1 `vw_ultimo_periodo`: varredura total da bronze insert-only a cada checagem, sem índices declarados; custo cresce linearmente. Materializar último período em tabela de controle.
8. **[Nit]** §4 (L450–456): teste rígido "IPCA IBGE = BCB" aborta toda a gold por lag de revisão entre fontes oficiais. Definir tolerância/carência ou flag sem abortar.

## Structural (3 Major, 3 Nit)

1. **[Major]** §1 (L24–83): standard exige Problem Statement e Goals/Non-Goals; spec abre direto na arquitetura. Motivação e limites só no prd, sem link.
2. **[Major]** Ausência de seção consolidada "Riscos e mitigações" (itens dispersos em 2.2/2.4, 8.4, 9.2); impossível auditar cobertura.
3. **[Major]** §1, §9.1, §9.3: "Alternatives Considered" só existe para ingestão; API REST vs conexão direta, site sem build, Streamlit Cloud aparecem como caminho único sem rationale.
4. **[Nit]** Preâmbulo (L3–20): "v0.13" vs changelog v0.14; changelog embutido no blockquote.
5. **[Nit]** §2.2 L118: referência cruzada errada — incremental é seção 7, não 6.
6. **[Nit]** Separadores `---` inconsistentes (L83, 169, 425, 524); 5.4 isolada como seção de primeiro nível.

## Style (2 Major, 4 Nit)

1. **[Major]** L3–4: versão vigente ambígua (v0.13 × v0.14 sem data).
2. **[Nit]** L3–20: mover changelog para seção/arquivo próprio.
3. **[Major]** §3.3 (L365–371), §9.1 (L730–740): células de tabela com 20+ colunas/parágrafos e abreviações por barra; ilegível renderizado. Quebrar em listas/subseções.
4. **[Nit]** L7, 37, 751–761: "snapshot"/"cópia de contingência"/"cópia antiga"/"JSON da gold" — fixar um termo.
5. **[Nit]** L177, 243, 353: instrução `etl_radar` repetida verbatim 3×; enunciar uma vez.
6. **[Nit]** L77, 475, 718, 770: registro oscilante (1ª pessoa/coloquial vs impessoal); padronizar.
