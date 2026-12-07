#!/usr/bin/env python
"""Compara o site montado pela CI com o docs/ publicado (Fase 9, passo 2).

Responde: "o artefato novo e equivalente ao que esta no ar?"

  ESTRUTURAL (reprova): arquivos que existem so de um lado, versao do app
  diferente, index.html diferente depois de normalizar BOM/quebra de linha.
  INFORMATIVO (so lista): arquivos com bytes diferentes (hash de build do
  Flutter, app.zip, service worker...) e diferencas dentro do app.zip nos
  modulos .py do projeto (essas REPROVAM: o codigo do app precisa ser igual,
  exceto a linha do BUILD_ID).

Uso: python tools/comparar_site.py --novo SITE_NOVO --base docs
Saida 0 = equivalente; 1 = diverge.
"""
import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

RE_BUILD_ID = re.compile(r'^BUILD_ID\s*=\s*"[0-9]*".*$', re.MULTILINE)


def _arquivos(raiz: Path) -> dict[str, Path]:
    return {p.relative_to(raiz).as_posix(): p for p in raiz.rglob("*")
            if p.is_file() and not any(parte.startswith(".") for parte in p.relative_to(raiz).parts)}


def _hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# O deploy.ps1 roda no PowerShell 5.1, que le o proprio arquivo como ANSI: o emoji
# do banner do iOS sai corrompido no docs/ (mojibake). O caminho novo (UTF-8)
# corrige isso; a comparacao desfaz a corrupcao para nao acusar so por ela.
MOJIBAKE = {"ðŸ“¤": "\U0001f4e4"}


def _norm_texto(p: Path) -> str:
    t = p.read_text(encoding="utf-8-sig").replace("\r\n", "\n").rstrip() + "\n"
    for ruim, bom in MOJIBAKE.items():
        t = t.replace(ruim, bom)
    return t


def _py_do_zip(p: Path) -> dict[str, str]:
    """Modulos .py do projeto (raiz do zip) normalizados, sem a linha do BUILD_ID."""
    out = {}
    with zipfile.ZipFile(p) as z:
        for nome in z.namelist():
            if nome.endswith(".py") and "/" not in nome:
                t = z.read(nome).decode("utf-8").replace("\r\n", "\n")
                out[nome] = RE_BUILD_ID.sub("BUILD_ID", t)
    return out


def comparar(novo: Path, base: Path, tolerar_versao: bool = False) -> tuple[list[str], list[str]]:
    erros: list[str] = []
    info: list[str] = []
    a, b = _arquivos(novo), _arquivos(base)
    for nome in sorted(set(a) - set(b)):
        erros.append(f"so no site novo: {nome}")
    for nome in sorted(set(b) - set(a)):
        erros.append(f"so no docs/ atual: {nome}")
    comuns = sorted(set(a) & set(b))

    if "version.json" in comuns:
        va = json.loads(a["version.json"].read_text(encoding="utf-8-sig"))
        vb = json.loads(b["version.json"].read_text(encoding="utf-8-sig"))
        if va.get("version") != vb.get("version"):
            msg = f"versao do app: novo={va.get('version')} base={vb.get('version')}"
            if tolerar_versao:
                info.append(msg + " (tolerado: docs/ ainda nao foi republicado)")
            else:
                erros.append(msg)
        else:
            info.append(f"versao do app igual: {va.get('version')}")

    if "index.html" in comuns and _norm_texto(a["index.html"]) != _norm_texto(b["index.html"]):
        erros.append("index.html difere (apos normalizar BOM e quebras de linha)")

    zn, zb = a.get("assets/app/app.zip"), b.get("assets/app/app.zip")
    if zn and zb:
        pn, pb = _py_do_zip(zn), _py_do_zip(zb)
        for mod in sorted(set(pn) | set(pb)):
            if tolerar_versao and mod == "_version.py":
                continue   # so carrega o numero da versao
            if pn.get(mod) != pb.get(mod):
                erros.append(f"app.zip: {mod} difere (fora a linha do BUILD_ID)")

    iguais = difs = 0
    difs_lista = []
    for nome in comuns:
        if _hash(a[nome]) == _hash(b[nome]):
            iguais += 1
        else:
            difs += 1
            difs_lista.append(nome)
    info.append(f"{iguais} arquivo(s) byte a byte iguais; {difs} com bytes diferentes (informativo)")
    for nome in difs_lista[:40]:
        info.append(f"  bytes diferentes: {nome}")
    if len(difs_lista) > 40:
        info.append(f"  ... e mais {len(difs_lista) - 40}")
    return erros, info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--novo", required=True, type=Path)
    ap.add_argument("--base", required=True, type=Path)
    ap.add_argument("--tolerar-versao", action="store_true",
                    help="versao diferente vira aviso (docs/ ainda na versao anterior)")
    a = ap.parse_args()
    erros, info = comparar(a.novo, a.base, a.tolerar_versao)
    print("\n".join(info))
    if erros:
        print("\nCOMPARACAO: DIVERGE")
        print("\n".join("  - " + e for e in erros))
        return 1
    print("\nCOMPARACAO: EQUIVALENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
