# Desenvolvimento

Código, comentários, mensagens de commit e textos da interface são em português do Brasil.

## Preparar o ambiente

```bash
pip install -r requirements-dev.txt
python main.py                 # abre o programa
ruff check .
python -m pytest tests
```

O executável é gerado com `python build_exe.py` (Windows) ou `./build_macos.sh` (macOS). O GitHub Actions compila as duas plataformas a cada push na `main`.

## Organização

```text
main.py                 entrada do programa e da linha de comando
vespera/
  cli.py                comandos render, info, versao, drx e sugerir
  config/               modelos com dados de exemplo, paletas, fontes e DEFAULT_CONFIG
  core/                 cálculo, leitura de arquivos e desenho; não importa o Qt
    projeto.py            abrir, salvar e exportar um projeto
    renderizacao.py       da configuração para a figura
    plot_engine.py        linhas, barras, dispersão e boxplot
    drx.py                difratogramas, CIF, reflexões e arquivo para o MAUD
    drx_grafico.py        gráfico de difratogramas
    sugestao.py           reconhece um arquivo e monta o gráfico sugerido
    sanitizer.py          conversão de números e estatística
    excel_exporter.py     planilha com gráfico nativo
    project_manager.py    lista de projetos e formato do arquivo
    updater.py            atualizações pelo GitHub
    paths.py              pastas do usuário e log
  gui/                  janela em PySide6
docs/                   site (GitHub Pages) e documentação
tests/                  pytest
```

Até a 1.1 o código ficava em `core/`, `ui/` e `config/`, na raiz. O atualizador apaga essas pastas ao instalar a 1.2.

## Regras do código

**Núcleo separado da janela.** `vespera/core` não pode importar o PySide6, para poder rodar em scripts e dentro do QGIS, que usa PyQt. Há um teste para isso (`test_nucleo_nao_carrega_o_qt`).

**Um caminho só para desenhar.** A janela e a linha de comando chamam `renderizacao.renderizar` e `exportar_figura`. Mudanças no desenho vão no núcleo.

**Opções novas.** Toda opção de gráfico entra em `DEFAULT_CONFIG` e em `carregar_config` e `obter_config`, de `sidebar_controls.py`. Sem isso ela não é salva no projeto.

**Arquivos novos.** Arrastar para a janela, "Importar planilha" e abrir pela linha de comando passam por `_sugerir_para_arquivos`. Um módulo novo precisa ensinar `sugestao.analisar_arquivos` a reconhecer os seus arquivos.

**DRX.** As fases são gravadas no projeto com o texto do CIF, em `config["drx_fases"]`. Não inclua no repositório CIFs de bases comerciais, como a ICSD; o exemplo de CeO₂ é gerado pelo código (`fase_exemplo_ceo2`).

**Aparência da janela.** Espaços, fontes, cantos e tamanhos vêm de `gui/design.py`, e as cores de `gui/styles.py`. Evite números soltos em `setSpacing`, `setContentsMargins` e `font-size`. Não use `min-height` em seletores genéricos do QSS, porque ele passa por cima do `setMinimumHeight` dos widgets.

**Painéis.** O painel da esquerda é um `QStackedWidget` com a tabela ou o painel de DRX; `_painel_dados()` devolve o que está em uso. Para saber se um painel está aberto, use `isHidden()`. Com a tela inicial na frente, `isVisible()` devolve falso mesmo com o painel aberto.

## Versões

O número fica no `version.json` e no `pyproject.toml`, e um teste confere se os dois batem.

- **Dev:** cada entrega na `main` recebe um número `X.Y.Z-dev.N`. Só instalações pelo código-fonte acompanham este canal.
- **Estável:** releases com tag `vX.Y.Z`, publicadas pelo mantenedor. O CI recusa a tag se ela não corresponder ao `version.json`.
