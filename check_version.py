#!/usr/bin/env python
"""Checagem de fonte unica de versao (Fase 1 do PLANO-REESTRUTURACAO).

Fonte unica: `pyproject.toml` (campo `version`). Daqui derivam:
  - `_version.py`   (gerado por `python check_version.py --gen`)
  - `APP_VERSION`   (main.py importa de `_version.py`, nunca digitado)
Esta checagem FALHA (exit 1) se divergirem:
  1. pyproject.toml  x  _version.py
  2. main.py precisa importar APP_VERSION de _version (sem literal digitado)
  3. pyproject.toml  x  ultima entrada do CHANGELOG.md
  4. requirements.txt  x  dependencia flet do pyproject (tem de ser `==`)
  5. README.md nao pode ter contagem de testes digitada a mao

Uso:
  python check_version.py          # confere (exit 0 = ok, 1 = divergencia)
  python check_version.py --gen    # regrava _version.py a partir do pyproject
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEMVER = r"\d+\.\d+\.\d+"


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def pyproject_version() -> str:
    m = re.search(rf'^version\s*=\s*"({SEMVER})"\s*$', _read("pyproject.toml"), re.M)
    if not m:
        raise SystemExit("ERRO: `version = \"X.Y.Z\"` nao encontrado no pyproject.toml")
    return m.group(1)


def pyproject_flet_pin() -> str | None:
    m = re.search(r'"(flet[^"]*)"', _read("pyproject.toml"))
    return m.group(1) if m else None


def generated_version() -> str | None:
    p = ROOT / "_version.py"
    if not p.exists():
        return None
    m = re.search(rf'^__version__\s*=\s*"({SEMVER})"', p.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else None


def changelog_version() -> str | None:
    m = re.search(rf"^## \[({SEMVER})\]", _read("CHANGELOG.md"), re.M)
    return m.group(1) if m else None


def gen() -> None:
    v = pyproject_version()
    (ROOT / "_version.py").write_text(
        "# GERADO por `python check_version.py --gen` a partir do pyproject.toml.\n"
        "# NAO editar a mao: bump de versao e feito SEMPRE no pyproject.toml primeiro.\n"
        f'__version__ = "{v}"\n',
        encoding="utf-8", newline="\n",
    )
    print(f"_version.py gerado: {v}")


def check() -> list[str]:
    erros: list[str] = []
    pv = pyproject_version()

    gv = generated_version()
    if gv is None:
        erros.append("_version.py ausente ou ilegivel (rode: python check_version.py --gen)")
    elif gv != pv:
        erros.append(f"_version.py ({gv}) != pyproject.toml ({pv}) (rode: python check_version.py --gen)")

    main_src = _read("main.py")
    if not re.search(r"^\s*from _version import __version__ as APP_VERSION\s*$", main_src, re.M):
        erros.append("main.py nao importa APP_VERSION de _version")
    if re.search(rf'^APP_VERSION\s*=\s*"{SEMVER}"', main_src, re.M):
        erros.append("main.py tem APP_VERSION digitado a mao (deve vir de _version.py)")

    cv = changelog_version()
    if cv is None:
        erros.append("CHANGELOG.md: nenhuma entrada '## [X.Y.Z]' encontrada")
    elif cv != pv:
        erros.append(f"CHANGELOG.md (ultima entrada {cv}) != pyproject.toml ({pv})")

    pin = pyproject_flet_pin()
    req = [l.strip() for l in _read("requirements.txt").splitlines()
           if l.strip() and not l.strip().startswith("#")]
    req_flet = next((l for l in req if l.lower().startswith("flet")), None)
    if pin is None or "==" not in pin:
        erros.append(f"pyproject.toml: flet nao esta travado com == (achei: {pin!r})")
    if req_flet is None:
        erros.append("requirements.txt: sem dependencia flet")
    elif "==" not in req_flet:
        erros.append(f"requirements.txt: flet solto ({req_flet!r}); deve ser == travado")
    elif pin and req_flet != pin:
        erros.append(f"requirements.txt ({req_flet}) != pyproject.toml ({pin})")

    for m in re.finditer(r"(?<![\w.])\d+\s+testes\b", _read("README.md")):
        erros.append(f"README.md: contagem de testes digitada a mao ({m.group(0)!r}); "
                     "use texto sem numero")
    return erros


if __name__ == "__main__":
    if "--gen" in sys.argv[1:]:
        gen()
        sys.exit(0)
    problemas = check()
    if problemas:
        print("check_version: FALHOU")
        for p in problemas:
            print(f"  - {p}")
        sys.exit(1)
    print(f"check_version: OK (versao {pyproject_version()})")
