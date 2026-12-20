# Site de apoio — Radar de Expansão

Página única e enxuta para o diretor da rede de academias: **onde abrir** as próximas unidades e **se é a hora**,
com o motivo em linguagem de negócio. Quem quiser ir além (as 687 cidades, a ficha de cada uma, o simulador de região
e o histórico do momento econômico) segue para o dashboard: https://radar-expansao.streamlit.app.

1. **Topo (a resposta):** "Já sabemos onde abrir" + o veredito do momento, as 5 cidades com a nota e o mapa do Brasil
   à noite com o radar marcando cada uma.
2. **Quando abrir:** o veredito (Expandir agora / com cautela / Esperar) e três mostradores — juros (Selic), inflação
   (IPCA 12 meses) e dólar (média de 30 dias) —, cada um com o estado, o porquê e o que significa para a academia;
   "o que muda o jogo" diz quantos sinais precisam mudar para a recomendação virar.
3. **Onde abrir:** as 5 cidades, com nota, posição, população, **por que** (os critérios mais fortes) e **atenção**
   (o ponto fraco que mais pesa), escritos a partir das notas e dos indicadores. Cada cidade leva à ficha no dashboard.
4. **Por que não…?** As cidades do topo do ranking que ficaram fora da lista (trava de renda ou região repetida).
   A seção some se nenhuma ficou de fora.
5. **Método:** os seis critérios e os pesos, e os limites do Radar.
6. **Dashboard:** chamada para o Streamlit (o botão também fica no topo de todas as seções).
7. **Bastidores:** do dado público à decisão (coleta, tratamento, automação, entrega), números das camadas, repositório
   e o **pitch em vídeo** (modal; o endereço `#pitch` abre direto).

**Não é o dashboard oficial** (esse é o Streamlit em `src/app/`): é a porta de entrada pública do projeto.

## Stack (sem etapa de build e sem bibliotecas)

| Parte | Como é feito |
|---|---|
| Página | `index.html` + `css/estilo.css`, escritos à mão |
| Lógica | JavaScript puro em ES modules (`js/*.js`), sem framework e sem biblioteca de terceiros |
| Mapa | SVG desenhado sobre a foto do Brasil à noite, na mesma projeção (`js/mapa.js`); contornos das UFs da malha do IBGE |
| Fontes | Big Shoulders Display (títulos), Archivo (texto) e JetBrains Mono (rótulos), pelo Google Fonts |
| Dados | JSONs estáticos em `dados/`, exportados da camada gold — contrato em [`dados/README.md`](dados/README.md) |
| Hospedagem | Servidor autohospedado do projeto (nginx em Docker, exposto por túnel), que atualiza a partir da branch `junior` |

O navegador nunca fala com o banco, então nenhuma credencial vai para o site. A política de segurança de conteúdo (CSP)
só deixa carregar arquivos do próprio site e as fontes do Google; todo texto vindo dos dados é escapado antes de entrar no HTML.

## Estrutura

```
site/
├── index.html          página única; o texto fixo está aqui, todo número e nome de cidade vem dos dados
├── css/estilo.css      identidade (escuro + verde-limão), seções e versão para celular
├── js/
│   ├── main.js         ponto de entrada: carrega os dados e preenche cada seção
│   ├── dados.js        leitura e validação dos JSONs colunares (formato, colunas, idade do meta.json)
│   ├── sinais.js       o "quando": veredito, mostradores de juros/inflação/dólar e frases
│   ├── cidades.js      o "onde": lista do topo, as 5 colunas (por que / atenção) e "Por que não…?"
│   ├── mapa.js         camada SVG do mapa do topo (cidades, rótulos e contornos das UFs)
│   ├── movimento.js    entradas na rolagem, números contando e menu do topo
│   ├── pitch.js        modal do pitch em vídeo
│   └── formato.js      números e datas em pt-BR e escape de HTML
├── dados/              gerado por src/exportacao/ (ver dados/README.md); o dashboard usa a mesma pasta como contingência
├── img/                ícone, prévia do link, pôster do pitch e fotos (créditos abaixo)
└── video/              pitch em vídeo legendado
```

O site usa de `dados/` só `meta`, `ranking_expansao`, `ranking_criterio`, `parametro_ranking`, `contexto_macro`,
`momento_expansao`, `momento_atual`, `indicadores_municipio` e `malha/ufs.topo.json`. Os outros arquivos da pasta
(`territorio.json` e as demais malhas) continuam sendo exportados porque o dashboard os usa quando a API não responde.

## Abrir localmente

Os módulos JavaScript e o `fetch` dos JSONs **não funcionam abrindo o `index.html` direto** (`file://`).
Use um servidor estático simples, a partir da raiz do repositório:

```powershell
python -m http.server 8000 --directory site
```

Depois abra http://localhost:8000.

Endereços do site anterior continuam valendo: `?municipio=<código IBGE>` leva à ficha da cidade no dashboard e
`?centro=…` ao simulador de região.

## Atualizar os dados

```powershell
# com o ambiente virtual ativo, na raiz do repositório
python -m src.exportacao.baixar_territorio   # só quando o IBGE mudar a divisão territorial
python -m src.exportacao.exportar_site       # regenera site/dados/*.json e a imagem de prévia
```

O `exportar_site.py` lê as tabelas `gold.*` com as credenciais do `.env` (o mesmo banco dos scripts de transformação),
conta as linhas de cada camada (números dos "Bastidores") e confere a soma dos pesos, as notas entre 0 e 100 e a
quantidade de cidades recomendadas antes de gravar; antes disso, roda o contrato de qualidade da gold
(`src/transformacao/qualidade.py`, relatório em `output/qualidade.json`) e só grava se ele aprovar. O site não calcula nota nem escolhe as recomendadas: só lê a gold.
Por isso, quando a gold muda, basta exportar e publicar que o site inteiro muda junto: cidades, frases, veredito e mostradores.
Se os dados passarem de 45 dias, o site mostra um aviso de que a atualização pode ter parado.

A **imagem de prévia do link** (`img/previa.jpg`, 1200 × 630, usada pelas tags `og:image` e `twitter:image`) é gerada por
`src/exportacao/gerar_previa.py` a partir dos próprios dados, com o Edge/Chrome sem janela; o `exportar_site.py` a refaz
no fim de cada exportação.

## Publicação

O site está no ar em **https://radar-expansao.lovelearning.com.br**.

Ele é servido pelo servidor autohospedado do projeto: um nginx em Docker, exposto à internet por um túnel, que serve a
pasta `site/` direto de um clone do repositório. Esse clone faz `git pull` da branch `junior` **a cada 10 minutos**,
então não há passo de build nem de deploy:

1. rode `exportar_site.py` (se os dados mudaram) e confira o site localmente;
2. faça commit e push em `site/` na branch `junior`;
3. em até 10 minutos a versão nova está no ar (confira, por exemplo, o `gerado_em` de `dados/meta.json`).

**Cache:** o `index.html` tem o marcador `__VERSAO__` (meta `radar-versao`, `?v=` no CSS, no `main.js`, no pôster e no
vídeo do pitch e no *import map* de todos os módulos; os JSONs de `dados/` também levam `?v=`). No servidor, o
`atualizar.sh` troca o marcador pelo hash do commit depois do `git pull`, e o `index.html` vai com
`Cache-Control: no-cache`; assim cada commit gera URLs novas e o navegador e o Cloudflare não seguram versão velha.
**Módulo novo em `js/` precisa entrar no import map do `index.html`.** Localmente o marcador fica literal e o site funciona igual.

## Movimento, acessibilidade e desempenho

- **Reduzir movimento:** com a opção do sistema ligada, tudo aparece pronto e parado (sem entradas, contagens nem varredura do radar).
- **Números:** o valor final já está na página desde o início; a contagem só roda quando a seção aparece na tela.
- **Leitores de tela:** link "Pular para as 5 cidades", títulos em ordem, mostradores com rótulo completo
  (valor e estado), semáforo sempre com texto além da cor.
- **Celular:** menu recolhido, seções em pilha, áreas de toque de 44 px.
- **Desempenho:** nenhuma biblioteca de terceiros (≈ 85 KB de CSS + JS); o topo aparece sem esperar o arquivo grande de
  indicadores, que só alimenta as frases das cidades; o vídeo do pitch só carrega quando o modal abre.

## Créditos

- Site (desenho e código da versão atual): **Rodrigo Vincensi**, do Squad DROP Database.

### Imagens

- `img/brasil-noite.jpg`: Brasil à noite, NASA Earth Observatory (Black Marble), domínio público, recortado na projeção do mapa.
- `img/academia-vazia.webp` e `img/treino-limao.webp`: imagens ilustrativas de academia geradas pelo squad com assistente de IA, sem marca nem academia real.
- `img/previa.jpg` e `img/pitch-poster.jpg`: geradas pelo projeto a partir dos próprios dados e do vídeo do pitch.
