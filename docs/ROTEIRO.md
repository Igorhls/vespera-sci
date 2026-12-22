# Roteiro do Vespera Sci

*Para onde o Vespera Sci está indo, em linguagem simples. Atualizado em dezembro de 2026 (versão 1.2.0-dev.1, canal Dev).*

Até agora o Vespera Sci é um programa para fazer **gráficos científicos prontos para publicação** sem programar. O próximo passo é ir além: virar um **estúdio de análise de dados acadêmicos**. A ideia é que a pessoa abra o arquivo que sai do equipamento do laboratório (um difratômetro, um espectrômetro, uma planilha, uma camada do QGIS) e o Vespera reconheça o que é, organize os dados e entregue **gráficos e tabelas** no padrão dos artigos.

O modelo é o **QGIS**, o programa livre de mapas: um aplicativo completo, com instalador, painéis que a pessoa arruma do seu jeito, bibliotecas que outros programas podem usar e espaço para complementos.

## Como ler este roteiro

Cada etapa diz **o que é**, **por que importa** para quem pesquisa, o **estado** e do que ela **depende**.

| Estado | O que significa |
|---|---|
| **Pronto** | Já está no programa. "Pronto (Dev)" quer dizer que está na versão de testes (canal Dev) e ainda vai chegar à versão Estável. |
| **Em andamento** | Já começou a ser feito, mas ainda não chegou ao programa. |
| **Planejado** | Está decidido que vai entrar, mas o trabalho ainda não começou. |

As datas não são fixas: o Vespera é feito por um pesquisador, no tempo livre, e cada novidade passa primeiro pelo canal Dev antes de ir para a versão Estável.

## O que já existe

- Quatro tipos de gráfico: linhas, barras com desvio padrão, dispersão com regressão (R² e intervalo de confiança de 95%) e boxplot.
- Exportação para artigo: PNG 300 DPI, TIFF 600 DPI, PDF e SVG; planilha Excel com o gráfico nativo do Excel.
- Colar dados do Excel sem perder a vírgula decimal, estatística descritiva, projetos salvos em arquivo (`.vespera`).
- Tela inicial com modelos prontos, tema claro e escuro, atualização automática verificada (SHA-256).
- Windows e macOS (Apple Silicon e Intel), 100% local e offline.

---

## Etapa 1 · A base

### 1.1 Biblioteca Python e linha de comando — **Pronto (Dev)**

- **O que é:** o "motor" do Vespera (`vespera.core`) funciona sem abrir a janela. Dá para gerar figuras a partir de um script em Python ou com o comando `vespera` no terminal, inclusive muitas de uma vez (`vespera render *.vespera`).
- **Por que importa:** quem tem dezenas de amostras ou repete o mesmo gráfico toda semana não precisa refazer à mão. A figura sai idêntica à da janela, porque é o mesmo motor.
- **Depende de:** nada. É a base de todas as etapas seguintes (módulos de dados, plugin do QGIS, processamento em lote).
- Entregue na versão 1.2.0-dev.1.

---

## Etapa 2 · Dados de laboratório

O coração da mudança: o Vespera passa a entender os arquivos que saem dos equipamentos, não só tabelas.

### 2.1 Módulo de DRX (difração de raios X) — **Em andamento**

A DRX mostra quais fases cristalinas existem num material e em que quantidade. O refinamento (método de Rietveld) é feito em programas como o **MAUD**. O Vespera **não substitui o MAUD**: ele automatiza o trabalho repetitivo antes e depois dele, que hoje é feito à mão entre o editor de texto, o MAUD e o Origin.

- **Parte A, em andamento:**
  - abrir difratogramas da Shimadzu (`.RAW` e texto), PANalytical (`.xrdml`) e arquivos de texto comuns (`.xy`, `.csv`);
  - carregar fases a partir de arquivos **CIF** (a "ficha" da estrutura cristalina) e marcar no gráfico onde cada pico deveria aparecer, com os índices *hkl*;
  - gerar o arquivo pronto para o MAUD (só 2θ e intensidade, decimal com ponto), sem limpar o cabeçalho à mão.
- **Parte B, planejada:** importar a saída do MAUD e montar sozinho o **gráfico de Rietveld** (observado, calculado, diferença e marcas das fases, com várias amostras empilhadas) e a **tabela de resultados** (Rwp, % de cada fase, parâmetros de rede, tamanho de cristalito, microdeformação).
- **Parte C, planejada:** contas rápidas sem precisar do MAUD (tamanho de cristalito por Scherrer, Williamson-Hall).
- **Por que importa:** o caminho "arquivo do difratômetro → figura do artigo" leva horas e é cheio de passos manuais. A meta é anexar o arquivo e, com poucos cliques, ter o gráfico e a tabela finais.
- **Depende de:** etapa 1.1. A parte B depende da ferramenta de tabelas (2.2) para a tabela de resultados.

### 2.2 Ferramenta de tabelas — **Planejado**

- **O que é:** montar tabelas formatadas dentro do Vespera, como já se faz com as figuras: escolher colunas, casas decimais, média ± desvio, unidades e notas de rodapé. Exportar para **Excel**, para **imagem** (PNG/SVG) e em **formato de artigo** (tabela de três linhas, no padrão dos periódicos e da ABNT, para colar no Word ou usar no LaTeX).
- **Por que importa:** todo artigo e toda dissertação têm tabelas, e montá-las é tão trabalhoso quanto as figuras. Com isso, gráfico e tabela saem dos mesmos dados, sem digitar de novo.
- **Depende de:** etapa 1.1. É usada pelos resultados do DRX (2.1 B), pelo FRX (2.4) e pelas outras técnicas (2.5).

### 2.3 Arraste o arquivo e o Vespera sugere o que fazer — **Em andamento**

- **O que é:** a pessoa arrasta qualquer arquivo para a janela (planilha, difratograma, espectro, projeto). O Vespera reconhece o tipo de dado e sugere o próximo passo: "Isto parece um difratograma de raios X. Quer marcar as fases ou preparar o arquivo para o MAUD?", ou "Duas colunas numéricas: quer um gráfico de dispersão com regressão?".
- **Por que importa:** é o que torna o programa intuitivo para quem não sabe por onde começar, e é o que liga tudo: cada módulo novo ensina o Vespera a reconhecer mais um tipo de arquivo.
- **Depende de:** leitores de arquivo dos módulos (2.1, depois 2.4 e 2.5) e da ferramenta de tabelas (2.2). Começa com planilhas e DRX e cresce a cada módulo.
- **Já pronto (canal Dev, 1.2.0-dev.4):** planilhas (.xlsx, .csv, .txt), difratogramas e CIF. Ao soltar o arquivo, um cartão mostra o que ele parece ser e as ações possíveis, com a recomendada em destaque.

### 2.4 Módulo de FRX (fluorescência de raios X) — **Planejado**

- **O que é:** a FRX diz **de que elementos** um material é feito, geralmente como porcentagem de óxidos (SiO₂, Al₂O₃, Fe₂O₃...). O módulo vai ler os relatórios dos equipamentos, somar e normalizar os teores, considerar a perda ao fogo e gerar a **tabela de composição** e gráficos de composição (barras empilhadas, comparação entre amostras).
- **Por que importa:** FRX e DRX costumam andar juntas na caracterização de materiais (uma diz os elementos, a outra as fases). Ter as duas no mesmo lugar evita juntar resultados à mão.
- **Depende de:** ferramenta de tabelas (2.2) e reconhecimento de arquivos (2.3). Precisamos de arquivos reais de equipamentos para acertar os formatos.

### 2.5 Outras técnicas comuns nos laboratórios — **Planejado**

Sugestões para depois do DRX e do FRX, escolhidas por serem muito usadas em materiais, química e ambiental. A ordem vai depender de quem usar e pedir.

- **FTIR e Raman (espectroscopia vibracional):** espectros empilhados, troca entre transmitância e absorbância, marcação das bandas dos grupos químicos.
- **UV-Vis:** espectros de absorção, curva de calibração (concentração) e gráfico de Tauc para estimar o *band gap* de semicondutores.
- **Análise térmica (TGA/DSC):** curva de perda de massa e sua derivada (DTG), com as etapas e as temperaturas marcadas automaticamente.
- **Adsorção de gases (BET):** isotermas, área superficial e distribuição de tamanho de poros.
- **Granulometria:** distribuição do tamanho de partículas, curva acumulada e valores D10, D50 e D90.

- **Depende de:** o mesmo caminho do DRX: leitor de arquivo, gráfico típico da técnica e tabela de resultados (2.2), reconhecido pelo arraste (2.3).

---

## Etapa 3 · Um programa completo, no estilo do QGIS

### 3.1 Instalador próprio para Windows — **Planejado**

- **O que é:** hoje o Windows recebe um `.zip` para extrair. O instalador terá assistente de instalação, atalho no menu Iniciar, arquivos `.vespera` abrindo com duplo clique e desinstalador, como no QGIS.
- **Por que importa:** é a primeira impressão de quem baixa. Extrair um `.zip` confunde muita gente e deixa o programa "solto" numa pasta qualquer.
- **Depende de:** nada; pode ser feito a qualquer momento. Cuidado necessário: instalar na pasta do usuário (sem pedir senha de administrador), para a atualização automática continuar funcionando. Assinar o instalador digitalmente evita o aviso "o Windows protegeu o computador".

### 3.2 Interface em painéis — **Em andamento**

- **O que é:** hoje a janela tem três áreas fixas (dados, figura, propriedades). A ideia é ter painéis que se soltam, mudam de lugar e são lembrados, e vários conjuntos de dados no mesmo projeto (por exemplo, todas as amostras de DRX de uma vez).
- **Por que importa:** quando o Vespera passar a fazer gráficos, tabelas e análises de várias técnicas, uma janela fixa fica apertada. Cada pessoa organiza o espaço como trabalha.
- **Depende de:** etapa 1.1 (o desenho já foi separado da janela). Fica mais útil quando os módulos de dados (etapa 2) existirem.
- **Já pronto (canal Dev, 1.2.0-dev.5):** uma coluna de ícones à esquerda abre dados, estatística, calculadora e colagem, um painel por vez; clicar de novo fecha e o gráfico fica com a tela. As propriedades abrem ao clicar no gráfico e fecham sozinhas em telas de notebook. A escala de espaçamento, fontes e cantos é única (grade de 4 px).

### 3.3 Integração com o QGIS — **Em andamento (base pronta)**

- **O que é:** um complemento (plugin) do QGIS, "Enviar ao Vespera", que manda a tabela de atributos de uma camada direto para um gráfico ou tabela do Vespera.
- **Já feito:** o motor do Vespera roda dentro do Python do QGIS sem instalar nada; um script de teste já gera, a partir de uma camada, o PDF do gráfico e um projeto `.vespera` que abre no aplicativo.
- **Falta:** transformar isso num plugin de verdade, com botão e janela de opções, e publicar no repositório oficial de complementos do QGIS.
- **Por que importa:** muitas medições de campo já nascem georreferenciadas no QGIS (pontos de coleta, estações). Com o plugin, mapa e gráfico saem dos mesmos dados.
- **Depende de:** etapa 1.1 (pronta). O instalador (3.1) facilita o plugin encontrar o Vespera no computador.

---

## Etapa 4 · Cara própria e aprendizado

### 4.1 Identidade visual própria — **Planejado**

- **O que é:** cores, ícones e arte do programa e do site criados a partir da logo do Vespera.
- **Por que importa:** um programa reconhecível transmite cuidado e confiança, e fica mais fácil de lembrar e indicar.
- **Depende de:** interface em painéis (3.2), para não redesenhar duas vezes.

### 4.2 Videoaulas curtas — **Planejado**

- **O que é:** vídeos de poucos minutos, cada um com uma tarefa ("do Excel ao gráfico de barras", "do difratograma ao gráfico de Rietveld", "do QGIS ao boxplot").
- **Por que importa:** muita gente aprende melhor vendo. Os vídeos servem para aulas, grupos de pesquisa e para quem está começando.
- **Depende de:** interface estável (3.2 e 4.1) e do arraste com sugestões (2.3). Gravar antes disso faria os vídeos envelhecerem rápido.

---

## Etapa 5 · Linux

### 5.1 Versões para Ubuntu e Fedora — **Planejado**

- **O que é:** pacotes para instalar o Vespera nas distribuições Linux mais usadas em universidades: Ubuntu (e derivados, como Mint) e Fedora.
- **Por que importa:** muitos laboratórios e computadores de pesquisa usam Linux. O código já roda nele (inclusive tem a pasta de dados do usuário prevista); falta empacotar.
- **Depende de:** a compilação automática no GitHub ganhar uma etapa para Linux. A atualização automática interna deve ser desligada nesses pacotes, porque no Linux quem atualiza é a loja ou o gerenciador de pacotes.

**Formatos possíveis:**

| Formato | Prós | Contras |
|---|---|---|
| **.deb** (Ubuntu, Debian, Mint) | Instala com dois cliques e aparece na Central de Programas. Um PPA permite atualizar junto com o sistema (`apt`). | O PPA exige compilar no Launchpad com as bibliotecas que cada versão do Ubuntu oferece, e as versões do PySide6 e do Matplotlib variam muito entre elas. Na prática, começar por um `.deb` autocontido baixado do site. |
| **.rpm / COPR** (Fedora) | O COPR é o "PPA do Fedora": um repositório gratuito com atualização pelo `dnf`. O Fedora costuma trazer versões recentes das bibliotecas Python. | Atende só a família Fedora/RHEL. É mais um pacote para manter e testar a cada versão. |
| **Flatpak** (Flathub) | Um pacote só para Ubuntu, Fedora e quase todas as outras distribuições. Aparece nas lojas de aplicativos (GNOME Software, KDE Discover), que cuidam das atualizações. Roda isolado do sistema. | Download maior, porque traz o Qt junto. O isolamento pede cuidado para abrir arquivos fora da pasta pessoal e para conversar com o QGIS instalado pelo sistema. |

**Recomendação:** começar pelo **Flatpak no Flathub**, que cobre as duas famílias com um único pacote e mantém as atualizações em dia. Em seguida, gerar `.deb` e `.rpm` autocontidos na compilação automática, para quem prefere o formato nativo. COPR e PPA ficam para quando houver usuários pedindo.

---

## Princípios que não mudam

- **Livre e gratuito**, sob a licença GPL-3.0.
- **Local e offline:** os dados de pesquisa não saem do computador.
- **Mesma figura em todo lugar:** janela, biblioteca, linha de comando e plugin do QGIS usam o mesmo motor.
- **Primeiro no canal Dev:** toda novidade é testada na versão Dev antes de ir para a versão Estável.

## Resumo da ordem

| # | Etapa | Estado | Depende de |
|---|---|---|---|
| 1.1 | Biblioteca Python e linha de comando | Pronto (Dev) | — |
| 2.1 | DRX: leitura, fases (CIF) e arquivo para o MAUD | Em andamento | 1.1 |
| 2.1 | DRX: gráfico de Rietveld e tabela a partir do MAUD | Planejado | 2.1 A, 2.2 |
| 2.2 | Ferramenta de tabelas | Planejado | 1.1 |
| 2.3 | Arraste o arquivo e receba sugestões | Em andamento | 2.1, 2.2 |
| 2.4 | FRX | Planejado | 2.2, 2.3 |
| 2.5 | FTIR/Raman, UV-Vis, TGA/DSC, BET, granulometria | Planejado | 2.2, 2.3 |
| 3.1 | Instalador para Windows | Planejado | — |
| 3.2 | Interface em painéis | Em andamento | 1.1 |
| 3.3 | Plugin do QGIS | Em andamento (base pronta) | 1.1 |
| 4.1 | Identidade visual própria | Planejado | 3.2 |
| 4.2 | Videoaulas curtas | Planejado | 2.3, 3.2, 4.1 |
| 5.1 | Linux (Flatpak, .deb, .rpm) | Planejado | compilação para Linux |

Sugestões e pedidos de formato de arquivo são bem-vindos na [página de problemas e sugestões](https://github.com/Igorhls/vespera-sci/issues).

---

## Proposta: novo título do site (não aplicado)

O título atual ("Gráficos científicos prontos para publicação, sem programar.") descreve bem o Vespera de hoje, mas não o estúdio de dados que ele está virando. Proposta para quando o módulo de DRX chegar ao canal Estável (antes disso, o título prometeria algo que ainda não está no programa):

- **Selo:** Livre e de código aberto · Windows e macOS
- **Título:** Do arquivo do equipamento à figura do artigo.
- **Subtítulo:** O Vespera Sci é um estúdio livre de análise de dados acadêmicos. Abra a planilha, o difratograma ou a camada do QGIS: ele organiza os dados, sugere a análise e entrega gráficos e tabelas no padrão dos periódicos e da ABNT. Tudo no seu computador, sem programar.

Alternativas de título:

- "Seus dados de laboratório, prontos para o artigo."
- "Um estúdio livre para analisar e publicar dados de pesquisa."
