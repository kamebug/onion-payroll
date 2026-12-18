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
import re
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import test_render as T  # instala o Flet falso e importa o main.py ATUAL como T.M

NOVO = T.M


def carregar_baseline(ref: str):
    """Carrega o main.py do commit `ref` COM TODOS os módulos locais daquele commit
    (payroll_calc, ui_theme, tab_*.py, ...). Sem isso, o baseline importaria os
    módulos do disco (versão nova) e a comparação seria dele consigo mesmo."""
    import tempfile
    nomes = subprocess.run(["git", "ls-tree", "--name-only", ref], cwd=ROOT,
                           capture_output=True, check=True).stdout.decode().split()
    pys = [n for n in nomes if n.endswith(".py") and "/" not in n]
    tmp = Path(tempfile.mkdtemp(prefix="baseline_ui_"))
    for n in pys:
        dados = subprocess.run(["git", "show", f"{ref}:{n}"], cwd=ROOT,
                               capture_output=True, check=True).stdout
        (tmp / n).write_bytes(dados.replace(bytes([13, 10]), bytes([10])))
    locais = {Path(n).stem for n in pys}
    guardados = {k: sys.modules.pop(k) for k in list(sys.modules) if k in locais}
    sys.path.insert(0, str(tmp))
    try:
        src = (tmp / "main.py").read_text(encoding="utf-8")
        mod = types.ModuleType("main_baseline")
        mod.__file__ = str(tmp / "main.py")
        sys.modules["main_baseline"] = mod
        exec(compile(src, str(tmp / "main.py"), "exec"), mod.__dict__)
    finally:
        sys.path.remove(str(tmp))
        for k in list(sys.modules):          # descarta os módulos do baseline...
            if k in locais:
                del sys.modules[k]
        sys.modules.update(guardados)        # ...e devolve os módulos novos
    return mod


def _set_scale(mod, valor):
    """Ajusta a escala no lado certo: `set_scale` do ui_theme (Fase 6.0+) ou o
    global SCALE do main.py (commits anteriores à 6.0)."""
    if hasattr(mod, "set_scale"):
        mod.set_scale(valor)
    else:
        mod.SCALE = valor


def _tokens_de_tema():
    """Nomes de cor que o ui_theme.py (v2.66+) controla. Vazio em commits antigos."""
    try:
        import ui_theme
        # ACCENT_TEXT substituiu 'ACCENT' (que nunca foi token) em textos: não conta
        return set(getattr(ui_theme, "TOKENS_TEMA", ())) - {"ACCENT_TEXT"}
    except Exception:
        return set()


_HEX = re.compile(r"#[0-9a-fA-F]{6,8}")


def _fn(f):
    c = f.__code__
    consts = [x for x in c.co_consts if isinstance(x, (str, int, float, bool, type(None)))]
    # v2.66: uma cor que antes era literal ("#333333") e agora é um token de tema
    # (BORDER) vira nome GLOBAL em vez de constante. Para a comparação continuar
    # significando "mesmo comportamento", o token entra com o SEU VALOR no tema
    # escuro, e as constantes são comparadas sem ordem e sem diferenciar
    # maiúsculas/minúsculas em cores hexadecimais (que o Flet também não diferencia).
    tokens = _tokens_de_tema()
    g = getattr(f, "__globals__", {})
    for n in c.co_names:
        if n in tokens and isinstance(g.get(n), str):
            consts.append(g[n])
    consts = tuple(sorted(((x.lower() if isinstance(x, str) and _HEX.fullmatch(x) else x)
                           for x in consts), key=repr))
    # co_names fica de fora de proposito: dependencias injetadas por parametro
    # (Fase 6) viram variaveis livres/locais em vez de globais. O comportamento
    # delas e comparado pelo nivel 5 (handlers).
    return ("fn", f.__name__, consts, c.co_argcount)


def dump(o, vistos=None):
    vistos = vistos if vistos is not None else set()
    if isinstance(o, str):
        # cor hexadecimal: o Flet não diferencia maiúsculas de minúsculas
        if _HEX.fullmatch(o):
            return o.lower()
        # horários gerados na hora (ex.: exported_at do backup) não são diferença real
        return re.sub(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}", "<agora>", o)
    if isinstance(o, (int, float, bool, type(None), bytes)):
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


import asyncio
import inspect
import re


def _coletar_handlers(raiz):
    """(indice, atributo) de cada handler callable, em ordem determinística."""
    achados, vistos, ordem = [], set(), []

    def visita(o):
        if id(o) in vistos:
            return
        if isinstance(o, T.FakeControl):
            vistos.add(id(o))
            ordem.append(o)
            for k, v in sorted(vars(o).items()):
                visita(v)
        elif isinstance(o, (list, tuple)):
            for x in o:
                visita(x)
        elif isinstance(o, dict):
            for k in sorted(o, key=str):
                visita(o[k])
    visita(raiz)
    for i, c in enumerate(ordem):
        for k, v in sorted(vars(c).items()):
            if k.startswith("on_") and callable(v):
                achados.append((i, k))
    return achados, ordem


def _norm(txt):
    txt = re.sub(r"0x[0-9a-fA-F]+", "0x?", txt)
    return re.sub(r"id='[0-9]+'", "id='?'", txt)


def _disparar(h):
    ev = T.MagicMock()
    try:
        r = h(ev)
        if inspect.iscoroutine(r):
            r.close()
            r = "<coroutine>"
        return ("ok", r if isinstance(r, (str, int, float, bool, type(None))) else type(r).__name__)
    except Exception as e:                                    # noqa: BLE001
        return ("exc", type(e).__name__, str(e)[:120])


def _executar_handler(mod, fn, estado, cache, idx, attr):
    """Reconstrói a aba do zero, dispara UM handler e, em seguida, os handlers dos
    diálogos/overlays que ele abriu (até 2 níveis). Devolve tudo que foi observado."""
    st = preparar(mod, estado, cache)
    page = T.pagina_falsa()
    # Espiona o storage: cada chamada (nome + argumentos) entra na comparação.
    chamadas, originais = [], {}
    for nome_f in ("save_json", "load_json", "remove_storage"):
        if hasattr(mod, nome_f):
            originais[nome_f] = getattr(mod, nome_f)

            def espiao(*a, _n=nome_f, **k):
                chamadas.append((_n, dump(a[1:]), dump(k)))
                return originais[_n](*a, **k)
            setattr(mod, nome_f, espiao)
    try:
        return _executar_handler_espiado(mod, fn, st, page, idx, attr, chamadas)
    finally:
        for nome_f, f in originais.items():
            setattr(mod, nome_f, f)


def _executar_handler_espiado(mod, fn, st, page, idx, attr, chamadas):
    raiz = getattr(mod, fn)(page, st, T.MagicMock())
    _, ordem = _coletar_handlers(raiz)
    resultados = [_disparar(getattr(ordem[idx], attr))]
    aberto = dump(page.overlay)     # overlay logo após o clique (antes de fechar)
    disparados = set()
    for _nivel in range(2):
        pendentes = []
        for item in list(page.overlay):
            hs, ctrls = _coletar_handlers(item)
            for i, at in hs:
                chave = (id(ctrls[i]), at)
                if chave not in disparados:
                    disparados.add(chave)
                    pendentes.append((_nivel, i, at, ctrls[i]))
        for nivel, i, at, c in pendentes:
            resultados.append((f"dialogo{nivel}.{i}.{at}", _disparar(getattr(c, at))))
    return (resultados, chamadas, aberto,
            _norm(repr(page.method_calls)),
            dump(page.overlay), dump(st),
            _norm(repr(sorted((k, repr(v)) for k, v in mod._mem_cache.items()))))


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
    print(f"[1/5] CORES:    {len(cores)} constantes de cor comparadas")

    # 2. escala
    for esc in (1.0, 1.4, 1.8):
        _set_scale(base, esc)
        _set_scale(NOVO, esc)
        for v in (1, 7, 9, 10, 13, 16, 22, 100):
            if base.scaled(v) != NOVO.scaled(v):
                erros.append(f"scaled({v}) com escala {esc}: {base.scaled(v)} != {NOVO.scaled(v)}")
    _set_scale(base, 1.0)
    _set_scale(NOVO, 1.0)
    print("[2/5] ESCALA:   scaled() igual em 3 escalas x 8 valores")

    # 3. helpers de layout
    n = 0
    for esc in (1.0, 1.8):
        _set_scale(base, esc)
        _set_scale(NOVO, esc)
        for chamada in (lambda m: m.card(T.FakeControl("x")), lambda m: m.card(T.FakeControl("x"), 4, 2),
                        lambda m: m.divider(), lambda m: m.yen(123456), lambda m: m.yen(0),
                        lambda m: m.section_header("Titulo")):
            n += 1
            d = primeira_diferenca(dump(chamada(base)), dump(chamada(NOVO)))
            if d:
                erros.append(f"helper: {d}")
    _set_scale(base, 1.0)
    _set_scale(NOVO, 1.0)
    print(f"[3/5] HELPERS:  {n} chamadas comparadas")

    # 4. abas inteiras
    total = 0
    for nome_cen, cfg, vazio in montar_cenarios():
        for esc in (1.0, 1.8):
            T.M  # noqa
            estado = T.montar_estado(vazio=vazio, **cfg)      # preenche o cache do main ATUAL
            cache = copy.deepcopy(NOVO._mem_cache)
            for nome_aba, fn in T.ABAS:
                for mod in (base, NOVO):
                    _set_scale(mod, esc)
                _set_scale(NOVO, esc)
                res = []
                for mod in (base, NOVO):
                    st = preparar(mod, estado, cache)
                    res.append(dump(getattr(mod, fn)(T.pagina_falsa(), st, T.MagicMock())))
                total += 1
                d = primeira_diferenca(res[0], res[1])
                if d:
                    erros.append(f"aba {nome_aba} / cenario {nome_cen} / escala {esc}: {d}")
    _set_scale(NOVO, 1.0)
    print(f"[4/5] ABAS:     {total} construcoes comparadas (6 abas x cenarios x 2 escalas)")

    # 5. handlers (cliques/alterações) de cada aba
    n_h = 0
    for nome_cen, cfg, vazio in montar_cenarios()[:2] + montar_cenarios()[10:11]:
        estado = T.montar_estado(vazio=vazio, **cfg)
        cache = copy.deepcopy(NOVO._mem_cache)
        for nome_aba, fn in T.ABAS:
            base._mem_cache.clear()
            base._mem_cache.update(copy.deepcopy(cache))
            raiz_b = getattr(base, fn)(T.pagina_falsa(), copy.deepcopy(estado), T.MagicMock())
            hs_b, _ = _coletar_handlers(raiz_b)
            NOVO._mem_cache.clear()
            NOVO._mem_cache.update(copy.deepcopy(cache))
            raiz_n = getattr(NOVO, fn)(T.pagina_falsa(), copy.deepcopy(estado), T.MagicMock())
            hs_n, _ = _coletar_handlers(raiz_n)
            if hs_b != hs_n:
                erros.append(f"handlers: conjunto difere em {nome_aba}/{nome_cen}")
                continue
            for idx, attr in hs_b:
                n_h += 1
                rb = _executar_handler(base, fn, estado, cache, idx, attr)
                rn = _executar_handler(NOVO, fn, estado, cache, idx, attr)
                if rb != rn:
                    d = primeira_diferenca(dump(rb), dump(rn))
                    erros.append(f"handler {nome_aba}/{nome_cen} #{idx}.{attr}: {d}")
    print(f"[5/5] HANDLERS: {n_h} handlers disparados nos dois lados e comparados")

    print()
    if erros:
        print(f"COMPARACAO: REPROVADA ({len(erros)} divergencia(s))")
        for e in erros:
            print("  -", e)
        return 1
    print("COMPARACAO: APROVADA - baseline e novo geram a mesma interface")
    return 0


if __name__ == "__main__":
    sys.exit(main())
