"""
Simulador visual interativo (requisito opcional: representação gráfica + animação).

Gera um único arquivo HTML autocontido (abre em qualquer navegador, sem internet)
no qual a pessoa escolhe a rede, o algoritmo, o nó de origem, o recurso e o TTL,
executa a busca e acompanha a animação das mensagens rodada a rodada.

Os algoritmos rodam no próprio navegador, com exatamente as mesmas regras de
rede_p2p.py. O gerador aleatório é o mesmo do Python (Mersenne Twister), então
o passeio aleatório com a mesma semente percorre o mesmo caminho do terminal.
"""

import json
import math
import random
from pathlib import Path


def layout(network, iterations=500, seed=7):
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


def network_payload(network):
    pos = layout(network)
    return {
        "nome": network.name,
        "min_vizinhos": network.min_neighbors,
        "max_vizinhos": network.max_neighbors,
        "diametro": network.diameter(),
        "nos": [
            {"id": node, "x": round(pos[node][0], 4), "y": round(pos[node][1], 4),
             "recursos": sorted(network.resources[node])}
            for node in network.nodes
        ],
        "arestas": [list(edge) for edge in network.edges],
    }


def write_simulator(networks, path, initial=None):
    """Escreve o simulador com as redes informadas.

    initial (opcional): {"rede", "algoritmo", "origem", "recurso", "ttl", "seed",
    "auto"} - parâmetros já selecionados ao abrir; com "auto" a busca já começa.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "redes": [network_payload(net) for net in networks],
        "inicial": initial or {},
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = _TEMPLATE.replace("__DATA__", payload).replace("__ENGINE__", ENGINE_JS)
    path.write_text(page, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Motor de busca em JavaScript (mesmas regras de rede_p2p.py)
# ---------------------------------------------------------------------------

ENGINE_JS = r"""
const P2P = (() => {
  // Mersenne Twister idêntico ao módulo random do Python (random.Random(seed).choice).
  const N = 624, M = 397;
  class PyRandom {
    constructor(seed) {
      this.mt = new Uint32Array(N);
      let n = Math.abs(Math.floor(Number(seed) || 0));
      const key = [];
      while (n > 0) { key.push(n % 4294967296); n = Math.floor(n / 4294967296); }
      if (!key.length) key.push(0);
      this.initByArray(key);
    }
    initGenrand(s) {
      const mt = this.mt;
      mt[0] = s >>> 0;
      for (let i = 1; i < N; i++) {
        const p = mt[i - 1] ^ (mt[i - 1] >>> 30);
        mt[i] = (Math.imul(1812433253, p) + i) >>> 0;
      }
      this.mti = N;
    }
    initByArray(key) {
      this.initGenrand(19650218);
      const mt = this.mt;
      let i = 1, j = 0;
      for (let k = Math.max(N, key.length); k; k--) {
        const p = mt[i - 1] ^ (mt[i - 1] >>> 30);
        mt[i] = ((mt[i] ^ Math.imul(p, 1664525)) + key[j] + j) >>> 0;
        i++; j++;
        if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
        if (j >= key.length) j = 0;
      }
      for (let k = N - 1; k; k--) {
        const p = mt[i - 1] ^ (mt[i - 1] >>> 30);
        mt[i] = ((mt[i] ^ Math.imul(p, 1566083941)) - i) >>> 0;
        i++;
        if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
      }
      mt[0] = 0x80000000;
    }
    next() {
      const mt = this.mt;
      let y;
      if (this.mti >= N) {
        let kk;
        for (kk = 0; kk < N - M; kk++) {
          y = (mt[kk] & 0x80000000) | (mt[kk + 1] & 0x7fffffff);
          mt[kk] = mt[kk + M] ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
        }
        for (; kk < N - 1; kk++) {
          y = (mt[kk] & 0x80000000) | (mt[kk + 1] & 0x7fffffff);
          mt[kk] = mt[kk + (M - N)] ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
        }
        y = (mt[N - 1] & 0x80000000) | (mt[0] & 0x7fffffff);
        mt[N - 1] = mt[M - 1] ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
        this.mti = 0;
      }
      y = mt[this.mti++];
      y ^= y >>> 11;
      y ^= (y << 7) & 0x9d2c5680;
      y ^= (y << 15) & 0xefc60000;
      y ^= y >>> 18;
      return y >>> 0;
    }
    randbelow(n) {
      const k = 32 - Math.clz32(n);
      let r = this.next() >>> (32 - k);
      while (r >= n) r = this.next() >>> (32 - k);
      return r;
    }
    choice(items) { return items[this.randbelow(items.length)]; }
  }

  function sortKey(name) {
    const m = /^(.*?)(\d*)$/.exec(name);
    return [m[1], m[2] === "" ? -1 : Number(m[2]), name];
  }
  function compare(a, b) {
    const x = sortKey(a), y = sortKey(b);
    for (let i = 0; i < 3; i++) {
      if (x[i] < y[i]) return -1;
      if (x[i] > y[i]) return 1;
    }
    return 0;
  }

  // nos: [{id, recursos}], arestas: [[a, b]]
  function buildNetwork(rede) {
    const nodes = rede.nos.map(n => n.id).sort(compare);
    const adj = {}, res = {};
    nodes.forEach(n => { adj[n] = []; });
    rede.nos.forEach(n => { res[n.id] = new Set(n.recursos); });
    rede.arestas.forEach(([a, b]) => {
      if (!adj[a].includes(b)) adj[a].push(b);
      if (!adj[b].includes(a)) adj[b].push(a);
    });
    nodes.forEach(n => adj[n].sort(compare));
    return { nodes, adj, res };
  }

  const QUERY = "query", DUPLICATE = "duplicada", RESPONSE = "resposta";
  const ALGORITHMS = ["flooding", "informed_flooding", "random_walk", "informed_random_walk"];

  // cache: { nó: { recurso: detentor } } - é atualizado pela busca, como no Python.
  function search(net, cache, origin, resource, ttl, algo, seed) {
    if (!(origin in net.adj)) throw new Error(`Nó inicial inexistente: ${origin}`);
    if (!Number.isInteger(ttl) || ttl < 0) throw new Error("TTL deve ser um inteiro maior ou igual a zero.");
    if (!ALGORITHMS.includes(algo)) throw new Error(`Algoritmo inválido: ${algo}`);

    const informed = algo.startsWith("informed");
    const events = [];
    const involved = new Set([origin]);
    let queries = 0, duplicates = 0, responses = 0;

    const lookup = node => {
      if (net.res[node].has(resource)) return [node, false];
      if (informed) {
        const holder = (cache[node] || {})[resource];
        if (holder !== undefined && holder !== null) return [holder, true];
      }
      return [null, false];
    };
    const send = (round, from, to, kind) => {
      events.push([round, from, to, kind]);
      involved.add(from); involved.add(to);
      if (kind === RESPONSE) responses++; else queries++;
      return events.length - 1;
    };
    const markDuplicate = index => { events[index][3] = DUPLICATE; duplicates++; };
    const learn = (nodes, holder) => {
      nodes.forEach(n => { if (n !== holder) (cache[n] = cache[n] || {})[resource] = holder; });
    };
    const result = (found, holder, path, answeredBy, rounds, cacheHit) => ({
      algoritmo: algo, origem: origin, recurso: resource, ttl,
      encontrado: found, localizacao: holder, respondido_por: answeredBy, cache_hit: cacheHit,
      mensagens: queries + responses, mensagens_busca: queries, mensagens_resposta: responses,
      mensagens_duplicadas: duplicates, nos_envolvidos: involved.size,
      nos: [...involved].sort(compare), saltos: found ? path.length - 1 : null,
      rodadas: rounds, caminho: path, eventos: events,
    });

    if (algo === "flooding" || algo === "informed_flooding") {
      const [h0, fromCache0] = lookup(origin);
      if (h0 !== null) { learn([origin], h0); return result(true, h0, [origin], origin, 0, fromCache0); }

      const parent = new Map([[origin, null]]);
      const pathTo = node => { const p = []; while (node !== null) { p.push(node); node = parent.get(node); } return p.reverse(); };
      let transit = [];
      if (ttl > 0) net.adj[origin].forEach(nb => transit.push([origin, nb, QUERY, ttl - 1, send(1, origin, nb, QUERY)]));

      let round = 0;
      while (transit.length) {
        round++;
        for (const [, to, kind, data] of transit) {
          if (kind === RESPONSE && to === origin) {
            const [holder, answeredBy, route] = data;
            learn(route, holder);
            return result(true, holder, pathTo(answeredBy), answeredBy, round, answeredBy !== holder);
          }
        }
        const next = [];
        for (const [from, to, kind, data, index] of transit) {
          if (kind === RESPONSE) {
            const up = parent.get(to);
            next.push([to, up, RESPONSE, data, send(round + 1, to, up, RESPONSE)]);
            continue;
          }
          if (parent.has(to)) { markDuplicate(index); continue; }
          parent.set(to, from);
          const [holder] = lookup(to);
          if (holder !== null) {
            const route = pathTo(to);
            next.push([to, from, RESPONSE, [holder, to, route], send(round + 1, to, from, RESPONSE)]);
            continue;
          }
          if (data > 0) {
            net.adj[to].forEach(nb => {
              if (nb === from) return;
              next.push([to, nb, QUERY, data - 1, send(round + 1, to, nb, QUERY)]);
            });
          }
        }
        transit = next;
      }
      return result(false, null, [], null, round, false);
    }

    // Passeio aleatório
    const rng = new PyRandom(seed);
    let current = origin, previous = null, remaining = ttl, round = 0;
    const walk = [origin], visited = new Set([origin]);
    while (true) {
      const [holder, fromCache] = lookup(current);
      if (holder !== null) {
        const route = loopErased(walk);
        for (let i = route.length - 1; i > 0; i--) { round++; send(round, route[i], route[i - 1], RESPONSE); }
        learn(route, holder);
        return result(true, holder, route, current, round, fromCache);
      }
      if (remaining === 0) break;
      const neighbors = net.adj[current];
      let options = neighbors.filter(n => !visited.has(n));
      if (!options.length) {
        options = neighbors.filter(n => n !== previous);
        if (!options.length) options = neighbors;
      }
      const nxt = rng.choice(options);
      round++;
      send(round, current, nxt, QUERY);
      remaining--;
      previous = current; current = nxt;
      walk.push(current); visited.add(current);
    }
    return result(false, null, walk, null, round, false);
  }

  function loopErased(walk) {
    let route = [];
    const pos = new Map();
    for (const node of walk) {
      if (pos.has(node)) {
        const cut = pos.get(node);
        route.slice(cut + 1).forEach(r => pos.delete(r));
        route = route.slice(0, cut + 1);
      } else {
        pos.set(node, route.length);
        route.push(node);
      }
    }
    return route;
  }

  function distances(net, origin) {
    const dist = { [origin]: 0 }, queue = [origin];
    while (queue.length) {
      const cur = queue.shift();
      net.adj[cur].forEach(nb => { if (!(nb in dist)) { dist[nb] = dist[cur] + 1; queue.push(nb); } });
    }
    return dist;
  }

  return { PyRandom, buildNetwork, search, distances, compare, ALGORITHMS };
})();
if (typeof module !== "undefined") module.exports = P2P;
"""


_TEMPLATE = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Simulador de Busca em Redes P2P</title>
<style>
  :root {
    --bg: #0a0f1c; --bg-2: #0f1628; --panel: rgba(255,255,255,.035); --panel-2: rgba(255,255,255,.06);
    --border: rgba(255,255,255,.08); --border-2: rgba(255,255,255,.14);
    --text: #e8ecf5; --text-2: #9aa4b8; --text-3: #6b7489;
    --accent: #5b8cff; --accent-2: #8fb0ff;
    --query: #5b8cff; --dup: #6b7489; --resp: #ff8a3d;
    --holder: #ff8a3d; --cache: #f5c04a; --ok: #34d399; --fail: #f87171;
    --node: #1a2238; --node-stroke: #2c3756; --edge: #243049;
    --radius: 14px;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; background: radial-gradient(1200px 700px at 70% -10%, #16224a 0%, var(--bg) 55%) fixed, var(--bg);
               color: var(--text); font: 14px/1.45 "Segoe UI", system-ui, -apple-system, sans-serif; }
  button, select, input { font: inherit; color: inherit; }
  .app { max-width: 1600px; margin: 0 auto; padding: 18px 22px 28px; }

  /* Cabeçalho */
  header { display: flex; align-items: center; gap: 18px; flex-wrap: wrap; margin-bottom: 16px; }
  .brand { display: flex; align-items: center; gap: 12px; margin-right: auto; }
  .logo { width: 38px; height: 38px; border-radius: 11px; display: grid; place-items: center;
          background: linear-gradient(135deg, #5b8cff, #8a5bff); box-shadow: 0 6px 20px rgba(91,140,255,.35); }
  .brand h1 { font-size: 19px; margin: 0; letter-spacing: .2px; }
  .brand p { margin: 0; color: var(--text-2); font-size: 12.5px; }
  .chips { display: flex; gap: 8px; flex-wrap: wrap; }
  .chip { background: var(--panel); border: 1px solid var(--border); border-radius: 999px; padding: 5px 11px;
          font-size: 12.5px; color: var(--text-2); }
  .chip b { color: var(--text); font-weight: 600; }

  .layout { display: grid; grid-template-columns: 300px minmax(0, 1fr) 320px; gap: 16px; align-items: start; }
  @media (max-width: 1250px) { .layout { grid-template-columns: 290px minmax(0, 1fr); } .side-right { grid-column: 1 / -1; } }
  @media (max-width: 820px) { .layout { grid-template-columns: 1fr; } }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: var(--radius);
          backdrop-filter: blur(6px); }
  .pad { padding: 16px; }
  .label { font-size: 11.5px; text-transform: uppercase; letter-spacing: .9px; color: var(--text-3);
           font-weight: 600; margin: 0 0 8px; display: flex; justify-content: space-between; align-items: center; }
  .group + .group { margin-top: 18px; }

  /* Controles */
  .algos { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .algo { text-align: left; padding: 10px 11px; border-radius: 11px; border: 1px solid var(--border);
          background: var(--panel); cursor: pointer; transition: .15s; }
  .algo:hover { border-color: var(--border-2); background: var(--panel-2); }
  .algo strong { display: block; font-size: 13px; }
  .algo span { display: block; font-size: 11.5px; color: var(--text-2); margin-top: 2px; line-height: 1.3; }
  .algo[aria-pressed="true"] { border-color: var(--accent); background: rgba(91,140,255,.14);
                               box-shadow: inset 0 0 0 1px var(--accent); }
  .field { width: 100%; padding: 9px 11px; border-radius: 10px; border: 1px solid var(--border);
           background: var(--bg-2); outline: none; transition: .15s; }
  .field:focus { border-color: var(--accent); box-shadow: 0 0 0 3px rgba(91,140,255,.2); }
  select.field { appearance: none; cursor: pointer;
    background-image: linear-gradient(45deg, transparent 50%, var(--text-2) 50%), linear-gradient(135deg, var(--text-2) 50%, transparent 50%);
    background-position: calc(100% - 17px) 55%, calc(100% - 12px) 55%; background-size: 5px 5px; background-repeat: no-repeat; }
  .hint { font-size: 12px; color: var(--text-3); margin-top: 6px; }
  .ttl-row { display: flex; align-items: center; gap: 12px; }
  .ttl-val { min-width: 44px; text-align: center; font-size: 20px; font-weight: 700; color: var(--accent-2);
             font-variant-numeric: tabular-nums; }
  input[type=range] { -webkit-appearance: none; appearance: none; width: 100%; height: 6px; border-radius: 999px;
                      background: linear-gradient(90deg, var(--accent) var(--p, 0%), #263150 var(--p, 0%)); outline: none; }
  input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; width: 18px; height: 18px; border-radius: 50%;
                      background: #fff; border: 3px solid var(--accent); cursor: pointer; box-shadow: 0 2px 8px rgba(0,0,0,.4); }
  input[type=range]::-moz-range-thumb { width: 14px; height: 14px; border-radius: 50%; background: #fff;
                      border: 3px solid var(--accent); cursor: pointer; }
  .seed-row { display: flex; gap: 8px; }
  .toggle { display: flex; align-items: center; gap: 10px; cursor: pointer; user-select: none; font-size: 13px; }
  .toggle input { display: none; }
  .switch { width: 36px; height: 20px; border-radius: 999px; background: #2a3554; position: relative; transition: .2s; flex: none; }
  .switch::after { content: ""; position: absolute; top: 3px; left: 3px; width: 14px; height: 14px; border-radius: 50%;
                   background: #fff; transition: .2s; }
  .toggle input:checked + .switch { background: var(--accent); }
  .toggle input:checked + .switch::after { left: 19px; }
  .btn { border: 1px solid var(--border-2); background: var(--panel-2); border-radius: 10px; padding: 9px 14px;
         cursor: pointer; transition: .15s; font-weight: 600; }
  .btn:hover { background: rgba(255,255,255,.1); }
  .btn:disabled { opacity: .45; cursor: default; }
  .btn.primary { width: 100%; border: 0; padding: 12px; font-size: 15px;
                 background: linear-gradient(135deg, #5b8cff, #7a5bff); box-shadow: 0 8px 24px rgba(91,140,255,.35); }
  .btn.primary:hover { filter: brightness(1.08); }
  .btn-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }
  .btn.small { padding: 6px 10px; font-size: 12.5px; }
  .cache-info { font-size: 12.5px; color: var(--text-2); margin-top: 8px; }

  /* Palco */
  .stage { position: relative; overflow: hidden; }
  .stage svg { display: block; width: 100%; height: auto; }
  .legend { position: absolute; left: 14px; top: 14px; max-width: 55%; display: flex; gap: 12px; flex-wrap: wrap; font-size: 12px; color: var(--text-2);
            pointer-events: none; }
  .legend i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; vertical-align: -1px; }
  .toast { position: absolute; right: 14px; top: 8px; transform: translateY(-10px); opacity: 0; transition: .35s;
           padding: 9px 16px; border-radius: 999px; font-weight: 600; font-size: 13.5px; pointer-events: none;
           background: rgba(10,15,28,.85); border: 1px solid var(--border-2); white-space: nowrap; }
  .toast.show { opacity: 1; transform: translateY(0); }
  .toast.ok { border-color: rgba(52,211,153,.6); color: #b9f5dc; }
  .toast.fail { border-color: rgba(248,113,113,.6); color: #ffc9c9; }
  .player { display: flex; align-items: center; gap: 10px; padding: 10px 14px; border-top: 1px solid var(--border); }
  .icon-btn { width: 34px; height: 34px; border-radius: 9px; border: 1px solid var(--border); background: var(--panel);
              display: grid; place-items: center; cursor: pointer; transition: .15s; flex: none; }
  .icon-btn:hover { background: var(--panel-2); }
  .icon-btn.play { width: 42px; height: 42px; border-radius: 50%; border: 0; background: var(--accent); box-shadow: 0 4px 16px rgba(91,140,255,.45); }
  .icon-btn svg { width: 16px; height: 16px; fill: currentColor; }
  .timeline { flex: 1; }
  .round-label { font-variant-numeric: tabular-nums; color: var(--text-2); font-size: 12.5px; min-width: 92px; text-align: right; }
  .speed { background: var(--bg-2); border: 1px solid var(--border); border-radius: 8px; padding: 5px 6px; }
  #tip { position: fixed; z-index: 20; pointer-events: none; opacity: 0; transition: opacity .12s;
         background: rgba(12,18,34,.96); border: 1px solid var(--border-2); border-radius: 10px; padding: 9px 11px;
         font-size: 12.5px; max-width: 260px; box-shadow: 0 10px 30px rgba(0,0,0,.45); }
  #tip b { font-size: 13.5px; }
  #tip .muted { color: var(--text-2); }

  /* Painel direito */
  .stats { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .stat { background: var(--panel); border: 1px solid var(--border); border-radius: 11px; padding: 10px 12px; }
  .stat .v { font-size: 24px; font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1.15; }
  .stat .k { font-size: 11.5px; color: var(--text-2); }
  .stat.big { grid-column: 1 / -1; display: flex; align-items: baseline; justify-content: space-between; }
  .stat.big .v { font-size: 34px; }
  .result { margin-top: 10px; padding: 12px; border-radius: 11px; border: 1px solid var(--border); background: var(--panel); font-size: 13px; }
  .result.ok { border-color: rgba(52,211,153,.45); background: rgba(52,211,153,.08); }
  .result.fail { border-color: rgba(248,113,113,.45); background: rgba(248,113,113,.08); }
  .result .title { font-weight: 700; font-size: 14.5px; margin-bottom: 4px; }
  .path { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; margin-top: 6px; }
  .path span { background: var(--panel-2); border-radius: 6px; padding: 1px 7px; font-size: 12px; }
  .path em { color: var(--text-3); font-style: normal; font-size: 11px; }
  .log { margin-top: 12px; max-height: 300px; overflow: auto; font: 12px/1.55 ui-monospace, "Cascadia Code", Consolas, monospace;
         padding-right: 4px; }
  .log .r { color: var(--text-3); margin-top: 6px; font-family: "Segoe UI", system-ui, sans-serif; font-size: 11px;
            text-transform: uppercase; letter-spacing: .8px; }
  .log .m { display: flex; gap: 7px; align-items: center; opacity: .55; }
  .log .m.now { opacity: 1; }
  .log .m i { width: 7px; height: 7px; border-radius: 50%; flex: none; }
  .empty { color: var(--text-3); font-size: 12.5px; }

  /* Histórico */
  .history { margin-top: 16px; }
  .history-head { display: flex; justify-content: space-between; align-items: center; padding: 14px 16px 6px; }
  .history-head h2 { font-size: 15px; margin: 0; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
  th, td { padding: 8px 12px; text-align: left; border-bottom: 1px solid var(--border); white-space: nowrap; }
  th { color: var(--text-3); font-size: 11.5px; text-transform: uppercase; letter-spacing: .7px; font-weight: 600; }
  tbody tr { cursor: pointer; transition: background .12s; }
  tbody tr:hover { background: var(--panel-2); }
  tbody tr.sel { background: rgba(91,140,255,.12); }
  .bar { display: flex; align-items: center; gap: 8px; }
  .bar div { height: 8px; border-radius: 4px; background: var(--accent); min-width: 2px; }
  .pill { padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; }
  .pill.ok { background: rgba(52,211,153,.15); color: #8ef0c7; }
  .pill.fail { background: rgba(248,113,113,.15); color: #ffb1b1; }
  .scroll { overflow-x: auto; }

  /* SVG */
  .edge { stroke: var(--edge); stroke-width: 2; }
  .node-label { font-size: 12px; font-weight: 700; fill: #dfe6f5; pointer-events: none; text-anchor: middle; }
  .node-main { transition: fill .25s, stroke .25s; }
  .node { cursor: pointer; }
  .badge-text { font-size: 9.5px; font-weight: 700; fill: #dfe6f5; text-anchor: middle; pointer-events: none; }
</style>
</head>
<body>
<div class="app">
  <header>
    <div class="brand">
      <div class="logo"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round">
        <circle cx="5" cy="6" r="2.4"/><circle cx="19" cy="6" r="2.4"/><circle cx="12" cy="18" r="2.4"/>
        <path d="M7.2 7.2 10.6 16M16.8 7.2 13.4 16M7.5 6h9"/></svg></div>
      <div><h1>Simulador de Busca em Redes P2P</h1>
        <p>Rede não estruturada · inundação, passeio aleatório e busca informada</p></div>
    </div>
    <select id="rede" class="field" style="width:auto;min-width:190px" aria-label="Rede"></select>
    <div class="chips" id="netinfo"></div>
  </header>

  <div class="layout">
    <!-- Controles -->
    <aside class="card pad">
      <div class="group">
        <div class="label">Algoritmo</div>
        <div class="algos" id="algos"></div>
      </div>
      <div class="group">
        <div class="label">Nó de origem</div>
        <select id="origem" class="field"></select>
        <div class="hint">Dica: clique em um nó do grafo para escolhê-lo.</div>
      </div>
      <div class="group">
        <div class="label">Recurso procurado</div>
        <select id="recurso" class="field"></select>
        <div class="hint" id="holders"></div>
      </div>
      <div class="group">
        <div class="label">TTL <span id="reach" style="text-transform:none;letter-spacing:0;font-weight:500"></span></div>
        <div class="ttl-row"><input id="ttl" type="range" min="0" max="20" step="1"><div class="ttl-val" id="ttlval"></div></div>
      </div>
      <div class="group" id="seed-group">
        <div class="label">Semente do sorteio</div>
        <div class="seed-row">
          <input id="seed" class="field" type="number" min="0" step="1">
          <button class="btn" id="dice" title="Sortear outra semente">🎲</button>
        </div>
        <div class="hint">Mesma semente = mesmo caminho do terminal (--seed).</div>
      </div>
      <div class="group">
        <label class="toggle"><input type="checkbox" id="keep" checked><span class="switch"></span>Manter o cache entre as buscas</label>
        <div class="cache-info" id="cacheinfo"></div>
      </div>
      <div class="group">
        <button class="btn primary" id="go">▶ Buscar</button>
        <div class="btn-row">
          <button class="btn" id="compare" title="Executa os 4 algoritmos com o cache vazio">Comparar os 4</button>
          <button class="btn" id="clearcache">Limpar cache</button>
        </div>
      </div>
    </aside>

    <!-- Palco -->
    <section class="card stage">
      <div class="legend">
        <span><i style="background:var(--accent)"></i>Origem</span>
        <span><i style="background:var(--holder)"></i>Possui o recurso</span>
        <span><i style="background:var(--cache)"></i>Cache</span>
        <span><i style="background:var(--query)"></i>Requisição</span>
        <span><i style="background:var(--dup)"></i>Duplicada</span>
        <span><i style="background:var(--resp)"></i>Resposta</span>
      </div>
      <div class="toast" id="toast"></div>
      <svg id="svg" viewBox="0 0 1000 660" role="img" aria-label="Grafo da rede P2P">
        <defs>
          <filter id="glow" x="-200%" y="-200%" width="500%" height="500%">
            <feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
          </filter>
          <radialGradient id="nodeGrad" cx="35%" cy="30%" r="75%">
            <stop offset="0%" stop-color="#2a3557"/><stop offset="100%" stop-color="#161d31"/>
          </radialGradient>
        </defs>
        <g id="gEdges"></g><g id="gTrails"></g><g id="gFx"></g><g id="gNodes"></g><g id="gPackets"></g>
      </svg>
      <div class="player">
        <button class="icon-btn" id="restart" title="Voltar ao início"><svg viewBox="0 0 24 24"><path d="M6 5h2v14H6zM20 5v14L9 12z"/></svg></button>
        <button class="icon-btn" id="prev" title="Rodada anterior"><svg viewBox="0 0 24 24"><path d="M15 5v14L4 12z"/></svg></button>
        <button class="icon-btn play" id="play" title="Reproduzir / pausar"><svg viewBox="0 0 24 24" id="playicon"><path d="M7 4v16l13-8z"/></svg></button>
        <button class="icon-btn" id="next" title="Próxima rodada"><svg viewBox="0 0 24 24"><path d="M9 5v14l11-7z"/></svg></button>
        <input type="range" class="timeline" id="timeline" min="0" max="1" step="0.001" value="0" aria-label="Linha do tempo">
        <span class="round-label" id="roundlabel">Rodada 0 / 0</span>
        <select class="speed" id="speed" title="Velocidade">
          <option value="0.5">0,5×</option><option value="1" selected>1×</option><option value="2">2×</option><option value="4">4×</option>
        </select>
      </div>
    </section>

    <!-- Resultados -->
    <aside class="card pad side-right">
      <div class="label">Busca atual</div>
      <div class="stats">
        <div class="stat big"><div><div class="k">Mensagens trocadas</div><div class="v" id="sMsgs">0</div></div>
          <div style="text-align:right"><div class="k">Nós envolvidos</div><div class="v" id="sNodes">0</div></div></div>
        <div class="stat"><div class="v" id="sQuery" style="color:var(--accent-2)">0</div><div class="k">Requisições</div></div>
        <div class="stat"><div class="v" id="sDup" style="color:#a3acbf">0</div><div class="k">Duplicadas</div></div>
        <div class="stat"><div class="v" id="sResp" style="color:var(--resp)">0</div><div class="k">Respostas</div></div>
        <div class="stat"><div class="v" id="sRound">0</div><div class="k">Rodada</div></div>
      </div>
      <div class="result" id="result"><span class="empty">Escolha os parâmetros e clique em <b>Buscar</b>.</span></div>
      <div class="label" style="margin-top:14px">Mensagens</div>
      <div class="log" id="log"><div class="empty">Nenhuma mensagem ainda.</div></div>
    </aside>
  </div>

  <section class="card history">
    <div class="history-head"><h2>Histórico de buscas</h2>
      <button class="btn small" id="clearhist">Limpar histórico</button></div>
    <div class="scroll"><table>
      <thead><tr><th>#</th><th>Rede</th><th>Algoritmo</th><th>Busca</th><th>TTL</th><th>Resultado</th>
        <th>Mensagens</th><th>Duplicadas</th><th>Nós</th><th>Saltos</th><th>Rodadas</th><th>Cache</th></tr></thead>
      <tbody id="hist"></tbody>
    </table></div>
    <div class="hint" style="padding:8px 16px 14px">Clique em uma linha para rever a animação daquela busca.</div>
  </section>
</div>
<div id="tip"></div>

<script>
__ENGINE__
</script>
<script>
const DATA = __DATA__;
const NS = "http://www.w3.org/2000/svg";
const $ = id => document.getElementById(id);
const W = 1000, H = 660, PAD_X = 60, PAD_TOP = 96, PAD_BOTTOM = 40, R = 21;
const MISSING = "r_inexistente";
const ALGO_INFO = {
  flooding: ["Inundação", "Envia a todos os vizinhos"],
  informed_flooding: ["Inundação informada", "Inundação + cache local"],
  random_walk: ["Passeio aleatório", "Um vizinho sorteado por vez"],
  informed_random_walk: ["Passeio informado", "Passeio + cache local"],
};
const COLORS = { query: "var(--query)", duplicada: "var(--dup)", resposta: "var(--resp)" };
const KIND_LABEL = { query: "requisição", duplicada: "duplicada (descartada)", resposta: "resposta" };

const ini = DATA.inicial || {};
const state = {
  rede: null, net: null, pos: {}, caches: {}, algo: ini.algoritmo || "flooding",
  run: null, t: 0, playing: false, speed: 1, history: [], selected: null, last: 0,
};

function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
const ease = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));

// ---------------------------------------------------------------- controles
DATA.redes.forEach((r, i) => { const o = new Option(r.nome, i); $("rede").add(o); });
P2P.ALGORITHMS.forEach(a => {
  const b = document.createElement("button");
  b.className = "algo"; b.dataset.algo = a;
  b.innerHTML = `<strong>${ALGO_INFO[a][0]}</strong><span>${ALGO_INFO[a][1]}</span>`;
  b.onclick = () => { state.algo = a; syncAlgo(); preview(); };
  $("algos").appendChild(b);
});
function syncAlgo() {
  document.querySelectorAll(".algo").forEach(b => b.setAttribute("aria-pressed", b.dataset.algo === state.algo));
  $("seed-group").style.display = state.algo.includes("random") ? "" : "none";
}
function cache() { return state.caches[state.rede.nome] || (state.caches[state.rede.nome] = {}); }
function cacheSummary(c) {
  let entries = 0, nodes = 0;
  for (const n in c) { const k = Object.keys(c[n]).length; if (k) { entries += k; nodes++; } }
  return { entries, nodes };
}
function updateCacheInfo() {
  const { entries, nodes } = cacheSummary(cache());
  $("cacheinfo").textContent = entries ? `Cache atual: ${entries} entrada(s) em ${nodes} nó(s).` : "Cache vazio.";
}
function setRange(input) {
  const p = (input.value - input.min) / (input.max - input.min || 1) * 100;
  input.style.setProperty("--p", p + "%");
}

function loadNetwork(index) {
  stop();
  state.rede = DATA.redes[index];
  state.net = P2P.buildNetwork(state.rede);
  state.run = null;
  const r = state.rede;
  $("netinfo").innerHTML = [["Nós", r.nos.length], ["Arestas", r.arestas.length],
    ["Vizinhos", `${r.min_vizinhos}–${r.max_vizinhos}`], ["Diâmetro", r.diametro]]
    .map(([k, v]) => `<span class="chip">${k} <b>${v}</b></span>`).join("");
  const origin = $("origem"); origin.innerHTML = "";
  state.net.nodes.forEach(n => origin.add(new Option(n, n)));
  const resources = {};
  r.nos.forEach(n => n.recursos.forEach(x => (resources[x] = resources[x] || []).push(n.id)));
  const rs = $("recurso"); rs.innerHTML = "";
  const g1 = document.createElement("optgroup"); g1.label = "Recursos da rede";
  Object.keys(resources).sort(P2P.compare).forEach(x => {
    const holders = resources[x].sort(P2P.compare);
    g1.appendChild(new Option(`${x}  ·  em ${holders.join(", ")}`, x));
  });
  const g2 = document.createElement("optgroup"); g2.label = "Teste de busca sem sucesso";
  g2.appendChild(new Option(`${MISSING}  ·  não existe na rede`, MISSING));
  rs.append(g1, g2);
  state.resources = resources;
  const maxTtl = Math.max(20, r.diametro * 3, Number.isInteger(ini.ttl) ? ini.ttl : 0);
  $("ttl").max = maxTtl;
  buildGraph();
  updateCacheInfo();
}

function params() {
  return { origem: $("origem").value, recurso: $("recurso").value, ttl: +$("ttl").value,
           seed: Math.max(0, Math.floor(+$("seed").value || 0)), algo: state.algo };
}

// ---------------------------------------------------------------- grafo
const gEdges = $("gEdges"), gTrails = $("gTrails"), gFx = $("gFx"), gNodes = $("gNodes"), gPackets = $("gPackets");
const nodeEls = {};
function buildGraph() {
  [gEdges, gTrails, gFx, gNodes, gPackets].forEach(g => g.innerHTML = "");
  state.pos = {};
  state.rede.nos.forEach(n => {
    state.pos[n.id] = [PAD_X + n.x * (W - 2 * PAD_X), PAD_TOP + n.y * (H - PAD_TOP - PAD_BOTTOM)];
  });
  state.rede.arestas.forEach(([a, b]) => {
    const [x1, y1] = state.pos[a], [x2, y2] = state.pos[b];
    el("line", { x1, y1, x2, y2, class: "edge" }, gEdges);
  });
  for (const k in nodeEls) delete nodeEls[k];
  state.rede.nos.forEach(n => {
    const [x, y] = state.pos[n.id];
    const g = el("g", { class: "node", transform: `translate(${x},${y})`, tabindex: 0 }, gNodes);
    const halo = el("circle", { r: R + 9, fill: "none", stroke: "var(--accent)", "stroke-width": 2, opacity: 0 }, g);
    const main = el("circle", { r: R, class: "node-main", fill: "url(#nodeGrad)", stroke: "var(--node-stroke)", "stroke-width": 2 }, g);
    const label = el("text", { class: "node-label", dy: 4 }, g); label.textContent = n.id;
    const badge = el("g", { transform: `translate(${R * .72},${-R * .72})` }, g);
    el("circle", { r: 8, fill: "#3a4566", stroke: "var(--bg)", "stroke-width": 2 }, badge);
    const bt = el("text", { class: "badge-text", dy: 3.3 }, badge); bt.textContent = n.recursos.length;
    const cdot = el("circle", { cx: -R * .72, cy: -R * .72, r: 5.5, fill: "var(--cache)", stroke: "var(--bg)", "stroke-width": 2, opacity: 0 }, g);
    g.addEventListener("click", () => { $("origem").value = n.id; preview(); });
    g.addEventListener("mouseenter", ev => showTip(n, g));
    g.addEventListener("focus", ev => showTip(n, g));
    g.addEventListener("mouseleave", hideTip); g.addEventListener("blur", hideTip);
    nodeEls[n.id] = { g, halo, main, label, badge, cdot };
  });
}

function showTip(n, g) {
  const c = currentCache()[n.id] || {};
  const entries = Object.entries(c).sort((a, b) => P2P.compare(a[0], b[0]));
  const dist = P2P.distances(state.net, $("origem").value)[n.id];
  $("tip").innerHTML = `<b>${n.id}</b> <span class="muted">· ${dist} salto(s) da origem</span><br>` +
    `<span class="muted">Recursos:</span> ${n.recursos.join(", ")}<br>` +
    `<span class="muted">Vizinhos:</span> ${state.net.adj[n.id].join(", ")}<br>` +
    `<span class="muted">Cache:</span> ${entries.length ? entries.map(([r, h]) => `${r} → ${h}`).join(", ") : "vazio"}`;
  const rect = g.getBoundingClientRect();
  const tip = $("tip");
  tip.style.left = Math.min(window.innerWidth - 280, rect.right + 8) + "px";
  tip.style.top = (rect.top - 4) + "px";
  tip.style.opacity = 1;
}
function hideTip() { $("tip").style.opacity = 0; }

// Cache mostrado no grafo: antes da busca terminar, o de antes; ao final, o de depois.
function currentCache() {
  if (!state.run) return cache();
  return state.t >= state.run.max - 1e-9 ? state.run.cacheAfter : state.run.cacheBefore;
}

// ---------------------------------------------------------------- pré-visualização (sem busca)
function preview() {
  stop();
  state.run = null; state.selected = null;
  renderHistory();
  gTrails.innerHTML = ""; gPackets.innerHTML = ""; gFx.innerHTML = "";
  const p = params();
  const dist = P2P.distances(state.net, p.origem);
  const reach = state.net.nodes.filter(n => dist[n] <= p.ttl).length;
  const holders = p.recurso === MISSING ? [] : (state.resources[p.recurso] || []);
  $("holders").textContent = holders.length
    ? `Está em ${holders.join(", ")} (distância mínima: ${Math.min(...holders.map(h => dist[h]))} salto(s)).`
    : "Recurso que não existe: a busca vai terminar sem sucesso.";
  $("reach").textContent = state.algo.includes("flooding")
    ? `alcança ${reach} de ${state.net.nodes.length} nós` : `até ${p.ttl} passo(s)`;
  $("ttlval").textContent = p.ttl;
  setRange($("ttl"));
  const flooding = state.algo.includes("flooding");
  state.net.nodes.forEach(n => {
    const e = nodeEls[n];
    const inReach = !flooding || dist[n] <= p.ttl;
    e.g.style.opacity = inReach ? 1 : .35;
    e.main.setAttribute("fill", n === p.origem ? "var(--accent)" : "url(#nodeGrad)");
    e.main.setAttribute("stroke", holders.includes(n) ? "var(--holder)" : "var(--node-stroke)");
    e.main.setAttribute("stroke-width", holders.includes(n) ? 3.5 : 2);
    e.halo.setAttribute("opacity", n === p.origem ? .55 : 0);
    e.halo.setAttribute("stroke", "var(--accent)");
    e.halo.setAttribute("r", R + 9);
    e.cdot.setAttribute("opacity", Object.keys(cache()[n] || {}).length ? 1 : 0);
  });
  resetPanel();
  $("result").className = "result";
  $("result").innerHTML = `<span class="empty">Pronto para buscar <b>${p.recurso}</b> a partir de <b>${p.origem}</b> com TTL <b>${p.ttl}</b>.</span>`;
  $("log").innerHTML = '<div class="empty">Nenhuma mensagem ainda.</div>';
  setTimeline();
}

function resetPanel() {
  ["sMsgs", "sNodes", "sQuery", "sDup", "sResp", "sRound"].forEach(id => $(id).textContent = "0");
  $("toast").className = "toast";
}

// ---------------------------------------------------------------- execução
function execute(p, useCache) {
  const before = JSON.parse(JSON.stringify(cache()));
  const work = useCache ? cache() : {};
  const res = P2P.search(state.net, work, p.origem, p.recurso, p.ttl, p.algo, p.seed);
  const after = useCache ? JSON.parse(JSON.stringify(work)) : before;
  return { res, before, after };
}

function runSearch() {
  const p = params();
  const keep = $("keep").checked;
  const { res, before, after } = execute(p, keep);
  const item = addHistory(p, res, keep ? before : {}, keep ? after : before);
  updateCacheInfo();
  play(item);
}

function compareAll() {
  const p = params();
  let chosen = null;
  P2P.ALGORITHMS.forEach(a => {
    const q = { ...p, algo: a };
    const res = P2P.search(state.net, {}, q.origem, q.recurso, q.ttl, a, q.seed);
    const item = addHistory(q, res, {}, {}, true);
    if (a === state.algo) chosen = item;
  });
  play(chosen);
}

function addHistory(p, res, before, after, compared) {
  const item = { id: state.history.length + 1, rede: state.rede.nome, p, res, before, after, compared };
  state.history.push(item);
  return item;
}

function play(item) {
  if (item.rede !== state.rede.nome) {
    $("rede").value = DATA.redes.findIndex(r => r.nome === item.rede);
    loadNetwork(+$("rede").value);
  }
  state.algo = item.p.algo; syncAlgo();
  $("origem").value = item.p.origem; $("recurso").value = item.p.recurso;
  $("ttl").value = item.p.ttl; $("seed").value = item.p.seed;
  preview();
  state.selected = item.id;
  renderHistory();
  prepareRun(item);
  state.t = 0;
  start();
}

// Pré-calcula o que a animação precisa saber a cada instante.
function prepareRun(item) {
  const res = item.res;
  const max = Math.max(0, ...res.eventos.map(e => e[0]));
  const arrival = { [res.origem]: 0 };       // quando cada nó recebeu a busca pela 1ª vez
  res.eventos.forEach(([r, a, b, k]) => { if (k === "query" && !(b in arrival)) arrival[b] = r; });
  gTrails.innerHTML = ""; gPackets.innerHTML = ""; gFx.innerHTML = "";
  const packets = res.eventos.map(([r, a, b, k]) => {
    const [x1, y1] = state.pos[a], [x2, y2] = state.pos[b];
    // Respostas andam levemente deslocadas para não cobrir as requisições.
    const len = Math.hypot(x2 - x1, y2 - y1) || 1;
    const off = k === "resposta" ? 5 : 0;
    const ox = -(y2 - y1) / len * off, oy = (x2 - x1) / len * off;
    const sx = x1 + (x2 - x1) / len * R + ox, sy = y1 + (y2 - y1) / len * R + oy;
    const ex = x2 - (x2 - x1) / len * R + ox, ey = y2 - (y2 - y1) / len * R + oy;
    const trail = el("line", { x1: sx, y1: sy, x2: sx, y2: sy, stroke: COLORS[k], "stroke-width": k === "resposta" ? 3.5 : 2.5,
      "stroke-linecap": "round", opacity: 0, "stroke-dasharray": k === "duplicada" ? "5 6" : "" }, gTrails);
    const dot = el("circle", { r: k === "duplicada" ? 4.5 : 6, fill: COLORS[k], filter: k === "duplicada" ? "" : "url(#glow)", opacity: 0 }, gPackets);
    const cross = el("text", { x: ex, y: ey + 4, "text-anchor": "middle", "font-size": 13, "font-weight": 700, fill: "var(--dup)", opacity: 0 }, gPackets);
    cross.textContent = "×";
    return { r, a, b, k, sx, sy, ex, ey, trail, dot, cross };
  });
  const ripples = {};
  Object.entries(arrival).forEach(([n, t]) => {
    if (n === res.origem) return;
    const [x, y] = state.pos[n];
    ripples[n] = { t, c: el("circle", { cx: x, cy: y, r: R, fill: "none", stroke: "var(--query)", "stroke-width": 2, opacity: 0 }, gFx) };
  });
  const [ox, oy] = state.pos[res.origem];
  const final = el("circle", { cx: ox, cy: oy, r: R, fill: "none", stroke: res.encontrado ? "var(--ok)" : "var(--fail)", "stroke-width": 3, opacity: 0 }, gFx);
  let answerAt = null;
  if (res.encontrado && res.respondido_por !== res.origem) {
    // instante em que o nó que respondeu recebeu a requisição
    answerAt = arrival[res.respondido_por];
  } else if (res.encontrado) answerAt = 0;
  state.run = { item, res, max, arrival, packets, ripples, final, answerAt,
                cacheBefore: item.before, cacheAfter: item.after };
  setTimeline();
}

// ---------------------------------------------------------------- desenho por quadro
function render() {
  const run = state.run;
  if (!run) return;
  const t = state.t, res = run.res;
  // pacotes e rastros
  let sent = 0, q = 0, d = 0, rsp = 0;
  run.packets.forEach(pk => {
    const start = pk.r - 1, end = pk.r;
    if (t < start) { pk.dot.setAttribute("opacity", 0); pk.trail.setAttribute("opacity", 0); pk.cross.setAttribute("opacity", 0); return; }
    sent++;
    if (pk.k === "resposta") rsp++; else { q++; if (pk.k === "duplicada" && t >= end) d++; }
    const f = ease(clamp(t - start, 0, 1));
    const x = pk.sx + (pk.ex - pk.sx) * f, y = pk.sy + (pk.ey - pk.sy) * f;
    pk.trail.setAttribute("x2", x); pk.trail.setAttribute("y2", y);
    if (t < end) {
      pk.dot.setAttribute("cx", x); pk.dot.setAttribute("cy", y); pk.dot.setAttribute("opacity", 1);
      pk.trail.setAttribute("opacity", pk.k === "duplicada" ? .35 : .85);
      pk.cross.setAttribute("opacity", 0);
    } else {
      pk.dot.setAttribute("opacity", 0);
      const age = t - end;
      if (pk.k === "duplicada") {
        pk.trail.setAttribute("opacity", Math.max(.12, .35 - age * .4));
        pk.cross.setAttribute("opacity", Math.max(0, 1 - age * 1.6));
      } else {
        pk.trail.setAttribute("opacity", pk.k === "resposta" ? .9 : Math.max(.35, .85 - age * .5));
      }
    }
  });
  // nós
  const done = t >= run.max - 1e-9;
  const c = currentCache();
  state.net.nodes.forEach(n => {
    const e = nodeEls[n];
    const reached = n in run.arrival && run.arrival[n] <= t;
    let fill = reached ? "#26407a" : "url(#nodeGrad)";
    let stroke = reached ? "var(--query)" : "var(--node-stroke)";
    let sw = 2;
    if (n === res.respondido_por && run.answerAt !== null && t >= run.answerAt) {
      if (res.cache_hit) { fill = "var(--cache)"; stroke = "var(--cache)"; }
      else { fill = "var(--holder)"; stroke = "var(--holder)"; }
    }
    if (done && res.encontrado && n === res.localizacao && !res.cache_hit) { fill = "var(--holder)"; stroke = "var(--holder)"; }
    if (done && res.encontrado && res.cache_hit && n === res.localizacao) { stroke = "var(--holder)"; sw = 3.5; }
    if (n === res.origem) { fill = "var(--accent)"; stroke = "#cfe0ff"; }
    e.main.setAttribute("fill", fill); e.main.setAttribute("stroke", stroke); e.main.setAttribute("stroke-width", sw);
    e.g.style.opacity = 1;
    e.halo.setAttribute("opacity", n === res.origem ? .55 : 0);
    e.cdot.setAttribute("opacity", Object.keys(c[n] || {}).length ? 1 : 0);
  });
  // ondas quando um nó recebe a busca
  Object.values(run.ripples).forEach(rp => {
    const age = t - rp.t;
    if (age >= 0 && age < .8) {
      rp.c.setAttribute("r", R + age * 30); rp.c.setAttribute("opacity", (1 - age / .8) * .7);
    } else rp.c.setAttribute("opacity", 0);
  });
  // final: onda na origem
  if (done) {
    const a = (performance.now() / 1000) % 1.6;
    run.final.setAttribute("r", R + 4 + a * 22); run.final.setAttribute("opacity", Math.max(0, .8 - a / 1.6 * .8));
  } else run.final.setAttribute("opacity", 0);
  // painel
  const involved = new Set([res.origem]);
  res.eventos.forEach(([r, a, b]) => { if (r - 1 <= t) { involved.add(a); involved.add(b); } });
  $("sMsgs").textContent = sent; $("sQuery").textContent = q; $("sDup").textContent = d; $("sResp").textContent = rsp;
  $("sNodes").textContent = involved.size; $("sRound").textContent = Math.min(run.max, Math.ceil(t - 1e-9));
  $("timeline").value = run.max ? t / run.max : 1; setRange($("timeline"));
  $("roundlabel").textContent = `Rodada ${Math.min(run.max, Math.ceil(t - 1e-9))} / ${run.max}`;
  renderLog(t);
  renderResult(done);
}

let lastLogKey = "";
function renderLog(t) {
  const run = state.run;
  const cur = Math.ceil(t - 1e-9);
  const key = run.item.id + ":" + cur;
  if (key === lastLogKey) return;
  lastLogKey = key;
  const box = $("log");
  const evs = run.res.eventos.filter(e => e[0] <= Math.max(cur, 0) && e[0] - 1 <= t);
  if (!evs.length) { box.innerHTML = '<div class="empty">' + (run.max ? "Aguardando a primeira rodada…" : "Nenhuma mensagem foi necessária.") + "</div>"; return; }
  let html = "", lastRound = -1;
  evs.forEach(([r, a, b, k]) => {
    if (r !== lastRound) { html += `<div class="r">Rodada ${r}</div>`; lastRound = r; }
    const kind = r < cur || t >= run.max ? k : (k === "duplicada" ? "query" : k);
    html += `<div class="m ${r === cur ? "now" : ""}"><i style="background:${COLORS[kind]}"></i>${a} → ${b} <span style="color:var(--text-3)">${KIND_LABEL[kind]}</span></div>`;
  });
  box.innerHTML = html;
  box.scrollTop = box.scrollHeight;
}

function renderResult(done) {
  const res = state.run.res;
  const box = $("result");
  if (!done) {
    box.className = "result";
    box.innerHTML = `<div class="title">Buscando ${res.recurso}…</div><span class="empty">${ALGO_INFO[res.algoritmo][0]} a partir de ${res.origem}, TTL ${res.ttl}.</span>`;
    $("toast").className = "toast";
    return;
  }
  const path = res.caminho.map(n => `<span>${n}</span>`).join("<em>→</em>");
  if (res.encontrado) {
    box.className = "result ok";
    box.innerHTML = `<div class="title">✔ Recurso encontrado em ${res.localizacao}</div>` +
      (res.cache_hit ? `Localização informada pelo <b>cache</b> de ${res.respondido_por}.<br>` : "") +
      `${res.saltos} salto(s) até a resposta · ${res.rodadas} rodada(s) no total` +
      `<div class="path">${path}</div>`;
    $("toast").className = "toast show ok";
    $("toast").textContent = `✔ ${res.recurso} encontrado em ${res.localizacao} · ${res.mensagens} mensagens`;
  } else {
    box.className = "result fail";
    box.innerHTML = `<div class="title">✖ Recurso não encontrado</div>` +
      `O TTL de ${res.ttl} acabou ou a rede foi toda percorrida sem encontrar ${res.recurso}.` +
      (res.caminho.length ? `<div class="path">${path}</div>` : "");
    $("toast").className = "toast show fail";
    $("toast").textContent = `✖ ${res.recurso} não encontrado · ${res.mensagens} mensagens`;
  }
}

// ---------------------------------------------------------------- reprodução
// state.playing: o laço de quadros está ativo (a onda final continua pulsando).
// paused: o tempo da animação não avança (pausa, arraste da linha do tempo, passo a passo).
let paused = false;
function tick(now) {
  if (!state.playing) return;
  const dt = (now - state.last) / 1000; state.last = now;
  const run = state.run;
  if (run && !paused && state.t < run.max) {
    state.t = Math.min(run.max, state.t + dt * state.speed * 1.1);
    setPlayIcon(state.t < run.max);
  }
  if (run) render();
  requestAnimationFrame(tick);
}
function loop() {
  if (!state.playing) { state.playing = true; state.last = performance.now(); requestAnimationFrame(tick); }
}
function start() {
  if (!state.run) return;
  if (state.t >= state.run.max) state.t = 0;
  paused = false;
  setPlayIcon(state.run.max > 0);
  render();
  loop();
}
function stop() { state.playing = false; paused = false; setPlayIcon(false); }
function seek(t) {
  if (!state.run) return;
  state.t = clamp(t, 0, state.run.max);
  paused = true; setPlayIcon(false);
  render();
  loop();
}
function setPlayIcon(playing) {
  $("playicon").innerHTML = playing ? '<path d="M6 4h4v16H6zM14 4h4v16h-4z"/>' : '<path d="M7 4v16l13-8z"/>';
}
function setTimeline() {
  const run = state.run;
  $("timeline").disabled = !run;
  ["play", "prev", "next", "restart"].forEach(id => $(id).disabled = !run);
  if (!run) { $("roundlabel").textContent = "Rodada 0 / 0"; $("timeline").value = 0; setRange($("timeline")); }
}
$("play").onclick = () => {
  if (!state.run) return;
  if (paused || state.t >= state.run.max) start();
  else { paused = true; setPlayIcon(false); }
};
$("prev").onclick = () => seek(Math.ceil(state.t - 1e-9) - 1);
$("next").onclick = () => seek(Math.floor(state.t + 1e-9) + 1);
$("restart").onclick = () => seek(0);
$("timeline").oninput = e => { if (state.run) seek(+e.target.value * state.run.max); };
$("speed").onchange = e => state.speed = +e.target.value;

// ---------------------------------------------------------------- histórico
function renderHistory() {
  const body = $("hist");
  if (!state.history.length) { body.innerHTML = `<tr><td colspan="12" class="empty" style="cursor:default">Nenhuma busca ainda.</td></tr>`; return; }
  const maxMsgs = Math.max(1, ...state.history.map(h => h.res.mensagens));
  body.innerHTML = state.history.slice().reverse().map(h => {
    const r = h.res;
    const res = r.encontrado ? `<span class="pill ok">encontrado · ${r.localizacao}</span>` : `<span class="pill fail">não encontrado</span>`;
    const bar = `<div class="bar"><div style="width:${Math.round(r.mensagens / maxMsgs * 90)}px"></div>${r.mensagens}</div>`;
    return `<tr data-id="${h.id}" class="${h.id === state.selected ? "sel" : ""}">
      <td>${h.id}${h.compared ? " <span style='color:var(--text-3)'>(comp.)</span>" : ""}</td><td>${h.rede}</td>
      <td>${ALGO_INFO[r.algoritmo][0]}</td><td>${r.origem} → ${r.recurso}</td><td>${r.ttl}</td><td>${res}</td>
      <td>${bar}</td><td>${r.mensagens_duplicadas}</td><td>${r.nos_envolvidos}</td>
      <td>${r.saltos ?? "—"}</td><td>${r.rodadas}</td><td>${r.cache_hit ? "sim (" + r.respondido_por + ")" : "não"}</td></tr>`;
  }).join("");
  body.querySelectorAll("tr[data-id]").forEach(tr => tr.onclick = () => {
    const item = state.history.find(h => h.id === +tr.dataset.id);
    play(item);
  });
}

// ---------------------------------------------------------------- eventos
$("rede").onchange = e => { loadNetwork(+e.target.value); preview(); };
$("origem").onchange = preview;
$("recurso").onchange = preview;
$("ttl").oninput = preview;
$("dice").onclick = () => { $("seed").value = Math.floor(Math.random() * 100000); preview(); };
$("seed").onchange = preview;
$("go").onclick = runSearch;
$("compare").onclick = compareAll;
$("clearcache").onclick = () => { state.caches[state.rede.nome] = {}; updateCacheInfo(); preview(); };
$("clearhist").onclick = () => { state.history = []; state.selected = null; renderHistory(); };
document.addEventListener("keydown", e => {
  if (["INPUT", "SELECT", "BUTTON", "TEXTAREA"].includes(e.target.tagName)) return;
  if (e.key === "Enter") runSearch();
  if (e.key === " " && state.run) { e.preventDefault(); $("play").click(); }
  if (e.key === "ArrowRight" && state.run) $("next").click();
  if (e.key === "ArrowLeft" && state.run) $("prev").click();
});

// ---------------------------------------------------------------- início
(function init() {
  let idx = Math.max(0, DATA.redes.findIndex(r => r.nome === ini.rede));
  $("rede").value = idx;
  loadNetwork(idx);
  syncAlgo();
  if (ini.origem && ini.origem in state.net.adj) $("origem").value = ini.origem;
  const rsOpts = [...$("recurso").options].map(o => o.value);
  if (ini.recurso && rsOpts.includes(ini.recurso)) $("recurso").value = ini.recurso;
  else if (ini.recurso) { $("recurso").options[$("recurso").options.length - 1].value = ini.recurso;
    $("recurso").options[$("recurso").options.length - 1].text = `${ini.recurso}  ·  não existe na rede`; $("recurso").value = ini.recurso; }
  $("ttl").value = Number.isInteger(ini.ttl) ? ini.ttl : Math.max(1, DATA.redes[idx].diametro);
  $("seed").value = Number.isInteger(ini.seed) ? ini.seed : 42;
  renderHistory();
  preview();
  if (ini.auto) (ini.acao === "comparar" ? compareAll : runSearch)();
})();
</script>
</body>
</html>
"""
