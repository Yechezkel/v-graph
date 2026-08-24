const API = "/api";

let cy;
let graphData = { nodes: [], edges: [] };

async function fetchGraph() {
  const res = await fetch(`${API}/graph`);
  graphData = await res.json();
  populateEdgeTypeFilter();
  populateNodeSelects();
  renderGraph();
}

function populateEdgeTypeFilter() {
  const container = document.getElementById("edge-type-filters");
  const previouslyChecked = new Set(
    [...container.querySelectorAll("input:checked")].map((i) => i.value)
  );
  const types = [...new Set(graphData.edges.map((e) => e.type))];
  container.innerHTML = types
    .map((t) => {
      const checked = previouslyChecked.size === 0 || previouslyChecked.has(t);
      return `<label><input type="checkbox" value="${t}" ${checked ? "checked" : ""} onchange="renderGraph()"> ${t}</label>`;
    })
    .join("");
}

function populateNodeSelects() {
  const options = graphData.nodes
    .map((n) => `<option value="${n.id}">${n.name || n.id}</option>`)
    .join("");
  document.getElementById("edge-source").innerHTML = options;
  document.getElementById("edge-target").innerHTML = options;
}

function getFilters() {
  const geo = document.getElementById("geo-filter").value;
  const weightMin = Number(document.getElementById("weight-filter").value);
  const activeTypes = [
    ...document.querySelectorAll("#edge-type-filters input:checked"),
  ].map((i) => i.value);
  return { geo, weightMin, activeTypes };
}

function renderGraph() {
  const { geo, weightMin, activeTypes } = getFilters();
  document.getElementById("weight-value").textContent = weightMin;

  const filteredNodes = graphData.nodes.filter((n) => {
    if (geo === "with") return n.has_geography === true;
    if (geo === "without") return n.has_geography === false;
    return true;
  });
  const nodeIds = new Set(filteredNodes.map((n) => n.id));

  const filteredEdges = graphData.edges.filter(
    (e) =>
      nodeIds.has(e.source_id) &&
      nodeIds.has(e.target_id) &&
      e.weight >= weightMin &&
      activeTypes.includes(e.type)
  );

  const elements = [
    ...filteredNodes.map((n) => ({ data: { ...n } })),
    ...filteredEdges.map((e) => ({
      data: { ...e, source: e.source_id, target: e.target_id },
    })),
  ];

  if (cy) cy.destroy();
  cy = cytoscape({
    container: document.getElementById("cy"),
    elements,
    style: [
      {
        selector: "node",
        style: {
          "background-color": (ele) =>
            ele.data("has_geography") ? "#2ecc71" : "#e74c3c",
          label: (ele) => ele.data("name") || String(ele.data("id")).slice(0, 8),
          width: 40,
          height: 40,
          color: "#fff",
          "text-outline-width": 2,
          "text-outline-color": "#333",
          "font-size": 10,
        },
      },
      {
        selector: "edge",
        style: {
          width: (ele) => 1 + (ele.data("weight") / 100) * 8,
          opacity: (ele) => 0.15 + (ele.data("weight") / 100) * 0.85,
          "line-color": "#3498db",
          "target-arrow-color": "#3498db",
          "target-arrow-shape": "triangle",
          "curve-style": "bezier",
          label: "data(type)",
          "font-size": 8,
        },
      },
      {
        selector: "node:selected",
        style: { "border-width": 3, "border-color": "#f1c40f" },
      },
      {
        selector: "edge:selected",
        style: { "line-color": "#f1c40f", "target-arrow-color": "#f1c40f" },
      },
    ],
    layout: { name: "cose", animate: false },
  });

  cy.on("tap", "node", (evt) => showNodeDetails(evt.target.data()));
  cy.on("tap", "edge", (evt) => showEdgeDetails(evt.target.data()));
}

function addPropRow(containerId, key = "", value = "") {
  const container = document.getElementById(containerId);
  const row = document.createElement("div");
  row.className = "prop-row";
  row.innerHTML = `
    <input type="text" placeholder="key" class="prop-key" value="${key}">
    <input type="text" placeholder="value" class="prop-value" value="${value}">
    <button type="button" class="secondary" onclick="this.parentElement.remove()">✕</button>
  `;
  container.appendChild(row);
}

function parsePropValue(v) {
  if (v === "true") return true;
  if (v === "false") return false;
  if (v !== "" && !isNaN(v)) return Number(v);
  return v;
}

function collectProps(containerId) {
  const rows = document.querySelectorAll(`#${containerId} .prop-row`);
  const props = {};
  rows.forEach((row) => {
    const key = row.querySelector(".prop-key").value.trim();
    const value = row.querySelector(".prop-value").value;
    if (key) props[key] = parsePropValue(value);
  });
  return props;
}

// --- Node create/edit --------------------------------------------------

document.getElementById("node-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const has_geography = document.getElementById("node-has-geo").checked;
  const props = collectProps("node-props");
  const res = await fetch(`${API}/nodes`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ has_geography, ...props }),
  });
  if (!res.ok) {
    alert(`Failed to create node: ${await res.text()}`);
    return;
  }
  e.target.reset();
  document.getElementById("node-props").innerHTML = "";
  await fetchGraph();
});

function showNodeDetails(data) {
  const { id, has_geography, ...rest } = data;
  document.getElementById("details-panel").hidden = false;
  document.getElementById("details-content").innerHTML = `
    <h3>Node</h3>
    <p>${id}</p>
    <label class="checkbox-line"><input type="checkbox" id="edit-has-geo" ${has_geography ? "checked" : ""}> has_geography</label>
    <div id="edit-node-props" class="prop-rows"></div>
    <button type="button" class="secondary" onclick="addPropRow('edit-node-props')">+ Property</button>
    <button type="button" onclick="updateNode('${id}')">Save</button>
    <button type="button" class="danger" onclick="deleteNode('${id}')">Delete</button>
  `;
  Object.entries(rest).forEach(([k, v]) => addPropRow("edit-node-props", k, v));
}

async function updateNode(id) {
  const has_geography = document.getElementById("edit-has-geo").checked;
  const props = collectProps("edit-node-props");
  await fetch(`${API}/nodes/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ has_geography, ...props }),
  });
  await fetchGraph();
}

async function deleteNode(id) {
  if (!confirm("Delete this node and its edges?")) return;
  await fetch(`${API}/nodes/${id}`, { method: "DELETE" });
  document.getElementById("details-panel").hidden = true;
  await fetchGraph();
}

// --- Edge create/edit --------------------------------------------------

document.getElementById("edge-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const source_id = document.getElementById("edge-source").value;
  const target_id = document.getElementById("edge-target").value;
  const type = document.getElementById("edge-type").value.trim();
  const weight = Number(document.getElementById("edge-weight").value);
  const props = collectProps("edge-props");
  const res = await fetch(`${API}/edges`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_id, target_id, type, weight, ...props }),
  });
  if (!res.ok) {
    alert(`Failed to create edge: ${await res.text()}`);
    return;
  }
  e.target.reset();
  document.getElementById("edge-props").innerHTML = "";
  await fetchGraph();
});

function showEdgeDetails(data) {
  const { id, source_id, target_id, type, weight, ...rest } = data;
  document.getElementById("details-panel").hidden = false;
  document.getElementById("details-content").innerHTML = `
    <h3>Edge: ${type}</h3>
    <p>${source_id} &rarr; ${target_id}</p>
    <label>Weight <input type="number" id="edit-weight" min="0" max="100" value="${weight}"></label>
    <div id="edit-edge-props" class="prop-rows"></div>
    <button type="button" class="secondary" onclick="addPropRow('edit-edge-props')">+ Property</button>
    <button type="button" onclick="updateEdge('${id}')">Save</button>
    <button type="button" class="danger" onclick="deleteEdge('${id}')">Delete</button>
  `;
  Object.entries(rest).forEach(([k, v]) => addPropRow("edit-edge-props", k, v));
}

async function updateEdge(id) {
  const weight = Number(document.getElementById("edit-weight").value);
  const props = collectProps("edit-edge-props");
  await fetch(`${API}/edges/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ weight, ...props }),
  });
  await fetchGraph();
}

async function deleteEdge(id) {
  if (!confirm("Delete this edge?")) return;
  await fetch(`${API}/edges/${id}`, { method: "DELETE" });
  document.getElementById("details-panel").hidden = true;
  await fetchGraph();
}

// --- Wiring --------------------------------------------------------------

document.getElementById("refresh-btn").addEventListener("click", fetchGraph);
document.getElementById("seed-btn").addEventListener("click", async () => {
  if (!confirm("This replaces all current nodes/edges with mock VoIP data. Continue?")) return;
  await fetch(`${API}/seed`, { method: "POST" });
  await fetchGraph();
});
document.getElementById("geo-filter").addEventListener("change", renderGraph);
document.getElementById("weight-filter").addEventListener("input", renderGraph);
document.addEventListener("DOMContentLoaded", fetchGraph);
