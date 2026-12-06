#!/usr/bin/env python
"""Portao automatico de qualidade (Fase 2 do PLANO-REESTRUTURACAO).

Mesmos checks no CI (.github/workflows/test.yml) e no deploy.ps1:
  1. Testes de test_main.py, CONFERINDO a contagem executada contra
     `tests_esperados.txt` ("OK" com teste faltando e falha, nao sucesso).
     Testes pulados (skip) tambem reprovam.
  2. check_version.py (fonte unica de versao, Fase 1).
  3. Compilacao de todos os .py da raiz (pega erro de sintaxe).
  4. test_render.py, SE existir (Fase 4). Antes disso o passo e ignorado
     e ativa sozinho quando o arquivo entrar no repo.

Uso:  python run_checks.py     (exit 0 = tudo verde, 1 = reprovado)

Ao ADICIONAR ou REMOVER testes, atualize `tests_esperados.txt` no mesmo
commit. Remover teste do conjunto-ouro exige a aprovacao descrita em
docs-internos/CONJUNTO_OURO.md.
"""
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)  # test_main.py abre "main.py" por caminho relativo
sys.path.insert(0, str(ROOT))


def _titulo(txt: str) -> None:
    print(f"\n=== {txt} ===", flush=True)


def passo_testes() -> list[str]:
    _titulo("1/4 Testes (test_main.py)")
    try:
        esperado = int((ROOT / "tests_esperados.txt").read_text(encoding="utf-8").strip())
    except (OSError, ValueError) as e:
        return [f"tests_esperados.txt ausente ou invalido: {e}"]

    import test_main
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_main)
    encontrados = suite.countTestCases()
    res = unittest.TextTestRunner(verbosity=1).run(suite)

    erros: list[str] = []
    if not res.wasSuccessful():
        erros.append(f"testes falharam: {len(res.failures)} falha(s), {len(res.errors)} erro(s)")
    if res.skipped:
        erros.append(f"{len(res.skipped)} teste(s) pulado(s) — skip nao e permitido")
    if res.testsRun != esperado:
        erros.append(
            f"contagem de testes executados = {res.testsRun}, esperado = {esperado} "
            f"(tests_esperados.txt). Se adicionou/removeu teste de proposito, "
            f"atualize o arquivo no mesmo commit."
        )
    elif encontrados != res.testsRun:
        erros.append(f"carregados ({encontrados}) != executados ({res.testsRun})")
    else:
        print(f"contagem confere: {res.testsRun} == {esperado}")
    return erros


def passo_versao() -> list[str]:
    _titulo("2/4 check_version.py")
    import check_version
    erros = check_version.check()
    if not erros:
        print(f"OK (versao {check_version.pyproject_version()})")
    return erros


def passo_compilar() -> list[str]:
    _titulo("3/4 Compilacao dos .py da raiz")
    erros: list[str] = []
    for p in sorted(ROOT.glob("*.py")):
        try:
            compile(p.read_text(encoding="utf-8"), str(p.name), "exec")
            print(f"  ok  {p.name}")
        except SyntaxError as e:
            erros.append(f"{p.name}: erro de sintaxe na linha {e.lineno}: {e.msg}")
    return erros


def passo_render() -> list[str]:
    _titulo("4/4 Teste de renderizacao (test_render.py)")
    if not (ROOT / "test_render.py").exists():
        print("ignorado: test_render.py ainda nao existe (entra na Fase 4)")
        return []
    r = subprocess.run([sys.executable, "test_render.py"], cwd=ROOT)
    return [] if r.returncode == 0 else ["test_render.py falhou"]


def main() -> int:
    falhas: dict[str, list[str]] = {}
    for nome, fn in (("testes", passo_testes), ("versao", passo_versao),
                     ("compilacao", passo_compilar), ("render", passo_render)):
        erros = fn()
        if erros:
            falhas[nome] = erros
    print()
    if falhas:
        print("run_checks: REPROVADO")
        for nome, erros in falhas.items():
            for e in erros:
                print(f"  [{nome}] {e}")
        return 1
    print("run_checks: APROVADO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
