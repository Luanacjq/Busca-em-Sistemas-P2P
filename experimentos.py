"""
Testes comparativos entre os algoritmos de busca.

Para cada topologia e cada TTL, executa a MESMA carga de buscas (mesmas
origens, mesmos recursos, mesmas sementes) com os quatro algoritmos e mede:

  * taxa de sucesso (buscas por recursos existentes que encontraram o recurso);
  * mensagens por busca (média), separando buscas com e sem sucesso;
  * custo por sucesso (total de mensagens / buscas bem-sucedidas);
  * nós envolvidos por busca;
  * saltos até o recurso e rodadas até a origem receber a resposta (latência);
  * mensagens duplicadas (só ocorrem na inundação);
  * uso do cache (buscas respondidas pelo cache, nos algoritmos informados).

Nos algoritmos informados o cache começa vazio e vai sendo preenchido ao longo
da sequência de buscas, como aconteceria numa rede real.
"""

import csv
import json
import random
from datetime import datetime
from pathlib import Path

from rede_p2p import ALGORITHMS, P2PNetwork

MISSING_RESOURCE = "r_inexistente"
NOMES = {
    "flooding": "Inundação",
    "informed_flooding": "Inundação informada",
    "random_walk": "Passeio aleatório",
    "informed_random_walk": "Passeio aleatório informado",
}


def build_workload(network, num_queries, missing_ratio, seed):
    rng = random.Random(seed)
    resources = network.all_resources()
    workload = []
    for index in range(num_queries):
        origin = rng.choice(network.nodes)
        resource = MISSING_RESOURCE if rng.random() < missing_ratio else rng.choice(resources)
        workload.append((index, origin, resource, rng.randrange(1 << 30)))
    return workload


def summarize(results):
    total = len(results)
    existing = [r for r in results if r["recurso"] != MISSING_RESOURCE]
    successes = [r for r in results if r["encontrado"]]
    failures = [r for r in results if not r["encontrado"]]
    total_messages = sum(r["mensagens"] for r in results)

    def mean(values):
        values = list(values)
        return sum(values) / len(values) if values else None

    return {
        "buscas": total,
        "buscas_recurso_existente": len(existing),
        "sucessos": len(successes),
        "taxa_sucesso": len([r for r in existing if r["encontrado"]]) / len(existing) if existing else None,
        "msgs_por_busca": total_messages / total if total else None,
        "msgs_por_busca_sucesso": mean(r["mensagens"] for r in successes),
        "msgs_por_busca_falha": mean(r["mensagens"] for r in failures),
        "msgs_por_sucesso": total_messages / len(successes) if successes else None,
        "nos_por_busca": mean(r["nos_envolvidos"] for r in results),
        "saltos_medio": mean(r["saltos"] for r in successes),
        "rodadas_media": mean(r["rodadas"] for r in successes),
        "duplicadas_por_busca": mean(r["mensagens_duplicadas"] for r in results),
        "respostas_cache_pct": (sum(r["cache_hit"] for r in successes) / len(successes)) if successes else None,
    }


def run_experiments(config_paths, ttls, num_queries=300, missing_ratio=0.1,
                    seed=42, output_dir="evidencias", progress=print):
    networks = [P2PNetwork.from_file(path) for path in config_paths]
    summary_rows = []
    detail_rows = []
    topologies = []

    for network in networks:
        dmin, dmax, davg = network.degree_stats()
        diameter = network.diameter()
        topologies.append({
            "rede": network.name, "nos": len(network.nodes), "arestas": len(network.edges),
            "grau_min": dmin, "grau_max": dmax, "grau_medio": round(davg, 2),
            "diametro": diameter, "recursos_distintos": len(network.all_resources()),
        })
        workload = build_workload(network, num_queries, missing_ratio, seed)
        progress(f"  {network.name}: {len(network.nodes)} nós, diâmetro {diameter}, "
                 f"{len(workload)} buscas x {len(ttls)} TTLs x {len(ALGORITHMS)} algoritmos")

        for ttl in ttls:
            for algo in ALGORITHMS:
                network.clear_cache()   # cada sequência começa com cache vazio
                results = []
                for index, origin, resource, query_seed in workload:
                    result = network.search(origin, resource, ttl, algo, seed=query_seed)
                    results.append(result)
                    detail_rows.append({
                        "rede": network.name, "ttl": ttl, "algoritmo": algo, "busca": index + 1,
                        "origem": origin, "recurso": resource,
                        "encontrado": int(result["encontrado"]),
                        "localizacao": result["localizacao"] or "",
                        "respondido_por": result["respondido_por"] or "",
                        "cache_hit": int(result["cache_hit"]),
                        "mensagens": result["mensagens"],
                        "mensagens_busca": result["mensagens_busca"],
                        "mensagens_resposta": result["mensagens_resposta"],
                        "mensagens_duplicadas": result["mensagens_duplicadas"],
                        "nos_envolvidos": result["nos_envolvidos"],
                        "saltos": "" if result["saltos"] is None else result["saltos"],
                        "rodadas": result["rodadas"],
                    })
                row = {"rede": network.name, "ttl": ttl, "algoritmo": algo}
                row.update(summarize(results))
                summary_rows.append(row)

    out = Path(output_dir) / f"experimentos_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    params = {
        "configs": [str(p) for p in config_paths], "ttls": list(ttls),
        "buscas_por_rede": num_queries, "proporcao_recurso_inexistente": missing_ratio,
        "semente": seed, "data": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
    }
    _write_csv(out / "resumo.csv", summary_rows)
    _write_csv(out / "buscas_detalhadas.csv", detail_rows)
    _write_csv(out / "topologias.csv", topologies)
    text = _text_report(params, topologies, summary_rows)
    (out / "relatorio.txt").write_text(text, encoding="utf-8")
    (out / "relatorio.html").write_text(
        _html_report(params, topologies, summary_rows), encoding="utf-8"
    )
    return out, text


# ---------------------------------------------------------------------------
# Saídas
# ---------------------------------------------------------------------------

def _write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _csv_value(v) for k, v in row.items()})


def _csv_value(value):
    # Vírgula decimal para abrir direto no Excel em português.
    if isinstance(value, float):
        return f"{value:.4f}".replace(".", ",")
    return "" if value is None else value


def _fmt(value, kind="num"):
    if value is None:
        return "—"
    if kind == "pct":
        return f"{value * 100:.1f}%"
    if kind == "int":
        return f"{value:.0f}"
    return f"{value:.1f}"


def _reference_ttl(topology, ttls):
    """TTL usado na comparação direta: o menor TTL testado >= diâmetro da rede."""
    candidates = [t for t in ttls if t >= topology["diametro"]]
    return min(candidates) if candidates else max(ttls)


def _ttl_for_success(rows, target=0.9):
    for row in sorted(rows, key=lambda r: r["ttl"]):
        if row["taxa_sucesso"] is not None and row["taxa_sucesso"] >= target:
            return row["ttl"]
    return None


COLUMNS = [
    ("Algoritmo", lambda r: NOMES[r["algoritmo"]]),
    ("Sucesso", lambda r: _fmt(r["taxa_sucesso"], "pct")),
    ("Msgs/busca", lambda r: _fmt(r["msgs_por_busca"])),
    ("Msgs/busca c/ sucesso", lambda r: _fmt(r["msgs_por_busca_sucesso"])),
    ("Msgs/busca s/ sucesso", lambda r: _fmt(r["msgs_por_busca_falha"])),
    ("Msgs por sucesso", lambda r: _fmt(r["msgs_por_sucesso"])),
    ("Nós/busca", lambda r: _fmt(r["nos_por_busca"])),
    ("Saltos", lambda r: _fmt(r["saltos_medio"])),
    ("Rodadas", lambda r: _fmt(r["rodadas_media"])),
    ("Duplicadas", lambda r: _fmt(r["duplicadas_por_busca"])),
    ("Resp. cache", lambda r: _fmt(r["respostas_cache_pct"], "pct")),
]


def _text_table(rows, columns):
    header = [name for name, _ in columns]
    body = [[fn(row) for _, fn in columns] for row in rows]
    widths = [max(len(str(x)) for x in col) for col in zip(header, *body)]
    left = [i == 0 or h in ("Algoritmo", "Rede") for i, h in enumerate(header)]

    def fmt_row(cells):
        return "  ".join(str(c).ljust(w) if l else str(c).rjust(w)
                         for c, w, l in zip(cells, widths, left))

    lines = [fmt_row(header), "-" * len(fmt_row(header))]
    lines.extend(fmt_row(cells) for cells in body)
    return "\n".join(lines)


def _text_report(params, topologies, rows):
    ttls = params["ttls"]
    out = ["TESTES COMPARATIVOS - ALGORITMOS DE BUSCA EM REDES P2P",
           f"Data: {params['data']}",
           f"Buscas por rede e por TTL: {params['buscas_por_rede']} "
           f"({params['proporcao_recurso_inexistente'] * 100:.0f}% por recurso inexistente)",
           f"TTLs testados: {', '.join(map(str, ttls))} | semente: {params['semente']}",
           "",
           "Legenda: Msgs por sucesso = total de mensagens / buscas que encontraram o recurso.",
           "         Rodadas = tempo até a resposta chegar à origem (1 rodada = 1 salto).",
           "         Taxa de sucesso calculada só sobre buscas por recursos que existem.",
           "", "TOPOLOGIAS",
           _text_table(topologies, [
               ("Rede", lambda t: t["rede"]), ("Nós", lambda t: t["nos"]),
               ("Arestas", lambda t: t["arestas"]), ("Grau min", lambda t: t["grau_min"]),
               ("Grau max", lambda t: t["grau_max"]), ("Grau médio", lambda t: t["grau_medio"]),
               ("Diâmetro", lambda t: t["diametro"]),
               ("Recursos", lambda t: t["recursos_distintos"])]),
           ""]

    out.append("=" * 100)
    out.append("COMPARAÇÃO DIRETA (TTL de referência = menor TTL testado >= diâmetro da rede)")
    out.append("=" * 100)
    for topo in topologies:
        ref = _reference_ttl(topo, ttls)
        sel = [r for r in rows if r["rede"] == topo["rede"] and r["ttl"] == ref]
        out.append(f"\n{topo['rede']} (TTL = {ref})")
        out.append(_text_table(sel, COLUMNS))

    out.append("\n" + "=" * 100)
    out.append("INUNDAÇÃO x PASSEIO ALEATÓRIO - menor TTL que atinge 90% de sucesso e custo nesse TTL")
    out.append("=" * 100)
    h2h = []
    for topo in topologies:
        for algo in ALGORITHMS:
            sel = [r for r in rows if r["rede"] == topo["rede"] and r["algoritmo"] == algo]
            ttl90 = _ttl_for_success(sel)
            at = next((r for r in sel if r["ttl"] == ttl90), None)
            h2h.append({"rede": topo["rede"], "algoritmo": algo, "ttl90": ttl90,
                        "msgs": at["msgs_por_busca"] if at else None,
                        "custo": at["msgs_por_sucesso"] if at else None})
    out.append(_text_table(h2h, [
        ("Rede", lambda r: r["rede"]), ("Algoritmo", lambda r: NOMES[r["algoritmo"]]),
        ("TTL p/ 90%", lambda r: r["ttl90"] if r["ttl90"] is not None else "não atingiu"),
        ("Msgs/busca", lambda r: _fmt(r["msgs"])), ("Msgs por sucesso", lambda r: _fmt(r["custo"]))]))

    out.append("\n" + "=" * 100)
    out.append("RESULTADOS POR TTL")
    out.append("=" * 100)
    for topo in topologies:
        for ttl in ttls:
            sel = [r for r in rows if r["rede"] == topo["rede"] and r["ttl"] == ttl]
            out.append(f"\n{topo['rede']} - TTL {ttl}")
            out.append(_text_table(sel, COLUMNS))
    return "\n".join(out) + "\n"


def _html_report(params, topologies, rows):
    data = {
        "params": params,
        "topologias": topologies,
        "linhas": rows,
        "nomes": NOMES,
        "algoritmos": list(ALGORITHMS),
        "ttl_ref": {t["rede"]: _reference_ttl(t, params["ttls"]) for t in topologies},
    }
    return _HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


_HTML = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Comparação dos algoritmos de busca P2P</title>
<style>
  .viz-root {
    color-scheme: light;
    --surface-1: #ffffff; --surface-2: #f6f6f5; --border: #e2e2e2;
    --text-primary: #191919; --text-secondary: #666666; --grid: #ececec; --axis: #bdbdbd;
    --series-1: #257de0; --series-2: #f47230; --series-3: #00b894; --series-4: #f2a600;
  }
  @media (prefers-color-scheme: dark) {
    :root:where(:not([data-theme="light"])) .viz-root {
      color-scheme: dark;
      --surface-1: #191919; --surface-2: #222222; --border: #383838;
      --text-primary: #efefef; --text-secondary: #9c9c9c; --grid: #2c2c2c; --axis: #555555;
      --series-1: #338ced; --series-2: #e76624; --series-3: #00a888; --series-4: #d28e05;
    }
  }
  body { margin: 0; }
  .viz-root { background: var(--surface-1); color: var(--text-primary); min-height: 100vh;
              font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; padding: 24px; box-sizing: border-box; }
  h1 { font-size: 22px; margin: 0 0 4px; }
  h2 { font-size: 18px; margin: 32px 0 8px; }
  h3 { font-size: 15px; margin: 0 0 4px; }
  .muted { color: var(--text-secondary); }
  .filters { display: flex; gap: 12px; flex-wrap: wrap; align-items: center; margin: 16px 0; }
  select { font: inherit; padding: 4px 8px; border-radius: 6px; border: 1px solid var(--border);
           background: var(--surface-1); color: var(--text-primary); }
  .legend { display: flex; gap: 16px; flex-wrap: wrap; margin: 8px 0 4px; }
  .legend span.sw { display: inline-block; width: 18px; height: 3px; border-radius: 2px; vertical-align: 4px; margin-right: 6px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 16px; }
  .card { background: var(--surface-2); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }
  svg { width: 100%; height: auto; display: block; overflow: visible; }
  svg text { fill: var(--text-secondary); font-size: 11px; }
  svg text.lbl { fill: var(--text-primary); font-size: 11px; }
  table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; font-size: 13px; }
  th, td { padding: 5px 8px; border-bottom: 1px solid var(--border); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; }
  th { color: var(--text-secondary); font-weight: 600; }
  .scroll { overflow-x: auto; }
  #tip { position: fixed; pointer-events: none; display: none; background: var(--surface-1);
         border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px; font-size: 12px;
         box-shadow: 0 2px 10px rgba(0,0,0,.15); z-index: 10; }
  #tip .row { display: flex; gap: 8px; justify-content: space-between; }
  #tip .sw { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }
</style>
</head>
<body>
<div class="viz-root">
  <h1>Comparação dos algoritmos de busca em redes P2P</h1>
  <div class="muted" id="params"></div>

  <h2>Topologias testadas</h2>
  <div class="scroll"><table id="topos"></table></div>

  <h2>Comparação direta</h2>
  <div class="muted">Para cada rede, TTL de referência = menor TTL testado que alcança o diâmetro da rede.</div>
  <div id="direta"></div>

  <h2>Evolução com o TTL</h2>
  <div class="filters">
    <label>Rede <select id="rede"></select></label>
  </div>
  <div class="legend" id="legend"></div>
  <div class="grid" id="charts"></div>
  <h3 style="margin-top:16px">Tabela da rede selecionada</h3>
  <div class="scroll"><table id="tabela"></table></div>
</div>
<div id="tip"></div>
<script>
const D = __DATA__;
const SERIES = ["--series-1", "--series-2", "--series-3", "--series-4"];
const color = i => `var(${SERIES[i]})`;
const fmt = (v, k) => v === null || v === undefined ? "—" : k === "pct" ? (v * 100).toFixed(1) + "%" : v.toFixed(1);
const P = D.params;
document.getElementById("params").textContent =
  `${P.buscas_por_rede} buscas por rede e por TTL (mesma carga para todos os algoritmos; ` +
  `${Math.round(P.proporcao_recurso_inexistente * 100)}% por recurso inexistente) · TTLs ${P.ttls.join(", ")} · semente ${P.semente} · ${P.data}`;

document.getElementById("topos").innerHTML =
  "<tr><th>Rede</th><th>Nós</th><th>Arestas</th><th>Grau mín</th><th>Grau máx</th><th>Grau médio</th><th>Diâmetro</th><th>Recursos distintos</th></tr>" +
  D.topologias.map(t => `<tr><td>${t.rede}</td><td>${t.nos}</td><td>${t.arestas}</td><td>${t.grau_min}</td><td>${t.grau_max}</td><td>${t.grau_medio}</td><td>${t.diametro}</td><td>${t.recursos_distintos}</td></tr>`).join("");

const COLS = [
  ["Sucesso", r => fmt(r.taxa_sucesso, "pct")], ["Msgs/busca", r => fmt(r.msgs_por_busca)],
  ["Msgs/busca c/ sucesso", r => fmt(r.msgs_por_busca_sucesso)], ["Msgs/busca s/ sucesso", r => fmt(r.msgs_por_busca_falha)],
  ["Msgs por sucesso", r => fmt(r.msgs_por_sucesso)], ["Nós/busca", r => fmt(r.nos_por_busca)],
  ["Saltos", r => fmt(r.saltos_medio)], ["Rodadas", r => fmt(r.rodadas_media)],
  ["Duplicadas", r => fmt(r.duplicadas_por_busca)], ["Resp. cache", r => fmt(r.respostas_cache_pct, "pct")]];
function table(rows, first) {
  return `<tr><th>${first[0]}</th>${COLS.map(c => `<th>${c[0]}</th>`).join("")}</tr>` +
    rows.map(r => `<tr><td>${first[1](r)}</td>${COLS.map(c => `<td>${c[1](r)}</td>`).join("")}</tr>`).join("");
}
document.getElementById("direta").innerHTML = D.topologias.map(t => {
  const ttl = D.ttl_ref[t.rede];
  const rows = D.algoritmos.map(a => D.linhas.find(r => r.rede === t.rede && r.ttl === ttl && r.algoritmo === a));
  return `<h3 style="margin-top:14px">${t.rede} · TTL ${ttl}</h3><div class="scroll"><table>${table(rows, ["Algoritmo", r => D.nomes[r.algoritmo]])}</table></div>`;
}).join("");

document.getElementById("legend").innerHTML = D.algoritmos.map((a, i) =>
  `<span><span class="sw" style="background:${color(i)}"></span>${D.nomes[a]}</span>`).join("");

const sel = document.getElementById("rede");
D.topologias.forEach(t => { const o = document.createElement("option"); o.textContent = t.rede; sel.appendChild(o); });

const CHARTS = [
  {key: "taxa_sucesso", title: "Taxa de sucesso", kind: "pct"},
  {key: "msgs_por_busca", title: "Mensagens por busca (média)"},
  {key: "msgs_por_sucesso", title: "Mensagens por busca bem-sucedida (custo por sucesso)"},
  {key: "nos_por_busca", title: "Nós envolvidos por busca (média)"},
  {key: "rodadas_media", title: "Rodadas até a resposta chegar à origem"},
  {key: "respostas_cache_pct", title: "Sucessos respondidos pelo cache", kind: "pct"},
];
const NS = "http://www.w3.org/2000/svg";
const tip = document.getElementById("tip");
function mk(tag, attrs, parent) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); parent.appendChild(e); return e; }

function niceMax(v) { if (v <= 0) return 1; const p = Math.pow(10, Math.floor(Math.log10(v))); for (const m of [1, 2, 2.5, 5, 10]) if (m * p >= v) return m * p; return 10 * p; }

function lineChart(container, rede, spec) {
  const W = 520, H = 280, L = 48, R = 150, T = 12, B = 36;
  const ttls = P.ttls;
  const series = D.algoritmos.map(a => ttls.map(t => {
    const r = D.linhas.find(x => x.rede === rede && x.algoritmo === a && x.ttl === t); return r ? r[spec.key] : null; }));
  const all = series.flat().filter(v => v !== null);
  const ymax = spec.kind === "pct" ? 1 : niceMax(Math.max(1, ...all));
  const x = t => L + (t - ttls[0]) / Math.max(1, ttls[ttls.length - 1] - ttls[0]) * (W - L - R);
  const y = v => T + (1 - v / ymax) * (H - T - B);
  const card = document.createElement("div"); card.className = "card";
  card.innerHTML = `<h3>${spec.title}</h3>`;
  container.appendChild(card);
  const svg = mk("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${spec.title} por TTL, rede ${rede}`}, card);
  for (let i = 0; i <= 4; i++) {
    const v = ymax * i / 4;
    mk("line", {x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "var(--grid)", "stroke-width": 1}, svg);
    mk("text", {x: L - 6, y: y(v) + 4, "text-anchor": "end"}, svg).textContent = spec.kind === "pct" ? Math.round(v * 100) + "%" : (+v.toFixed(1)).toString();
  }
  mk("line", {x1: L, x2: W - R, y1: y(0), y2: y(0), stroke: "var(--axis)", "stroke-width": 1}, svg);
  ttls.forEach(t => mk("text", {x: x(t), y: H - B + 16, "text-anchor": "middle"}, svg).textContent = t);
  mk("text", {x: (L + W - R) / 2, y: H - 4, "text-anchor": "middle"}, svg).textContent = "TTL";

  const ends = [];
  series.forEach((vals, i) => {
    let d = "";
    vals.forEach((v, j) => { if (v === null) return; d += (d ? " L" : "M") + x(ttls[j]) + "," + y(v); });
    if (d) mk("path", {d, fill: "none", stroke: color(i), "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round"}, svg);
    const last = [...vals.keys()].reverse().find(j => vals[j] !== null);
    if (last !== undefined) ends.push({i, y: y(vals[last]), x: x(ttls[last])});
  });
  // Rótulos diretos no fim das linhas, afastados para não se sobreporem.
  ends.sort((a, b) => a.y - b.y);
  for (let k = 1; k < ends.length; k++) if (ends[k].y - ends[k - 1].y < 13) ends[k].y = ends[k - 1].y + 13;
  const bottom = H - B;
  for (let k = ends.length - 1; k >= 0; k--) {
    const limit = k === ends.length - 1 ? bottom : ends[k + 1].y - 13;
    if (ends[k].y > limit) ends[k].y = limit;
  }
  ends.forEach(e => mk("text", {x: W - R + 8, y: e.y + 4, class: "lbl"}, svg).textContent = D.nomes[D.algoritmos[e.i]]);

  // Camada de hover: linha guia + marcadores + tooltip com os 4 valores.
  const guide = mk("line", {y1: T, y2: H - B, stroke: "var(--axis)", "stroke-width": 1, visibility: "hidden"}, svg);
  const dots = series.map((_, i) => mk("circle", {r: 4, fill: color(i), stroke: "var(--surface-2)", "stroke-width": 2, visibility: "hidden"}, svg));
  const hit = mk("rect", {x: L, y: T, width: W - L - R, height: H - T - B, fill: "transparent"}, svg);
  hit.addEventListener("mousemove", ev => {
    const pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
    const p = pt.matrixTransform(svg.getScreenCTM().inverse());
    let j = 0; ttls.forEach((t, k) => { if (Math.abs(x(t) - p.x) < Math.abs(x(ttls[j]) - p.x)) j = k; });
    guide.setAttribute("x1", x(ttls[j])); guide.setAttribute("x2", x(ttls[j])); guide.setAttribute("visibility", "visible");
    series.forEach((vals, i) => { const v = vals[j]; const c = dots[i];
      if (v === null) { c.setAttribute("visibility", "hidden"); return; }
      c.setAttribute("cx", x(ttls[j])); c.setAttribute("cy", y(v)); c.setAttribute("visibility", "visible"); });
    tip.innerHTML = `<b>${rede} · TTL ${ttls[j]}</b><br>` + series.map((vals, i) =>
      `<div class="row"><span><span class="sw" style="background:${color(i)}"></span>${D.nomes[D.algoritmos[i]]}</span><b>${fmt(vals[j], spec.kind)}</b></div>`).join("");
    tip.style.display = "block"; tip.style.left = (ev.clientX + 14) + "px"; tip.style.top = (ev.clientY + 14) + "px";
  });
  hit.addEventListener("mouseleave", () => { tip.style.display = "none"; guide.setAttribute("visibility", "hidden"); dots.forEach(d => d.setAttribute("visibility", "hidden")); });
}

function render() {
  const rede = sel.value;
  const box = document.getElementById("charts"); box.innerHTML = "";
  CHARTS.forEach(spec => lineChart(box, rede, spec));
  const rows = D.linhas.filter(r => r.rede === rede).sort((a, b) => a.ttl - b.ttl || D.algoritmos.indexOf(a.algoritmo) - D.algoritmos.indexOf(b.algoritmo));
  document.getElementById("tabela").innerHTML = table(rows, ["TTL · Algoritmo", r => `${r.ttl} · ${D.nomes[r.algoritmo]}`]);
}
sel.onchange = render;
render();
</script>
</body>
</html>
"""
