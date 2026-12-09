"""
Trabalho 7 - Implementação de Algoritmos de Busca em Sistemas P2P

Exemplos:
  python main.py                                   # compara os 4 algoritmos (rede_malha, n1, r8, TTL 5)
  python main.py --config configs/rede_enunciado.txt --origem n1 --recurso r17 --ttl 4
  python main.py --algoritmo random_walk --ttl 6    # uma busca específica
  python main.py --interativo                      # várias buscas mantendo o cache
  python main.py --demo-cache                      # mostra o efeito do cache
  python main.py --experimentos                    # testes comparativos completos
  python main.py --validar-todas                   # valida todas as configs (inclusive as inválidas)

Somente biblioteca padrão do Python.
"""

import argparse
import csv
import random
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from rede_p2p import ALGORITHMS, NetworkConfigError, P2PNetwork
import visualizacao
import experimentos

DEFAULT_TTLS = [1, 2, 3, 4, 5, 6, 8, 10, 15, 20]


def configure_console():
    # Evita erro de acentuação em consoles antigos do Windows.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


# ---------------------------------------------------------------------------
# Impressão
# ---------------------------------------------------------------------------

def print_network(network):
    dmin, dmax, davg = network.degree_stats()
    print(f"Rede: {network.name}")
    print(f"Nós: {len(network.nodes)} | Arestas: {len(network.edges)} | "
          f"Vizinhos por nó: {dmin} a {dmax} (média {davg:.2f}; "
          f"limite {network.min_neighbors} a {network.max_neighbors}) | "
          f"Diâmetro: {network.diameter()}")


def print_network_details(network):
    print(f"\n{'Nó':6} {'Vizinhos':28} Recursos")
    print("-" * 70)
    for node in network.nodes:
        neighbors = ", ".join(sorted(network.adjacency[node], key=_key))
        print(f"{node:6} {neighbors:28} {', '.join(sorted(network.resources[node], key=_key))}")


def _key(name):
    prefix = name.rstrip("0123456789")
    suffix = name[len(prefix):]
    return (prefix, int(suffix) if suffix else -1, name)


def print_result(result):
    status = "ENCONTRADO" if result["encontrado"] else "NÃO ENCONTRADO"
    print("\n" + "=" * 64)
    print(f"Algoritmo:            {result['algoritmo']}")
    print(f"Busca:                {result['origem']} procura {result['recurso']} (TTL {result['ttl']})")
    print(f"Resultado:            {status}")
    if result["encontrado"]:
        print(f"Localização:          {result['localizacao']}")
        if result["cache_hit"]:
            print(f"Resposta pelo cache:  sim, dada por {result['respondido_por']}")
        else:
            print("Resposta pelo cache:  não")
        print(f"Saltos até resposta:  {result['saltos']}")
    print(f"Mensagens trocadas:   {result['mensagens']} "
          f"(requisições: {result['mensagens_busca']}, "
          f"das quais duplicadas: {result['mensagens_duplicadas']}; "
          f"respostas: {result['mensagens_resposta']})")
    print(f"Nós envolvidos:       {result['nos_envolvidos']} ({', '.join(result['nos'])})")
    label = "Caminho da busca:" if result["encontrado"] else "Caminho percorrido:"
    print(f"{label:22}{' -> '.join(result['caminho']) or '-'}")
    print(f"Rodadas (tempo):      {result['rodadas']}")
    print("=" * 64)


def print_summary(results):
    print(f"\n{'Algoritmo':22} {'Encontrou':>9} {'Local':>6} {'Mensagens':>10} "
          f"{'Duplic.':>8} {'Nós env.':>9} {'Saltos':>7} {'Cache':>6}")
    print("-" * 84)
    for r in results:
        print(f"{r['algoritmo']:22} {('Sim' if r['encontrado'] else 'Não'):>9} "
              f"{(r['localizacao'] or '-'):>6} {r['mensagens']:>10} "
              f"{r['mensagens_duplicadas']:>8} {r['nos_envolvidos']:>9} "
              f"{(r['saltos'] if r['saltos'] is not None else '-'):>7} "
              f"{('sim' if r['cache_hit'] else 'não'):>6}")


# ---------------------------------------------------------------------------
# Evidências (.txt e .csv)
# ---------------------------------------------------------------------------

COLUMNS = [
    "algoritmo", "origem", "recurso", "ttl", "encontrado", "localizacao",
    "respondido_por", "cache_hit", "mensagens", "mensagens_busca",
    "mensagens_duplicadas", "mensagens_resposta", "nos_envolvidos", "nos",
    "saltos", "rodadas", "caminho",
]


def save_evidence(network, results, output_dir, label, extra_lines=()):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    stem = f"{label}_{network.name}_{now.strftime('%Y%m%d_%H%M%S')}"
    csv_path = output / f"{stem}.csv"
    txt_path = output / f"{stem}.txt"

    with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        for result in results:
            row = dict(result)
            row["nos"] = ", ".join(row["nos"])
            row["caminho"] = " -> ".join(row["caminho"])
            row["encontrado"] = "sim" if row["encontrado"] else "não"
            row["cache_hit"] = "sim" if row["cache_hit"] else "não"
            writer.writerow(row)

    with txt_path.open("w", encoding="utf-8") as file:
        file.write("EVIDÊNCIAS - BUSCAS EM SISTEMA P2P\n")
        file.write(f"Data e hora: {now.strftime('%d/%m/%Y %H:%M:%S')}\n")
        dmin, dmax, davg = network.degree_stats()
        file.write(f"Rede: {network.name} | {len(network.nodes)} nós | {len(network.edges)} arestas | "
                   f"vizinhos {dmin}-{dmax} | diâmetro {network.diameter()}\n")
        file.write("=" * 70 + "\n")
        for r in results:
            file.write(
                f"\nAlgoritmo: {r['algoritmo']}\n"
                f"Busca: {r['origem']} procura {r['recurso']} com TTL {r['ttl']}\n"
                f"Encontrado: {'Sim' if r['encontrado'] else 'Não'}\n"
                f"Localização: {r['localizacao'] or 'não localizada'}\n"
                f"Resposta pelo cache: {('Sim, por ' + r['respondido_por']) if r['cache_hit'] else 'Não'}\n"
                f"Mensagens: {r['mensagens']} (requisições {r['mensagens_busca']}, "
                f"duplicadas {r['mensagens_duplicadas']}, respostas {r['mensagens_resposta']})\n"
                f"Nós envolvidos: {r['nos_envolvidos']} ({', '.join(r['nos'])})\n"
                f"Caminho: {' -> '.join(r['caminho']) or '-'}\n"
                f"Rodadas: {r['rodadas']}\n" + "-" * 70 + "\n"
            )
        for line in extra_lines:
            file.write(line + "\n")

    print(f"\nEvidências salvas em:\n- {csv_path}\n- {txt_path}")
    return txt_path


def simulator_networks(network=None):
    """Todas as redes válidas de configs/ (e a rede atual, se vier de outro arquivo)."""
    networks = []
    for path in default_configs():
        try:
            networks.append(P2PNetwork.from_file(path))
        except NetworkConfigError:
            pass
    if network is not None:
        networks = [n for n in networks if n.name != network.name]
        networks.insert(0, network)
    return networks


def save_animation(network, results, output_dir, label, open_browser, action="buscar"):
    """Gera o simulador já preenchido com os parâmetros desta execução e com a busca rodando."""
    last = results[-1]
    initial = {
        "rede": network.name, "algoritmo": last["algoritmo"], "origem": last["origem"],
        "recurso": last["recurso"], "ttl": last["ttl"], "seed": last.get("seed", 42),
        "auto": True, "acao": action,
    }
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = Path(output_dir) / f"simulador_{label}_{network.name}_{stamp}.html"
    visualizacao.write_simulator(simulator_networks(network), path, initial)
    print(f"- {path}  (simulador: abra no navegador para ver a animação e fazer outras buscas)")
    if open_browser:
        webbrowser.open(path.resolve().as_uri())


def run_simulator(args):
    """Gera o simulador interativo (simulador.html) com todas as redes válidas."""
    network = P2PNetwork.from_file(args.config) if args.config_informada else None
    initial = {"rede": network.name if network else "rede_malha", "algoritmo": args.algoritmo or "flooding",
               "origem": args.origem, "recurso": args.recurso, "ttl": args.ttl, "seed": args.seed}
    path = visualizacao.write_simulator(simulator_networks(network), Path("simulador.html"), initial)
    print(f"Simulador gerado: {path.resolve()}")
    print("Abra no navegador, escolha a rede, o algoritmo, a origem, o recurso e o TTL e clique em Buscar.")
    if args.abrir:
        webbrowser.open(path.resolve().as_uri())


# ---------------------------------------------------------------------------
# Modos de execução
# ---------------------------------------------------------------------------

def random_walk_average(network, origin, resource, ttl, runs=200):
    """Como o passeio é aleatório, uma execução só não basta: mostra a média."""
    rng = random.Random(12345)
    lines = [f"\nPASSEIO ALEATÓRIO - média de {runs} execuções (sementes diferentes, cache vazio):"]
    for algo in ("random_walk",):
        found = 0
        messages = 0
        hops = []
        for _ in range(runs):
            network.clear_cache()
            r = network.search(origin, resource, ttl, algo, seed=rng.randrange(1 << 30))
            found += r["encontrado"]
            messages += r["mensagens"]
            if r["encontrado"]:
                hops.append(r["saltos"])
        lines.append(f"  taxa de sucesso: {found / runs * 100:.1f}% | "
                     f"mensagens por busca: {messages / runs:.1f} | "
                     f"saltos médios quando encontra: "
                     f"{(sum(hops) / len(hops)) if hops else 0:.1f}")
    network.clear_cache()
    return lines


def run_comparison(network, args):
    print(f"\nCOMPARAÇÃO DOS QUATRO ALGORITMOS: {args.origem} procura {args.recurso} com TTL {args.ttl}")
    print("(cada algoritmo começa com o cache vazio)")
    results = []
    for algo in ALGORITHMS:
        network.clear_cache()
        result = network.search(args.origem, args.recurso, args.ttl, algo, seed=args.seed)
        results.append(result)
        print_result(result)
    print("\nRESUMO COMPARATIVO")
    print_summary(results)
    extra = random_walk_average(network, args.origem, args.recurso, args.ttl)
    for line in extra:
        print(line)
    save_evidence(network, results, args.saida, "comparacao", ["", "RESUMO"] + extra)
    if args.visualizar:
        for r in results:
            r["seed"] = args.seed
        save_animation(network, results[:1], args.saida, "comparacao", args.abrir, action="comparar")


def run_single(network, args):
    network.clear_cache()
    result = network.search(args.origem, args.recurso, args.ttl, args.algoritmo, seed=args.seed)
    result["seed"] = args.seed
    print_result(result)
    save_evidence(network, [result], args.saida, "busca")
    if args.visualizar:
        save_animation(network, [result], args.saida, "busca", args.abrir)


def run_cache_demo(network, args):
    """Mesma busca repetida a partir de cada nó, com e sem o cache."""
    print(f"\nDEMONSTRAÇÃO DO CACHE: todos os nós procuram {args.recurso} (TTL {args.ttl}), um após o outro.")
    print("Sem cache: cada busca começa do zero. Com cache: os nós aprendem a localização.")
    rows = []
    results_for_animation = []
    for base, informed in (("flooding", "informed_flooding"),
                           ("random_walk", "informed_random_walk")):
        totals = {}
        for algo in (base, informed):
            network.clear_cache()
            total = 0
            for i, node in enumerate(network.nodes):
                r = network.search(node, args.recurso, args.ttl, algo, seed=args.seed + i)
                r["seed"] = args.seed + i
                total += r["mensagens"]
                rows.append(r)
                if algo == informed and i < 3:
                    results_for_animation.append(r)
            totals[algo] = total
        print(f"\n{'Ordem':>5}  {'Origem':6} {base:>22} {informed:>24}  Cache usado?")
        print("-" * 75)
        n = len(network.nodes)
        a = [r for r in rows if r["algoritmo"] == base][-n:]
        b = [r for r in rows if r["algoritmo"] == informed][-n:]
        for i, (ra, rb) in enumerate(zip(a, b), start=1):
            print(f"{i:>5}  {ra['origem']:6} {ra['mensagens']:>22} {rb['mensagens']:>24}  "
                  f"{('sim (' + rb['respondido_por'] + ')') if rb['cache_hit'] else 'não'}")
        reduction = 1 - totals[informed] / totals[base] if totals[base] else 0
        print(f"{'TOTAL':>5}  {'':6} {totals[base]:>22} {totals[informed]:>24}  "
              f"redução de {reduction * 100:.1f}%")
    network.clear_cache()
    save_evidence(network, rows, args.saida, "demo_cache")
    if args.visualizar:
        save_animation(network, results_for_animation[:1], args.saida, "demo_cache", args.abrir)


def ask(prompt, default=None):
    text = input(f"{prompt}{f' [{default}]' if default is not None else ''}: ").strip()
    return text or (str(default) if default is not None else "")


def ask_int(prompt, default):
    value = ask(prompt, default)
    try:
        return int(value)
    except ValueError:
        raise ValueError(f"o TTL deve ser um número inteiro (recebido: '{value}').") from None


def interactive(network, args):
    """Menu para várias buscas, mantendo o cache entre elas."""
    results = []
    print("\nMODO INTERATIVO — o cache é mantido entre as buscas.")
    options = {
        "1": "Fazer uma busca",
        "2": "Comparar os 4 algoritmos (cache vazio)",
        "3": "Mostrar nós, vizinhos e recursos",
        "4": "Mostrar o cache dos nós",
        "5": "Limpar o cache",
        "0": "Sair e salvar as evidências",
    }
    last = {"origem": args.origem, "recurso": args.recurso, "ttl": args.ttl, "algo": "informed_flooding"}
    while True:
        print("\n" + "  ".join(f"[{k}] {v}" for k, v in options.items()))
        choice = input("Opção: ").strip()
        try:
            if choice == "1":
                print("Algoritmos: " + ", ".join(f"{i + 1}={a}" for i, a in enumerate(ALGORITHMS)))
                algo = ask("Algoritmo", last["algo"])
                if algo.isdigit() and 1 <= int(algo) <= len(ALGORITHMS):
                    algo = ALGORITHMS[int(algo) - 1]
                origin = ask("Nó inicial", last["origem"])
                resource = ask("Recurso", last["recurso"])
                ttl = ask_int("TTL", last["ttl"])
                last.update(origem=origin, recurso=resource, ttl=ttl, algo=algo)
                query_seed = random.randrange(100000)
                result = network.search(origin, resource, ttl, algo, seed=query_seed)
                result["seed"] = query_seed
                results.append(result)
                print_result(result)
            elif choice == "2":
                origin = ask("Nó inicial", last["origem"])
                resource = ask("Recurso", last["recurso"])
                ttl = ask_int("TTL", last["ttl"])
                saved = network.cache
                batch = []
                for algo in ALGORITHMS:
                    network.clear_cache()
                    batch.append(network.search(origin, resource, ttl, algo, seed=args.seed))
                network.cache = saved
                print_summary(batch)
                results.extend(batch)
            elif choice == "3":
                print_network_details(network)
            elif choice == "4":
                entries = [(n, network.cache[n]) for n in network.nodes if network.cache[n]]
                if not entries:
                    print("Cache vazio.")
                for node, cache in entries:
                    print(f"{node}: " + ", ".join(f"{r} -> {h}" for r, h in sorted(cache.items())))
            elif choice == "5":
                network.clear_cache()
                print("Cache limpo.")
            elif choice == "0":
                break
            else:
                print("Opção inválida.")
        except ValueError as exc:
            print(f"Entrada inválida: {exc}")

    if results:
        save_evidence(network, results, args.saida, "interativo")
        if args.visualizar:
            save_animation(network, results, args.saida, "interativo", args.abrir)
    else:
        print("Nenhuma busca foi executada.")


def default_configs():
    return sorted(p for p in Path("configs").glob("*.*") if p.suffix.lower() in (".json", ".txt", ".yaml", ".yml"))


def validate_all():
    paths = default_configs() + sorted(Path("configs/invalidas").glob("*.*"))
    for path in paths:
        try:
            network = P2PNetwork.from_file(path)
            print(f"\n[VÁLIDA]   {path}")
            print_network(network)
        except NetworkConfigError as exc:
            print(f"\n[INVÁLIDA] {path}\n  " + str(exc).replace("\n", "\n  "))


def run_experiments(args):
    configs = [Path(c) for c in args.configs] if args.configs else default_configs()
    ttls = [int(t) for t in args.ttls.split(",")] if args.ttls else DEFAULT_TTLS
    print(f"\nTESTES COMPARATIVOS: {len(configs)} rede(s), TTLs {ttls}, "
          f"{args.buscas} buscas por rede e TTL")
    out, text = experimentos.run_experiments(
        configs, ttls, num_queries=args.buscas, missing_ratio=args.inexistentes,
        seed=args.seed, output_dir=args.saida,
    )
    # Mostra no terminal a comparação direta e a tabela dos 90%.
    head = text.split("RESULTADOS POR TTL")[0].rstrip("= \n")
    print("\n" + head)
    print(f"\nRelatórios completos em {out}:")
    for name in ("relatorio.html", "relatorio.txt", "resumo.csv", "buscas_detalhadas.csv", "topologias.csv"):
        print(f"- {out / name}")
    if args.abrir:
        webbrowser.open((out / "relatorio.html").resolve().as_uri())


def main():
    configure_console()
    parser = argparse.ArgumentParser(description="Simulador de algoritmos de busca em redes P2P.")
    parser.add_argument("--config", default="configs/rede_malha.json",
                        help="Arquivo de configuração (.json ou .txt no formato do enunciado).")
    parser.add_argument("--origem", default="n1", help="node_id: nó que inicia a busca.")
    parser.add_argument("--recurso", default="r8", help="resource_id: recurso procurado.")
    parser.add_argument("--ttl", type=int, default=5, help="TTL: limite de saltos da busca.")
    parser.add_argument("--algoritmo", choices=ALGORITHMS, default=None,
                        help="Algoritmo específico. Se omitido, compara os quatro.")
    parser.add_argument("--seed", type=int, default=42, help="Semente do passeio aleatório.")
    parser.add_argument("--saida", default="evidencias", help="Pasta dos relatórios.")
    parser.add_argument("--interativo", action="store_true",
                        help="Várias buscas mantendo o cache entre elas.")
    parser.add_argument("--demo-cache", action="store_true",
                        help="Todos os nós buscam o mesmo recurso: compara com e sem cache.")
    parser.add_argument("--mostrar-rede", action="store_true",
                        help="Lista nós, vizinhos e recursos depois de validar.")
    parser.add_argument("--visualizar", action="store_true",
                        help="Gera o simulador visual já com esta busca animada.")
    parser.add_argument("--simulador", action="store_true",
                        help="Gera simulador.html: página interativa para escolher algoritmo, origem, recurso e TTL.")
    parser.add_argument("--abrir", action="store_true",
                        help="Abre o HTML gerado no navegador.")
    parser.add_argument("--validar-todas", action="store_true",
                        help="Valida todos os arquivos de configs/ e configs/invalidas/.")
    parser.add_argument("--experimentos", action="store_true",
                        help="Executa os testes comparativos em todas as topologias.")
    parser.add_argument("--configs", nargs="+", help="Redes usadas em --experimentos (padrão: configs/*).")
    parser.add_argument("--ttls", help="TTLs de --experimentos, ex.: 1,2,3,4,6,8")
    parser.add_argument("--buscas", type=int, default=300, help="Buscas por rede e TTL em --experimentos.")
    parser.add_argument("--inexistentes", type=float, default=0.1,
                        help="Fração das buscas por recurso inexistente em --experimentos.")
    args = parser.parse_args()
    args.config_informada = any(a == "--config" or a.startswith("--config=") for a in sys.argv[1:])

    try:
        if args.validar_todas:
            validate_all()
            return
        if args.experimentos:
            run_experiments(args)
            return
        if args.simulador:
            run_simulator(args)
            return

        network = P2PNetwork.from_file(args.config)
        print(f"Arquivo '{args.config}' carregado e validado com sucesso:")
        print("  - rede conectada (não particionada)")
        print(f"  - todos os nós têm entre {network.min_neighbors} e {network.max_neighbors} vizinhos")
        print("  - todos os nós possuem recursos")
        print("  - não há arestas de um nó para ele mesmo")
        print_network(network)
        if args.mostrar_rede:
            print_network_details(network)

        if args.interativo:
            interactive(network, args)
        elif args.demo_cache:
            run_cache_demo(network, args)
        elif args.algoritmo:
            run_single(network, args)
        else:
            run_comparison(network, args)
        if args.visualizar is False and not args.interativo:
            print("\nDica: use --visualizar (ou --simulador) para ver a rede e a animação da busca.")
    except NetworkConfigError as exc:
        print(f"\nERRO NA CONFIGURAÇÃO ({args.config}):\n{exc}")
        raise SystemExit(1)
    except ValueError as exc:
        print(f"\nERRO: {exc}")
        raise SystemExit(1)
    except (KeyboardInterrupt, EOFError):
        print("\nEncerrado.")


if __name__ == "__main__":
    main()
