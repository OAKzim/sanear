# Auditoria do notebook SANEAR

## Fonte e conferência local

O notebook [tratamento_corrigido.ipynb](../tratamento_corrigido.ipynb) lê o CSV nacional do SNIS, converte `id_municipio` para inteiro e mantém todas as colunas para os 20 geocódigos do dicionário `rmc`. Paulínia já aparece no notebook com o código `3536505`.

- A célula `ea009b14` procura `arquivos públicos/Dados unificados/br_mdr_snis_municipio_agua_esgoto.csv` a partir do diretório de execução. Na ausência de `arquivos públicos`, usa um caminho absoluto para a pasta `PI` desta máquina. O arquivo encontrado nesse caminho é idêntico, byte a byte, à cópia na raiz do repositório. A base nacional contém 119.256 linhas e 133 colunas.
- O filtro reproduzido sobre o CSV local retornou **470 chaves únicas `(id_municipio, ano)`**, com **20 municípios** e **28 anos** de **1995 a 2022**. Em 2022 há 20 registros. Em 1996 há um único município. A cobertura varia por ano e por indicador.
- As 470 linhas de ambos os CSVs da RMC coincidem com a fonte filtrada nos campos originais, após comparar números pelo valor. Os nomes coincidem com o dicionário `rmc`. O CSV com nomes tem 135 campos porque a gravação também inclui o índice do DataFrame em uma coluna sem cabeçalho.

## DataFrames e coleções propostas

| Estrutura | Célula | Função e destino |
| --- | --- | --- |
| `df` | `ea009b14` | Fonte intermediária nacional. O filtro de municípios produz a base para a carga. |
| `df_municipios` | `f555b9cd`, `a99bf84f` | Recorte de 470 × 133, salvo em [`dados_RMC.csv`](../dados_RMC.csv) com `index=False`. Alimenta os protótipos do grafo e é a base de `df_municipios_novo`. |
| `df_municipios_novo` | `ef62155c`, `8b7b2390` | Recorte de 470 × 134 com `nome_municipio`, salvo em [`dados_RMC_nomes.CSV`](../dados_RMC_nomes.CSV). Fonte proposta para `indicadores_rmc`, com um documento por município e ano, sem o índice serializado do pandas. Reúne os campos necessários às agregações e aos filtros municipais. |
| População residente do IBGE | [CSV complementar](../data/populacao_ibge_rmc.csv) | Fonte de `populacao_ibge`, com cobertura das 470 chaves do SNIS. Cada documento guarda a população total, o ano, o geocódigo e a origem da medida. |
| `df_conferência`, `df_rmc`, `contagem_series`, `resumo_rmc` | `a0eeddd8`, `1cdc0ad7` | Releitura e verificações dos mesmos 470 registros. O resumo com 20 linhas será referência para validar contagens por município. |
| `df_plot`, `df_heat`, `matriz_heat`, `matriz_freq`, `df_base`, `df_sem_outliers` | `a02e5585`, `88c242af` | Recortes e resultados calculados para os protótipos de perda de água. O dashboard pode calcular suas agregações a partir de `indicadores_rmc`. |
| Nós do [grafo bipartido](../claude/grafo_bipartito.html) | Séries de marcadores do Plotly | Fonte de `grafo_nos`, com 24 documentos para 2022. Cada nó tem tipo (`municipio` ou `criterio`), identificador, rótulo e atributos visuais. Os nós de município também têm `id_municipio`. |
| Arestas do [grafo bipartido](../claude/grafo_bipartito.html) | Série de linhas do Plotly | Fonte de `grafo_arestas`, com 50 documentos para 2022. Cada registro liga um município ao critério que ele atende e guarda os identificadores dos dois nós. |

A célula `d0aadbcb` contém a chamada a `preparar_dados_rmc.executar` dentro de uma string, de modo que ela fica inativa numa execução do notebook. O [script de preparação](../preparar_dados_rmc.py) tem fluxo próprio. Ele converte a chave para `geocodigo` textual e separa `municipios`, `populacao`, `indicadores_saneamento`, `infraestrutura`, `volumes_operacionais`, `financeiro_investimentos` e `outros_atributos` em `dados_rmc/`, além de gerar arquivos de conferência. Essa pasta está ausente no checkout atual. O [importador anterior](../mongo_importar.py) depende de `mongo_config.py`, também ausente do projeto. A proposta de carga segue o conjunto final nomeado do notebook.

## Plotagem e geração do grafo

| Célula ou arquivo | Implementação e saída |
| --- | --- |
| `a02e5585` | Seaborn e Matplotlib, com boxplot anual de perdas e tentativa de heatmap por grupo. Procura `municipio`, coluna ausente em `df_municipios`, e cai no heatmap de frequência por seis faixas. Para o heatmap do PDF, a chave municipal está disponível em `id_municipio` e `nome_municipio`. |
| `88c242af` | Boxplot e heatmap após remover valores fora de 1,5 IQR por ano. Usa o `df` nacional. A saída gravada mostra 94.086 observações antes do filtro e 92.700 depois. |
| `3330480c` | `construir_grafo_similaridade_rmc()` lê `dados_RMC.csv`, padroniza seis indicadores e calcula similaridade cosseno. Adiciona arestas com similaridade de pelo menos 0,60 ou entre os dois vizinhos mais similares por nó. Detecta comunidades por modularidade e usa um layout por forças no Plotly. Os nomes podem ser fornecidos pelo parâmetro `nomes_municipios`. Gera [`grafo_similaridade_rmc_2022.html`](../grafo_similaridade_rmc_2022.html). |
| `b761baea`, `8dff0218` | `gerar_mapa_grafo_seguro()` lê um DataFrame ou `dados_RMC.csv`, trata nulos com imputação ou exclusão configurável e plota as conexões em coordenadas municipais. Usa cosseno, limiar de 0,60 ou dois vizinhos. A cor representa perda de água. Gera [`mapa_grafo_rmc.html`](../mapa_grafo_rmc.html). O código referencia `RMC`, mas o notebook define o dicionário como `rmc`. O resultado armazenado requer conferência após resolver essa dependência. |
| [`claude/grafo_rmc.py`](../claude/grafo_rmc.py) | Protótipo de similaridade. Lê `dados_RMC_nomes.CSV` por um caminho absoluto de outro ambiente, usa cinco indicadores padronizados, similaridade `1 / (1 + distância euclidiana)` e três vizinhos. Gera `grafo_rmc_mapa.html` e `grafo_rmc_arestas.csv`. O CSV de arestas presente em `claude/` tem 43 registros. |

Os dois grafos do notebook têm saídas gravadas de 20 nós e 25 arestas em 2022. Essas são contagens do notebook salvo. A conferência local desta auditoria executou a comparação dos CSVs, sem recalcular os grafos.

## Grafo oficial

O grafo escolhido é [Municípios da RMC × faixas de desempenho (2022)](../claude/grafo_bipartito.html). A leitura dos dados embutidos no `Plotly.newPlot` confirmou 20 nós municipais associados aos geocódigos do CSV, quatro nós de critério e 50 arestas únicas. Os 100 extremos das arestas foram identificados pelas coordenadas `x` e `y` dos nós. A cor de cada município corresponde ao total de critérios atingidos, de zero a quatro.

| Critério no HTML | Municípios conectados |
| --- | ---: |
| Perda de água até a mediana, exibida como 32,5% | 10 |
| Coleta de esgoto de pelo menos 90% | 10 |
| Tratamento de esgoto de pelo menos 90% | 15 |
| Arrecadação de pelo menos 1 vez a despesa de exploração | 15 |

A carga deve ler as séries JSON já gravadas no HTML, sem executar o JavaScript da página, preservar as posições e conexões e carregar somente o ano disponível, 2022. O critério de perdas tem um limiar arredondado para exibição no HTML. As arestas gravadas são a fonte para definir quais municípios atendem a esse critério.

## Divergências com o PDF

O [PDF de referência](../Gr%C3%A1ficos%20-%20SANEAR.pdf) lista seis gráficos e um grafo. As colunas indicadas para mapa de calor, dispersão, cascata, ranking de energia e boxplot financeiro estão presentes. Entre os 470 registros há, por exemplo, 60 sem o índice de perda, 74 sem o investimento total do prestador e 113 sem o consumo elétrico do sistema de água. Esses vazios precisam ser considerados nas agregações.

- **Grafo.** O PDF descreve similaridade municipal ponderada, com indicadores normalizados que incluem energia. O grafo escolhido conecta municípios aos quatro critérios da tabela, com arestas sem peso e sem um critério de energia. O ranking de intensidade energética continua entre os seis gráficos do dashboard.
- **População total do IBGE.** O CSV do SNIS traz medidas urbanas e de atendimento. A série municipal total foi complementada com estimativas, censos e contagens oficiais do IBGE, conforme [as fontes na especificação](graficos_spec.md#fontes-da-população). O cruzamento conferiu uma observação do IBGE para cada uma das 470 chaves. A fonte registra a população atendida de esgoto como `populacao_atentida_esgoto`, grafia já indicada no PDF.

O notebook e os CSVs foram inspecionados em modo de leitura. Esta auditoria não executou o importador nem acessou o Atlas.
