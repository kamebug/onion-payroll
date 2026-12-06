#!/usr/bin/env python
"""Comparador de INTERFACE: baseline (git) x main.py atual — Fase 6.

Carrega o main.py do commit `--base` e o main.py atual, ambos com o Flet FALSO
do test_render.py, constroi cada aba nos MESMOS cenarios e compara a arvore
de controles inteira (tipo, todas as propriedades, filhos, textos, cores,
tamanhos). Callbacks sao comparados por nome/constantes (nao por identidade).

Tambem compara as constantes de cor, `scaled()` em varias escalas e os helpers
card/divider/yen/section_header.

Uso:  python tools/comparar_ui.py --base <commit>      (exit 0 = equivalentes)
"""
import argparse
import copy
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import test_render as T  # instala o Flet falso e importa o main.py ATUAL como T.M

NOVO = T.M


def carregar_baseline(ref: str):
    src = subprocess.run(["git", "show", f"{ref}:main.py"], cwd=ROOT,
                         capture_output=True, check=True).stdout.decode("utf-8")
    mod = types.ModuleType("main_baseline")
    mod.__file__ = "main_baseline.py"
    sys.modules["main_baseline"] = mod
    exec(compile(src.replace("\r\n", "\n"), "main_baseline.py", "exec"), mod.__dict__)
    return mod


def _fn(f):
    c = f.__code__
    consts = tuple(x for x in c.co_consts if isinstance(x, (str, int, float, bool, type(None))))
    return ("fn", f.__name__, c.co_names, consts, c.co_argcount)


def dump(o, vistos=None):
    vistos = vistos if vistos is not None else set()
    if isinstance(o, (str, int, float, bool, type(None), bytes)):
        return o
    if isinstance(o, (list, tuple)):
        return [dump(x, vistos) for x in o]
    if isinstance(o, dict):
        return {str(k): dump(v, vistos) for k, v in sorted(o.items(), key=lambda kv: str(kv[0]))}
    if isinstance(o, (types.FunctionType, types.MethodType)):
        return _fn(getattr(o, "__func__", o))
    if isinstance(o, T.FakeControl) or isinstance(type(o), T._Meta):
        if id(o) in vistos:
            return ("ciclo", type(o).__name__)
        vistos = vistos | {id(o)}
        return (type(o).__name__, dump(dict(vars(o)), vistos))
    if isinstance(type(o), type) and type(o).__name__ == "MagicMock":
        return "<mock>"
    if isinstance(o, type):
        return ("tipo", o.__name__)
    return ("obj", type(o).__name__, repr(o))


def primeira_diferenca(a, b, caminho="raiz"):
    if type(a) != type(b):
        return f"{caminho}: tipo {type(a).__name__} != {type(b).__name__}"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{caminho}.{k}: presente so de um lado"
            d = primeira_diferenca(a[k], b[k], f"{caminho}.{k}")
            if d:
                return d
        return None
    if isinstance(a, (list, tuple)):
        if len(a) != len(b):
            return f"{caminho}: tamanho {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = primeira_diferenca(x, y, f"{caminho}[{i}]")
            if d:
                return d
        return None
    return None if a == b else f"{caminho}: {a!r} != {b!r}"


def preparar(mod, state, cache):
    mod._mem_cache.clear()
    mod._mem_cache.update(copy.deepcopy(cache))
    return copy.deepcopy(state)


CENARIOS = []


def montar_cenarios():
    cen = [("completo", dict(), False), ("vazio", dict(), True)]
    for ciclo in ("4x2", "5x2", "alternating", "alternating_monthly"):
        for turno in ("night", "day"):
            cen.append((f"{ciclo}/{turno}", dict(cycle_type=ciclo, shift_type=turno,
                                                 shift_anchor_date="2026-01-05"), False))
    cen += [("pin", dict(pin_enabled=True), False), ("sem-pin", dict(pin_enabled=False), False),
            ("avancado", dict(use_leader_addon=True, break_periods_enabled=True,
                              break_periods_detailed=[{"start": "00:00", "end": "00:30"}],
                              kyujitsu_rate_mode="1.25", night_interval_minutes=15,
                              round_mode="half_up", wage_round_mode="down"), False)]
    return cen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    a = ap.parse_args()
    base = carregar_baseline(a.base)
    erros = []

    # 1. constantes de cor / escala / helpers
    cores = [k for k, v in vars(base).items() if k.isupper() and isinstance(v, str) and v.startswith("#")]
    for k in cores:
        if getattr(NOVO, k, None) != getattr(base, k):
            erros.append(f"constante {k}: {getattr(NOVO, k, None)!r} != {getattr(base, k)!r}")
    print(f"[1/4] CORES:    {len(cores)} constantes de cor comparadas")

    # 2. escala
    for esc in (1.0, 1.4, 1.8):
        base.SCALE = esc
        sc = getattr(NOVO, "set_scale", None)
        if sc is None:
            NOVO.SCALE = esc
        else:
            sc(esc)
        for v in (1, 7, 9, 10, 13, 16, 22, 100):
            if base.scaled(v) != NOVO.scaled(v):
                erros.append(f"scaled({v}) com escala {esc}: {base.scaled(v)} != {NOVO.scaled(v)}")
    base.SCALE = 1.0
    NOVO.set_scale(1.0) if hasattr(NOVO, "set_scale") else setattr(NOVO, "SCALE", 1.0)
    print("[2/4] ESCALA:   scaled() igual em 3 escalas x 8 valores")

    # 3. helpers de layout
    n = 0
    for esc in (1.0, 1.8):
        base.SCALE = esc
        NOVO.set_scale(esc) if hasattr(NOVO, "set_scale") else setattr(NOVO, "SCALE", esc)
        for chamada in (lambda m: m.card(T.FakeControl("x")), lambda m: m.card(T.FakeControl("x"), 4, 2),
                        lambda m: m.divider(), lambda m: m.yen(123456), lambda m: m.yen(0),
                        lambda m: m.section_header("Titulo")):
            n += 1
            d = primeira_diferenca(dump(chamada(base)), dump(chamada(NOVO)))
            if d:
                erros.append(f"helper: {d}")
    base.SCALE = 1.0
    NOVO.set_scale(1.0) if hasattr(NOVO, "set_scale") else setattr(NOVO, "SCALE", 1.0)
    print(f"[3/4] HELPERS:  {n} chamadas comparadas")

    # 4. abas inteiras
    total = 0
    for nome_cen, cfg, vazio in montar_cenarios():
        for esc in (1.0, 1.8):
            T.M  # noqa
            estado = T.montar_estado(vazio=vazio, **cfg)      # preenche o cache do main ATUAL
            cache = copy.deepcopy(NOVO._mem_cache)
            for nome_aba, fn in T.ABAS:
                for mod in (base, NOVO):
                    mod.SCALE = esc
                NOVO.set_scale(esc) if hasattr(NOVO, "set_scale") else None
                res = []
                for mod in (base, NOVO):
                    st = preparar(mod, estado, cache)
                    res.append(dump(getattr(mod, fn)(T.pagina_falsa(), st, T.MagicMock())))
                total += 1
                d = primeira_diferenca(res[0], res[1])
                if d:
                    erros.append(f"aba {nome_aba} / cenario {nome_cen} / escala {esc}: {d}")
    NOVO.set_scale(1.0) if hasattr(NOVO, "set_scale") else None
    print(f"[4/4] ABAS:     {total} construcoes comparadas (6 abas x cenarios x 2 escalas)")

    print()
    if erros:
        print(f"COMPARACAO: REPROVADA ({len(erros)} divergencia(s))")
        for e in erros[:20]:
            print("  -", e)
        return 1
    print("COMPARACAO: APROVADA - baseline e novo geram a mesma interface")
    return 0


if __name__ == "__main__":
    sys.exit(main())
