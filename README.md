# Trabalho 7 — Algoritmos de Busca em Sistemas P2P

Simulador em Python de uma rede P2P não estruturada, com os quatro algoritmos pedidos no enunciado:

| `algo`                 | Descrição |
|------------------------|-----------|
| `flooding`             | Inundação: cada nó repassa a requisição a todos os vizinhos (exceto quem enviou). |
| `informed_flooding`    | Inundação + cache local de localização de recursos. |
| `random_walk`          | Passeio aleatório: a requisição segue por um único vizinho sorteado a cada salto. |
| `informed_random_walk` | Passeio aleatório + cache local de localização de recursos. |

Usa **somente a biblioteca padrão** (Python 3.8 ou superior). Não é preciso instalar nada com `pip`.

## Arquivos

```text
main.py            interface de linha de comando (todos os modos de execução)
rede_p2p.py        leitura da configuração, validações e algoritmos de busca
experimentos.py    testes comparativos (tabelas, CSV e relatório HTML com gráficos)
visualizacao.py    simulador visual interativo (gera simulador.html)
simulador.html     simulador pronto: abra no navegador
configs/           redes válidas usadas nos testes
configs/invalidas/ redes com erro, para demonstrar as validações
evidencias/        relatórios gerados ao executar o programa
```

## 1. Formato do arquivo de configuração

São aceitos dois formatos.

**Formato texto, igual ao enunciado** (`.txt`, `.yaml` ou `.yml`), como em `configs/rede_enunciado.txt`:

```text
num_nodes: 12
min_neighbors: 2
max_neighbors: 4
resources:
   n1: r1, r2, r3
   n2: r4, r5
edges:
   n1, n2
   n1, n3
```

**JSON** (`.json`), como em `configs/rede_malha.json`:

```json
{
  "num_nodes": 3, "min_neighbors": 1, "max_neighbors": 2,
  "resources": { "n1": ["r1"], "n2": ["r2", "r3"], "n3": ["r3"] },
  "edges": [["n1", "n2"], ["n2", "n3"]]
}
```

Um mesmo recurso pode estar em mais de um nó (réplicas).

### Verificações feitas após a leitura

1. A rede não pode estar particionada: todo nó precisa ter caminho até todos os outros.
2. O número de vizinhos de cada nó deve estar entre `min_neighbors` e `max_neighbors`.
3. Não pode haver nó sem recursos.
4. Não pode haver aresta de um nó para ele mesmo.

Também são recusados: campos ausentes, valores não inteiros, arestas duplicadas, arestas com nós que não existem e `num_nodes` diferente da quantidade de nós descrita. Todos os erros encontrados são listados de uma vez.

### Redes incluídas

| Arquivo | Nós | Vizinhos | Característica |
|---|---|---|---|
| `rede_anel.json` | 8 | 2 | anel: cada nó tem exatamente 2 vizinhos |
| `rede_malha.json` | 10 | 2 a 4 | malha intermediária |
| `rede_densa.json` | 10 | 4 a 5 | muitas ligações |
| `rede_enunciado.txt` | 12 | 2 a 3 | formato texto do enunciado, vários recursos por nó e réplicas |
| `rede_grande.json` | 30 | 2 a 5 | rede maior; `r_video` (6 cópias), `r_musica` (4) e `r_livro` (2) são replicados |

## 2. Como executar

Abra o terminal na pasta do projeto (no VS Code: **Terminal > Novo Terminal**). No Windows, se `python` não funcionar, use `py`.

### 2.1 Validar as configurações

```bash
python main.py --validar-todas
```

Mostra quais redes são válidas e, para cada rede de `configs/invalidas/`, qual regra foi violada. Para testar uma rede inválida isoladamente:

```bash
python main.py --config configs/invalidas/particionada.json
```

### 2.2 Uma busca (parâmetros do enunciado)

```bash
python main.py --config configs/rede_malha.json --origem n1 --recurso r8 --ttl 5 --algoritmo flooding
```

| Opção | Parâmetro do enunciado |
|---|---|
| `--origem` | `node_id` |
| `--recurso` | `resource_id` |
| `--ttl` | `ttl` |
| `--algoritmo` | `algo` (`flooding`, `informed_flooding`, `random_walk`, `informed_random_walk`) |

Ao final, o programa informa o **número total de mensagens** trocadas e o **número total de nós envolvidos**. Também mostra a localização, se a resposta veio de um cache, o caminho e o número de rodadas. Use `--seed` para mudar o sorteio do passeio aleatório.

### 2.3 Comparar os quatro algoritmos numa mesma busca

```bash
python main.py --config configs/rede_malha.json --origem n1 --recurso r8 --ttl 5
```

Cada algoritmo começa com o cache vazio. Como uma única execução do passeio aleatório depende do sorteio, o programa também mostra a média de 200 execuções.

### 2.4 Demonstrar o cache (busca informada)

```bash
python main.py --config configs/rede_densa.json --recurso r10 --ttl 8 --demo-cache
```

Todos os nós procuram o mesmo recurso, um após o outro. O programa mostra, busca a busca, as mensagens com e sem cache e a redução total.

### 2.5 Modo interativo (demonstração ao vivo)

```bash
python main.py --config configs/rede_enunciado.txt --interativo --visualizar
```

O menu permite fazer buscas, comparar os quatro algoritmos, listar nós, vizinhos e recursos, ver o conteúdo do cache e limpá-lo. O cache é mantido entre as buscas.

### 2.6 Simulador visual: representação gráfica e animação (requisito opcional)

```bash
python main.py --simulador --abrir
```

Gera o `simulador.html` (na pasta do projeto), uma página única que abre em qualquer navegador, sem internet. Nela você:

- escolhe a **rede** (todas as redes válidas de `configs/`), o **algoritmo**, o **nó de origem** (na lista ou clicando no nó do grafo), o **recurso** e o **TTL**;
- vê, antes de buscar, onde o recurso está e até onde o TTL alcança (os nós fora do alcance ficam apagados);
- clica em **Buscar** e acompanha a animação: requisições em azul, duplicadas tracejadas em cinza com um "×" e respostas em laranja voltando à origem;
- pausa, avança ou volta rodada a rodada, arrasta a linha do tempo e muda a velocidade;
- vê ao vivo o contador de mensagens (requisições, duplicadas e respostas), os nós envolvidos e o registro de cada mensagem;
- usa **Comparar os 4** para rodar os quatro algoritmos com os mesmos parâmetros;
- liga ou desliga **Manter o cache** para ver a busca informada aprendendo. O ponto amarelo indica um nó com cache, e passar o mouse sobre ele mostra o conteúdo do cache;
- clica numa linha do **Histórico** para rever qualquer busca.

Os algoritmos da página seguem exatamente as mesmas regras do `rede_p2p.py`, e o sorteio do passeio aleatório usa o mesmo gerador do Python. Com a mesma semente, a página faz o mesmo caminho e conta as mesmas mensagens que o terminal (conferido em 3000 buscas).

Acrescentar `--visualizar` a um comando de busca gera o simulador já preenchido com aquela busca, em `evidencias/simulador_*.html`:

```bash
python main.py --config configs/rede_grande.json --origem n1 --recurso r_livro --ttl 6 --algoritmo flooding --visualizar --abrir
```

### 2.7 Testes comparativos (tabelas e gráficos)

```bash
python main.py --experimentos --abrir
```

Para cada rede de `configs/` e cada TTL (1, 2, 3, 4, 5, 6, 8, 10, 15 e 20), os quatro algoritmos executam **a mesma sequência de 300 buscas**: mesmas origens, mesmos recursos e mesmas sementes. Dez por cento dessas buscas são por um recurso que não existe. Leva poucos segundos.

Os arquivos são gerados em `evidencias/experimentos_<data>/`:

| Arquivo | Conteúdo |
|---|---|
| `relatorio.html` | tabelas e gráficos interativos (escolha a rede no seletor) |
| `relatorio.txt` | as mesmas tabelas em texto |
| `resumo.csv` | uma linha por rede × TTL × algoritmo (abre no Excel) |
| `buscas_detalhadas.csv` | uma linha por busca executada |
| `topologias.csv` | características de cada rede (grau, diâmetro etc.) |

Métricas calculadas:

| Métrica | Significado |
|---|---|
| Taxa de sucesso | % das buscas por recursos existentes que encontraram o recurso |
| Msgs/busca | média de mensagens por busca (também separada em buscas com e sem sucesso) |
| Msgs por sucesso | total de mensagens ÷ buscas bem-sucedidas (custo de cada recurso localizado) |
| Nós/busca | média de nós envolvidos |
| Saltos | distância média até o nó que respondeu |
| Rodadas | tempo até a resposta chegar à origem |
| Duplicadas | requisições recebidas por um nó que já tinha recebido a mesma busca (só na inundação) |
| Resp. cache | % dos sucessos respondidos pelo cache (algoritmos informados) |
| TTL p/ 90% | menor TTL com o qual o algoritmo encontra o recurso em pelo menos 90% das buscas |

As opções `--configs`, `--ttls 1,2,4,8`, `--buscas 500`, `--inexistentes 0.2` e `--seed` permitem mudar o experimento.

## 3. Como as mensagens são contadas

A simulação é feita em **rodadas**: uma mensagem enviada na rodada *t* chega ao destino na rodada *t + 1*.

- **Requisição (QUERY):** cada envio de um nó para um vizinho conta 1 mensagem. Na inundação, cópias que chegam a um nó que já recebeu a busca também contam; elas aparecem como *duplicadas* e são descartadas.
- **Resposta:** quem tem o recurso responde pelo caminho inverso. Cada salto da resposta até a origem conta 1 mensagem.
- **Fim da busca:** a busca termina quando a primeira resposta chega à origem. Entram na contagem todas as mensagens enviadas até esse instante, inclusive as que ainda circulavam em paralelo na inundação. Se nenhuma resposta chegar, a busca termina quando não houver mais mensagens circulando, e o resultado é "não encontrado".
- **TTL:** é o número máximo de saltos da requisição. Cada salto decrementa o TTL e, quando ele chega a zero, a requisição não é mais repassada. Com TTL 0 só o próprio nó de origem é consultado.
- **Nós envolvidos:** a origem mais todos os nós que enviaram ou receberam alguma mensagem.
- **Passeio aleatório:** a requisição carrega a lista de nós já visitados e prefere vizinhos ainda não visitados. Se não houver nenhum, escolhe um vizinho diferente do remetente. A resposta volta pelo caminho percorrido, sem os ciclos.
- **Busca informada (cache):** cada nó guarda `recurso → nó que o possui`. Quando uma resposta passa por um nó a caminho da origem, ele aprende a localização. Nas versões informadas, um nó que já sabe a localização responde direto à origem e não repassa a busca. Se a própria origem já sabe, a busca custa 0 mensagens.

## 4. Evidências

Veja `evidencias/README_EVIDENCIAS.txt` para a lista de comandos e de capturas de tela sugeridas.
