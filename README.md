# Vespera Sci

**Estúdio Científico de Análise de Dados e Geração de Gráficos Acadêmicos**  
Versão: **1.0.0 (Beta)** | Licença: **GNU GPL v3.0** | Plataformas: **Windows 10/11 (x64)** e **macOS 13+ Ventura (Apple Silicon & Intel)**

---

## 1. Visão Geral

O **Vespera Sci** é uma aplicação desktop desenvolvida para pesquisadores, docentes e estudantes que necessitam processar dados experimentais, efetuar análises estatísticas descritivas e gerar figuras científicas no padrão editorial de periódicos internacionais e normas ABNT (*OriginLab Pro*, *Nature*, *Science*).

O software opera de forma 100% local e offline, garantindo a privacidade dos dados brutos de pesquisa, com suporte nativo a temas visuais claro e escuro.

* **Repositório Oficial:** [github.com/Igorhls/vespera-sci](https://github.com/Igorhls/vespera-sci)
* **Releases e Instaladores:** [github.com/Igorhls/vespera-sci/releases](https://github.com/Igorhls/vespera-sci/releases)

---

## 2. Modalidades Gráficas e Métodos Estatísticos

O Vespera Sci disponibiliza quatro motores de renderização gráfica baseados em Matplotlib, calibrados para rigor visual e precisão paramétrica:

### 2.1 Gráfico de Séries Temporais e Linhas (Pontos P1 a Pn)
* Destinado ao acompanhamento de medições ao longo de pontos de coleta ou estações experimentais.
* Suporte a séries sobrepostas (ex.: Manhã, Tarde e Noite).
* Controle milimétrico de marcadores geométricos (círculos, quadrados, triângulos, losangos) e espessura de traçado.
* Opções de estilos contínuos, tracejados, pontilhados ou traço-ponto.

### 2.2 Gráfico de Barras Agrupadas com Desvio Padrão
* Desvio padrão desenhado como barra de erro (± DP) sobre a média, no padrão dos periódicos; o layout legado com o desvio como barra separada continua disponível em *Opções de Barras*.
* Comparação de médias e dispersões amostrais entre diferentes períodos ou variáveis.
* Exibição de valores numéricos no topo das barras com formatação regional brasileira (vírgula decimal).
* Padrões de hachuras científicas (linhas diagonais, xadrez, pontilhados) para diferenciação gráfica em publicações monocromáticas (preto e branco).
* Ajuste de espaçamento entre grupos e subgrupos de barras.

### 2.3 Gráfico de Dispersão e Regressão Linear Simples
* Análise bivariada entre pares de variáveis quantitativas (X vs. Y).
* Traçado da reta de ajuste pelo método dos mínimos quadrados ordinários (MQO).
* Cálculo em tempo real dos seguintes parâmetros científicos:
  * Coeficiente de determinação ($R^2$) e percentual de variância explicada.
  * Coeficiente de correlação linear de Pearson ($r$) com classificação de força e sentido.
  * Erro padrão da estimativa ($S_e$).
  * Equação analítica da reta ($y = ax + b$).
  * Banda opcional do intervalo de confiança de 95% da reta ajustada, calculada com a distribuição *t* de Student (n − 2 graus de liberdade): $\hat{y} \pm t \cdot S_e \sqrt{1/n + (x-\bar{x})^2/S_{xx}}$.

### 2.4 Boxplot e Distribuição Amostral (Diagrama de Caixas)
* Avaliação comparativa da dispersão e assimetria térmica/ambiental.
* Cálculo automático dos parâmetros descritivos:
  * Mediana ($Q_2$) e Quartis ($Q_1$ a 25% e $Q_3$ a 75%).
  * Amplitude interquartílica ($\text{IQR} = Q_3 - Q_1$).
  * Limites dos *whiskers* baseados na regra clássica de Tukey ($1{,}5 \times \text{IQR}$).
  * Identificação de dados discrepantes (*outliers*) destacados visualmente.
  * Marcador de média amostral em losango vazado.
  * Opção de sobreposição de pontos experimentais reais via *jitter* aleatório controlado.

### 2.5 Difração de Raios X (DRX) — canal Dev
Fluxo do laboratório até a figura do artigo, em volta do MAUD (o Vespera prepara os dados e faz o gráfico; o
refinamento de Rietveld continua no MAUD):
* **Leitura direta dos arquivos do difratômetro:** Shimadzu `.RAW` (binário) e `.txt` (ASCII), PANalytical
  `.xrdml` e texto em colunas (`.xy`, `.csv`, `.dat`, `.txt`, com vírgula ou ponto decimal). Basta arrastar os
  arquivos para a janela.
* **Fases a partir do CIF:** cela, simetria e átomos são lidos do arquivo `.cif`; o Vespera calcula as posições
  dos picos (lei de Bragg) e uma intensidade aproximada (fator de estrutura com f ≈ Z e Lorentz-polarização),
  aplica as extinções sistemáticas e marca a fase abaixo das curvas, com os índices (hkl) sobre os picos da
  amostra que combina com a fase.
* **Figura de publicação:** amostras empilhadas, intensidade normalizada em unidades arbitrárias (u.a.),
  fórmula com subscrito na legenda (CeO₂) e as mesmas exportações PDF/SVG/PNG/TIFF dos outros gráficos.
* **Arquivo para o MAUD:** só 2θ e intensidade, ponto decimal e sem cabeçalho (o passo que era feito à mão
  no bloco de notas), para uma amostra ou em lote.
* **Planilha:** intensidades de todas as amostras e a lista de reflexões de cada fase (2θ, d, hkl, I, multiplicidade).

---

## 3. Recursos de Interface e Produtividade

* **Início Limpo e Modular:** A aplicação inicializa em branco por padrão, permitindo montar experimentos do zero com facilidade (`Ctrl+N`), preservando sessões e projetos anteriores.
* **Gráfico em Primeiro Plano (canal Dev):** Uma coluna de ícones à esquerda do editor abre os painéis sob demanda: Dados, Estatística, Calculadora e Colar do Excel (um por vez; clicar de novo no ícone fecha o painel) e, embaixo, Propriedades. Clicar no eixo, na legenda ou numa série abre as propriedades já no elemento clicado. Em janelas com menos de 1500 px de largura, as propriedades começam fechadas para o gráfico não ficar espremido.
* **Arraste o Arquivo e Receba uma Sugestão (canal Dev):** Solte na janela uma planilha (`.xlsx`, `.xls`, `.csv`, `.tsv`, `.txt`, com vírgula ou ponto decimal), um difratograma ou um `.cif`. Um cartão diz o que o arquivo parece ser e oferece as ações possíveis, com a recomendada em destaque: colunas de média e desvio (nomes com "DP", "desvio", "SD", "erro") viram barras com barra de erro; duas colunas numéricas viram dispersão com regressão; várias medidas com muitas linhas viram boxplot; séries ao longo de uma coluna em ordem viram linhas. Os nomes das colunas entram nos eixos e na legenda. O mesmo caminho vale para "Importar planilha" e para arquivos abertos pela linha de comando.
* **Galeria de Modelos Prontos (Templates):** Acesso rápido a modelos pré-configurados e dados experimentais de referência para séries temporais, barras com desvio, dispersão com regressão e diagramas de boxplot.
* **Séries e Colunas Dinâmicas:** Adicione (`+ Série`) ou remova (`- Série`) colunas livremente no modo de séries temporais. Dê duplo clique no cabeçalho de qualquer coluna para renomeá-la de forma imediata.
* **Gerenciamento de Arquivos de Projeto (`.json`, compatível com `.vespera`):** Salve e reabra projetos completos em arquivos independentes com atalhos padrão (`Ctrl+O`, `Ctrl+S`, `Ctrl+Shift+S`) e histórico persistente de projetos recentes.
* **Colagem Direta no Grid (`Ctrl+V`):** Permite copiar blocos de dados de planilhas eletrônicas (Excel, Google Sheets, LibreOffice Calc) e colá-los diretamente sobre a tabela. As linhas são expandidas dinamicamente conforme necessário. Se o bloco colado parecer ter perdido a vírgula decimal (ex.: `274` em vez de `27,4`), o Vespera Sci pergunta antes de corrigir. Os valores nunca são alterados sem confirmação.
* **Histórico de Edição (`Ctrl+Z` e `Ctrl+Y`):** Mecanismo de desfazer e refazer integrado à matriz de dados, retendo até 60 etapas de alterações.
* **Sinalização Visual de Células Vazias / NaN:** Destaque em tom âmbar nas células com valores numéricos faltantes, prevenindo inconsistências em relatórios analíticos.
* **Legenda Arrastável com o Mouse:** A legenda do gráfico pode ser reposicionada livremente no canvas através de arrasto direto.
* **Controles de Eixos Estilo OriginLab:**
  * Configuração individual das 4 bordas do quadro (*Top, Bottom, Left, Right Spines*).
  * Ticks principais e secundários direcionáveis para fora (`out`) ou para dentro (`in`).
  * Controle de passo de escala nos eixos X e Y.
* **Resumo Estatístico Descritivo:** Painel dinâmico que sintetiza médias, desvios padrão, amplitudes e quartis à medida que os dados são alterados.
* **Calculadora Rápida Integrada:** Utilitário para cálculo instantâneo de média e desvio padrão amostral a partir de valores numéricos brutos.

---

## 4. Padrões de Exportação Científica

* **Vetor SVG (`.svg`):** Gráficos vetoriais de resolução infinita, ideais para editoração gráfica e diagramação web.
* **Vetor PDF (`.pdf`):** Documento vetorial para inclusão direta em artigos científicos diagramados em LaTeX ou Microsoft Word.
* **Imagem Rasterizada (`.png` a 300 DPI):** Figura de alta densidade de pixels pronta para impressão editorial, relatórios técnicos e dissertações.
* **Imagem TIFF (`.tif` a 600 DPI, compressão LZW):** Formato exigido por diversos periódicos para submissão de figuras.
* **Planilhas Microsoft Excel (`.xlsx`):** Arquivos gerados via OpenPyXL contendo as tabelas estruturadas e formatadas com metadados experimentais.
* **Arquivos de Projeto (`.json` / `.vespera`):** Salva o estado completo da sessão de trabalho, incluindo dados tabulares, nomes de séries e preferências de formatação estética.

### Onde ficam os dados do usuário
O histórico de projetos (`projetos_salvos.json`) e o log de diagnóstico (`vespera.log`) ficam numa pasta do usuário, fora da instalação, e não são afetados por atualizações:
* **Windows:** `%APPDATA%\VesperaSci`
* **macOS:** `~/Library/Application Support/VesperaSci`
* **Linux:** `~/.local/share/VesperaSci`

---

## 5. Instalação e Execução

### 5.1 No Windows (Binário Standalone)
1. Acesse a aba de [Releases](https://github.com/Igorhls/vespera-sci/releases) do repositório.
2. Baixe o pacote compactado `VesperaSci-Windows-x64.zip`.
3. Extraia o arquivo para uma pasta local e execute `VesperaSci.exe`.

### 5.2 No macOS (Ventura 13 ou Superior — Apple Silicon & Intel)
1. Acesse a aba de [Releases](https://github.com/Igorhls/vespera-sci/releases) e baixe a imagem correspondente à sua arquitetura:
   * **MacBooks Apple Silicon (M1/M2/M3/M4):** `VesperaSci-macOS-AppleSilicon-arm64.dmg`
   * **MacBooks Intel (x86_64):** `VesperaSci-macOS-Intel-x86_64.dmg`
2. Dê dois cliques no arquivo `.dmg` e arraste o aplicativo **Vespera Sci** para a pasta **Applications**.
3. Na primeira execução:
   * Clique com o **botão direito** sobre o aplicativo e selecione **Abrir**, confirmando a execução; ou
   * Acesse **Ajustes do Sistema > Privacidade e Segurança** e clique em **Abrir Mesmo Assim**.

### 5.3 Atualizações
A partir da versão 1.1.0, o próprio app avisa quando há versão nova (ícone de atualização na barra superior) e se instala sozinho: no Windows a troca acontece ao fechar o Vespera Sci; no macOS o novo `.dmg` é baixado para a pasta Downloads.

> **Quem usa o aplicativo instalado na versão 1.0.0 (Windows `.exe` ou macOS `.app`) precisa atualizar manualmente uma única vez.**
> O atualizador da 1.0.0 não consegue substituir o aplicativo instalado: ele informa que a atualização foi concluída e passa a mostrar 1.1.0 no atualizador, mas o programa continua na 1.0.0 (o título da janela segue "v1.0.0"). A instalação pelo código-fonte não é afetada.

**Passo a passo (versão 1.0.0 → 1.1.0 ou superior):**
1. **Faça uma cópia de segurança dos seus projetos.** Na 1.0.0 eles ficam dentro da pasta do aplicativo. Abra cada projeto importante, clique em **Backup (.json)** e salve o arquivo nos Documentos.
2. Feche o Vespera Sci e baixe a versão mais recente na aba de [Releases](https://github.com/Igorhls/vespera-sci/releases).
3. Instale por cima da antiga:
   * **Windows:** extraia o `VesperaSci-Windows-x64.zip` **na mesma pasta da instalação antiga**, substituindo os arquivos. Assim a nova versão encontra os projetos salvos e os transfere para `%APPDATA%\VesperaSci` na primeira abertura.
   * **macOS:** abra o `.dmg` e arraste o **Vespera Sci** para **Applications**, escolhendo **Substituir**.
4. Abra o Vespera Sci e confira se o título da janela mostra a versão nova. Se algum projeto não aparecer na lista, use **Abrir arquivo…** na tela inicial e escolha o backup do passo 1.

Depois dessa atualização manual, as próximas versões chegam pelo próprio app.

### 5.4 Execução via Código-Fonte (Python 3.10+)
Caso prefira executar diretamente pelo interpretador Python:

```bash
# 1. Clonar o repositório
git clone https://github.com/Igorhls/vespera-sci.git
cd vespera-sci

# 2. Instalar dependências
python -m pip install --upgrade pip
pip install -r requirements.txt

# 3. Iniciar a aplicação
python main.py
```

### 5.5 Biblioteca Python e Linha de Comando

O motor do Vespera Sci (`vespera.core`) funciona sem a janela e sem o Qt. Ele serve para scripts, para gerar figuras em lote e para outros programas. A figura sai igual à da janela.

```python
from vespera.core import Projeto

proj = Projeto.abrir("campanha_agosto.vespera")   # projeto salvo pelo aplicativo
proj.titulo_grafico = "Temperatura do ar — Agosto"
proj.exportar("figura.pdf")                       # .png (300 DPI), .tif (600 DPI), .pdf ou .svg
proj.exportar("figura.png", dpi=600)
```

Também dá para montar um projeto a partir de um `DataFrame`:

```python
import pandas as pd
from vespera.core import Projeto

df = pd.DataFrame({"Ponto": ["P1", "P2", "P3"], "X": [30.1, 32.4, 35.0], "Y": [26.8, 28.5, 30.5]})
proj = Projeto("dispersao", df, titulo_grafico="Ts x Ta", min_y=25, max_y=32,
               config={"exibir_equacao_dispersao": True, "exibir_banda_dispersao": True})
proj.salvar("ts_ta.vespera")   # abre no aplicativo
proj.exportar("ts_ta.svg")
```

Linha de comando (no Windows, `vespera.exe` fica ao lado do `VesperaSci.exe`; pelo código-fonte, use `python main.py` no lugar de `vespera`, ou `pip install -e .` para ter o comando `vespera`):

```bash
vespera projeto.vespera                              # abre o aplicativo com o projeto
vespera render projeto.vespera -o figura.pdf         # exporta uma figura
vespera render *.vespera --formato svg --pasta figs  # exporta várias de uma vez
vespera info projeto.vespera [--json]                # resumo do projeto
vespera versao
```

---

### 5.6 Sugestão pela Linha de Comando

```bash
vespera sugerir medidas.xlsx                                  # o que o arquivo parece ser e as ações possíveis
vespera sugerir medidas.xlsx --acao barras -o figura.pdf      # monta o gráfico sugerido (--projeto barras.vespera)
```

```python
from vespera.core.sugestao import analisar_arquivos, montar_projeto

analise = analisar_arquivos(["medidas.xlsx"])
proj = montar_projeto(analise, analise.acoes[0].id)   # a primeira ação é a recomendada
proj.exportar("figura.pdf")
```

### 5.7 DRX pela Linha de Comando

```bash
vespera drx converter *.RAW --pasta maud/                 # arquivos prontos para o MAUD
vespera drx grafico a.RAW b.txt --cif CeO2.cif -o difratograma.pdf --projeto drx.vespera
vespera drx info amostra.RAW                              # formato, faixa de 2θ, passo, radiação
vespera drx fases CeO2.cif --faixa 10 80                  # reflexões calculadas: 2θ, d, hkl, intensidade
```

```python
from vespera.core.drx import Fase, ler_difratograma

dif = ler_difratograma("amostra.RAW")
for r in Fase.abrir("CeO2.cif").reflexoes(dif.comprimento_onda, 10, 80):
    print(f"{r.dois_theta:.2f}  {r.rotulo}  {r.intensidade:.0f}%")
```

---

## 6. Arquitetura do Software

O código segue separação estrita de responsabilidades em camadas desacopladas:

```text
vespera-sci/
├── main.py                     # Ponto de entrada (aplicativo e linha de comando)
├── version.json                # Metadados de versão e controle de atualizações
├── requirements.txt            # Dependências de execução (PySide6, Matplotlib, Pandas, etc.)
├── requirements-dev.txt        # Ferramentas de desenvolvimento (PyInstaller, pytest, ruff)
├── pyproject.toml              # Pacote Python (pip install -e .), lint (ruff) e testes
├── VesperaSci.spec             # Empacotamento PyInstaller (VesperaSci.exe/.app e vespera.exe)
├── docs/                       # Site do projeto (GitHub Pages)
│
└── vespera/                    # Pacote Python do Vespera Sci
    ├── cli.py                  # Linha de comando: vespera render | info | versao | drx | sugerir
    ├── config/                 # Paletas, fontes, DEFAULT_CONFIG e modelos de dados prontos
    │   ├── presets.py
    │   └── themes.py
    ├── core/                   # Motor científico, sem interface (não importa o Qt)
    │   ├── projeto.py          # Classe Projeto: abrir, salvar, renderizar e exportar um .vespera
    │   ├── renderizacao.py     # Configuração -> figura (o mesmo caminho da janela e da linha de comando)
    │   ├── plot_engine.py      # Desenho Matplotlib (Linhas, Barras, Dispersão, Boxplot)
    │   ├── drx.py              # DRX: leitores de difratograma, CIF, reflexões (hkl) e arquivo para o MAUD
    │   ├── drx_grafico.py      # Difratograma: amostras empilhadas, marcas das fases e índices hkl
    │   ├── sugestao.py         # Arquivo solto -> o que ele parece ser -> gráfico montado (planilhas, DRX, CIF)
    │   ├── sanitizer.py        # Sanitização de entradas, conversão numérica e estatística
    │   ├── excel_exporter.py   # Planilhas .xlsx com gráfico nativo do Excel
    │   ├── project_manager.py  # Lista de projetos e formato do arquivo de projeto (JSON)
    │   ├── paths.py            # Pastas de instalação, recursos e dados do usuário; logging
    │   └── updater.py          # Atualizações via GitHub (Releases com SHA-256 ou branch main)
    └── gui/                    # Aplicativo desktop (PySide6 / Qt)
        ├── app.py              # Inicialização da janela
        ├── main_window.py      # Janela principal, menus e projetos
        ├── data_table_widget.py, drx_painel.py, plot_canvas_widget.py, sidebar_controls.py, home_widget.py, ...
        ├── sugestao_dialog.py  # Cartão de sugestão ao soltar ou abrir um arquivo
        ├── barra_atividades.py # Coluna de ícones que abre cada painel sob demanda
        ├── design.py           # Escala única de espaçamento, fontes e cantos (grade de 4 px)
        └── styles.py           # Temas Claro e Escuro (QSS)
│
├── tests/                      # Suíte de testes automatizados
│   ├── test_all.py             # Sanitização, estatística, plotagem, exportação e atualizador
│   ├── test_api_cli.py         # Biblioteca (vespera.core) e linha de comando
│   ├── test_drx.py             # DRX: leitores, CIF, reflexões, MAUD, gráfico, painel e CLI
│   ├── test_sugestao.py        # Sugestão automática: leitura de planilhas, regras, gráficos e cartão
│   └── test_interface.py       # Janela: barra de atividades, painéis sob demanda e arquivo solto
│
└── .github/workflows/          # Automação de CI/CD (GitHub Actions)
    └── build.yml               # Compilação multiplataforma para Windows e macOS
```

---

## 7. Testes Automatizados

A aplicação inclui uma suíte de testes unitários que valida a integridade dos cálculos matemáticos, da renderização gráfica e da exportação de dados:

```bash
pip install -r requirements-dev.txt
ruff check .
python -m pytest tests
```

---

## 8. Licença

Este projeto é distribuído sob a licença **GNU General Public License v3.0 (GPL-3.0)**. Consulte o arquivo [`LICENSE`](LICENSE) para mais informações.
