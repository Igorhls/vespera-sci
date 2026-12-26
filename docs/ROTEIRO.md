# Roteiro

Atualizado em dezembro de 2026, na versão 1.2.0-dev.5.

O Vespera Sci começou como um programa de gráficos. O plano é que ele também abra os arquivos que saem dos equipamentos de laboratório e entregue a figura e a tabela do artigo. A referência de programa livre é o QGIS: instalador próprio, painéis que cada um arruma do seu jeito, biblioteca em Python e complementos.

Não há datas prometidas. Tudo passa primeiro pela versão em desenvolvimento (Dev) e depois vai para a Estável.

| Etapa | Item | Situação |
|---|---|---|
| 1 | Biblioteca Python e linha de comando | Pronto na Dev |
| 2 | DRX: leitura, fases e arquivo para o MAUD | Pronto na Dev |
| 2 | DRX: gráfico de Rietveld e tabela a partir do MAUD | Planejado |
| 2 | Sugestão de gráfico ao arrastar um arquivo | Pronto na Dev para planilhas, difratogramas e CIF |
| 2 | Tabelas formatadas | Planejado |
| 2 | FRX | Planejado |
| 2 | Outras técnicas | Em estudo |
| 3 | Painéis | Em andamento |
| 3 | Plugin do QGIS | Em andamento |
| 3 | Instalador para Windows | Planejado |
| 4 | Identidade visual e videoaulas | Planejado |
| 5 | Linux | Planejado |

## 1. Base

O código que desenha os gráficos foi separado da janela. Com isso dá para gerar figuras por script ou pelo terminal, inclusive muitas de uma vez. As etapas seguintes dependem dessa separação. Exemplos em [PYTHON.md](PYTHON.md).

## 2. Dados de laboratório

### Difração de raios X

O refinamento de Rietveld continua no MAUD. O Vespera cuida do trabalho manual em volta dele.

Já funciona na Dev: abrir difratogramas da Shimadzu, da PANalytical e em texto, marcar os picos das fases a partir do CIF e gravar o arquivo limpo para o MAUD.

Falta ler o que o MAUD exporta e montar o gráfico de Rietveld (observado, calculado e diferença) e a tabela de resultados (Rwp, porcentagem de cada fase, parâmetros de rede, tamanho de cristalito e microdeformação). Para isso são necessários arquivos reais de saída do MAUD. Depois vêm contas rápidas que dispensam o MAUD, como Scherrer e Williamson-Hall.

### Sugestão ao arrastar um arquivo

Ao soltar um arquivo na janela, o programa diz o que ele parece ser e oferece os gráficos que combinam. Cada técnica nova acrescenta os seus formatos.

### Tabelas

Montar a tabela do artigo com os mesmos dados do gráfico: casas decimais, média ± desvio, unidades e notas. Saída para Excel, imagem, Word e LaTeX. A tabela de resultados do DRX e a composição do FRX dependem desta ferramenta.

### Fluorescência de raios X

Ler o relatório do equipamento, normalizar os teores de óxidos, considerar a perda ao fogo e comparar amostras em tabela e gráfico. Também depende de arquivos reais para acertar os formatos.

### Outras técnicas

A ordem depende de quem usar e pedir:

- FTIR e Raman: espectros empilhados, conversão entre transmitância e absorbância, bandas marcadas.
- UV-Vis: espectros, curva de calibração e gráfico de Tauc.
- TGA e DSC: perda de massa, derivada e temperaturas de cada evento.
- BET: isotermas, área superficial e tamanho de poros.
- Granulometria: distribuição, curva acumulada, D10, D50 e D90.

## 3. Programa completo

**Painéis.** Na Dev, uma coluna de ícones abre dados, estatística, calculadora e propriedades, e o gráfico fica com o resto da tela. Falta poder soltar e reposicionar os painéis, guardar o arranjo e ter vários conjuntos de dados no mesmo projeto.

**QGIS.** O código do Vespera já roda no Python do QGIS, testado com um script que gera o gráfico a partir de uma camada. Falta o plugin, com botão e janela de opções, para mandar a tabela de atributos direto para o Vespera.

**Instalador para Windows.** Substitui o `.zip`: atalho no menu Iniciar, `.vespera` abrindo com duplo clique e desinstalador. Deve instalar na pasta do usuário, sem pedir senha de administrador, para a atualização automática continuar funcionando.

## 4. Identidade e videoaulas

Cores e ícones do programa e do site passam a seguir a logo. As videoaulas, curtas e com uma tarefa cada, ficam para quando a interface parar de mudar.

## 5. Linux

O programa roda pelo código-fonte; falta empacotar. As opções:

| Formato | A favor | Contra |
|---|---|---|
| Flatpak | Um pacote para Ubuntu, Fedora e outras; atualização pela loja de aplicativos | Download maior; o isolamento dificulta acessar arquivos e conversar com o QGIS |
| .deb | Formato nativo do Ubuntu, Debian e Mint | Um PPA depende das versões do PySide6 e do Matplotlib de cada Ubuntu |
| .rpm | Formato nativo do Fedora; o COPR hospeda o repositório de graça | Atende só a família Fedora |

A ideia é começar pelo Flatpak, que cobre os dois sistemas, e depois gerar `.deb` e `.rpm` com as dependências incluídas. Nesses pacotes o atualizador interno fica desligado, porque quem atualiza é o sistema.

## Sugestões

Se o seu equipamento gera um formato que o Vespera não abre, conte em uma [issue](https://github.com/Igorhls/vespera-sci/issues) e, se puder, anexe um arquivo de exemplo.
