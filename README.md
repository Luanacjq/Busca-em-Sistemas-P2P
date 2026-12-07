# Trabalho 7 — Algoritmos de Busca em Sistemas P2P

Implementação em Python dos algoritmos solicitados no enunciado:
- `flooding`
- `informed_flooding`
- `random_walk`
- `informed_random_walk`

O programa lê uma configuração JSON, valida a topologia, executa buscas e compara o número de mensagens e a quantidade de nós envolvidos. Não depende de bibliotecas externas.

## 1. Requisitos

- Python 3.10 ou superior (recomendado).
- VS Code (opcional).
- Não é necessário instalar pacotes com pip.

Para conferir se o Python está instalado, abra o terminal e execute:

```bash
python --version
```

No Windows, se `python` não funcionar, tente:

```bash
py --version
```

## 2. Abrir o projeto

1. Extraia o arquivo ZIP.
2. Abra a pasta `trabalho_p2p` no VS Code.
3. Abra o terminal integrado: **Terminal > Novo Terminal**.
4. Confira se o terminal está na pasta que contém `main.py`.

## 3. Executar a comparação dos quatro algoritmos

No terminal, execute:

```bash
python main.py
```

No Windows, também pode usar:

```bash
py main.py
```

Por padrão, o programa carrega `configs/rede_malha.json`, inicia a busca em `n1`, procura `r8` com TTL 5 e compara os quatro algoritmos.

## 4. Executar um algoritmo específico

Exemplo de inundação:

```bash
python main.py --config configs/rede_malha.json --origem n1 --recurso r8 --ttl 5 --algoritmo flooding
```

Passeio aleatório:

```bash
python main.py --config configs/rede_malha.json --origem n1 --recurso r8 --ttl 5 --algoritmo random_walk
```

Inundação informada:

```bash
python main.py --config configs/rede_malha.json --origem n1 --recurso r8 --ttl 5 --algoritmo informed_flooding
```

Passeio aleatório informado:

```bash
python main.py --config configs/rede_malha.json --origem n1 --recurso r8 --ttl 5 --algoritmo informed_random_walk
```

## 5. Modo interativo (para demonstrar o cache)

Para realizar várias buscas na mesma rede sem apagar o cache entre elas:

```bash
python main.py --config configs/rede_malha.json --interativo
```

O programa solicitará algoritmo, nó inicial, recurso e TTL. Faça uma primeira busca
informada até encontrar um recurso e depois repita uma busca informada a partir de
um nó que participou da busca anterior. O terminal indicará se o cache foi utilizado.
Digite `sair` para encerrar e salvar os relatórios.

## 6. Testar outras topologias

Execute a comparação com cada arquivo:

```bash
python main.py --config configs/rede_anel.json --origem n1 --recurso r6 --ttl 6
```

```bash
python main.py --config configs/rede_malha.json --origem n1 --recurso r8 --ttl 5
```

```bash
python main.py --config configs/rede_densa.json --origem n1 --recurso r10 --ttl 4
```

Você também pode alterar origem, recurso e TTL. Os nós e recursos válidos estão descritos nos arquivos JSON.

## 7. Evidências

Toda execução gera automaticamente dois arquivos na pasta `evidencias/`:

- Um arquivo `.txt`, com os detalhes de cada busca.
- Um arquivo `.csv`, que pode ser aberto no Excel ou Google Planilhas.

Os nomes incluem data e hora para não sobrescrever evidências anteriores.

### Evidências que você deve registrar manualmente

Tire capturas de tela reais do seu computador mostrando:

1. O terminal com a mensagem de configuração carregada e validada.
2. A comparação dos quatro algoritmos e seus totais de mensagens/nós.
3. Uma execução usando `rede_anel.json`.
4. Uma execução usando `rede_densa.json`.
5. Os arquivos `.txt` e `.csv` criados na pasta `evidencias`.
6. Opcional: uma execução com recurso inexistente ou TTL baixo, para demonstrar busca sem sucesso.

Salve as capturas de tela dentro de `evidencias/`, por exemplo:

- `01-configuracao-validada.png`
- `02-comparacao-algoritmos.png`
- `03-topologia-anel.png`
- `04-topologia-densa.png`
- `05-relatorios-gerados.png`

As imagens não estão preenchidas antecipadamente: você deve capturar as telas depois de executar o programa. Não use resultados inventados como evidência.

## 8. Formato do arquivo de configuração

Os arquivos estão em JSON. Exemplo simplificado:

```json
{
  "num_nodes": 3,
  "min_neighbors": 1,
  "max_neighbors": 2,
  "resources": {
    "n1": ["r1"],
    "n2": ["r2"],
    "n3": ["r3"]
  },
  "edges": [
    ["n1", "n2"],
    ["n2", "n3"]
  ]
}
```

Regras verificadas pelo programa:
- A rede deve ser conectada (não pode estar particionada).
- O grau de cada nó deve respeitar `min_neighbors` e `max_neighbors`.
- Todo nó deve possuir pelo menos um recurso.
- Não pode existir aresta de um nó para ele mesmo.

## 9. Como funciona a contagem

- Cada mensagem de requisição enviada de um nó para um vizinho conta como uma mensagem.
- Quando o recurso é encontrado, cada salto da resposta até o nó de origem também é contado.
- Em uma consulta atendida pelo cache, são contadas as mensagens necessárias para consultar o detentor conhecido e retornar a localização à origem.
- Nós envolvidos são os nós que participaram da requisição ou da rota de consulta/resposta contabilizada.
- O TTL limita os saltos da requisição. A resposta percorre o caminho de retorno e também é contabilizada.

O passeio aleatório usa a semente padrão `42` para que a sequência de escolhas seja reproduzível. Altere `--seed` para experimentar outra sequência.

## 10. Observação sobre cache

O cache é mantido durante a execução do programa. Uma comparação inicial limpa o cache antes de cada algoritmo, evitando que um algoritmo seja favorecido por uma busca anterior. Para demonstrar o efeito do cache, seria possível executar buscas sequenciais no mesmo processo; a interface atual compara os algoritmos com cache inicial limpo.

## 11. Estrutura

```text
trabalho_p2p/
├── main.py
├── README.md
├── configs/
│   ├── rede_anel.json
│   ├── rede_malha.json
│   └── rede_densa.json
└── evidencias/
    └── README_EVIDENCIAS.txt
```
