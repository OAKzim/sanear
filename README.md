# SANEAR

Dashboard de saneamento da Região Metropolitana de Campinas. O FastAPI consulta e agrega os dados no MongoDB Atlas. Os gráficos usam Plotly.js e o grafo usa vis-network.

## 1. Preparar o ambiente

Use Python 3.12. No Windows, abra o PowerShell na raiz do projeto.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

Se você instalou o Python pelo `uv`, pode criar o ambiente com `uv venv --python 3.12 .venv` e instalar os pacotes com `uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt`. Se o ambiente já estiver criado, use diretamente o executável da pasta `.venv`.

Em macOS ou Linux, crie o ambiente com `python3.12 -m venv .venv`, ative com `source .venv/bin/activate` e instale com `python -m pip install -r requirements.txt`. Se o `.env` ainda não existir, copie o exemplo com `cp .env.example .env`.

## 2. Configurar o Atlas

1. Crie ou use um cluster gratuito **M0** no MongoDB Atlas.
2. Crie um usuário de banco em **Database Access**, com leitura e escrita no banco `sanear`.
3. Em **Network Access**, adicione o IP público da máquina que executará a carga e a API.
4. No Atlas, abra **Connect → Drivers**. Preencha `MONGODB_URI` no arquivo local `.env` com a URI fornecida e a senha do usuário de banco. Codifique caracteres reservados da senha para uso na URI. `MONGODB_DATABASE` permite escolher outro nome, com `sanear` como padrão. O arquivo `.env` é ignorado pelo Git.

## 3. Exportar e conferir

```powershell
.\.venv\Scripts\python.exe scripts/export_to_mongo.py --dry-run
.\.venv\Scripts\python.exe scripts/export_to_mongo.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

| Coleção | Contagem esperada na versão ativa |
| --- | ---: |
| `indicadores_rmc` | 470 |
| `populacao_ibge` | 470 |
| `grafo_nos` | 24 |
| `grafo_arestas` | 50 |

A primeira linha valida os arquivos locais. A segunda grava lotes de até 5.000 operações e ativa a versão depois de validar as quatro contagens. Repetir a carga com o mesmo conteúdo reutiliza os documentos. Versões anteriores ficam no banco e a API lê a versão indicada em `cargas`. O teste no banco usa o `.env` e compara a versão ativa às contagens calculadas localmente.

## 4. Rodar o dashboard

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Em macOS ou Linux, substitua `.\.venv\Scripts\python.exe` por `python` nos comandos, com o ambiente ativo. Mantenha o terminal aberto e acesse [o dashboard em localhost](http://127.0.0.1:8000/) ou [a documentação da API](http://127.0.0.1:8000/docs). O navegador recebe dados pelos endpoints FastAPI e carrega as bibliotecas de visualização de CDNs públicas.

## Origem dos dados

O exportador lê os CSVs já gerados pelo notebook e o recorte oficial do IBGE. Para o grafo, extrai as séries gravadas no HTML bipartido de 2022. A auditoria descreve as fontes e os problemas dos protótipos anteriores. A especificação registra os filtros, as agregações e as referências do IBGE. [Auditoria](docs/auditoria.md) · [Especificação](docs/graficos_spec.md)
