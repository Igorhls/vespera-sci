# Vespera Sci

Programa para fazer gráficos científicos a partir de dados de planilha ou de laboratório, sem programar. Roda no Windows e no macOS, funciona sem internet e é livre (GPL-3.0).

[Site](https://igorhls.github.io/vespera-sci/) · [Download](https://github.com/Igorhls/vespera-sci/releases/latest) · [Roteiro](docs/ROTEIRO.md) · [Relatar um problema](https://github.com/Igorhls/vespera-sci/issues)

![Editor do Vespera Sci com um gráfico de dispersão, a reta de regressão e a tabela de dados](docs/img/telas/editor_dispersao.png)

## O que ele faz

| Gráfico | O que inclui |
|---|---|
| Linhas | Quantas séries houver na tabela, com marcador, traço e cor por série |
| Barras | Média com barra de erro (± desvio padrão) ou com o desvio como barra separada; hachuras para impressão em preto e branco |
| Dispersão | Regressão linear por mínimos quadrados, com equação, R², r de Pearson, erro padrão e banda de confiança de 95% da reta |
| Boxplot | Quartis, mediana, média, whiskers de Tukey (1,5 × IQR), outliers e, se quiser, os pontos medidos |
| Difração de raios X | Difratogramas empilhados, com os picos de cada fase calculados a partir do CIF (versão 1.2, em desenvolvimento) |

As figuras saem com 216 × 135 mm, em PNG (300 DPI), TIFF (600 DPI, LZW), PDF ou SVG. Os dados também podem ser exportados para uma planilha do Excel com o gráfico nativo.

Outras coisas úteis no dia a dia:

- Dá para colar direto do Excel, do Google Sheets ou do LibreOffice. Se os números parecerem ter perdido a vírgula (`274` no lugar de `27,4`), o programa pergunta antes de corrigir.
- Clicar no eixo, na legenda ou numa série abre as opções daquele elemento. A legenda pode ser arrastada.
- Cada projeto é um arquivo `.vespera` ou `.json`, com os dados e a formatação.
- A tabela tem desfazer e refazer (60 passos), e as células vazias ficam destacadas.

## Instalação

A versão estável está na [página de releases](https://github.com/Igorhls/vespera-sci/releases/latest).

**Windows 10 e 11 (64 bits).** Baixe `VesperaSci-Windows-x64.zip`, extraia numa pasta e abra `VesperaSci.exe`.

**macOS 13 ou mais recente.** Baixe o `.dmg` do seu processador: `AppleSilicon-arm64` (M1 em diante) ou `Intel-x86_64`. Arraste o Vespera Sci para Applications. Na primeira vez, clique com o botão direito no app e escolha Abrir; se o macOS bloquear, libere em Ajustes do Sistema > Privacidade e Segurança.

**Pelo código-fonte (Python 3.10 ou mais recente).** É assim que se usa a versão em desenvolvimento, que hoje é a única com DRX, sugestão de gráfico, biblioteca Python e linha de comando:

```bash
git clone https://github.com/Igorhls/vespera-sci.git
cd vespera-sci
pip install -r requirements.txt
python main.py
```

Não há pacote para Linux ainda. Pelo código-fonte os testes automáticos rodam no Ubuntu, mas o uso no dia a dia não foi validado.

### Atualizações

A partir da 1.1.0 o programa avisa quando sai uma versão nova. No Windows a troca acontece ao fechar o Vespera Sci; no macOS o `.dmg` novo vai para a pasta Downloads.

<details>
<summary>Se você ainda usa a versão 1.0.0 instalada, precisa atualizar à mão uma vez</summary>

<br>

O atualizador da 1.0.0 diz que concluiu, mas não consegue trocar o programa: o título da janela continua "v1.0.0". Para resolver:

1. Abra cada projeto importante, clique em **Backup (.json)** e guarde o arquivo em Documentos. Na 1.0.0 os projetos ficam dentro da pasta do programa.
2. Feche o Vespera Sci e baixe a [versão mais recente](https://github.com/Igorhls/vespera-sci/releases/latest).
3. No Windows, extraia o `.zip` na mesma pasta da instalação antiga, substituindo os arquivos: assim os projetos salvos são encontrados e transferidos na primeira abertura. No macOS, arraste o app para Applications e escolha Substituir.
4. Confira a versão no título da janela. Se faltar algum projeto, use **Abrir arquivo…** na tela inicial e escolha o backup.

Quem roda pelo código-fonte não é afetado.

</details>

### Onde ficam os seus dados

A lista de projetos (`projetos_salvos.json`) e o log (`vespera.log`) ficam fora da pasta do programa, e as atualizações não mexem neles:

- Windows: `%APPDATA%\VesperaSci`
- macOS: `~/Library/Application Support/VesperaSci`
- Linux: `~/.local/share/VesperaSci`

## Difração de raios X

*Versão 1.2, em desenvolvimento.*

O módulo de DRX cuida do que vem antes e depois do refinamento. O Rietveld continua sendo feito no MAUD.

- Lê `.RAW` e `.txt` da Shimadzu, `.xrdml` da PANalytical e arquivos em colunas (`.xy`, `.csv`, `.dat`, `.txt`).
- Lê a fase de um arquivo CIF, calcula a posição dos picos e escreve os índices (hkl) no gráfico.
- Grava o arquivo que o MAUD abre: só 2θ e intensidade, com ponto decimal e sem cabeçalho.
- Exporta uma planilha com as intensidades e a lista de reflexões de cada fase.

As intensidades calculadas são aproximadas (o fator de espalhamento é tomado como o número atômico). Servem para identificar e marcar fases, não para quantificar.

## Python e linha de comando

*Versão 1.2, em desenvolvimento.*

O mesmo código que desenha na janela pode ser usado em scripts:

```python
from vespera.core import Projeto

proj = Projeto.abrir("campanha_agosto.vespera")
proj.exportar("figura.pdf")
```

```bash
vespera render *.vespera --formato svg --pasta figuras
```

Os demais comandos e exemplos estão em [docs/PYTHON.md](docs/PYTHON.md).

## Contribuir

Um arquivo de equipamento que o Vespera não abre, um erro ou uma sugestão já ajudam: abra uma [issue](https://github.com/Igorhls/vespera-sci/issues). Para mexer no código, veja o [CONTRIBUTING.md](CONTRIBUTING.md).

## Licença

[GPL-3.0](LICENSE).
