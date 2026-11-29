const statusElement = document.getElementById("status");
const routeSummary = document.getElementById("route-summary");
const graphContainer = document.getElementById("graph");
const changesByEdge = new Map();
const conditionFields = [
  ["traffic", "traffic-select"],
  ["road_type", "road-type-select"],
  ["road_condition", "road-condition-select"],
];

let graphData;
let cy;

function edgeKey(edge) {
  return `${edge.source}-${edge.target}`;
}

function formatMinutes(value) {
  if (value === null || value === undefined) {
    return "tidak tersedia";
  }
  return new Intl.NumberFormat("id-ID", {
    maximumFractionDigits: 6,
  }).format(value);
}

function appendOptions(select, values) {
  select.replaceChildren();
  for (const value of values) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
    select.append(option);
  }
}

function edgeLabel(edge) {
  return `${edge.edge_id} · ${formatMinutes(edge.weight)} menit`;
}

function graphPosition(node, bounds) {
  const [longitude, latitude] = node.pos;
  const longitudeRange = bounds.maxLongitude - bounds.minLongitude || 1;
  const latitudeRange = bounds.maxLatitude - bounds.minLatitude || 1;
  return {
    x: 45 + ((longitude - bounds.minLongitude) / longitudeRange) * 910,
    y: 45 + ((bounds.maxLatitude - latitude) / latitudeRange) * 610,
  };
}

function buildGraph() {
  const longitudes = graphData.nodes.map((node) => node.pos[0]);
  const latitudes = graphData.nodes.map((node) => node.pos[1]);
  const bounds = {
    minLongitude: Math.min(...longitudes),
    maxLongitude: Math.max(...longitudes),
    minLatitude: Math.min(...latitudes),
    maxLatitude: Math.max(...latitudes),
  };

  const elements = [
    ...graphData.nodes.map((node) => ({
      data: {
        id: `node-${node.id}`,
        nodeId: node.id,
        label: node.label,
      },
      position: graphPosition(node, bounds),
    })),
    ...graphData.edges.map((edge) => ({
      data: {
        id: `edge-${edge.source}-${edge.target}`,
        source: `node-${edge.source}`,
        target: `node-${edge.target}`,
        sourceId: edge.source,
        targetId: edge.target,
        key: edgeKey(edge),
        label: edgeLabel(edge),
      },
    })),
  ];

  cy = cytoscape({
    container: graphContainer,
    elements,
    layout: { name: "preset", fit: true, padding: 40 },
    style: [
      {
        selector: "node",
        style: {
          label: "data(label)",
          "background-color": "#2274a5",
          color: "#172033",
          "font-size": 9,
          "text-wrap": "wrap",
          "text-max-width": 95,
          "text-valign": "bottom",
          "text-margin-y": 5,
          width: 22,
          height: 22,
          "border-width": 2,
          "border-color": "#fff",
        },
      },
      {
        selector: "node.route",
        style: {
          "background-color": "#e4572e",
          "border-color": "#ffd166",
          "border-width": 4,
        },
      },
      {
        selector: "edge",
        style: {
          label: "data(label)",
          "curve-style": "bezier",
          "line-color": "#9aa9b8",
          "target-arrow-color": "#9aa9b8",
          "target-arrow-shape": graphData.directed ? "triangle" : "none",
          "arrow-scale": 0.7,
          width: 1.5,
          "font-size": 7,
          color: "#526174",
          "text-background-color": "#fff",
          "text-background-opacity": 0.85,
          "text-background-padding": 2,
        },
      },
      {
        selector: "edge.route",
        style: {
          "line-color": "#e4572e",
          "target-arrow-color": "#e4572e",
          width: 4,
          "z-index": 10,
        },
      },
      {
        selector: "edge.closed",
        style: {
          "line-style": "dashed",
          "line-color": "#b42318",
          "target-arrow-color": "#b42318",
        },
      },
    ],
  });

  cy.on("tap", "edge", (event) => {
    document.getElementById("edge-select").value = event.target.data("key");
    syncConditionSelectors();
  });
}

function getSelectedEdge() {
  const selectedKey = document.getElementById("edge-select").value;
  return graphData.edges.find((edge) => edgeKey(edge) === selectedKey);
}

function syncConditionSelectors() {
  const edge = getSelectedEdge();
  if (!edge) {
    return;
  }
  const pendingChange = changesByEdge.get(edgeKey(edge)) || {};
  for (const [field, selectId] of conditionFields) {
    document.getElementById(selectId).value =
      pendingChange[field] ?? edge[field];
  }
}

function resetEdgeDisplay() {
  for (const edge of graphData.edges) {
    const element = cy.getElementById(`edge-${edge.source}-${edge.target}`);
    element.data("label", edgeLabel(edge));
    element.removeClass("closed");
  }
}

function showRoute(path) {
  cy.elements().removeClass("route");
  for (const nodeId of path) {
    cy.getElementById(`node-${nodeId}`).addClass("route");
  }
  for (let index = 0; index < path.length - 1; index += 1) {
    cy.getElementById(`edge-${path[index]}-${path[index + 1]}`).addClass("route");
  }
}

function renderNarratives(narratives) {
  const list = document.getElementById("narratives");
  list.replaceChildren();
  for (const item of narratives) {
    const line = document.createElement("li");
    line.textContent = item.action_narrative;
    list.append(line);
  }
}

async function recalculateRoute() {
  const button = document.getElementById("apply-change");
  button.disabled = true;
  statusElement.textContent = "Menghitung rute dengan LPAStar...";

  try {
    const response = await fetch("/api/route", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        start_node: Number(document.getElementById("start-node").value),
        goal_node: Number(document.getElementById("goal-node").value),
        road_changes: Array.from(changesByEdge.values()),
      }),
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.detail || "Permintaan rute gagal.");
    }

    resetEdgeDisplay();
    for (const update of result.updated_edges) {
      const element = cy.getElementById(
        `edge-${update.edge[0]}-${update.edge[1]}`,
      );
      element.data(
        "label",
        `${update.edge_id} · ${formatMinutes(update.new_weight)} menit`,
      );
      if (update.new_weight >= 999999) {
        element.addClass("closed");
      }
    }

    showRoute(result.path);
    routeSummary.textContent =
      result.path.length > 0
        ? `Total waktu: ${formatMinutes(result.total_time_minutes)} menit`
        : "Rute tidak ditemukan";
    renderNarratives(result.narratives);
    statusElement.textContent = "Rute berhasil diperbarui.";
  } catch (error) {
    statusElement.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

function saveSelectedRoadChange() {
  const edge = getSelectedEdge();
  if (!edge) {
    statusElement.textContent = "Pilih ruas jalan terlebih dahulu.";
    return;
  }

  const change = { edge: [edge.source, edge.target] };
  for (const [field, selectId] of conditionFields) {
    const value = document.getElementById(selectId).value;
    if (value !== edge[field]) {
      change[field] = value;
    }
  }

  const key = edgeKey(edge);
  if (Object.keys(change).length === 1) {
    changesByEdge.delete(key);
  } else {
    changesByEdge.set(key, change);
  }
  recalculateRoute();
}

async function loadGraph() {
  if (typeof cytoscape !== "function") {
    throw new Error("Cytoscape.js gagal dimuat. Periksa koneksi internet.");
  }

  const response = await fetch("/api/graph");
  if (!response.ok) {
    throw new Error("Data graf tidak dapat dimuat.");
  }
  graphData = await response.json();

  document.getElementById("case-description").textContent =
    graphData.description;

  const edgeSelect = document.getElementById("edge-select");
  for (const edge of graphData.edges) {
    const option = document.createElement("option");
    option.value = edgeKey(edge);
    option.textContent =
      `${edge.edge_id}: ${edge.from_label} → ${edge.to_label}`;
    edgeSelect.append(option);
  }

  for (const [field, selectId] of conditionFields) {
    appendOptions(
      document.getElementById(selectId),
      Object.keys(graphData.multipliers[field]),
    );
  }

  for (const [elementId, nodeId] of [
    ["start-node", graphData.start_node],
    ["goal-node", graphData.goal_node],
  ]) {
    const select = document.getElementById(elementId);
    for (const node of graphData.nodes) {
      const option = document.createElement("option");
      option.value = node.id;
      option.textContent = `${node.label} (Node ${node.id})`;
      select.append(option);
    }
    select.value = nodeId;
  }

  buildGraph();
  syncConditionSelectors();
  await recalculateRoute();
}

document
  .getElementById("edge-select")
  .addEventListener("change", syncConditionSelectors);
document
  .getElementById("apply-change")
  .addEventListener("click", saveSelectedRoadChange);
document.getElementById("reset").addEventListener("click", () => {
  changesByEdge.clear();
  syncConditionSelectors();
  recalculateRoute();
});
document.getElementById("start-node").addEventListener("change", recalculateRoute);
document.getElementById("goal-node").addEventListener("change", recalculateRoute);

loadGraph().catch((error) => {
  statusElement.textContent = error.message;
  routeSummary.textContent = "Graf tidak dapat dimuat";
});
