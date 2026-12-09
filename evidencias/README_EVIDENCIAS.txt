EVIDÊNCIAS DO TRABALHO
======================

Esta pasta recebe automaticamente os relatórios (.txt, .csv e .html) quando
você executa o programa. Execute os comandos abaixo na pasta do projeto
(onde está o main.py), na ordem, e tire as capturas de tela indicadas.

  1. Validação das configurações (válidas e inválidas)
       python main.py --validar-todas
     Captura: 01-validacao.png

  2. Comparação dos 4 algoritmos numa busca
       python main.py --config configs/rede_malha.json --origem n1 --recurso r8 --ttl 5 --visualizar
     Captura: 02-comparacao-malha.png
     Abra o evidencias/simulador_comparacao_*.html no navegador (a busca já
     começa animada) e capture: 03-animacao.png
     Simulador completo para a apresentação ao vivo:
       python main.py --simulador --abrir

  3. Rede no formato texto do enunciado
       python main.py --config configs/rede_enunciado.txt --origem n1 --recurso r17 --ttl 4
     Captura: 04-rede-enunciado.png

  4. Busca sem sucesso (recurso inexistente e TTL baixo)
       python main.py --config configs/rede_anel.json --origem n1 --recurso r99 --ttl 3
       python main.py --config configs/rede_anel.json --origem n1 --recurso r5 --ttl 2 --algoritmo flooding
     Captura: 05-sem-sucesso.png

  5. Efeito do cache (busca informada)
       python main.py --config configs/rede_densa.json --recurso r10 --ttl 8 --demo-cache
     Captura: 06-cache.png

  6. Testes comparativos (tabelas e gráficos)
       python main.py --experimentos --abrir
     Capturas: 07-experimentos-terminal.png, 08-relatorio-tabelas.png e
     09-relatorio-graficos.png (escolha cada rede no seletor do relatório)

  7. A pasta evidencias com os arquivos gerados
     Captura: 10-arquivos-gerados.png

Máquina usada nos testes: capturas/00-maquina-dos-testes.png (fastfetch).
Os resultados desta pasta vêm de execuções reais; os .txt de terminal/ registram a saída de cada comando.
