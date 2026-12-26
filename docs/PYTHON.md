# Python e linha de comando

O pacote `vespera.core` desenha os gráficos sem abrir a janela e sem depender do Qt. A janela, os scripts e o comando `vespera` usam o mesmo código, então a figura é a mesma nos três.

Disponível a partir da 1.2, ainda em desenvolvimento. Para instalar a partir de uma cópia do repositório:

```bash
pip install -e .
```

Isso cria o comando `vespera`. Sem instalar, use `python main.py` no lugar dele. No executável para Windows, o `vespera.exe` fica ao lado do `VesperaSci.exe`.

## Projetos

Abrir um projeto salvo pelo programa, mudar o título e exportar:

```python
from vespera.core import Projeto

proj = Projeto.abrir("campanha_agosto.vespera")
proj.titulo_grafico = "Temperatura do ar em agosto"
proj.exportar("figura.pdf")            # também .svg, .png (300 DPI) e .tif (600 DPI)
proj.exportar("figura.png", dpi=600)
```

Montar um projeto a partir de um `DataFrame`:

```python
import pandas as pd
from vespera.core import Projeto

df = pd.DataFrame({"Ponto": ["P1", "P2", "P3"], "X": [30.1, 32.4, 35.0], "Y": [26.8, 28.5, 30.5]})
proj = Projeto("dispersao", df, titulo_grafico="Ts x Ta", min_y=25, max_y=32,
               config={"exibir_equacao_dispersao": True, "exibir_banda_dispersao": True})
proj.salvar("ts_ta.vespera")           # abre no programa
proj.exportar("ts_ta.svg")
```

As opções aceitas em `config` estão em `DEFAULT_CONFIG`, no arquivo [`vespera/config/themes.py`](../vespera/config/themes.py).

No terminal:

```bash
vespera projeto.vespera                              # abre o programa com o projeto
vespera render projeto.vespera -o figura.pdf
vespera render *.vespera --formato svg --pasta figs  # várias figuras de uma vez
vespera info projeto.vespera                         # resumo; aceita --json
vespera versao
```

## Sugestão de gráfico

Lê uma planilha e diz quais gráficos fazem sentido para ela. A primeira ação é a recomendada.

```python
from vespera.core.sugestao import analisar_arquivos, montar_projeto

analise = analisar_arquivos(["medidas.xlsx"])
proj = montar_projeto(analise, analise.acoes[0].id)
proj.exportar("figura.pdf")
```

```bash
vespera sugerir medidas.xlsx
vespera sugerir medidas.xlsx --acao barras -o figura.pdf
```

## Difração de raios X

```python
from vespera.core.drx import Fase, ler_difratograma

dif = ler_difratograma("amostra.RAW")
for r in Fase.abrir("CeO2.cif").reflexoes(dif.comprimento_onda, 10, 80):
    print(f"{r.dois_theta:.2f}  {r.rotulo}  {r.intensidade:.0f}%")
```

```bash
vespera drx info amostra.RAW                   # formato, faixa de 2θ, passo, radiação
vespera drx converter *.RAW --pasta maud       # arquivos para o MAUD
vespera drx fases CeO2.cif --faixa 10 80       # 2θ, d, hkl e intensidade calculados
vespera drx grafico a.RAW b.txt --cif CeO2.cif -o difratograma.pdf
```

Todos os comandos aceitam `--help`.
