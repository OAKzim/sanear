# SANEAR

Dashboard de saneamento da Região Metropolitana de Campinas. O FastAPI consulta e agrega os dados no MongoDB Atlas. Os gráficos usam Plotly.js e o grafo usa vis-network.

## 1. Preparar o ambiente

Use Python 3.12. Na raiz do projeto, execute no PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Em macOS ou Linux, ative com `source .venv/bin/activate` e copie o exemplo com `cp .env.example .env`.

## 2. Configurar o Atlas

1. Crie ou use um cluster gratuito **M0** no MongoDB Atlas.
2. Crie um usuário de banco em **Database Access**, com leitura e escrita no banco `sanear`.
3. Em **Network Access**, adicione o IP público da máquina que executará a carga e a API.
4. No Atlas, abra **Connect → Drivers**. Preencha `MONGODB_URI` no arquivo local `.env` com a URI fornecida e a senha do usuário de banco. Codifique caracteres reservados da senha para uso na URI. `MONGODB_DATABASE` permite escolher outro nome, com `sanear` como padrão. O arquivo `.env` é ignorado pelo Git.

## 3. Exportar e conferir

```powershell
python scripts/export_to_mongo.py --dry-run
python scripts/export_to_mongo.py
python -m unittest discover -s tests -v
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
uvicorn app.main:app --reload
```

Acesse [o dashboard em localhost](http://127.0.0.1:8000/) ou [a documentação da API](http://127.0.0.1:8000/docs). O navegador recebe dados somente pelos endpoints FastAPI. A conexão externa do navegador serve para carregar as bibliotecas gratuitas de visualização.

## Origem dos dados

O exportador lê os CSVs já gerados pelo notebook e o recorte oficial do IBGE. Para o grafo, extrai as séries gravadas no HTML bipartido de 2022. A auditoria descreve as fontes e os problemas dos protótipos anteriores. A especificação registra os filtros, as agregações e as referências do IBGE. [Auditoria](docs/auditoria.md) · [Especificação](docs/graficos_spec.md)
