# n8n/ — workflows exportados (sem credenciais)

Automação da etapa 6. Os dois cenários de ingestão do [`spec.md`](../spec.md) (seção 8) gravam na mesma bronze, com a
mesma trava (`bronze.trava_carga`) e a mesma transformação (`src/transformacao/executar.py`, rodada pelo container de ETL).
Os três arquivos do cenário A foram exportados do n8n do servidor em 20/12/2026, depois da publicação da versão da entrega.

**Agenda ativa** (America/Sao_Paulo): diário às 05:00 (BCB + silver + gold + semáforo) e carga completa segunda, quarta
e sexta às 06:00 (IBGE + BCB + silver + gold); se algum falhar, o **Radar · Cenário A · erro** registra a falha em
`bronze.execucao`. Os jobs não se sobrepõem: horários diferentes (o diário leva menos de 1 minuto) e a mesma trava do banco.

| Arquivo | Workflow | O que faz |
|---|---|---|
| `radar-expansao-cenario-a.json` | **Radar · Cenário A** | Segunda, quarta e sexta às 06:00: `GET /saude` do container de ETL → `POST /rodar/cenario-a`, **assíncrono** (202 + `job_id`) → `GET /job/<id>` a cada 30 s, até ~60 min, buscando o resultado da carga incremental em Python + silver/gold. 200 = sucesso; 409 (trava ou container ocupado), erros e tempo esgotado ficam registrados em `bronze.execucao`, e só o erro marca a execução como falha |
| `radar-expansao-cenario-a-diario.json` | **Radar · Cenário A · diário** | Todos os dias às 05:00: mesmo fluxo do completo, mas `POST /rodar/cenario-a-diario` (síncrono, ~1 min): só a fonte BCB (Selic/dólar diários + IPCA mensal) + transformação silver/gold, para a janela de 30 dias não congelar e a gold ficar sempre fresca (spec seção 7) |
| `radar-expansao-cenario-a-erro.json` | **Radar · Cenário A · erro** | *Error workflow* dos dois workflows do A: registra a falha em `bronze.execucao` (`recurso = 'alerta_falha'`) e **avisa no grupo do squad no Telegram** (nó *Avisa no Telegram*: workflow, nó, erro, horário e link da execução; testado em 20/12/2026 às 12:00); também pode notificar num webhook Slack/Discord, se configurado. **Não solta a trava** — ela é do container, renovada por heartbeat |
| `radar-expansao-cenario-b.json` | **Radar · Cenário B** | O próprio n8n chama o IBGE e o BCB: pega a trava (`em_uso_por = 'n8n'`), lê o último período salvo, monta as chamadas (ano × UF), grava cada JSON com `origem_carga = 'n8n'`, fecha `bronze.execucao`, chama `POST /rodar/transformar` se houve resposta nova e solta a trava. Agenda de segunda 07:00, **desligada** (workflow inativo) |
| `radar-expansao-cenario-b-grava-resposta.json` | **Radar · Cenário B · grava resposta** | Sub-workflow: renova a trava (lease, `desde = now()`), um GET com 3 tentativas, validação do JSON e `INSERT` em `bronze.api_resposta` (`ON CONFLICT DO NOTHING`). Não salva as execuções bem-sucedidas, para não guardar os JSON |
| `radar-expansao-cenario-b-erro.json` | **Radar · Cenário B · erro** | *Error workflow* do cenário B: se a execução agendada quebrar no meio, solta a trava, fecha as execuções abertas com `status = 'erro'` e notifica no mesmo webhook do cenário A, se configurado |

## Pré-requisitos

- n8n autohospedado na rede Docker `radar`, a mesma do banco e do container de ETL: `docker network create radar`, depois
  `docker compose up -d` nesta pasta (modelo [`compose.yml`](compose.yml) + `.env` criado do [`.env.example`](.env.example),
  com versão fixa da imagem e a chave de cifra das credenciais).
- **Container de ETL do cenário A** ([`disparador/`](disparador/)): imagem Python fixa com o disparador HTTP interno
  ([`disparador.py`](disparador/disparador.py)) que roda só jobs fixos (carga incremental, job diário do BCB, transformação).
  Numa pasta própria do servidor: copie `Dockerfile`, `requirements.txt`, `disparador.py` e `compose.yml`, crie o `.env` do
  [`.env.example`](disparador/.env.example) (senha do `etl_radar` e `RADAR_ETL_TOKEN` gerado com `openssl rand -hex 32`),
  clone o repositório em `repo/` e rode `docker compose build && docker compose up -d`. Ele não publica porta: só o n8n,
  na mesma rede, chama `http://radar-etl:9000`.
- Três credenciais criadas no n8n **com estes nomes**:

| Nome da credencial | Tipo | Campos |
|---|---|---|
| `Radar · Postgres etl_radar` | Postgres | host do banco na rede Docker, porta 5432, banco `postgres`, usuário `etl_radar`, senha do `etl_radar`, SSL desligado (rede interna) |
| `Radar · X-Radar-Token` | Header Auth | Name `X-Radar-Token`, Value = `RADAR_ETL_TOKEN` do `.env` do container de ETL |
| `Telegram account` | Telegram API | token do bot de alertas do squad (criado no BotFather; fica só no n8n) |

## Importar

1. **Workflows → Import from File**, nesta ordem: `…-cenario-b-grava-resposta.json`, `…-cenario-b-erro.json`,
   `…-cenario-a-erro.json`, `…-cenario-a.json`, `…-cenario-a-diario.json` e `…-cenario-b.json`.
2. Em cada nó Postgres e nos nós HTTP que chamam o container (`Dispara cenário A`, `Consulta o job`, `Dispara job diário`,
   `Transforma (radar-etl)`), escolha a credencial correspondente (os arquivos trazem só o nome, nunca o segredo).
3. No **Radar · Cenário B**:
   - nó **Grava cada resposta** → escolha o workflow **Radar · Cenário B · grava resposta** (no arquivo está o marcador
     `ID_DO_SUBWORKFLOW_GRAVAR`);
   - **Settings → Error workflow** → **Radar · Cenário B · erro** (marcador `ID_DO_WORKFLOW_DE_ERRO`).
4. Nos dois workflows do A (**completo e diário**): **Settings → Error workflow** → **Radar · Cenário A · erro** (marcador
   `ID_DO_WORKFLOW_DE_ERRO_A` nos arquivos).
5. **Telegram:** no nó *Avisa no Telegram* do **Radar · Cenário A · erro**, escolha a credencial `Telegram account` e troque
   o marcador `ID_DO_CHAT_TELEGRAM` pelo grupo do squad que recebe os alertas (o ID não vai para o repositório).
   **Webhook (opcional):** nos nós *Monta o alerta* dos dois workflows de erro, troque o marcador
   `<URL_DO_WEBHOOK_DE_ALERTA>` pela URL do webhook (Slack ou Discord) criada pelo squad **dentro do n8n** — a URL não vai
   para o repositório. Sem canal configurado, a falha fica só registrada em `bronze.execucao`.
6. **Publique (ative)** o **Radar · Cenário B · grava resposta** e os dois workflows de erro: no n8n 2.x um
   workflow só pode chamar sub-workflows publicados. Nenhum deles tem agenda; só rodam quando chamados.
7. Ative o **Radar · Cenário A** (segunda, quarta e sexta 06:00) e o **Radar · Cenário A · diário** (todos os dias 05:00), fuso
   `America/Sao_Paulo`. Deixe o **Radar · Cenário B** inativo e rode-o pelo botão *Execute workflow*; para agendá-lo,
   basta ativá-lo (segunda 07:00, uma hora depois do A).

## Estado no servidor do projeto

| Workflow | Situação |
|---|---|
| Radar · Cenário A | **ativo** — carga completa segunda, quarta e sexta 06:00 (America/Sao_Paulo); versão assíncrona da entrega, executada de ponta a ponta em 20/12/2026 11:32 (prints no README, seção 5.1) |
| Radar · Cenário A · diário | **ativo** — todos os dias 05:00: Selic e dólar + recálculo da gold e do semáforo; executado em 20/12/2026 11:35 |
| Radar · Cenário A · erro | **ativo** — alerta de falha; *error workflow* do A completo e do diário: registra em `bronze.execucao` e avisa no grupo do squad no Telegram (testado em 20/12/2026 12:00) |
| Radar · Cenário B | **inativo** — demonstração e comparação, roda manual |
| Radar · Cenário B · grava resposta | publicado (chamado só pelo cenário B); reimportar a versão com renovação de trava (v0.15) |
| Radar · Cenário B · erro | publicado (*error workflow* do cenário B); reimportar a versão com notificação (v0.15) |

## Parâmetros do cenário B (nó **Config**)

| Parâmetro | Padrão | Para quê |
|---|---|---|
| `MODO` | `incremental` | `inicial` ignora o que já foi salvo e baixa tudo de novo (sem duplicar: o hash barra respostas iguais) |
| `ANO_INICIO` | `2022` | agregados municipais só deste ano em diante; o histórico completo é do cenário A |
| `DATA_INICIO_BCB` | `2015-01-01` | início do histórico do BCB quando a série ainda não tem nada salvo pelo n8n |
| `AGREGADOS`, `SERIES_BCB`, `LOCALIDADES`, `UFS` | iguais aos de `src/ingestao/` | mesmos recursos do cenário A |

## Exportar de novo sem credenciais

Depois de mudar um workflow no n8n, exporte (*Download*) e, antes de commitar, troque o `id` de cada credencial por
`CREDENCIAL_POSTGRES` / `CREDENCIAL_TOKEN` / `CREDENCIAL_TELEGRAM`, o chat do Telegram por `ID_DO_CHAT_TELEGRAM`, os IDs do sub-workflow e do error workflow pelos marcadores acima e apague os
campos `id`, `versionId`, `meta.instanceId`, `active`, `shared` e `tags` da raiz. Nenhum arquivo daqui pode ter senha, token,
IP ou endereço interno.
