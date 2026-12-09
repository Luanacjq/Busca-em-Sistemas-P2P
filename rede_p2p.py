"""
Rede P2P não estruturada: leitura da configuração, validação e algoritmos de busca.

Somente biblioteca padrão do Python.

Modelo de simulação (igual para os quatro algoritmos)
------------------------------------------------------
* A simulação é feita em rodadas síncronas: toda mensagem enviada na rodada t
  chega ao destino na rodada t + 1.
* Existem dois tipos de mensagem, e as duas são contadas:
    - QUERY:    requisição de busca, enviada de um nó a um vizinho;
    - RESPOSTA: informa a localização do recurso; volta salto a salto, pelo
                caminho inverso, até o nó que iniciou a busca.
* A busca termina quando a primeira RESPOSTA chega ao nó de origem (a
  localização foi informada) ou quando não há mais mensagens circulando
  (busca sem sucesso). O total de mensagens é tudo o que foi enviado até
  esse instante, inclusive mensagens que ainda circulavam em paralelo.
* TTL = número máximo de saltos de uma QUERY. Cada salto decrementa o TTL e,
  quando ele chega a zero, a QUERY não é mais retransmitida.
"""

import json
import random
import re
from collections import deque
from pathlib import Path


ALGORITHMS = (
    "flooding",
    "informed_flooding",
    "random_walk",
    "informed_random_walk",
)

QUERY = "query"
DUPLICATE = "duplicada"
RESPONSE = "resposta"


class NetworkConfigError(Exception):
    """Erro em arquivo de configuração ou topologia inválida."""


# ---------------------------------------------------------------------------
# Leitura da configuração (JSON ou formato texto do enunciado)
# ---------------------------------------------------------------------------

def _clean(item):
    return item.strip().strip("[]()").strip().strip("'\"").strip()


def _split_list(text):
    """'r1, r2' / '[r1, r2]' / '["r1", "r2"]' -> ['r1', 'r2']"""
    text = text.strip()
    if text[:1] in "[(" and text[-1:] in "])":
        text = text[1:-1]
    return [_clean(item) for item in text.split(",") if _clean(item)]


def parse_text_config(text):
    """Lê o formato do enunciado e também YAML equivalente (.txt, .yaml ou .yml):

        num_nodes: 12             num_nodes: 12
        min_neighbors: 2          ...
        max_neighbors: 4          resources:
        resources:                  n1: [r1, r2, r3]      (ou uma lista com "- r1")
           n1: r1, r2, r3         edges:
        edges:                      - [n1, n2]            (ou "- - n1" / "  - n2")
           n1, n2
    """
    config = {"resources": {}, "edges": []}
    section = None
    current_node = None      # nó cujos recursos vêm em lista "- r1" nas linhas seguintes
    current_edge = None      # aresta escrita como lista "- - n1" / "  - n2"
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip() or line.strip() in ("---", "..."):
            continue
        content = line.strip()
        # itens de lista ("- ...") pertencem à seção atual mesmo sem recuo
        indented = line[0] in " 	" or (content.startswith("-") and section is not None)
        nested = re.match(r"^-\s+-\s+(.*)$", content)
        if nested:
            content = "- - " + nested.group(1)
        elif re.match(r"^-\s+", content):
            content = "- " + content[1:].strip()

        if not indented:
            if current_edge is not None and len(current_edge) != 2:
                raise NetworkConfigError(f"Linha {number}: aresta deve ter 2 nós.")
            current_node = current_edge = None
            if ":" not in content:
                raise NetworkConfigError(f"Linha {number}: esperado 'chave: valor'.")
            key, value = (part.strip() for part in content.split(":", 1))
            if key in ("resources", "edges"):
                section = key
                if value and value not in ("{}", "[]"):
                    raise NetworkConfigError(
                        f"Linha {number}: os itens de '{key}' devem vir nas linhas seguintes."
                    )
            elif key in ("num_nodes", "min_neighbors", "max_neighbors"):
                section = None
                try:
                    config[key] = int(_clean(value))
                except ValueError:
                    raise NetworkConfigError(
                        f"Linha {number}: '{key}' deve ser um número inteiro."
                    ) from None
            else:
                raise NetworkConfigError(f"Linha {number}: chave desconhecida '{key}'.")

        elif section == "resources":
            if content.startswith("- ") or content == "-":
                if current_node is None:
                    raise NetworkConfigError(f"Linha {number}: recurso sem nó ('n1:' antes da lista).")
                config["resources"][current_node].extend(_split_list(content[1:]))
                continue
            if ":" not in content:
                raise NetworkConfigError(f"Linha {number}: esperado 'nó: r1, r2, ...'.")
            node, items = (part.strip() for part in content.split(":", 1))
            node = _clean(node)
            if node in config["resources"]:
                raise NetworkConfigError(f"Linha {number}: nó {node} repetido em resources.")
            config["resources"][node] = _split_list(items)
            current_node = node if not items else None

        elif section == "edges":
            if content.startswith("- - "):          # início de aresta em lista YAML
                if current_edge is not None and len(current_edge) != 2:
                    raise NetworkConfigError(f"Linha {number}: aresta deve ter 2 nós.")
                current_edge = [_clean(content[4:])]
                config["edges"].append(current_edge)
                continue
            if content.startswith("- ") and current_edge is not None and len(current_edge) == 1                     and "," not in content:
                current_edge.append(_clean(content[2:]))
                continue
            if content.startswith("- "):
                content = content[2:]
            if current_edge is not None and len(current_edge) != 2:
                raise NetworkConfigError(f"Linha {number}: aresta deve ter 2 nós.")
            current_edge = None
            parts = _split_list(content)
            if len(parts) != 2:
                raise NetworkConfigError(f"Linha {number}: aresta deve ter 2 nós ('n1, n2').")
            config["edges"].append(parts)
        else:
            raise NetworkConfigError(f"Linha {number}: conteúdo fora de uma seção.")

    if any(len(edge) != 2 for edge in config["edges"]):
        raise NetworkConfigError("Toda aresta deve ter exatamente 2 nós.")
    return config


def load_config(filename):
    path = Path(filename)
    if not path.is_file():
        raise NetworkConfigError(f"Arquivo não encontrado: {path}")
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        try:
            config = json.loads(text)
        except json.JSONDecodeError as exc:
            raise NetworkConfigError(f"JSON inválido: {exc}") from exc
    else:
        config = parse_text_config(text)
    if not isinstance(config, dict):
        raise NetworkConfigError("A configuração deve ser um objeto com as chaves do enunciado.")
    return config


# ---------------------------------------------------------------------------
# Rede
# ---------------------------------------------------------------------------

class P2PNetwork:
    def __init__(self, config, name="rede"):
        self.name = name
        self._check_fields(config)
        self.num_nodes = config["num_nodes"]
        self.min_neighbors = config["min_neighbors"]
        self.max_neighbors = config["max_neighbors"]

        self.resources = {}
        for node, items in config["resources"].items():
            if isinstance(items, str):
                items = _split_list(items)
            self.resources[str(node)] = {str(item).strip() for item in items if str(item).strip()}

        self.edges = [tuple(str(n).strip() for n in edge) for edge in config["edges"]]
        nodes = set(self.resources)
        for edge in self.edges:
            nodes.update(edge)
        self.nodes = sorted(nodes, key=_node_sort_key)
        self.adjacency = {node: set() for node in self.nodes}
        for left, right in self.edges:
            self.adjacency[left].add(right)
            self.adjacency[right].add(left)
        for node in self.nodes:
            self.resources.setdefault(node, set())

        self.cache = {node: {} for node in self.nodes}
        self.validate()

    @classmethod
    def from_file(cls, filename):
        return cls(load_config(filename), name=Path(filename).stem)

    @staticmethod
    def _check_fields(config):
        required = ("num_nodes", "min_neighbors", "max_neighbors", "resources", "edges")
        missing = [key for key in required if key not in config]
        if missing:
            raise NetworkConfigError("Campos ausentes na configuração: " + ", ".join(missing))
        for key in ("num_nodes", "min_neighbors", "max_neighbors"):
            if not isinstance(config[key], int) or isinstance(config[key], bool):
                raise NetworkConfigError(f"'{key}' deve ser um número inteiro.")
        if not isinstance(config["resources"], dict):
            raise NetworkConfigError("'resources' deve mapear cada nó para sua lista de recursos.")
        if not isinstance(config["edges"], list):
            raise NetworkConfigError("'edges' deve ser uma lista de pares de nós.")
        for edge in config["edges"]:
            if not isinstance(edge, (list, tuple)) or len(edge) != 2:
                raise NetworkConfigError(f"Aresta inválida: {edge!r} (use [\"n1\", \"n2\"]).")

    def validate(self):
        """Faz todas as verificações e informa todos os problemas de uma vez."""
        errors = []

        if self.num_nodes < 1:
            errors.append("num_nodes deve ser maior que zero.")
        if self.min_neighbors < 0 or self.max_neighbors < self.min_neighbors:
            errors.append("Limites de vizinhos inválidos (0 <= min_neighbors <= max_neighbors).")
        if len(self.nodes) != self.num_nodes:
            errors.append(
                f"num_nodes = {self.num_nodes}, mas a configuração descreve "
                f"{len(self.nodes)} nó(s): {', '.join(self.nodes)}."
            )

        # Requisito 4: sem arestas de um nó para ele mesmo.
        for left, right in self.edges:
            if left == right:
                errors.append(f"Aresta de {left} para ele mesmo.")

        seen = set()
        for left, right in self.edges:
            key = frozenset((left, right))
            if left != right and key in seen:
                errors.append(f"Aresta duplicada: {left} - {right}.")
            seen.add(key)

        # Requisito 3: todo nó precisa ter ao menos um recurso.
        for node in self.nodes:
            if not self.resources[node]:
                errors.append(f"O nó {node} não possui recursos.")

        # Requisito 2: grau dentro dos limites (laços não contam como vizinho).
        for node in self.nodes:
            degree = len(self.adjacency[node] - {node})
            if not self.min_neighbors <= degree <= self.max_neighbors:
                errors.append(
                    f"{node} possui {degree} vizinho(s); o permitido é de "
                    f"{self.min_neighbors} a {self.max_neighbors}."
                )

        # Requisito 1: a rede não pode estar particionada.
        if self.nodes:
            reachable = self._reachable(self.nodes[0])
            if len(reachable) != len(self.nodes):
                missing = sorted(set(self.nodes) - reachable, key=_node_sort_key)
                errors.append(
                    "A rede está particionada. Nós sem caminho até "
                    f"{self.nodes[0]}: {', '.join(missing)}."
                )

        if errors:
            raise NetworkConfigError(
                "Configuração inválida:\n  - " + "\n  - ".join(errors)
            )

    def _reachable(self, start):
        visited = {start}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            for neighbor in self.adjacency[current]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        return visited

    # -- utilidades ---------------------------------------------------------

    def all_resources(self):
        items = set()
        for values in self.resources.values():
            items |= values
        return sorted(items, key=_node_sort_key)

    def holders(self, resource):
        return [node for node in self.nodes if resource in self.resources[node]]

    def degree_stats(self):
        degrees = [len(self.adjacency[node]) for node in self.nodes]
        return min(degrees), max(degrees), sum(degrees) / len(degrees)

    def diameter(self):
        best = 0
        for start in self.nodes:
            dist = {start: 0}
            queue = deque([start])
            while queue:
                current = queue.popleft()
                for neighbor in self.adjacency[current]:
                    if neighbor not in dist:
                        dist[neighbor] = dist[current] + 1
                        queue.append(neighbor)
            best = max(best, max(dist.values()))
        return best

    def clear_cache(self):
        self.cache = {node: {} for node in self.nodes}

    def cache_entries(self):
        return sum(len(entries) for entries in self.cache.values())

    # -- busca --------------------------------------------------------------

    def search(self, node_id, resource_id, ttl, algo, seed=None):
        if node_id not in self.adjacency:
            raise ValueError(f"Nó inicial inexistente: {node_id}")
        if not isinstance(ttl, int) or ttl < 0:
            raise ValueError("TTL deve ser um inteiro maior ou igual a zero.")
        if algo not in ALGORITHMS:
            raise ValueError(f"Algoritmo inválido: {algo} (use {', '.join(ALGORITHMS)})")

        search = _Search(self, node_id, resource_id, ttl, algo)
        if algo in ("flooding", "informed_flooding"):
            return search.run_flooding()
        return search.run_random_walk(random.Random(seed))


class _Search:
    """Estado de uma única operação de busca."""

    def __init__(self, network, origin, resource, ttl, algo):
        self.net = network
        self.origin = origin
        self.resource = resource
        self.ttl = ttl
        self.algo = algo
        self.informed = algo.startswith("informed")
        self.events = []          # para a animação: (rodada, de, para, tipo)
        self.query_messages = 0
        self.duplicate_messages = 0
        self.response_messages = 0
        self.involved = {origin}

    # Um nó "conhece" o recurso se o possui ou, na busca informada, se o
    # cache local dele já sabe onde o recurso está.
    def _lookup(self, node):
        if self.resource in self.net.resources[node]:
            return node, False
        if self.informed:
            holder = self.net.cache[node].get(self.resource)
            if holder is not None:
                return holder, True
        return None, False

    def _send(self, round_, sender, receiver, kind):
        self.events.append((round_, sender, receiver, kind))
        self.involved.add(sender)
        self.involved.add(receiver)
        if kind == RESPONSE:
            self.response_messages += 1
        else:
            self.query_messages += 1
        return len(self.events) - 1

    def _mark_duplicate(self, index):
        round_, sender, receiver, _ = self.events[index]
        self.events[index] = (round_, sender, receiver, DUPLICATE)
        self.duplicate_messages += 1

    def _learn(self, nodes, holder):
        """Atualiza o cache dos nós por onde a informação de localização passou.
        O cache é mantido em todos os algoritmos, mas só os informados o consultam."""
        for node in nodes:
            if node != holder:
                self.net.cache[node][self.resource] = holder

    def _result(self, found, holder, path, answered_by, rounds, cache_hit):
        return {
            "algoritmo": self.algo,
            "origem": self.origin,
            "recurso": self.resource,
            "ttl": self.ttl,
            "encontrado": found,
            "localizacao": holder,
            "respondido_por": answered_by,
            "cache_hit": cache_hit,
            "mensagens": self.query_messages + self.response_messages,
            "mensagens_busca": self.query_messages,
            "mensagens_resposta": self.response_messages,
            "mensagens_duplicadas": self.duplicate_messages,
            "nos_envolvidos": len(self.involved),
            "nos": sorted(self.involved, key=_node_sort_key),
            # Saltos da QUERY até o nó que respondeu (detentor ou nó com cache).
            "saltos": len(path) - 1 if found else None,
            "rodadas": rounds,
            "caminho": path,
            "eventos": self.events,
        }

    # ------------------------------------------------------------------
    # Inundação (flooding / informed_flooding)
    # ------------------------------------------------------------------
    def run_flooding(self):
        holder, from_cache = self._lookup(self.origin)
        if holder is not None:
            self._learn([self.origin], holder)
            return self._result(True, holder, [self.origin], self.origin, 0, from_cache)

        # Cada nó guarda de quem recebeu a QUERY pela primeira vez (caminho de volta).
        parent = {self.origin: None}
        # Mensagens em trânsito: (de, para, tipo, dados, índice do evento)
        in_transit = []
        if self.ttl > 0:
            for neighbor in sorted(self.net.adjacency[self.origin], key=_node_sort_key):
                index = self._send(1, self.origin, neighbor, QUERY)
                in_transit.append((self.origin, neighbor, QUERY, self.ttl - 1, index))

        round_ = 0
        while in_transit:
            round_ += 1

            # 1) Chegou alguma resposta à origem nesta rodada? Então a busca termina aqui.
            for sender, receiver, kind, data, _ in in_transit:
                if kind == RESPONSE and receiver == self.origin:
                    holder, answered_by, route = data
                    self._learn(route, holder)
                    path = self._path_to(answered_by, parent)
                    return self._result(True, holder, path, answered_by, round_,
                                        answered_by != holder)

            # 2) Processa as demais mensagens que chegaram nesta rodada.
            next_transit = []
            for sender, receiver, kind, data, index in in_transit:
                if kind == RESPONSE:
                    nxt = parent[receiver]
                    new_index = self._send(round_ + 1, receiver, nxt, RESPONSE)
                    next_transit.append((receiver, nxt, RESPONSE, data, new_index))
                    continue

                # QUERY já recebida antes por este nó: é duplicada e é descartada.
                if receiver in parent:
                    self._mark_duplicate(index)
                    continue
                parent[receiver] = sender
                holder, _ = self._lookup(receiver)
                if holder is not None:
                    # O nó responde à origem e não retransmite a QUERY.
                    route = self._path_to(receiver, parent)
                    new_index = self._send(round_ + 1, receiver, sender, RESPONSE)
                    next_transit.append(
                        (receiver, sender, RESPONSE, (holder, receiver, route), new_index)
                    )
                    continue
                if data > 0:  # ainda há TTL: retransmite a todos, menos ao remetente
                    for neighbor in sorted(self.net.adjacency[receiver], key=_node_sort_key):
                        if neighbor == sender:
                            continue
                        new_index = self._send(round_ + 1, receiver, neighbor, QUERY)
                        next_transit.append((receiver, neighbor, QUERY, data - 1, new_index))
            in_transit = next_transit

        return self._result(False, None, [], None, round_, False)

    def _path_to(self, node, parent):
        path = []
        while node is not None:
            path.append(node)
            node = parent[node]
        return list(reversed(path))

    # ------------------------------------------------------------------
    # Passeio aleatório (random_walk / informed_random_walk)
    # ------------------------------------------------------------------
    def run_random_walk(self, rng):
        current = self.origin
        walk = [self.origin]
        visited = {self.origin}
        previous = None
        remaining = self.ttl
        round_ = 0

        while True:
            holder, from_cache = self._lookup(current)
            if holder is not None:
                # A resposta volta pelo caminho percorrido, sem os ciclos.
                route = _loop_erased(walk)
                for sender, receiver in zip(reversed(route), reversed(route[:-1])):
                    round_ += 1
                    self._send(round_, sender, receiver, RESPONSE)
                self._learn(route, holder)
                return self._result(True, holder, route, current, round_, from_cache)

            if remaining == 0:
                break

            # Prefere vizinhos ainda não visitados pela QUERY; evita voltar ao
            # remetente se houver outra opção.
            neighbors = sorted(self.net.adjacency[current], key=_node_sort_key)
            options = [n for n in neighbors if n not in visited]
            if not options:
                options = [n for n in neighbors if n != previous] or neighbors
            nxt = rng.choice(options)
            round_ += 1
            self._send(round_, current, nxt, QUERY)
            remaining -= 1
            previous, current = current, nxt
            walk.append(current)
            visited.add(current)

        return self._result(False, None, walk, None, round_, False)


def _loop_erased(walk):
    """Remove ciclos do caminho (n1 n2 n3 n2 n4 -> n1 n2 n4)."""
    route = []
    position = {}
    for node in walk:
        if node in position:
            cut = position[node]
            for removed in route[cut + 1:]:
                del position[removed]
            route = route[:cut + 1]
        else:
            position[node] = len(route)
            route.append(node)
    return route


def _node_sort_key(name):
    """Ordena n2 antes de n10."""
    prefix = name.rstrip("0123456789")
    suffix = name[len(prefix):]
    return (prefix, int(suffix) if suffix else -1, name)
