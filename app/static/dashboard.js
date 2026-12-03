const byId = (id) => document.getElementById(id);
const cards = [...document.querySelectorAll("[data-endpoint]")];
const startYear = byId("start-year");
const endYear = byId("end-year");
const municipalOptions = byId("municipal-options");
const municipalFilter = byId("municipal-filter");
const palette = { water: "#1874a5", sewer: "#13806b", population: "#775b9c", amber: "#c66f2d" };
const sources = {
  estimativa_arquivo: "Estimativa do IBGE",
  sidra_6579: "Estimativa do IBGE · SIDRA 6579",
  contagem_1996: "Contagem da População 1996",
  populacao_2007: "IBGE · contagem e estimativas de 2007",
  sidra_202: "Censo Demográfico · SIDRA 202",
  sidra_4714: "Censo Demográfico 2022 · SIDRA 4714",
};
let metadata;
let currentRequest;
let network;
const count = new Intl.NumberFormat("pt-BR");

async function fetchJSON(path, signal) {
  try {
    const response = await fetch("/api/" + path, { signal, cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) {
      const error = new Error(typeof payload.detail === "string" ? payload.detail : "Filtros inválidos.");
      error.status = response.status;
      throw error;
    }
    return payload;
  } catch (error) {
    if (error.name === "AbortError" || error.status) throw error;
    throw new Error("A API local está inacessível.");
  }
}

function setStatus(text, error = false) {
  byId("status-copy").textContent = text;
  byId("dashboard-status").dataset.error = String(error);
  byId("retry").hidden = !error;
}

function setCardStatus(card, message) {
  const surface = card.querySelector(".graph-content") ?? card.querySelector(".plot");
  surface.hidden = Boolean(message);
  const status = card.querySelector(".chart-status");
  status.textContent = message;
  status.hidden = !message;
}

function municipalityIds() {
  return [...municipalOptions.querySelectorAll("input:checked")].map((input) => Number(input.value));
}

function updateMunicipalSummary() {
  const selected = municipalityIds();
  const label = selected.length === 1
    ? metadata.municipios.find((m) => m.id === selected[0]).nome
    : count.format(selected.length) + " municípios";
  byId("municipal-summary").textContent = selected.length ? label : "Todos os municípios";
}

function resetFilters() {
  endYear.value = metadata.anos.at(-1);
  startYear.value = metadata.anos.at(Math.max(-5, -metadata.anos.length));
  municipalOptions.querySelectorAll("input").forEach((input) => { input.checked = false; });
  updateMunicipalSummary();
}

function setupFilters() {
  for (const select of [startYear, endYear]) {
    select.replaceChildren(...metadata.anos.map((year) => new Option(year, year)));
    select.disabled = false;
  }
  metadata.municipios.sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
  municipalOptions.replaceChildren(...metadata.municipios.map((municipio) => {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = municipio.id;
    label.append(input, municipio.nome);
    return label;
  }));
  byId("apply").disabled = false;
  byId("reset").disabled = false;
  resetFilters();
}

const layout = {
  autosize: true,
  height: 350,
  margin: { l: 61, r: 24, b: 53, t: 30 },
  font: { family: "Segoe UI, system-ui, sans-serif", color: "#29464f", size: 12 },
  hoverlabel: { bgcolor: "#13323e", font: { color: "white" } },
  paper_bgcolor: "#fff",
  plot_bgcolor: "#fff",
  separators: ",.",
};
const axis = { gridcolor: "#e6eef0", zerolinecolor: "#a9bec4", automargin: true };
const formatYear = { ...axis, dtick: 1, title: { text: "Ano" } };
const hoverEnd = "<extra></extra>";
const reference = (x0, x1, y0, y1, xref = "x", yref = "y") => ({
  type: "line", x0, x1, y0, y1, xref, yref, layer: "below",
  line: { color: "#899da4", width: 1, dash: "dot" },
});

function cobertura(rows) {
  const names = { agua: "Atendida com água", esgoto: "Atendida com esgoto", total: "População total (IBGE)" };
  const colors = { agua: palette.water, esgoto: palette.sewer, total: palette.population };
  const traces = Object.keys(names).map((key) => ({
    type: "scatter", mode: "lines+markers", name: names[key], x: rows.map((r) => r.ano),
    y: rows.map((r) => r[key]), connectgaps: false,
    line: { color: colors[key], width: 2.5, dash: key === "total" ? "dash" : "solid" },
    marker: { size: 6 },
    customdata: rows.map((r) => [r["n_" + key], key === "total"
      ? (r.fontes ?? []).map((source) => sources[source] ?? "IBGE").join(", ") : "SNIS"]),
    hovertemplate: "<b>" + names[key] + "</b><br>%{x} · %{y:,.0f} habitantes<br>%{customdata[0]} municípios<br>%{customdata[1]}" + hoverEnd,
  }));
  return [traces, {
    xaxis: { ...formatYear, nticks: 8, dtick: undefined, tickformat: "d" },
    yaxis: { ...axis, title: { text: "Habitantes" }, rangemode: "tozero" },
    legend: { orientation: "h", y: -0.26, yanchor: "top" },
    margin: { ...layout.margin, b: 88 },
  }];
}

function perdas(rows, filters) {
  if (!rows.some((r) => r.perda !== null)) return null;
  const nomes = metadata.municipios.filter((m) => !filters.municipios.length || filters.municipios.includes(m.id));
  const years = metadata.anos.filter((year) => year >= filters.start && year <= filters.end);
  const values = new Map(rows.map((r) => [r.id_municipio + "/" + r.ano, r.perda]));
  return [[{
    type: "heatmap", x: years.map(String), y: nomes.map((m) => m.nome),
    z: nomes.map((m) => years.map((ano) => values.get(m.id + "/" + ano) ?? null)),
    colorscale: [[0, "#ecf8f5"], [0.4, "#8ecec3"], [0.7, "#398e98"], [1, "#163c64"]],
    xgap: 1.5, ygap: 1.5, hoverongaps: false,
    colorbar: { title: { text: "%" }, thickness: 10, len: 0.84 },
    hovertemplate: "<b>%{y}</b><br>%{x} · %{z:.1f}%" + hoverEnd,
  }], {
    height: Math.max(350, nomes.length * 18 + 92),
    xaxis: { ...axis, type: "category", title: { text: "Ano" }, tickangle: years.length > 10 ? -45 : 0 },
    yaxis: { ...axis, autorange: "reversed", tickfont: { size: 11 } },
    margin: { l: 78, r: 24, b: 52, t: 24 },
  }];
}

function investimentos(rows) {
  const tamanhos = rows.map((r) => Math.max(2000, r.populacao ?? 0));
  return [[{
    type: "scatter", mode: "markers", text: rows.map((r) => r.municipio),
    x: rows.map((r) => r.investimento), y: rows.map((r) => r.avanco),
    marker: {
      size: tamanhos, sizemode: "area", sizeref: 2 * Math.max(...tamanhos) / 40 ** 2,
      sizemin: 5, color: palette.sewer, opacity: 0.72, line: { color: "#074d47", width: 1 },
    },
    customdata: rows.map((r) => [r.inicio, r.fim, r.anos_validos,
      r.populacao === null ? "Sem registro" : count.format(r.populacao)]),
    hovertemplate: "<b>%{text}</b><br>Investimento: R$ %{x:,.0f}<br>Avanço: %{y:+.1f} p.p.<br>Tratamento: %{customdata[0]:.1f}% para %{customdata[1]:.1f}%<br>Anos com investimento: %{customdata[2]}<br>População urbana: %{customdata[3]}" + hoverEnd,
  }], {
    xaxis: { ...axis, title: { text: "Investimento acumulado (R$)" } },
    yaxis: { ...axis, title: { text: "Mudança no tratamento (p.p.)" } },
    shapes: [reference(0, 1, 0, 0, "paper")],
  }];
}

function redes(rows, filters) {
  const traces = rows.map((r, index) => ({
    type: "waterfall", orientation: "v", name: r.rede === "agua" ? "Rede de água" : "Rede de esgoto",
    measure: ["absolute", "relative", "total"],
    x: [String(filters.start), "Variação", String(filters.end)],
    y: [r.inicio, r.variacao, null],
    customdata: [[r.inicio, r.municipios], [r.variacao, r.municipios], [r.fim, r.municipios]],
    xaxis: index ? "x2" : "x", yaxis: index ? "y2" : "y",
    increasing: { marker: { color: palette.sewer } },
    decreasing: { marker: { color: palette.amber } },
    totals: { marker: { color: r.rede === "agua" ? palette.water : palette.population } },
    connector: { line: { color: "#a1b2b7" } },
    hovertemplate: "<b>%{x}</b><br>%{customdata[0]:,.1f} km<br>%{customdata[1]} municípios" + hoverEnd,
  }));
  const xaxis = { ...axis, type: "category" };
  const yaxis = { ...axis, title: { text: "km", standoff: 4 } };
  return [traces, {
    showlegend: false,
    grid: { rows: 1, columns: traces.length, pattern: "independent", xgap: 0.22 },
    xaxis, xaxis2: xaxis, yaxis, yaxis2: yaxis,
    annotations: traces.map((trace, i) => ({
      text: trace.name, showarrow: false, x: 0.5, y: 1.05,
      xref: i ? "x2 domain" : "x domain", yref: "paper",
    })),
  }];
}

function energia(rows) {
  return [[{
    type: "bar", orientation: "h",
    x: rows.map((r) => r.intensidade), y: rows.map((r) => r.municipio),
    customdata: rows.map((r) => [r.anos_validos, r.anos_corrigidos ?? 0]),
    marker: { color: palette.water },
    hovertemplate: "<b>%{y}</b><br>%{x:.3f} kWh/m³<br>%{customdata[0]} anos com dados<br>%{customdata[1]} anos com estimativa por mediana" + hoverEnd,
  }], {
    height: Math.max(330, 23 * rows.length + 86),
    xaxis: { ...axis, title: { text: "kWh/m³" }, rangemode: "tozero" },
    yaxis: { ...axis, type: "category", autorange: "reversed", tickfont: { size: 11 } },
    margin: { ...layout.margin, l: 112 },
  }];
}

function financas(rows) {
  return [[{
    type: "box", orientation: "h",
    y: rows.map((r) => r.municipio),
    q1: rows.map((r) => r.q1), median: rows.map((r) => r.mediana), q3: rows.map((r) => r.q3),
    lowerfence: rows.map((r) => r.bigode_inferior), upperfence: rows.map((r) => r.bigode_superior),
    customdata: rows.map((r) => [r.n, r.extremos]),
    fillcolor: "#d0e9e5", line: { color: palette.sewer }, boxpoints: false,
    hovertemplate: "<b>%{y}</b><br>%{x:.2f}×<br>%{customdata[0]} anos · %{customdata[1]} extremos" + hoverEnd,
    name: "Arrecadação / despesa",
  }], {
    height: Math.max(330, 23 * rows.length + 86),
    xaxis: { ...axis, title: { text: "Arrecadação / despesa (vezes)" }, ticksuffix: "×", rangemode: "tozero" },
    yaxis: { ...axis, type: "category", autorange: "reversed", tickfont: { size: 11 } },
    shapes: [reference(1, 1, 0, 1, "x", "paper")],
    margin: { ...layout.margin, l: 112 },
  }];
}

const charts = { cobertura, perdas, investimentos, redes, energia, financas };

function renderGraph(card, graph) {
  if (!window.vis?.Network) throw new Error("A biblioteca do grafo está indisponível.");
  network?.destroy();
  const towns = graph.nos.filter((node) => node.tipo === "municipio");
  const criteria = graph.nos.filter((node) => node.tipo === "criterio");
  const nodesById = new Map(graph.nos.map((n) => [n.no_id, n]));
  const links = new Map(graph.nos.map((n) => [n.no_id, []]));
  for (const edge of graph.arestas) {
    links.get(edge.municipio).push(edge.criterio);
    links.get(edge.criterio).push(edge.municipio);
  }
  const shades = ["#b6d4e2", "#84b2ca", "#518eae", "#286c92", "#1b4060"];
  const nodes = graph.nos.map((node) => {
    const municipal = node.tipo === "municipio";
    const color = municipal ? shades[node.criterios_atingidos] : node.cor;
    const label = municipal ? node.rotulo : node.grupo;
    const title = document.createElement("div");
    title.textContent = municipal ? node.detalhes.join(" · ") : node.rotulo;
    return {
      id: node.no_id, label, title, x: node.x * 140, y: -node.y * 140,
      size: Math.max(8, node.tamanho * 0.55), shape: municipal ? "dot" : "diamond",
      color: { background: color, border: "#fff", highlight: { background: color, border: "#173e4c" } },
    };
  });
  const edges = graph.arestas.map((edge) => ({ from: edge.municipio, to: edge.criterio }));
  network = new vis.Network(card.querySelector(".network"), { nodes, edges }, {
    physics: false, edges: { smooth: false, color: { color: "#aabdbe", highlight: "#254e6e" }, width: 1.25 },
    nodes: { borderWidth: 1.4, font: { color: "#1a3640", face: "Segoe UI", size: 13,
      strokeWidth: 3, strokeColor: "#fbfdfd" } },
    interaction: { hover: true, tooltipDelay: 180, navigationButtons: false },
  });
  network.fit();
  const details = byId("graph-details");
  details.hidden = true;
  details.replaceChildren();
  network.on("selectNode", ({ nodes: selected }) => {
    const node = nodesById.get(selected[0]);
    if (!node) return;
    const connected = links.get(node.no_id).map((id) => nodesById.get(id).rotulo);
    const name = document.createElement("strong");
    name.textContent = node.rotulo;
    const lines = node.tipo === "municipio" ? node.detalhes.slice(1) : [];
    details.replaceChildren(name, document.createElement("br"),
      [...lines, connected.length ? connected.join(", ") : "Nenhuma conexão no recorte."].join(" · "));
    details.hidden = false;
  });
  network.on("deselectNode", () => { details.hidden = true; });
  byId("graph-count").textContent = count.format(towns.length) + " municípios · "
    + count.format(graph.arestas.length) + " vínculos · " + graph.ano;
  byId("graph-legend").replaceChildren(...criteria.map((criterion) => {
    const label = document.createElement("span");
    label.className = "legend-item";
    const dot = document.createElement("span");
    dot.className = "legend-dot";
    dot.style.backgroundColor = criterion.cor;
    label.append(dot, criterion.grupo);
    return label;
  }));
}

async function loadDashboard() {
  const filterError = byId("filter-error");
  filterError.hidden = true;
  const filters = { start: Number(startYear.value), end: Number(endYear.value), municipios: municipalityIds() };
  if (filters.start > filters.end) {
    filterError.textContent = "O ano final deve ser igual ou posterior ao ano inicial.";
    filterError.hidden = false;
    return;
  }
  municipalFilter.open = false;
  currentRequest?.abort();
  const request = new AbortController();
  currentRequest = request;
  setStatus("Atualizando os gráficos…");
  let failures = 0;
  await Promise.all(cards.map(async (card) => {
    const endpoint = card.dataset.endpoint;
    if (["redes", "investimentos"].includes(endpoint) && filters.start === filters.end) {
      setCardStatus(card, "Escolha dois anos distintos para comparar.");
      return;
    }
    setCardStatus(card, "Carregando…");
    const params = new URLSearchParams();
    if (endpoint !== "grafo") {
      params.set("ano_inicio", filters.start);
      params.set("ano_fim", filters.end);
    }
    filters.municipios.forEach((id) => params.append("municipio", id));
    try {
      const data = await fetchJSON(endpoint + "?" + params, request.signal);
      if (request.signal.aborted) return;
      if (endpoint === "grafo") {
        if (!data.nos.some((node) => node.tipo === "municipio")) {
          setCardStatus(card, "Grafo indisponível para os municípios selecionados.");
          return;
        }
        setCardStatus(card, "");
        renderGraph(card, data);
        return;
      }
      const result = data.length ? charts[endpoint](data, filters) : null;
      if (!result) {
        setCardStatus(card, "Sem dados para esse recorte.");
        return;
      }
      if (!window.Plotly) throw new Error("A biblioteca dos gráficos está indisponível.");
      setCardStatus(card, "");
      await Plotly.react(card.querySelector(".plot"), result[0], { ...layout, ...result[1] }, {
        responsive: true, displaylogo: false,
        modeBarButtonsToRemove: ["lasso2d", "select2d"],
        toImageButtonOptions: { format: "png", filename: "sanear-" + endpoint, scale: 2 },
      });
    } catch (error) {
      if (request.signal.aborted) return;
      failures++;
      setCardStatus(card, error.message || "Falha ao carregar o gráfico.");
    }
  }));
  if (request.signal.aborted) return;
  const n = filters.municipios.length || metadata.municipios.length;
  const description = String(filters.start) + (filters.start === filters.end ? "" : " a " + filters.end)
    + " · " + count.format(n) + (n === 1 ? " município" : " municípios");
  setStatus(failures ? "Alguns componentes não puderam ser carregados." : description, Boolean(failures));
}

async function initialize() {
  if (metadata) {
    await loadDashboard();
    return;
  }
  setStatus("Consultando os dados disponíveis…");
  cards.forEach((card) => setCardStatus(card, "Carregando…"));
  try {
    const data = await fetchJSON("metadados");
    if (!data.anos.length) throw new Error("A carga ativa está sem dados.");
    metadata = data;
    setupFilters();
    await loadDashboard();
  } catch (error) {
    setStatus(error.message, true);
    cards.forEach((card) => setCardStatus(card, "Dados temporariamente indisponíveis."));
  }
}

byId("filters").addEventListener("submit", (event) => {
  event.preventDefault();
  loadDashboard();
});
byId("reset").addEventListener("click", () => { resetFilters(); loadDashboard(); });
byId("retry").addEventListener("click", initialize);
byId("fit-graph").addEventListener("click", () => network?.fit({ animation: true }));
municipalOptions.addEventListener("change", updateMunicipalSummary);
document.addEventListener("click", (event) => {
  if (!municipalFilter.contains(event.target)) municipalFilter.open = false;
});
municipalFilter.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    municipalFilter.open = false;
    byId("municipal-summary").focus();
  }
});
initialize();
