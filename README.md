# SANEAR

Dashboard de saneamento da Região Metropolitana de Campinas (RMC), com seis gráficos e um grafo de desempenho municipal. O preparo filtra os 20 municípios na base nacional do SNIS; o FastAPI consulta e agrega os dados no MongoDB Atlas. A interface usa Plotly.js e vis-network.

## Estrutura versionada

```text
sanear/
|-- .env.example
|-- .gitignore
|-- README.md
|-- requirements.txt
|-- br_mdr_snis_municipio_agua_esgoto.csv
|-- app/
|   |-- db.py
|   |-- graficos.py
|   |-- main.py
|   `-- static/
|       |-- dashboard.css
|       |-- dashboard.js
|       `-- index.html
|-- data/
|   `-- populacao_ibge_rmc.csv
|-- docs/
|   |-- auditoria.md
|   `-- graficos_spec.md
|-- scripts/
|   |-- config.py
|   |-- preparar_dados.py
|   |-- gerar_grafo.py
|   `-- export_to_mongo.py
`-- tests/
    |-- test_app.py
    |-- test_preparo.py
    |-- test_export.py
    `-- test_grafo.py
```

`data/generated/` é criada durante o preparo e ignorada pelo Git. O único arquivo nacional original é `br_mdr_snis_municipio_agua_esgoto.csv`. **Exceção autorizada:** `data/populacao_ibge_rmc.csv` permanece versionado porque a população total oficial não pode ser deduzida das medidas de atendimento e população urbana do SNIS. São 470 observações com suas fontes, descritas na [especificação](docs/graficos_spec.md#fontes-da-população).

## Pré-requisitos

- Python 3.12 e Git.
- Dependências de `requirements.txt`: FastAPI, Uvicorn, PyMongo, python-dotenv, pandas e NumPy.
- MongoDB Atlas para publicar e consultar os dados do painel; o preparo e os testes locais funcionam sem o banco.
- Internet para instalar dependências, acessar o Atlas e carregar as bibliotecas visuais pelas CDNs. O preparo não baixa dados externos.
- Node.js é opcional, usado apenas na verificação de sintaxe do JavaScript.

Os comandos abaixo partem da raiz do repositório. Os caminhos padrão dos scripts são resolvidos a partir dos próprios arquivos, sem depender de caminhos pessoais ou do diretório de trabalho. Caminhos personalizados passados por argumentos são relativos ao terminal.

## Instalação

Para uma cópia local da branch já criada:

```text
git switch projeto-limpo
```

Depois de publicar a branch no GitHub, uma instalação nova pode usar `git clone --branch projeto-limpo https://github.com/OAKzim/sanear.git` e `cd sanear`.

### Windows (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

### Linux ou macOS

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
```

## Configuração do MongoDB Atlas

1. Crie ou utilize um cluster no Atlas e um usuário de banco com leitura e escrita no banco escolhido.
2. Autorize o IP da máquina em **Network Access**.
3. Em **Connect → Drivers**, obtenha a URI e preencha o `.env` local. Codifique os caracteres reservados da senha na URI.

```dotenv
MONGODB_URI=
MONGODB_DATABASE=sanear
```

`MONGODB_URI` recebe a URI real somente no arquivo local. `MONGODB_DATABASE` tem o padrão `sanear`. O `.env` e os demais arquivos de credenciais são ignorados pelo Git; `.env.example` contém apenas as chaves sem segredos.

## Ordem de execução

1. Preparar `data/generated/indicadores_rmc.csv` a partir do SNIS nacional, incluindo a normalização do índice de energia de Santo Antônio de Posse.
2. Validar a carga com `--dry-run`: o exportador reaplica a normalização de forma idempotente, gera o HTML do grafo, lê esse HTML e monta as coleções, nessa ordem, sem conectar ao Atlas.
3. Executar os testes locais.
4. Publicar os dados no Atlas quando desejar atualizar a carga ativa.
5. Iniciar o servidor web.

Existe uma dependência real do exportador em relação ao HTML do grafo: dele saem os documentos de `grafo_nos` e `grafo_arestas`. A construção ocorre obrigatoriamente dentro de `preparar_carga()`, antes da leitura do HTML e antes de qualquer publicação. Portanto, não é necessário executar `gerar_grafo.py` separadamente; esse comando serve para inspecionar o HTML. Se a geração falhar, o exportador interrompe a operação. O fluxo completo é **SNIS → recorte e normalização → CSV derivado → geração do grafo → leitura do HTML → carga local → publicação no Atlas**. A população do IBGE entra na validação da carga como fonte complementar.

### Windows (PowerShell)

```powershell
.\.venv\Scripts\python.exe scripts/preparar_dados.py
.\.venv\Scripts\python.exe scripts/export_to_mongo.py --dry-run
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# Publica no Atlas configurado no .env:
.\.venv\Scripts\python.exe scripts/export_to_mongo.py

# Mantém o servidor aberto no terminal:
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

### Linux ou macOS

```bash
.venv/bin/python scripts/preparar_dados.py
.venv/bin/python scripts/export_to_mongo.py --dry-run
.venv/bin/python -m unittest discover -s tests -v

# Publica no Atlas configurado no .env:
.venv/bin/python scripts/export_to_mongo.py

# Mantém o servidor aberto no terminal:
.venv/bin/python -m uvicorn app.main:app --reload
```

Acesse [o dashboard](http://127.0.0.1:8000/) e [a documentação da API](http://127.0.0.1:8000/docs). O painel lê a versão ativa no Atlas; arquivos locais novos passam a aparecer no painel depois da publicação.

## Preparação dos dados e geração do grafo

[`preparar_dados.py`](scripts/preparar_dados.py) concentra o tratamento necessário à aplicação: normaliza o identificador municipal, filtra os 20 geocódigos, acrescenta `nome_municipio`, valida anos e chaves e aplica a correção de energia descrita abaixo antes de gravar o CSV. Os demais indicadores permanecem como observados; não há corte de índices em 0–100, remoção de linhas ou preenchimento das lacunas.

A saída padrão contém 470 registros de 1995 a 2022 e 136 colunas: as 134 anteriores e duas colunas de rastreabilidade, sem índice serializado. Há um registro por chave `(id_municipio, ano)`, e a disponibilidade varia ao longo do período. Para personalizar o preparo, utilize `--entrada base.csv --saida recorte.csv`.

### Correção localizada do índice de energia

A função `normalizar_energia_posse()` trata somente `indice_consumo_energia_agua` de Santo Antônio de Posse (`3548005`). Um pico precisa ser **estritamente maior que três vezes a mediana histórica do município e, ao mesmo tempo, três vezes a mediana dos outros municípios da RMC no mesmo ano**. As referências usam observações positivas e finitas, com pelo menos três observações em cada referência; na falta delas, nenhum valor é estimado. O fator três é uma regra conservadora deste projeto, não um teste que comprove erro de medição.

Os picos são substituídos pela mediana histórica do próprio município, excluindo os picos identificados. A mediana reduz a influência dos extremos e preserva o patamar local. Nos dados versionados, a mediana inicial é 0,97; a mediana de reposição é 0,94. Os valores de 2016 (2,42), 2019 e 2020 (1,78) continuam observados. As lacunas de 2012–2015 continuam ausentes; não são criadas linhas para anos sem registro. Paulínia e todos os outros municípios permanecem inalterados.

| Ano | Índice observado | Índice corrigido | Mediana dos demais municípios no ano |
| --- | ---: | ---: | ---: |
| 2017 | 6,48 | 0,94 | 0,77 |
| 2018 | 7,00 | 0,94 | 0,80 |

O CSV e os documentos em `indicadores_rmc` carregam `indice_consumo_energia_agua_original` e `indice_consumo_energia_agua_tratamento`. O tratamento informa `observado`, `ausente` ou `corrigido_mediana_historica`. O índice corrigido é uma **estimativa estatística**, sem substituir o valor na base nacional. Repetir o tratamento utiliza a coluna original e produz o mesmo resultado; o exportador também o aplica para impedir que um CSV antigo ou informado por `--snis` contorne a correção. O preparo imprime os registros corrigidos no terminal, sem criar outro arquivo de auditoria.

O gráfico de energia originalmente usa consumo elétrico dividido pelo volume produzido. Para refletir a correção autorizada, somente nos registros corrigidos de Posse a agregação usa `índice corrigido × volume` como consumo estimado. Mantém a soma dos consumos dividida pela soma dos volumes no período e o cálculo original nos demais registros; as colunas de consumo e volume permanecem intactas. O hover informa quantos anos usam estimativa por mediana. Cargas antigas sem a marcação continuam com o cálculo original. O grafo bipartido não utiliza esse índice e mantém os seus critérios.

O grafo bipartido usa os municípios de **2022** e quatro critérios:

| Critério | Conexão criada quando |
| --- | --- |
| Perdas | Índice de perda de água ≤ mediana dos municípios em 2022 |
| Cobertura | Coleta de esgoto ≥ 90% |
| Tratamento | Tratamento de esgoto ≥ 90% |
| Finanças | Arrecadação / despesa de exploração ≥ 1, com despesa positiva |

A mediana usa a precisão do CSV; o rótulo exibe uma casa decimal. Valores ausentes não criam conexões para o critério correspondente. A função `gerar_grafo()` grava `data/generated/grafo_bipartito.html`, substituindo a versão anterior. O exportador sempre executa essa geração antes de extrair nós e arestas, inclusive com `--dry-run`; uma falha interrompe a carga.

Para gerar somente o HTML, depois do preparo:

```powershell
.\.venv\Scripts\python.exe scripts/gerar_grafo.py
```

No Linux, use `.venv/bin/python scripts/gerar_grafo.py`. Abra o HTML no navegador com internet para carregar o Plotly pela CDN. O gerador aceita `--snis recorte.csv --saida grafo.html`. O exportador aceita `--snis recorte.csv --populacao ibge.csv --grafo grafo.html`; `--grafo` define o arquivo que será gerado e lido, sobrescrevendo seu conteúdo.

## Publicação e coleções

| Coleção | Contagem com as fontes versionadas |
| --- | ---: |
| `indicadores_rmc` | 470 |
| `populacao_ibge` | 470 |
| `grafo_nos` | 24 |
| `grafo_arestas` | 50 |

O exportador prepara toda a carga localmente antes de abrir a conexão. Publica lotes de até 5.000 operações e só ativa a versão em `cargas` depois de conferir as quatro contagens. O mesmo conteúdo reutiliza a mesma versão; versões anteriores permanecem no banco. As coleções e suas chaves são mantidas, com as duas colunas de rastreabilidade nos indicadores. Após publicar a nova carga, o gráfico aplica o tratamento descrito acima; os demais pipelines permanecem iguais. **Executar sem `--dry-run` grava no Atlas e atualiza a versão ativa.**

## Testes e manutenção

A suíte padrão não acessa o Atlas. Ela verifica tratamento de dados, geração e leitura do grafo, contagens, conversão BSON, rotas HTTP/ASGI, arquivos da interface e filtros. Os testes da API utilizam dados simulados em memória; não comprovam a execução dos pipelines em um servidor MongoDB real.

A consulta opcional ao banco é somente de leitura e exige uma carga já publicada:

```powershell
$env:SANEAR_TEST_ATLAS = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_export.py -k test_contagens_da_carga_ativa_no_atlas -v
Remove-Item Env:SANEAR_TEST_ATLAS
```

No Linux: `SANEAR_TEST_ATLAS=1 .venv/bin/python -m unittest discover -s tests -p test_export.py -k test_contagens_da_carga_ativa_no_atlas -v`.

Opcionalmente, execute `node --check app/static/dashboard.js`. CSVs derivados, JSONs, HTMLs de protótipos, ambientes, caches, logs e credenciais não devem ser adicionados ao Git. O HTML, CSS e JavaScript em `app/static/` são fontes da interface e permanecem versionados.

O [relatório de reorganização](docs/auditoria.md) registra o inventário, as dependências, as exclusões e a validação. A [especificação dos gráficos](docs/graficos_spec.md) descreve as agregações e as fontes populacionais.
