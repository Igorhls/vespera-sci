"""
Linha de comando do Vespera Sci.

    vespera                                 abre o aplicativo
    vespera projeto.vespera                 abre o aplicativo já com o projeto
    vespera render projeto.vespera -o figura.pdf
    vespera render *.vespera --formato png --pasta figuras/
    vespera info projeto.vespera [--json]
    vespera versao
    vespera sugerir medidas.xlsx                 o que o arquivo parece ser e que gráficos fazem sentido
    vespera sugerir medidas.xlsx --acao barras -o figura.pdf [--projeto barras.vespera]

Difração de raios X (DRX):
    vespera drx converter *.RAW --pasta maud/      só 2θ e intensidade, pronto para o MAUD
    vespera drx grafico a.RAW b.txt --cif CeO2.cif -o difratograma.pdf [--projeto drx.vespera]
    vespera drx info amostra.RAW [--json]
    vespera drx fases CeO2.cif [--lambda 1.5406] [--faixa 10 80]

Fora do executável: python -m vespera ... (ou o comando `vespera`, após pip install -e .).
No Windows instalado: vespera.exe (console), ao lado do VesperaSci.exe.
"""

import argparse
import glob
import json
import os
import sys

COMANDOS = ("render", "info", "versao", "drx", "sugerir")


def _expandir(padroes: list) -> list:
    """Expande curingas (o cmd.exe do Windows não faz isso pelo programa)."""
    arquivos = []
    for padrao in padroes:
        encontrados = sorted(glob.glob(padrao)) if any(c in padrao for c in "*?[") else [padrao]
        arquivos.extend(encontrados)
    return arquivos


def _criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vespera",
        description="Vespera Sci: gráficos científicos a partir de projetos .vespera, sem abrir a janela.",
    )
    sub = parser.add_subparsers(dest="comando", metavar="comando")

    p_render = sub.add_parser(
        "render",
        help="exporta a figura de um ou mais projetos",
        description="Exporta a figura de projetos .vespera/.json. Formato pela extensão de -o ou por --formato.",
    )
    p_render.add_argument("projetos", nargs="+", help="arquivos de projeto (aceita curingas: *.vespera)")
    p_render.add_argument("-o", "--saida", help="arquivo de saída (.png, .tif, .pdf, .svg); só com um projeto")
    p_render.add_argument("-f", "--formato", choices=["png", "tif", "pdf", "svg"], default="pdf",
                          help="formato quando não há -o (padrão: pdf)")
    p_render.add_argument("-p", "--pasta", help="pasta de saída quando não há -o (padrão: a do projeto)")
    p_render.add_argument("--dpi", type=float, help="resolução (padrão: 300 para PNG, 600 para TIFF)")

    p_info = sub.add_parser("info", help="mostra o resumo de um projeto")
    p_info.add_argument("projeto")
    p_info.add_argument("--json", action="store_true", help="saída em JSON (para scripts)")

    sub.add_parser("versao", help="mostra a versão instalada")

    p_drx = sub.add_parser("drx", help="difração de raios X: converter para o MAUD, gráfico, fases do CIF")
    sub_drx = p_drx.add_subparsers(dest="acao_drx", metavar="ação")
    p_conv = sub_drx.add_parser("converter", help="grava só 2θ e intensidade (ponto decimal), pronto para o MAUD")
    p_conv.add_argument("arquivos", nargs="+", help="difratogramas (.RAW, .txt, .xrdml, .xy, .csv; aceita curingas)")
    p_conv.add_argument("-p", "--pasta", help="pasta de saída (padrão: a de cada arquivo)")
    p_graf = sub_drx.add_parser("grafico", help="difratogramas empilhados com as fases marcadas")
    p_graf.add_argument("arquivos", nargs="+", help="difratogramas (aceita curingas)")
    p_graf.add_argument("--cif", nargs="*", default=[], help="arquivos CIF das fases a marcar")
    p_graf.add_argument("-o", "--saida", help="figura (.pdf, .png, .tif, .svg); padrão: difratograma.pdf")
    p_graf.add_argument("--projeto", help="também grava o projeto .vespera (para continuar no aplicativo)")
    p_graf.add_argument("--titulo", default="", help="título do gráfico")
    p_graf.add_argument("--sem-hkl", action="store_true", help="não escreve os índices (hkl)")
    p_graf.add_argument("--sem-empilhar", action="store_true", help="curvas sobrepostas em vez de empilhadas")
    p_graf.add_argument("--dpi", type=float)
    p_dinfo = sub_drx.add_parser("info", help="resumo de um difratograma (formato, faixa, passo, radiação)")
    p_dinfo.add_argument("arquivos", nargs="+")
    p_dinfo.add_argument("--json", action="store_true")
    p_fases = sub_drx.add_parser("fases", help="reflexões calculadas de uma fase (CIF): 2θ, d, hkl, intensidade")
    p_fases.add_argument("cif")
    p_fases.add_argument("--lambda", dest="comprimento_onda", type=float, default=1.5406,
                         help="comprimento de onda em Å (padrão: 1.5406, Cu Kα1)")
    p_fases.add_argument("--faixa", nargs=2, type=float, default=[10.0, 90.0], metavar=("MIN", "MAX"))
    p_fases.add_argument("--json", action="store_true")

    p_sug = sub.add_parser("sugerir", help="diz o que um arquivo parece ser e monta o gráfico sugerido")
    p_sug.add_argument("arquivos", nargs="+", help="planilha (.xlsx, .csv, .txt), difratograma ou CIF")
    p_sug.add_argument("--acao", help="monta esta ação (ex.: barras, linhas, dispersao, boxplot); padrão: só listar")
    p_sug.add_argument("-o", "--saida", help="figura de saída (.pdf, .png, .tif, .svg) ao usar --acao")
    p_sug.add_argument("--projeto", help="também grava o projeto (.vespera) ao usar --acao")
    p_sug.add_argument("--json", action="store_true")
    return parser


def _cmd_sugerir(args) -> int:
    from vespera.core.sugestao import analisar_arquivos, montar_projeto

    analise = analisar_arquivos(_expandir(args.arquivos))
    if not args.acao:
        if args.json:
            print(json.dumps({"tipo": analise.tipo, "descricao": analise.descricao, "erro": analise.erro,
                              "acoes": [{"id": a.id, "titulo": a.titulo, "detalhe": a.detalhe} for a in analise.acoes]},
                             ensure_ascii=False, indent=2))
        else:
            print(analise.descricao)
            for i, a in enumerate(analise.acoes):
                print(f"  {a.id:<12} {a.titulo}{'  (recomendado)' if i == 0 else ''}")
            if analise.erro:
                print(f"Aviso: {analise.erro}", file=sys.stderr)
        return 0 if analise.acoes else 1
    if args.acao.startswith("drx"):
        print("Para difratogramas use `vespera drx grafico` ou `vespera drx converter`.", file=sys.stderr)
        return 2
    try:
        proj = montar_projeto(analise, args.acao)
    except (ValueError, KeyError, IndexError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1
    if args.projeto:
        print(f"Projeto: {proj.salvar(args.projeto)}")
    saida = args.saida or (None if args.projeto else f"{analise.nome}_{args.acao}.pdf")
    if saida:
        print(f"Figura: {proj.exportar(saida)}")
    return 0


def _cmd_render(args) -> int:
    from vespera.core.projeto import Projeto

    projetos = _expandir(args.projetos)
    if not projetos:
        print("Nenhum projeto encontrado.", file=sys.stderr)
        return 1
    if args.saida and len(projetos) > 1:
        print("Use -o com um único projeto; para vários, use --formato e --pasta.", file=sys.stderr)
        return 2

    falhas = 0
    for caminho in projetos:
        try:
            proj = Projeto.abrir(caminho)
            if args.saida:
                destino = args.saida
            else:
                pasta = args.pasta or os.path.dirname(os.path.abspath(caminho))
                os.makedirs(pasta, exist_ok=True)
                base = os.path.splitext(os.path.basename(caminho))[0]
                destino = os.path.join(pasta, f"{base}.{args.formato}")
            proj.exportar(destino, dpi=args.dpi)
            print(f"{caminho} -> {destino}")
        except (OSError, ValueError, KeyError) as e:
            falhas += 1
            print(f"ERRO em {caminho}: {e}", file=sys.stderr)
    return 1 if falhas else 0


def _cmd_info(args) -> int:
    from vespera.core.projeto import Projeto

    try:
        resumo = Projeto.abrir(args.projeto).resumo()
    except (OSError, ValueError) as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(resumo, ensure_ascii=False, indent=2))
    else:
        print(f"Projeto:       {resumo['nome']}")
        print(f"Tipo:          {resumo['tipo']}")
        print(f"Título:        {resumo['titulo_grafico'] or '(sem título)'}")
        print(f"Linhas:        {resumo['linhas']} (identificador: {resumo['identificador']})")
        print(f"Séries:        {', '.join(resumo['series'])}")
        print(f"Limites de Y:  {resumo['limites_y'][0]} a {resumo['limites_y'][1]}")
    return 0


def _cmd_drx(args) -> int:
    from vespera.core import drx

    acao = args.acao_drx
    if acao is None:
        _criar_parser().parse_args(["drx", "--help"])
        return 0
    if acao == "converter":
        arquivos = _expandir(args.arquivos)
        falhas = 0
        for origem, destino, erro in drx.converter_para_maud(arquivos, args.pasta):
            if erro:
                falhas += 1
                print(f"ERRO em {origem}: {erro}", file=sys.stderr)
            else:
                print(f"{origem} -> {destino}")
        return 1 if falhas or not arquivos else 0
    if acao == "info":
        resumos = []
        for caminho in _expandir(args.arquivos):
            try:
                resumos.append(drx.ler_difratograma(caminho).resumo())
            except (OSError, ValueError) as e:
                print(f"ERRO em {caminho}: {e}", file=sys.stderr)
                return 1
        if args.json:
            print(json.dumps(resumos if len(resumos) > 1 else resumos[0], ensure_ascii=False, indent=2))
        else:
            for r in resumos:
                extras = " · ".join(f"{k} {r[k]}" for k in ("alvo", "kV", "mA") if k in r)
                print(f"{r['nome']}: {r['formato'] if 'formato' in r else ''} · {r['pontos']} pontos · "
                      f"2θ {r['2theta_inicial']}–{r['2theta_final']}° (passo {r['passo']}) · "
                      f"λ {r['comprimento_onda']} Å" + (f" · {extras}" if extras else ""))
        return 0
    if acao == "fases":
        try:
            fase = drx.Fase.abrir(args.cif)
        except (OSError, ValueError) as e:
            print(f"ERRO: {e}", file=sys.stderr)
            return 1
        refl = fase.reflexoes(args.comprimento_onda, *args.faixa)
        if args.json:
            print(json.dumps({**fase.resumo(), "reflexoes": [
                {"2theta": round(r.dois_theta, 4), "d": round(r.d, 5), "hkl": list(r.hkl),
                 "intensidade": round(r.intensidade, 2), "multiplicidade": r.multiplicidade} for r in refl]},
                ensure_ascii=False, indent=2))
            return 0
        a, b, c, al, be, ga = fase.celula
        print(f"{fase.nome}  {fase.grupo_espacial}  a={a:g} b={b:g} c={c:g} Å  α={al:g} β={be:g} γ={ga:g}°")
        for aviso in fase.avisos:
            print(f"aviso: {aviso}")
        print(f"{'2θ (°)':>9} {'d (Å)':>8}  {'hkl':<10} {'I (%)':>6}  mult.")
        for r in refl:
            print(f"{r.dois_theta:9.3f} {r.d:8.4f}  {r.rotulo:<10} {r.intensidade:6.1f}  {r.multiplicidade}")
        return 0
    # grafico
    from vespera.core.projeto import Projeto

    difs = []
    for caminho in _expandir(args.arquivos):
        try:
            difs.append(drx.ler_difratograma(caminho))
        except (OSError, ValueError) as e:
            print(f"ERRO em {caminho}: {e}", file=sys.stderr)
            return 1
    fases = []
    for caminho in _expandir(args.cif):
        try:
            fases.append(drx.Fase.abrir(caminho).para_dict())
        except (OSError, ValueError) as e:
            print(f"ERRO em {caminho}: {e}", file=sys.stderr)
            return 1
    if not difs:
        print("Nenhum difratograma encontrado.", file=sys.stderr)
        return 1
    config = {"drx_fases": fases, "drx_comprimento_onda": difs[0].comprimento_onda,
              "drx_mostrar_hkl": not args.sem_hkl, "drx_empilhar": not args.sem_empilhar}
    proj = Projeto(tipo="drx", dados=drx.dataframe_de_difratogramas(difs), nome="Difratogramas",
                   titulo_dia="Difratogramas", titulo_grafico=args.titulo, config=config)
    destino = args.saida or "difratograma.pdf"
    proj.exportar(destino, dpi=args.dpi)
    print(f"Figura: {destino}")
    if args.projeto:
        proj.salvar(args.projeto)
        print(f"Projeto: {args.projeto}")
    return 0


def _cmd_versao(_args) -> int:
    from vespera.core.updater import ler_versao_local

    info = ler_versao_local()
    status = f" ({info['status']})" if info.get("status") else ""
    print(f"Vespera Sci {info.get('version', '0.0.0')}{status}")
    return 0


def _saida_utf8():
    """Acentos corretos quando a saída vai para um pipe ou arquivo (no console o Python já usa Unicode)."""
    for fluxo in (sys.stdout, sys.stderr):
        if fluxo is not None and not fluxo.isatty() and hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    # Sem comando: abre o aplicativo (com o projeto, se um arquivo foi passado), como `qgis arquivo.qgz`
    if not argv or (argv[0] not in COMANDOS and not argv[0].startswith("-")):
        if len(argv) > 1:
            print("Uso: vespera [projeto.vespera] | vespera <comando> ... (veja vespera --help)", file=sys.stderr)
            return 2
        from vespera.gui.app import executar

        return executar(argv[0] if argv else None)

    _saida_utf8()
    args = _criar_parser().parse_args(argv)
    if args.comando is None:
        _criar_parser().print_help()
        return 0
    comandos = {"render": _cmd_render, "info": _cmd_info, "versao": _cmd_versao, "drx": _cmd_drx,
                "sugerir": _cmd_sugerir}
    return comandos[args.comando](args)


if __name__ == "__main__":
    sys.exit(main())
