"""
Linha de comando do Vespera Sci.

    vespera                                 abre o aplicativo
    vespera projeto.vespera                 abre o aplicativo já com o projeto
    vespera render projeto.vespera -o figura.pdf
    vespera render *.vespera --formato png --pasta figuras/
    vespera info projeto.vespera [--json]
    vespera versao

Fora do executável: python -m vespera ... (ou o comando `vespera`, após pip install -e .).
No Windows instalado: vespera.exe (console), ao lado do VesperaSci.exe.
"""

import argparse
import glob
import json
import os
import sys

COMANDOS = ("render", "info", "versao")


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
    return parser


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
    return {"render": _cmd_render, "info": _cmd_info, "versao": _cmd_versao}[args.comando](args)


if __name__ == "__main__":
    sys.exit(main())
