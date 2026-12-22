# 🚀 Vespera Sci — Documento de Contexto e Arquitetura para Agentes de IA (Handoff Blueprint)

> **Instrução para o Agente de IA:**  
> Leia este documento integralmente antes de propor ou executar qualquer ação. Ele contém todo o histórico, regras de negócio, dados experimentais, especificações gráficas e o plano de trabalho acordado com o usuário para a construção do software desktop **Vespera Sci**.

---

## ⚠️ REGRA DE OURO DE INTERAÇÃO COM O USUÁRIO
1. **Consulte sempre antes de executar:** O usuário solicitou expressamente ser consultado **antes** do início ou execução de cada etapa. Apresente o que será feito, aguarde o "de acordo" e só então gere/modifique os arquivos.
2. **Idioma:** Português (Brasil).
3. **Repositórios:**
   * **Repositório Legado/Web (Streamlit — Mantido intacto para o TCC):** `https://github.com/Igorhls/malu-tcc.git`
   * **Novo Repositório Oficial (Aplicação Desktop — Vespera Sci):** `https://github.com/Igorhls/vespera-sci.git`

---

## 1. Status Atual das 3 Etapas

* ✅ **Etapa 1 (Concluída):** Setup do repositório `vespera-sci`, documentação oficial (`README.md`) e extração modular completa das camadas `config/` (`themes.py`, `presets.py`) e `core/` (`sanitizer.py`, `plot_engine.py`, `excel_exporter.py`, `project_manager.py`).
* ✅ **Etapa 2 (Concluída):** Construção do aplicativo desktop nativo em **PySide6** (`main.py` e módulos dentro de `ui/`: `main_window.py`, `sidebar_controls.py`, `data_table_widget.py`, `plot_canvas_widget.py`).
* ✅ **Etapa 3 (Concluída):** Implementação do sistema de **Auto-Update via GitHub** (`core/updater.py` + `ui/update_dialog.py`), lançadores locais com 1 clique (`Iniciar_Vespera_Sci.bat`, `Instalar_Vespera_Sci.bat`) e script de empacotamento `.exe` (`build_exe.py`).

---

## 2. Arquitetura de Diretórios (`vespera-sci`)

Desde a 1.2.0 o código fica no pacote `vespera/` (antes: pastas `core/`, `ui/` e `config/` na raiz; o atualizador
remove essas pastas antigas ao instalar a versão nova).

```text
vespera-sci/
├── main.py                 # Entrada: chama vespera.cli.main (sem argumentos ou com um arquivo, abre a janela)
├── version.json            # Versão (SemVer; canal Dev usa X.Y.Z-dev.N). pyproject.toml acompanha (PEP 440)
├── VesperaSci.spec         # PyInstaller: VesperaSci.exe (janela) + vespera.exe (console, só no Windows)
├── docs/                   # Site do GitHub Pages (index.html, estilo.css, img/)
└── vespera/
    ├── cli.py              # vespera render | info | versao | drx (converter, grafico, info, fases)
    ├── config/             # presets.py (modelos com dados), themes.py (paletas, fontes, DEFAULT_CONFIG)
    ├── core/               # NUNCA importar PySide6 aqui (teste test_nucleo_nao_carrega_o_qt)
    │   ├── projeto.py      # Projeto: de_dict/abrir/salvar/para_dict/metadados/renderizar/exportar/resumo
    │   ├── renderizacao.py # renderizar(tipo, df, cfg, meta, fig=None), exportar_figura, cores/hachuras/legenda
    │   ├── drx.py          # DRX: Difratograma, ler_difratograma (Shimadzu RAW/ASCII, XRDML, colunas), CIF
    │   │                   #   (parser próprio, operações de simetria sem eval), Fase.reflexoes, MAUD
    │   ├── drx_grafico.py  # renderizar_difratograma (tipo "drx"; opções drx_* no DEFAULT_CONFIG)
    │   ├── plot_engine.py, sanitizer.py, excel_exporter.py, project_manager.py, paths.py, updater.py
    └── gui/                # app.py (executar), design.py (tokens), styles.py (temas/QSS), main_window.py, drx_painel.py, sidebar_controls.py, plot_canvas_widget.py, ...
```

Regras:
* A janela desenha com `vespera.core.renderizacao.renderizar` e lê projetos com `Projeto.de_dict`; a CLI usa os
  mesmos caminhos, então a figura é a mesma. Ao mudar o desenho, mude no núcleo, não na GUI.
* Modo DRX: o painel da esquerda é um QStackedWidget (`table_widget` ou `drx_painel`); `_painel_dados()` devolve o
  painel do modo atual. As fases ficam no projeto com o texto do CIF (`config["drx_fases"]`). Não incluir CIFs de
  bases comerciais (ICSD) no repositório: o exemplo de CeO2 é gerado em código (`fase_exemplo_ceo2`).
* Interface: espaços, fontes, cantos e tamanhos vêm de `vespera/gui/design.py` (`Esp`, `Fonte`, `Raio`, `Tam`,
  grade de 4 px); cores, de `styles.py` (`THEME_LIGHT`/`THEME_DARK`). Não usar números soltos em `setSpacing`,
  `setContentsMargins` ou `font-size`. Não pôr `min-height` em seletores genéricos do QSS: ele passa por cima do
  `setMinimumHeight` dos widgets (quebrou os cartões da tela inicial).
* Barra de atividades (`gui/barra_atividades.py`): ícones à esquerda abrem as seções do painel da esquerda
  (`SECOES_PAINEL`, na ordem das abas da tabela, cuja barra de abas fica escondida) e as propriedades. O painel da
  esquerda fica em `moldura_esquerda` (título + fechar + `painel_esquerdo`). Para saber se um painel está aberto use
  `isHidden()`, não `isVisible()`: o editor fica escondido atrás da tela inicial e `isVisible()` dá falso.
* Sugestão automática: `vespera.core.sugestao` (sem Qt) analisa o arquivo e monta o `Projeto`; a janela só mostra
  o cartão (`gui/sugestao_dialog.py`). Arraste, "Importar planilha" e arquivos da linha de comando passam por
  `_sugerir_para_arquivos`. Um módulo novo (FRX etc.) deve ensinar `analisar_arquivos` a reconhecer seus arquivos.
* Exportação de figura sempre por `exportar_figura` (PNG 300 DPI, TIFF 600 DPI LZW, PDF, SVG; bbox tight).
* Toda chave nova de configuração entra em `DEFAULT_CONFIG` e é lida/escrita em `sidebar_controls.carregar_config`
  e `obter_config`.
* Canais de atualização: tudo vai para o Dev (main + version.json X.Y.Z-dev.N); tag `v*` e release Estável só por
  ordem do dono do projeto.
