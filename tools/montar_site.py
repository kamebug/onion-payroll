#!/usr/bin/env python
"""Monta o site publicavel do Onion Payroll (Fase 9 do PLANO-REESTRUTURACAO).

Reproduz o que o deploy.ps1 faz em maquina local, mas sem caminho gravado,
sem prompt e sem editar arquivo do repositorio:

  1. copia o codigo para uma pasta limpa (build_src) -- TODO .py de producao
     da raiz, sem lista fixa (arquivo novo nao e mais esquecido em silencio);
  2. grava o BUILD_ID so na COPIA do main.py (substituicao exata, que falha
     alto se a linha nao existir ou existir duas vezes);
  3. roda `flet build web --base-url /onion-payroll`;
  4. copia as paginas extras (feedback, compartilhar, imagens, feriados);
  5. injeta no index.html o cabecalho (anti-cache, theme-color, Google
     Analytics so com consentimento, banner de instalacao, splash) e o corpo
     (tela de carregamento) a partir de site/*.html, liberando o zoom;
  6. confere o resultado: cada injecao aconteceu uma vez, as imagens
     referenciadas existem, o BUILD_ID esta dentro do app.zip.

Uso:
  python tools/montar_site.py --out SAIDA --build-id 2612071230
  python tools/montar_site.py --out SAIDA --build-id 2612071230 --web-dir build/web
      (--web-dir reaproveita um build do Flet ja pronto e pula o passo 3)

Codigo de saida: 0 = site montado e conferido; 1 = falhou (mensagem clara).
"""
import argparse
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE_URL = "/onion-payroll"
LIMITE_APP_ZIP_MB = 90

# Arquivos .py da raiz que NAO vao para o app publicado.
EXCLUIR_PY = {"run_checks.py", "check_version.py"}
EXTRAS = ["feedback.html", "compartilhar.html", "qr-app.png", "logo-loading.gif",
          "holidays.json", "feriados-empresa.csv"]
RE_BUILD_ID = re.compile(r'^BUILD_ID\s*=\s*"[0-9]*".*$', re.MULTILINE)


class ErroMontagem(Exception):
    pass


def modulos_de_producao(raiz: Path = RAIZ) -> list[str]:
    """Todo .py da raiz, menos testes e ferramentas do portao."""
    return sorted(p.name for p in raiz.glob("*.py")
                  if not p.name.startswith("test_") and p.name not in EXCLUIR_PY)


def gravar_build_id(texto_main: str, build_id: str) -> str:
    if not re.fullmatch(r"[0-9]{10}", build_id):
        raise ErroMontagem(f"BUILD_ID invalido: {build_id!r} (esperado yyMMddHHmm)")
    achados = RE_BUILD_ID.findall(texto_main)
    if len(achados) != 1:
        raise ErroMontagem(f"main.py: esperava exatamente 1 linha BUILD_ID, achei {len(achados)}")
    nova = f'BUILD_ID       = "{build_id}"   # gravado pelo build de CI (tools/montar_site.py)'
    return RE_BUILD_ID.sub(lambda _: nova, texto_main)


def preparar_build_src(raiz: Path, destino: Path, build_id: str) -> None:
    # assets/icon.png e a fonte de TODOS os icones, do favicon e do splash que o Flet
    # gera; sem ele o build sai com os icones padrao do Flet, em silencio.
    if not (raiz / "assets" / "icon.png").exists():
        raise ErroMontagem("assets/icon.png ausente (e a fonte dos icones do app)")
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    for nome in modulos_de_producao(raiz):
        shutil.copy2(raiz / nome, destino / nome)
    main = destino / "main.py"
    texto = main.read_text(encoding="utf-8")
    main.write_text(gravar_build_id(texto, build_id), encoding="utf-8", newline="")
    for nome in ("requirements.txt", "pyproject.toml"):
        shutil.copy2(raiz / nome, destino / nome)
    shutil.copytree(raiz / "assets", destino / "assets")


def injetar_html(html: str, head: str, body: str) -> str:
    """Mesmas substituicoes do deploy.ps1, mas falhando alto se alguma nao ocorrer."""
    html = re.sub(r'<meta\s+name="theme-color"[^>]*>\s*', "", html)
    if html.count("</head>") != 1:
        raise ErroMontagem(f"index.html: esperava 1 </head>, achei {html.count('</head>')}")
    html = html.replace("</head>", head.rstrip("\n") + "\n</head>")
    if html.count("<body>") != 1:
        raise ErroMontagem(f"index.html: esperava 1 <body>, achei {html.count('<body>')}")
    html = html.replace("<body>", "<body>\n" + body.rstrip("\n"))
    html = re.sub(r",\s*maximum-scale=1\.0,\s*user-scalable=no", "", html)
    if "user-scalable=no" in html:
        raise ErroMontagem("index.html: o viewport ainda bloqueia o zoom (formato do Flet mudou?)")
    return html


def conferir_site(out: Path, build_id: str) -> list[str]:
    """Verificacoes do resultado. Devolve a lista de problemas (vazia = ok)."""
    erros: list[str] = []
    idx = out / "index.html"
    if not idx.exists():
        return ["index.html ausente"]
    html = idx.read_text(encoding="utf-8-sig")
    exigencias = {
        'id="onion-splash"': 1,
        "banner.id = 'onion-install-banner'": 2,   # Android/desktop e iOS
        "googletagmanager.com/gtag/js": 1,
        "var CHAVE = 'flutter.onion_analytics_consent';": 1,
        'name="theme-color"': 1,
    }
    for trecho, qtd in exigencias.items():
        n = html.count(trecho)
        if n != qtd:
            erros.append(f"index.html: {trecho!r} aparece {n}x (esperado {qtd}x)")
    if re.search(r'<script[^>]*src="https://www\.googletagmanager', html):
        erros.append("index.html: tag estatica do Google Analytics (deve carregar so com consentimento)")
    # imagens/arquivos locais citados nos trechos injetados
    for ref in sorted(set(re.findall(r'(?:src|href)="((?:icons/|logo-)[^"]+)"', html))):
        if not (out / ref).exists():
            erros.append(f"index.html referencia {ref}, que nao existe no site")
    for extra in EXTRAS:
        if not (out / extra).exists():
            erros.append(f"pagina extra ausente: {extra}")
    zip_path = out / "assets" / "app" / "app.zip"
    if not zip_path.exists():
        erros.append("assets/app/app.zip ausente")
    else:
        mb = zip_path.stat().st_size / 1048576
        if mb > LIMITE_APP_ZIP_MB:
            erros.append(f"app.zip com {mb:.1f} MB (limite {LIMITE_APP_ZIP_MB} MB)")
        try:
            with zipfile.ZipFile(zip_path) as z:
                nomes = set(z.namelist())
                for mod in modulos_de_producao():
                    if mod not in nomes:
                        erros.append(f"app.zip sem o modulo {mod}")
                if "main.py" in nomes:
                    texto = z.read("main.py").decode("utf-8")
                    if f'BUILD_ID       = "{build_id}"' not in texto:
                        erros.append("o main.py dentro do app.zip nao tem o BUILD_ID pedido")
        except zipfile.BadZipFile:
            erros.append("app.zip corrompido")
    return erros


def rodar_flet(flet: str, build_src: Path) -> Path:
    print(f"==> flet build web (em {build_src})", flush=True)
    # --yes: aceita instalar o Flutter SDK sem perguntar (na CI nao ha teclado);
    # stdin fechado: qualquer outra pergunta falha na hora em vez de travar.
    r = subprocess.run([flet, "build", "web", "--base-url", BASE_URL, "--yes"],
                       cwd=build_src, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise ErroMontagem("flet build web falhou")
    web = build_src / "build" / "web"
    if not web.exists():
        raise ErroMontagem("flet build web terminou sem gerar build/web")
    return web


def montar(out: Path, build_id: str, flet: str | None = None,
           web_dir: Path | None = None, raiz: Path = RAIZ) -> None:
    out = out.resolve()
    if out.exists():
        shutil.rmtree(out)
    if web_dir is None:
        flet = flet or shutil.which("flet")
        if not flet:
            raise ErroMontagem("comando `flet` nao encontrado (pip install -r requirements.txt)")
        build_src = out.parent / (out.name + "_src")
        preparar_build_src(raiz, build_src, build_id)
        web_dir = rodar_flet(flet, build_src)
    print(f"==> copiando {web_dir} -> {out}", flush=True)
    shutil.copytree(web_dir, out)
    for nome in EXTRAS:
        if not (raiz / nome).exists():
            raise ErroMontagem(f"pagina extra ausente na raiz do projeto: {nome}")
        shutil.copy2(raiz / nome, out / nome)
    head = (raiz / "site" / "head_injection.html").read_text(encoding="utf-8")
    body = (raiz / "site" / "body_injection.html").read_text(encoding="utf-8")
    idx = out / "index.html"
    html = idx.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    idx.write_text(injetar_html(html, head, body), encoding="utf-8", newline="\n")
    erros = conferir_site(out, build_id)
    if erros:
        raise ErroMontagem("conferencia do site reprovou:\n  - " + "\n  - ".join(erros))
    mb = sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1048576
    print(f"==> site montado e conferido: {out} ({mb:.1f} MB, BUILD_ID {build_id})")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--build-id", required=True)
    ap.add_argument("--flet", help="caminho do executavel flet (padrao: o do PATH)")
    ap.add_argument("--web-dir", type=Path, help="build do Flet ja pronto (pula o flet build)")
    a = ap.parse_args()
    try:
        montar(a.out, a.build_id, a.flet, a.web_dir)
    except ErroMontagem as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
