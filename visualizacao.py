"""
Representação gráfica da rede e animação das buscas (requisito opcional).

Gera um arquivo HTML autocontido (abre em qualquer navegador, sem internet):
  * desenho da rede com os recursos de cada nó;
  * animação, rodada a rodada, das mensagens trocadas em cada busca.
"""

import html
import json
import math
import random
from datetime import datetime
from pathlib import Path


def layout(network, iterations=400, seed=7):
    """Posições dos nós (algoritmo de força de Fruchterman-Reingold), em [0, 1]."""
    nodes = network.nodes
    n = len(nodes)
    rng = random.Random(seed)
    pos = {
        node: [0.5 + 0.4 * math.cos(2 * math.pi * i / n) + rng.uniform(-0.01, 0.01),
               0.5 + 0.4 * math.sin(2 * math.pi * i / n) + rng.uniform(-0.01, 0.01)]
        for i, node in enumerate(nodes)
    }
    k = math.sqrt(1.0 / n)
    temperature = 0.1
    for _ in range(iterations):
        disp = {node: [0.0, 0.0] for node in nodes}
        for i, a in enumerate(nodes):
            for b in nodes[i + 1:]:
                dx = pos[a][0] - pos[b][0]
                dy = pos[a][1] - pos[b][1]
                dist = max(math.hypot(dx, dy), 1e-4)
                force = k * k / dist
                disp[a][0] += dx / dist * force
                disp[a][1] += dy / dist * force
                disp[b][0] -= dx / dist * force
                disp[b][1] -= dy / dist * force
        for a, b in network.edges:
            dx = pos[a][0] - pos[b][0]
            dy = pos[a][1] - pos[b][1]
            dist = max(math.hypot(dx, dy), 1e-4)
            force = dist * dist / k
            disp[a][0] -= dx / dist * force
            disp[a][1] -= dy / dist * force
            disp[b][0] += dx / dist * force
            disp[b][1] += dy / dist * force
        for node in nodes:
            dx, dy = disp[node]
            dist = max(math.hypot(dx, dy), 1e-4)
            pos[node][0] += dx / dist * min(dist, temperature)
            pos[node][1] += dy / dist * min(dist, temperature)
        temperature *= 0.99

    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    span_x = max(max(xs) - min(xs), 1e-6)
    span_y = max(max(ys) - min(ys), 1e-6)
    return {
        node: [(p[0] - min(xs)) / span_x, (p[1] - min(ys)) / span_y]
        for node, p in pos.items()
    }


def _search_payload(result):
    return {
        "titulo": f"{result['algoritmo']} | {result['origem']} busca {result['recurso']} | TTL {result['ttl']}",
        "algoritmo": result["algoritmo"],
        "origem": result["origem"],
        "recurso": result["recurso"],
        "encontrado": result["encontrado"],
        "localizacao": result["localizacao"],
        "respondido_por": result["respondido_por"],
        "cache_hit": result["cache_hit"],
        "mensagens": result["mensagens"],
        "nos_envolvidos": result["nos_envolvidos"],
        "eventos": [list(event) for event in result["eventos"]],
    }


def write_html(network, results, output_dir, label="rede"):
    """Escreve o HTML com a rede e (se houver) a animação das buscas."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = output / f"{label}_{timestamp}.html"

    pos = layout(network)
    data = {
        "rede": network.name,
        "nos": [
            {"id": node, "x": pos[node][0], "y": pos[node][1],
             "recursos": sorted(network.resources[node])}
            for node in network.nodes
        ],
        "arestas": [list(edge) for edge in network.edges],
        "buscas": [_search_payload(r) for r in results],
    }
    page = _TEMPLATE.replace("__TITLE__", html.escape(f"Rede P2P - {network.name}"))
    page = page.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    path.write_text(page, encoding="utf-8")
    return path


_TEMPLATE = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root {
    color-scheme: light;
    --surface: #ffffff; --surface-2: #f5f5f4; --border: #dddddd;
    --text: #191919; --text-2: #666666;
    --edge: #c8c8c8; --node: #e9e9e9;
    --query: #257de0; --dup: #9c9c9c; --resp: #f47230;
    --origin: #257de0; --holder: #f47230; --cache: #f2a600; --involved: #cce3fd;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      color-scheme: dark;
      --surface: #191919; --surface-2: #232323; --border: #383838;
      --text: #efefef; --text-2: #9c9c9c;
      --edge: #4a4a4a; --node: #383838;
      --query: #338ced; --dup: #6a6a6a; --resp: #e76624;
      --origin: #338ced; --holder: #e76624; --cache: #d28e05; --involved: #1b3f6b;
    }
  }
  * { box-sizing: border-box; }
  body { margin: 0; font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
         background: var(--surface); color: var(--text); }
  header { padding: 16px 24px 8px; }
  h1 { font-size: 20px; margin: 0 0 4px; }
  .sub { color: var(--text-2); }
  main { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 16px; padding: 8px 24px 24px; }
  @media (max-width: 900px) { main { grid-template-columns: 1fr; } }
  .panel { background: var(--surface-2); border: 1px solid var(--border); border-radius: 8px; padding: 12px; }
  svg { width: 100%; height: auto; display: block; }
  .controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }
  select, button { font: inherit; padding: 4px 10px; border-radius: 6px; border: 1px solid var(--border);
                   background: var(--surface); color: var(--text); cursor: pointer; }
  .legend { display: grid; gap: 4px; margin-top: 8px; }
  .legend span { display: inline-block; width: 12px; height: 12px; border-radius: 50%; margin-right: 6px; vertical-align: -1px; }
  .legend .line { border-radius: 2px; height: 3px; width: 18px; vertical-align: 3px; }
  dl { display: grid; grid-template-columns: auto 1fr; gap: 2px 10px; margin: 0; }
  dt { color: var(--text-2); }
  dd { margin: 0; font-variant-numeric: tabular-nums; }
  #log { max-height: 260px; overflow: auto; font: 12px/1.5 ui-monospace, Consolas, monospace; margin-top: 8px; }
  #tip { position: fixed; pointer-events: none; background: var(--surface); border: 1px solid var(--border);
         border-radius: 6px; padding: 6px 8px; font-size: 12px; display: none; box-shadow: 0 2px 8px rgba(0,0,0,.15); }
  .node-label { font-size: 11px; font-weight: 600; fill: var(--text); pointer-events: none; }
</style>
</head>
<body>
<header>
  <h1 id="titulo"></h1>
  <div class="sub" id="subtitulo"></div>
</header>
<main>
  <div class="panel">
    <div class="controls">
      <select id="busca" aria-label="Busca"></select>
      <button id="play">▶ Animar</button>
      <button id="step">Próxima rodada</button>
      <button id="reset">Reiniciar</button>
      <label>Velocidade <input id="speed" type="range" min="200" max="2000" value="900" step="100"></label>
    </div>
    <svg id="svg" viewBox="0 0 1000 680" role="img" aria-label="Grafo da rede P2P"></svg>
  </div>
  <aside class="panel">
    <dl id="info"></dl>
    <div class="legend">
      <div><span style="background:var(--origin)"></span>Nó de origem</div>
      <div><span style="background:var(--holder)"></span>Nó que possui o recurso</div>
      <div><span style="background:var(--cache)"></span>Respondeu pelo cache</div>
      <div><span style="background:var(--involved)"></span>Nó envolvido na busca</div>
      <div><span class="line" style="background:var(--query)"></span>QUERY (requisição)</div>
      <div><span class="line" style="background:var(--dup)"></span>QUERY duplicada (descartada)</div>
      <div><span class="line" style="background:var(--resp)"></span>RESPOSTA (volta à origem)</div>
    </div>
    <div id="log"></div>
  </aside>
</main>
<div id="tip"></div>
<script>
const DATA = __DATA__;
const NS = "http://www.w3.org/2000/svg";
const svg = document.getElementById("svg");
const W = 1000, H = 680, PAD = 60;
const P = {};
DATA.nos.forEach(n => P[n.id] = [PAD + n.x * (W - 2 * PAD), PAD + n.y * (H - 2 * PAD)]);
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  (parent || svg).appendChild(e);
  return e;
}
const gEdges = el("g", {}), gMsgs = el("g", {}), gNodes = el("g", {});
const edgeEls = {};
DATA.arestas.forEach(([a, b]) => {
  edgeEls[[a, b].sort().join("|")] = el("line", {x1: P[a][0], y1: P[a][1], x2: P[b][0], y2: P[b][1],
    stroke: "var(--edge)", "stroke-width": 2}, gEdges);
});
const nodeEls = {};
const tip = document.getElementById("tip");
DATA.nos.forEach(n => {
  const g = el("g", {transform: `translate(${P[n.id][0]},${P[n.id][1]})`, tabindex: 0}, gNodes);
  const c = el("circle", {r: 18, fill: "var(--node)", stroke: "var(--surface)", "stroke-width": 2}, g);
  el("circle", {r: 30, fill: "transparent"}, g);   // área de hover maior que o nó
  const t = el("text", {class: "node-label", "text-anchor": "middle", dy: 4}, g);
  t.textContent = n.id;
  const show = ev => { tip.style.display = "block"; tip.innerHTML = `<b>${n.id}</b><br>Recursos: ${n.recursos.join(", ")}`;
    const r = g.getBoundingClientRect(); tip.style.left = (r.right + 6) + "px"; tip.style.top = (r.top) + "px"; };
  g.addEventListener("mouseenter", show); g.addEventListener("focus", show);
  g.addEventListener("mouseleave", () => tip.style.display = "none");
  g.addEventListener("blur", () => tip.style.display = "none");
  nodeEls[n.id] = c;
});

document.getElementById("titulo").textContent = `Rede P2P: ${DATA.rede}`;
document.getElementById("subtitulo").textContent =
  `${DATA.nos.length} nós, ${DATA.arestas.length} arestas. Passe o mouse sobre um nó para ver os recursos.`;

const sel = document.getElementById("busca");
if (!DATA.buscas.length) {
  sel.innerHTML = "<option>Somente a rede (nenhuma busca)</option>";
  ["play", "step", "reset"].forEach(id => document.getElementById(id).disabled = true);
}
DATA.buscas.forEach((b, i) => { const o = document.createElement("option"); o.value = i; o.textContent = `${i + 1}. ${b.titulo}`; sel.appendChild(o); });

let busca = null, round = 0, maxRound = 0, timer = null;
const info = document.getElementById("info"), log = document.getElementById("log");
const kindName = {query: "QUERY", duplicada: "QUERY duplicada", resposta: "RESPOSTA"};
const kindColor = {query: "var(--query)", duplicada: "var(--dup)", resposta: "var(--resp)"};

function setInfo(sent) {
  if (!busca) { info.innerHTML = ""; return; }
  const rows = [["Algoritmo", busca.algoritmo], ["Origem", busca.origem], ["Recurso", busca.recurso],
    ["Rodada", `${round} de ${maxRound}`], ["Mensagens até agora", sent],
    ["Resultado", round >= maxRound ? (busca.encontrado ? `encontrado em ${busca.localizacao}` : "não encontrado") : "em andamento"],
    ["Total de mensagens", round >= maxRound ? busca.mensagens : "—"],
    ["Nós envolvidos", round >= maxRound ? busca.nos_envolvidos : "—"],
    ["Usou cache", round >= maxRound ? (busca.cache_hit ? `sim (${busca.respondido_por})` : "não") : "—"]];
  info.innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");
}

function paint() {
  gMsgs.innerHTML = "";
  const involved = new Set([busca.origem]);
  let sent = 0;
  log.innerHTML = "";
  busca.eventos.forEach(([r, a, b, k]) => {
    if (r > round) return;
    sent++; involved.add(a); involved.add(b);
    const line = document.createElement("div");
    line.textContent = `r${r}: ${a} → ${b}  ${kindName[k]}`;
    log.appendChild(line);
    if (r === round) {
      const [x1, y1] = P[a], [x2, y2] = P[b];
      el("line", {x1, y1, x2, y2, stroke: kindColor[k], "stroke-width": k === "duplicada" ? 2 : 4,
        "stroke-dasharray": k === "duplicada" ? "6 5" : "", "stroke-linecap": "round"}, gMsgs);
      const dot = el("circle", {r: 6, fill: kindColor[k], stroke: "var(--surface)", "stroke-width": 2}, gMsgs);
      const anim = el("animateMotion", {dur: Math.min(+speed.value, 900) + "ms", fill: "freeze",
        path: `M${x1},${y1} L${x2},${y2}`}, dot);
      anim.beginElement && anim.beginElement();
    }
  });
  log.scrollTop = log.scrollHeight;
  DATA.nos.forEach(n => {
    let fill = involved.has(n.id) ? "var(--involved)" : "var(--node)";
    if (round >= maxRound && busca.encontrado) {
      if (n.id === busca.localizacao) fill = "var(--holder)";
      if (busca.cache_hit && n.id === busca.respondido_por) fill = "var(--cache)";
    }
    if (n.id === busca.origem) fill = "var(--origin)";
    nodeEls[n.id].setAttribute("fill", fill);
  });
  setInfo(sent);
}

function load(i) {
  stop();
  busca = DATA.buscas[i];
  round = 0;
  maxRound = Math.max(0, ...busca.eventos.map(e => e[0]));
  paint();
}
function stepOnce() { if (round < maxRound) { round++; paint(); } else stop(); }
function stop() { clearInterval(timer); timer = null; document.getElementById("play").textContent = "▶ Animar"; }
const speed = document.getElementById("speed");
document.getElementById("play").onclick = () => {
  if (timer) return stop();
  if (round >= maxRound) { round = 0; paint(); }
  document.getElementById("play").textContent = "⏸ Pausar";
  timer = setInterval(stepOnce, +speed.value);
};
document.getElementById("step").onclick = () => { stop(); stepOnce(); };
document.getElementById("reset").onclick = () => { stop(); round = 0; paint(); };
sel.onchange = () => load(+sel.value);
if (DATA.buscas.length) load(0);
</script>
</body>
</html>
"""
