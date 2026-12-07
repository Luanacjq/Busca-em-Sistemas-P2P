"""
Trabalho 7 - Implementação de Algoritmos de Busca em Sistemas P2P
Execução: python main.py
Somente biblioteca padrão do Python.
"""

import argparse
import csv
import json
import random
from collections import deque
from pathlib import Path
from datetime import datetime


ALGORITHMS = (
    "flooding",
    "informed_flooding",
    "random_walk",
    "informed_random_walk",
)


class NetworkConfigError(Exception):
    """Erro em arquivo de configuração ou topologia inválida."""


class P2PNetwork:
    def __init__(self, config):
        self.num_nodes = config["num_nodes"]
        self.min_neighbors = config["min_neighbors"]
        self.max_neighbors = config["max_neighbors"]
        self.resources = {
            node: set(items) for node, items in config["resources"].items()
        }
        self.adjacency = {f"n{i}": set() for i in range(1, self.num_nodes + 1)}
        self.cache = {node: {} for node in self.adjacency}

        for left, right in config["edges"]:
            self.adjacency[left].add(right)
            self.adjacency[right].add(left)

        self.validate()

    @classmethod
    def from_file(cls, filename):
        path = Path(filename)
        if not path.exists():
            raise NetworkConfigError(f"Arquivo não encontrado: {path}")
        try:
            with path.open("r", encoding="utf-8") as file:
                config = json.load(file)
        except json.JSONDecodeError as exc:
            raise NetworkConfigError(f"JSON inválido: {exc}") from exc

        required = {"num_nodes", "min_neighbors", "max_neighbors", "resources", "edges"}
        missing = required - set(config)
        if missing:
            raise NetworkConfigError(
                "Campos ausentes no JSON: " + ", ".join(sorted(missing))
            )
        return cls(config)

    def validate(self):
        expected_nodes = {f"n{i}" for i in range(1, self.num_nodes + 1)}
        if self.num_nodes < 1:
            raise NetworkConfigError("num_nodes deve ser maior que zero.")
        if self.min_neighbors < 0 or self.max_neighbors < self.min_neighbors:
            raise NetworkConfigError("Limites de vizinhos inválidos.")
        if set(self.resources) != expected_nodes:
            raise NetworkConfigError(
                "A seção resources deve possuir exatamente todos os nós da rede."
            )

        for node, items in self.resources.items():
            if not items:
                raise NetworkConfigError(f"O nó {node} não possui recursos.")

        for node, neighbors in self.adjacency.items():
            degree = len(neighbors)
            if degree < self.min_neighbors or degree > self.max_neighbors:
                raise NetworkConfigError(
                    f"{node} possui {degree} vizinho(s); "
                    f"o permitido é de {self.min_neighbors} a {self.max_neighbors}."
                )
            if node in neighbors:
                raise NetworkConfigError(f"Existe uma aresta de {node} para ele mesmo.")

        # Verifica se todos os nós são alcançáveis a partir do primeiro.
        start = next(iter(self.adjacency))
        visited = self._reachable(start)
        if visited != expected_nodes:
            missing = ", ".join(sorted(expected_nodes - visited))
            raise NetworkConfigError(
                f"A rede está particionada. Nós não alcançáveis: {missing}"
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

    def shortest_path(self, start, target):
        """Retorna um caminho mínimo (lista de nós) ou None."""
        if start == target:
            return [start]
        queue = deque([[start]])
        visited = {start}
        while queue:
            path = queue.popleft()
            for neighbor in sorted(self.adjacency[path[-1]]):
                if neighbor == target:
                    return path + [neighbor]
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(path + [neighbor])
        return None

    def clear_cache(self):
        self.cache = {node: {} for node in self.adjacency}

    def search(self, node_id, resource_id, ttl, algo, seed=None):
        if node_id not in self.adjacency:
            raise ValueError(f"Nó inicial inexistente: {node_id}")
        if ttl < 0:
            raise ValueError("TTL não pode ser negativo.")
        if algo not in ALGORITHMS:
            raise ValueError(f"Algoritmo inválido: {algo}")

        rng = random.Random(seed)
        if algo in ("flooding", "informed_flooding"):
            return self._flooding(node_id, resource_id, ttl, algo)
        return self._random_walk(node_id, resource_id, ttl, algo, rng)

    def _result(self, found, holder, messages, involved, path, algorithm,
                resource, origin, cache_hit=False):
        return {
            "encontrado": found,
            "recurso": resource,
            "origem": origin,
            "localizacao": holder,
            "algoritmo": algorithm,
            "mensagens": messages,
            "nos_envolvidos": len(involved),
            "nos": sorted(involved),
            "caminho": path,
            "cache_hit": cache_hit,
        }

    def _update_cache(self, nodes, resource, holder):
        for node in nodes:
            self.cache[node][resource] = holder

    def _try_cached_route(self, current, origin, resource, request_messages,
                          involved, path, algorithm):
        """Usa a localização conhecida no cache e contabiliza ida e resposta."""
        holder = self.cache[current].get(resource)
        if holder is None:
            return None
        route = self.shortest_path(current, holder)
        return_route = self.shortest_path(current, origin)
        if route is None or return_route is None:
            return None

        # Mensagens para consultar o detentor e devolver a localização à origem.
        extra_messages = max(0, len(route) - 1) + max(0, len(return_route) - 1)
        involved.update(route)
        involved.update(return_route)
        full_path = path + route[1:] + list(reversed(return_route[:-1]))
        return self._result(
            True, holder, request_messages + extra_messages, involved,
            full_path, algorithm, resource, origin, cache_hit=True
        )

    def _flooding(self, origin, resource, ttl, algorithm):
        informed = algorithm == "informed_flooding"
        queue = deque([(origin, 0, [origin])])
        visited = {origin}
        involved = {origin}
        messages = 0

        while queue:
            current, depth, path = queue.popleft()

            if informed:
                cached = self._try_cached_route(
                    current, origin, resource, messages, involved, path, algorithm
                )
                if cached:
                    self._update_cache(involved, resource, cached["localizacao"])
                    return cached

            if resource in self.resources[current]:
                # A resposta percorre o caminho inverso até o nó que iniciou a busca.
                messages += depth
                self._update_cache(involved, resource, current)
                return self._result(
                    True, current, messages, involved, path, algorithm, resource, origin
                )

            if depth >= ttl:
                continue

            for neighbor in sorted(self.adjacency[current]):
                if neighbor not in visited:
                    visited.add(neighbor)
                    involved.add(neighbor)
                    messages += 1  # Mensagem de requisição enviada ao vizinho.
                    queue.append((neighbor, depth + 1, path + [neighbor]))

        return self._result(
            False, None, messages, involved, [], algorithm, resource, origin
        )

    def _random_walk(self, origin, resource, ttl, algorithm, rng):
        informed = algorithm == "informed_random_walk"
        current = origin
        path = [origin]
        involved = {origin}
        messages = 0
        visited = {origin}

        for depth in range(ttl + 1):
            if informed:
                cached = self._try_cached_route(
                    current, origin, resource, messages, involved, path, algorithm
                )
                if cached:
                    self._update_cache(involved, resource, cached["localizacao"])
                    return cached

            if resource in self.resources[current]:
                messages += depth
                self._update_cache(involved, resource, current)
                return self._result(
                    True, current, messages, involved, path, algorithm, resource, origin
                )

            if depth == ttl:
                break

            options = sorted(self.adjacency[current] - visited)
            if not options:
                # Se todos os vizinhos já foram visitados, permite revisitar um vizinho.
                options = sorted(self.adjacency[current])
            if not options:
                break

            next_node = rng.choice(options)
            messages += 1
            current = next_node
            path.append(current)
            involved.add(current)
            visited.add(current)

        return self._result(
            False, None, messages, involved, path, algorithm, resource, origin
        )


def print_result(result):
    status = "ENCONTRADO" if result["encontrado"] else "NÃO ENCONTRADO"
    print("\n" + "=" * 58)
    print(f"Resultado: {status}")
    print(f"Algoritmo: {result['algoritmo']}")
    print(f"Recurso procurado: {result['recurso']}")
    print(f"Nó inicial: {result['origem']}")
    print(f"Localização: {result['localizacao'] or 'não localizada'}")
    print(f"Mensagens trocadas: {result['mensagens']}")
    print(f"Nós envolvidos: {result['nos_envolvidos']} ({', '.join(result['nos'])})")
    print(f"Caminho percorrido: {' -> '.join(result['caminho']) or 'não houve caminho'}")
    print(f"Resultado obtido pelo cache: {'sim' if result['cache_hit'] else 'não'}")
    print("=" * 58)


def save_evidence(results, output_dir, label):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = output / f"{label}_{timestamp}.csv"
    txt_path = output / f"{label}_{timestamp}.txt"

    columns = [
        "algoritmo", "recurso", "origem", "encontrado", "localizacao",
        "mensagens", "nos_envolvidos", "nos", "caminho", "cache_hit"
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        for result in results:
            row = result.copy()
            row["nos"] = ", ".join(row["nos"])
            row["caminho"] = " -> ".join(row["caminho"])
            writer.writerow(row)

    with txt_path.open("w", encoding="utf-8") as file:
        file.write("EVIDÊNCIAS - BUSCAS EM SISTEMA P2P\n")
        file.write(f"Data e hora: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
        file.write("=" * 65 + "\n")
        for result in results:
            file.write(
                f"\nAlgoritmo: {result['algoritmo']}\n"
                f"Recurso: {result['recurso']}\n"
                f"Nó inicial: {result['origem']}\n"
                f"Encontrado: {'Sim' if result['encontrado'] else 'Não'}\n"
                f"Localização: {result['localizacao'] or 'não localizada'}\n"
                f"Mensagens: {result['mensagens']}\n"
                f"Nós envolvidos: {result['nos_envolvidos']} ({', '.join(result['nos'])})\n"
                f"Caminho: {' -> '.join(result['caminho'])}\n"
                f"Cache utilizado: {'Sim' if result['cache_hit'] else 'Não'}\n"
                + "-" * 65 + "\n"
            )

    print(f"\nEvidências salvas em:\n- {csv_path}\n- {txt_path}")


def run_comparison(network, origin, resource, ttl, seed, output_dir):
    results = []
    print("\nCOMPARAÇÃO DOS QUATRO ALGORITMOS")
    print(f"Configuração: {network.num_nodes} nós | origem: {origin} | "
          f"recurso: {resource} | TTL: {ttl}")
    for algorithm in ALGORITHMS:
        # Cada algoritmo começa com cache limpo para a comparação inicial.
        network.clear_cache()
        result = network.search(origin, resource, ttl, algorithm, seed=seed)
        results.append(result)
        print_result(result)

    print("\nRESUMO COMPARATIVO")
    print(f"{'Algoritmo':25} {'Mensagens':>12} {'Nós envolvidos':>17} {'Encontrou':>12}")
    print("-" * 70)
    for result in results:
        print(
            f"{result['algoritmo']:25} {result['mensagens']:>12} "
            f"{result['nos_envolvidos']:>17} "
            f"{('Sim' if result['encontrado'] else 'Não'):>12}"
        )
    save_evidence(results, output_dir, "comparacao")
    return results



def interactive_search(network, seed, output_dir):
    """Menu para executar buscas consecutivas sem apagar o cache."""
    results = []
    print("\nMODO INTERATIVO — o cache será mantido entre as buscas.")
    print("Digite 'sair' no campo do algoritmo para encerrar.")
    while True:
        algorithm = input(
            "\nAlgoritmo (flooding, informed_flooding, random_walk, "
            "informed_random_walk) ou sair: "
        ).strip().lower()
        if algorithm == "sair":
            break
        if algorithm not in ALGORITHMS:
            print("Algoritmo inválido. Tente novamente.")
            continue
        origin = input("Nó inicial (ex.: n1): ").strip().lower()
        resource = input("Recurso procurado (ex.: r8): ").strip()
        try:
            ttl = int(input("TTL: ").strip())
            result = network.search(origin, resource, ttl, algorithm, seed=seed)
        except (ValueError, KeyError) as exc:
            print(f"Entrada inválida: {exc}")
            continue
        results.append(result)
        print_result(result)

    if results:
        save_evidence(results, output_dir, "buscas_interativas")
    else:
        print("Nenhuma busca foi executada.")


def main():
    parser = argparse.ArgumentParser(
        description="Simulador de algoritmos de busca em redes P2P."
    )
    parser.add_argument(
        "--config", default="configs/rede_malha.json",
        help="Caminho do arquivo JSON de configuração."
    )
    parser.add_argument("--origem", default="n1", help="Nó que inicia a busca.")
    parser.add_argument("--recurso", default="r8", help="Identificador do recurso.")
    parser.add_argument("--ttl", type=int, default=5, help="Limite de saltos.")
    parser.add_argument(
        "--algoritmo", choices=ALGORITHMS, default=None,
        help="Algoritmo específico. Se omitido, compara os quatro."
    )
    parser.add_argument("--seed", type=int, default=42, help="Semente do passeio aleatório.")
    parser.add_argument("--saida", default="evidencias", help="Pasta dos relatórios.")
    parser.add_argument(
        "--interativo", action="store_true",
        help="Permite realizar várias buscas mantendo o cache entre elas."
    )
    args = parser.parse_args()

    try:
        network = P2PNetwork.from_file(args.config)
        print("Arquivo de configuração carregado e validado com sucesso.")
        print(f"Nós: {network.num_nodes}")
        print(f"Limite de vizinhos: {network.min_neighbors} a {network.max_neighbors}")
        print(f"Total de ligações: {sum(map(len, network.adjacency.values())) // 2}")

        if args.interativo:
            interactive_search(network, args.seed, args.saida)
        elif args.algoritmo:
            network.clear_cache()
            result = network.search(
                args.origem, args.recurso, args.ttl, args.algoritmo, seed=args.seed
            )
            print_result(result)
            save_evidence([result], args.saida, "busca")
        else:
            run_comparison(
                network, args.origem, args.recurso, args.ttl,
                args.seed, args.saida
            )
    except (NetworkConfigError, ValueError, KeyError, TypeError) as exc:
        print(f"\nERRO: {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
