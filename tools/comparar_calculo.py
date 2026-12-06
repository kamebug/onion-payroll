#!/usr/bin/env python
"""Comparação baseline × novo do motor de cálculo (Fase 5 do PLANO-REESTRUTURACAO).

Prova que mover o bloco de cálculo do `main.py` para `payroll_calc.py` NÃO
mudou nada. Compara o bloco do `main.py` de um commit BASELINE (git) com o
módulo `payroll_calc` atual, em três níveis, e sai com código 1 se QUALQUER
coisa divergir:

  1. TEXTO  — o bloco movido é idêntico, byte a byte, ao do baseline.
  2. CÓDIGO — o bytecode de cada função (instruções, constantes, nomes,
              padrões de argumentos) é idêntico.
  3. COMPORTAMENTO — as mesmas chamadas, numa grade grande de cenários
              (ciclos × grupos × turnos × meses × overrides × feriados ×
              arredondamentos ...), devolvem resultados IGUAIS (inclusive
              exceções).

Uso (na raiz do repositório):
    python tools/comparar_calculo.py --base 1bd60e6
    python tools/comparar_calculo.py --base <commit> --amostras 20000

O baseline precisa ainda ter o bloco dentro do `main.py` (commits até a
Fase 5 inclusive). Não faz parte do portão (`run_checks.py`): é a
verificação pontual da fase de extração.
"""
import argparse
import copy
import importlib
import itertools
import math
import random
import subprocess
import sys
import types
import calendar
import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


# ── Carga do baseline ─────────────────────────────────────────────────
def bloco_do_main(texto: str) -> str:
    """Bloco movido: do banner 'BUSINESS LOGIC' até antes do banner 'MODAL HELPER'."""
    L = texto.replace("\r\n", "\n").split("\n")
    ini = next(i for i, l in enumerate(L) if l.startswith("#  BUSINESS LOGIC")) - 1
    fim = next(i for i, l in enumerate(L) if l.startswith("#  MODAL HELPER")) - 1
    return "\n".join(L[ini:fim]).rstrip("\n") + "\n"


def carregar_baseline(ref: str):
    bruto = subprocess.run(["git", "show", f"{ref}:main.py"], cwd=ROOT,
                           capture_output=True, check=True).stdout.decode("utf-8")
    bloco = bloco_do_main(bruto)
    ns = {"calendar": calendar, "hashlib": hashlib, "json": json, "math": math,
          "date": date, "datetime": datetime, "timedelta": timedelta,
          "Optional": Optional, "__name__": "baseline_calc"}
    exec(compile(bloco, "baseline_main.py", "exec"), ns)
    # Código compilado do main.py INTEIRO (sem executar): o CPython escolhe
    # LOAD_METHOD x LOAD_ATTR conforme o módulo importa ou não o objeto, então o
    # bytecode só é comparável com os imports do topo presentes.
    codigo_modulo = compile(bruto.replace(chr(13) + chr(10), chr(10)), "baseline_main_inteiro.py", "exec")
    codigos = {c.co_name: c for c in codigo_modulo.co_consts if isinstance(c, types.CodeType)}
    return bloco, ns, codigos


# ── 1. Texto ──────────────────────────────────────────────────────────
def comparar_texto(bloco_base: str, nome_modulo: str):
    texto = (ROOT / f"{nome_modulo}.py").read_text(encoding="utf-8").replace("\r\n", "\n")
    return [] if bloco_base in texto else ["o bloco do baseline NÃO aparece idêntico no módulo novo"]


# ── 2. Bytecode ───────────────────────────────────────────────────────
def _assinatura_codigo(co):
    consts = tuple(_assinatura_codigo(c) if isinstance(c, types.CodeType) else c
                   for c in co.co_consts)
    return (co.co_code, consts, co.co_names, co.co_varnames, co.co_freevars,
            co.co_cellvars, co.co_argcount, co.co_kwonlyargcount, co.co_flags)


def comparar_codigo(ns_base: dict, codigos_base: dict, mod):
    erros = []
    funcs_base = {k for k, v in ns_base.items() if isinstance(v, types.FunctionType)
                  and v.__module__ == "baseline_calc"}
    funcs_novo = {k for k, v in vars(mod).items() if isinstance(v, types.FunctionType)
                  and v.__module__ == mod.__name__}
    if funcs_base != funcs_novo:
        erros.append(f"conjunto de funções difere: só no baseline={sorted(funcs_base - funcs_novo)}, "
                     f"só no novo={sorted(funcs_novo - funcs_base)}")
    for nome in sorted(funcs_base & funcs_novo):
        a, b = ns_base[nome], getattr(mod, nome)
        if nome not in codigos_base:
            erros.append(f"{nome}: não achei o código no main.py compilado do baseline")
        elif _assinatura_codigo(codigos_base[nome]) != _assinatura_codigo(b.__code__):
            erros.append(f"{nome}: bytecode diferente")
        if a.__defaults__ != b.__defaults__ or a.__kwdefaults__ != b.__kwdefaults__:
            erros.append(f"{nome}: valores padrão dos argumentos diferem")
    # constantes de módulo (números, strings, tuplas, listas)
    for k, v in ns_base.items():
        if k.startswith("__") or isinstance(v, (types.FunctionType, types.ModuleType, type)):
            continue
        if k in ("calendar", "hashlib", "json", "math", "date", "datetime", "timedelta", "Optional"):
            continue
        if not hasattr(mod, k) or getattr(mod, k) != v:
            erros.append(f"constante {k} difere")
    return erros, len(funcs_base & funcs_novo)


# ── 3. Comportamento ──────────────────────────────────────────────────
def executar(f, *a, **k):
    try:
        return ("ok", f(*a, **k))
    except Exception as e:                       # exceções também precisam ser iguais
        return ("exc", type(e).__name__, str(e))


class Grade:
    def __init__(self, base, novo):
        self.base, self.novo = base, novo
        self.total = 0
        self.divergencias = []
        self.por_funcao = {}

    def caso(self, nome, *a, **k):
        # Cópia independente dos argumentos para cada lado: algumas funções
        # (ex.: parse_e_mesclar_feriados_corp_csv) MUTAM o dicionário recebido.
        ab, kb = copy.deepcopy((a, k))
        an, kn = copy.deepcopy((a, k))
        rb = executar(self.base[nome], *ab, **kb)
        rn = executar(getattr(self.novo, nome), *an, **kn)
        self.total += 1
        self.por_funcao[nome] = self.por_funcao.get(nome, 0) + 1
        if rb != rn and not (rb != rb and rn != rn):
            if len(self.divergencias) < 10:
                self.divergencias.append((nome, a, k, rb, rn))


def montar_grade(g: Grade, amostras: int, semente: int):
    rnd = random.Random(semente)
    horas = ["", "0", "835", "2035", "8:35", "08:35", "20:35", "20.35", "24:00", "25:61",
             "abc", "6,35", " 7:5 ", "1", "123456", "00:00", "23:59"]
    for s in horas:
        for f in ("normalize_hhmm", "parse_hhmm", "normalize_date", "normalize_yyyymm"):
            g.caso(f, s)
    for s in ["2026-06-03", "2026/06/03", "20260603", "3/6/2026", "2026-6-3", "", "x", "2026-13-40"]:
        g.caso("normalize_date", s)
    for s in ["2026-06", "202606", "2026/6", "6/2026", "", "x", "2026-13"]:
        g.caso("normalize_yyyymm", s)

    # arredondamentos
    for v in [-3.5, -0.5, 0, 0.49, 0.5, 0.51, 1.5, 2.5, 1234.5, 99999.99, 12345.4999, 1e6 + 0.5]:
        for modo in ("up", "half_up", "x", ""):
            g.caso("shisha_gofuuu", v, modo)
    for total in range(0, 241, 7):
        for bloco in (0, 1, 5, 15, 30):
            for modo in ("truncate", "nearest", "x"):
                g.caso("truncate_minutes", total, bloco, modo)

    # horários
    bases = [datetime(2026, 6, 3, 20, 35), datetime(2026, 6, 3, 8, 35), datetime(2026, 12, 31, 22, 0),
             datetime(2026, 2, 28, 21, 0), datetime(2028, 2, 28, 23, 30)]
    for ini in bases:
        for dur in (30, 240, 480, 600, 720, 840):
            fim = ini + timedelta(minutes=dur)
            g.caso("minutes_between", ini, fim)
            g.caso("night_minutes_in_range", ini, fim)
            pausas = [(ini + timedelta(minutes=60), ini + timedelta(minutes=90)),
                      (ini + timedelta(minutes=180), ini + timedelta(minutes=200))]
            for bp in (None, [], pausas):
                g.caso("night_minutes_worked", ini, fim, bp)
                g.caso("build_timeline_segments", ini, fim, ini + timedelta(minutes=dur - 60), bp)
    for t in ("20:35", "08:35", "", "x", "25:99"):
        g.caso("_anchor_to_shift", datetime(2026, 6, 3, 20, 35), t)

    # pagamento do turno
    for jikyuu in (1500, 1590, 1800):
        for stype in ("night", "day", ""):
            for (ini, fim) in (("20:35", "08:35"), ("08:35", "20:35"), ("", ""), ("22:00", "06:00"), ("08:35", "17:05")):
                for hol, yh in ((False, False), (True, False), (True, True)):
                    for rm, wrm, lead in (("truncate", "up", False), ("nearest", "half_up", True)):
                        g.caso("calculate_shift_pay", jikyuu, stype, ini, fim, 65, 15, hol, yh,
                               stype, rm, wrm, lead, 12000, 168, "", "20:35", "08:35",
                               [("00:00", "00:30")], 15)

    # calendários e ciclos
    meses = [(a, m) for a in (2024, 2025, 2026, 2028) for m in range(1, 13)]
    ancoras = [date(2026, 1, 5), date(2025, 6, 2), date(2026, 3, 17), date(2024, 12, 31)]
    for (a, m), anc in itertools.product(meses, ancoras):
        g.caso("generate_weekly_calendar", a, m)
        g.caso("generate_alternating_calendar", anc, a, m)
        for grupo, ag in itertools.product(("A", "B", "C"), (None, "A", "B")):
            g.caso("generate_4x2_calendar", anc, a, m, grupo, ag)
        for pad in ("5x2", "4x2", "x"):
            g.caso("generate_alternating_monthly_calendar", anc, a, m, pad, anc, "B", "A")
    eras = [{"until": "2026-03-01", "cycle_type": "4x2", "group": "B", "anchor_date": "2025-06-02",
             "anchor_group": None, "alt_monthly_rest_pattern": "5x2", "shift_anchor_date": None},
            {"until": "nao-e-data", "cycle_type": "5x2"}]
    for ct in ("4x2", "5x2", "alternating", "alternating_monthly", "x"):
        cfg = {"cycle_type": ct, "group": "A", "anchor_date": "2026-01-05", "anchor_group": "A",
               "alt_monthly_rest_pattern": "5x2", "shift_anchor_date": "2026-01-05"}
        g.caso("cycle_cfg_from_settings", dict(cfg, jikyuu=1500))
        g.caso("_generate_cycle_single", cfg, 2026, 6)
        for (a, m) in ((2026, 1), (2026, 2), (2026, 3), (2026, 6), (2028, 2)):
            for er in (None, [], eras[:1], eras):
                g.caso("generate_cycle_for_month", a, m, cfg, er)
        for d in (date(2026, 2, 10), date(2026, 3, 1), date(2026, 6, 6)):
            g.caso("cycle_cfg_for_date", d, cfg, eras)
    for d in (date(2026, 1, 31), date(2026, 12, 31), date(2028, 2, 29)):
        for n in (-13, -1, 0, 1, 12, 25):
            g.caso("_add_months", d, n)

    # histórico / vigência / yukyu / presença
    hist = [{"month": "2026-03", "jikyuu_effective": 1500, "fixed_monthly_bonus_effective": 0,
             "monthly_allowance_effective": 0, "deductions": 50000},
            {"month": "2026-05", "jikyuu_effective": 1590, "fixed_monthly_bonus_effective": 12000,
             "monthly_allowance_effective": 5000, "deductions": 0}, {"month": "2026-07"}]
    for mk in ("2025-12", "2026-03", "2026-04", "2026-05", "2026-06", "2026-07", "2027-01", "", "x"):
        for h in ([], hist):
            g.caso("jikyuu_vigente_para_mes", mk, h, 1400)
            g.caso("fixed_bonus_vigente_para_mes", mk, h, 777)
            g.caso("monthly_allowance_vigente_para_mes", mk, h, 555)
            g.caso("desconto_real_para_mes", mk, h)
    for adm in (date(2021, 4, 1), date(2025, 12, 31), date(2026, 5, 31), date(2020, 2, 29), None):
        for hoje in (date(2026, 6, 6), date(2026, 12, 7), date(2025, 1, 1)):
            for uso in ([], [date(2026, 1, 10)], [date(2025, 6, 1), date(2026, 2, 2), date(2026, 3, 3)]):
                g.caso("calcular_yukyu", adm, hoje, uso)
    ciclo = {d: ("work" if d % 3 else "off") for d in range(1, 31)}
    for ov in ({}, {3: {"status": "absent"}}, {"3": {"status": "absent"}, "5": {"status": "yukyu"}},
               {"4": {"status": "early", "end": "04:00"}}):
        for mh in ([], [1, 2], [29]):
            g.caso("calcular_presenca_mensal", ciclo, ov, mh)
    for csv in ("", "2026-08-13\n2026-12-25", "lixo\n2026-13-01\n2026-08-13;x", "2026-08-13\r\n2026-08-14\r\n"):
        for hc in ({}, {"2026-08": [13]}):
            g.caso("parse_e_mesclar_feriados_corp_csv", csv, hc)
    for pin, salt in (("1234", "sal"), ("0000", ""), ("", "x"), ("áéí", "ç")):
        g.caso("hash_pin", pin, salt)

    # previsão do mês: a função grande, em amostragem ampla
    overrides = [
        {}, {"3": {"status": "absent"}}, {"5": {"status": "yukyu"}},
        {"8": {"status": "normal", "start": "20:35", "end": "09:35", "break_min": 65, "abono": 3000, "extra_minutes": 30}},
        {"14": {"status": "early", "end": "04:00"}}, {"21": {"status": "holiday", "yukyu_on_holiday": False}},
        {"21": {"status": "holiday", "yukyu_on_holiday": True}}, {"28": {"status": "legal", "start": "20:35", "end": "08:35"}},
        {"3": {"status": "absent"}, "5": {"status": "yukyu"}, "8": {"status": "normal", "start": "21:00", "end": "07:00"},
         "14": {"status": "early", "end": "04:00"}, "28": {"status": "legal"}},
        {"1": {"status": "normal", "start": "", "end": ""}, "2": {"abono": 500}, "9": {"extra_minutes": 45}},
    ]
    meses_f = [(2025, 12)] + [(2026, m) for m in range(1, 13)] + [(2024, 2), (2028, 2), (2027, 1)]
    opcoes = dict(
        ym=meses_f, jikyuu=(1400, 1500, 1590, 1800), anchor=ancoras, group=("A", "B", "C"),
        ag=(None, "A", "B"), ct=("4x2", "5x2", "alternating", "alternating_monthly", "x"),
        turno=("night", "day", ""), horario=(("20:35", "08:35", 65, "06:35"), ("08:35", "20:35", 65, "16:35"),
                                              ("", "", 65, ""), ("22:00", "06:00", 60, "02:00")),
        ov=range(len(overrides)), hol=([], [1, 2], [20, 21, 22]), corp=(None, [], [12, 13], [4, 5, 29]),
        rm=("truncate", "nearest", "x"), wrm=("up", "half_up"), kyu=("1.35", "1.25", "normal"),
        lead=(False, True), nim=(0, 15, 30), fmb=(0, 12000), ma=(0, 5000), block=(1, 5, 15),
        dm=("fixed", "historical", "x"), brk=(None, [("00:00", "00:30"), ("02:00", "02:10")]),
        er=(None, [], eras[:1], eras), pat=("5x2", "4x2"), odd=(0, 50000),
    )
    nomes = list(opcoes)

    def chamar(c):
        ym = c["ym"]
        g.caso(
            "compute_monthly_forecast", ym[0], ym[1], c["jikyuu"], c["anchor"], c["group"],
            c["hol"], overrides[c["ov"]], c["odd"], 1000, c["dm"], 45000, 52000.5, c["block"],
            shift_type_cfg=c["turno"], cfg_start=c["horario"][0], cfg_end=c["horario"][1],
            cfg_break=c["horario"][2], cfg_ot=c["horario"][3], corp_holiday_days=c["corp"],
            cycle_type=c["ct"], fixed_monthly_bonus=c["fmb"], monthly_allowance=c["ma"],
            round_mode=c["rm"], wage_round_mode=c["wrm"], use_leader_addon=c["lead"],
            leader_addon_hours=168, night_interval_minutes=c["nim"], anchor_group=c["ag"],
            alt_monthly_rest_pattern=c["pat"], shift_anchor_date=c["anchor"], break_periods=c["brk"],
            cycle_eras=c["er"], kyujitsu_rate_mode=c["kyu"],
        )

    padrao = {k: (v[0] if not isinstance(v, range) else 0) for k, v in opcoes.items()}
    # (a) varredura de UM eixo por vez, a partir do padrão
    for eixo in nomes:
        for v in opcoes[eixo]:
            chamar(dict(padrao, **{eixo: v}))
    # (b) amostragem aleatória (semente fixa) em todo o espaço
    for _ in range(amostras):
        chamar({k: rnd.choice(list(v)) for k, v in opcoes.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="commit/tag cujo main.py ainda tem o bloco de cálculo")
    ap.add_argument("--modulo", default="payroll_calc")
    ap.add_argument("--amostras", type=int, default=6000)
    ap.add_argument("--semente", type=int, default=20261207)
    a = ap.parse_args()

    bloco_base, ns_base, codigos_base = carregar_baseline(a.base)
    mod = importlib.import_module(a.modulo)
    falhas = []

    erros = comparar_texto(bloco_base, a.modulo)
    print(f"[1/3] TEXTO:   bloco do baseline ({len(bloco_base.splitlines())} linhas) "
          f"{'idêntico' if not erros else 'DIVERGE'} no módulo novo")
    falhas += erros

    erros, n = comparar_codigo(ns_base, codigos_base, mod)
    print(f"[2/3] CÓDIGO:  {n} funções, bytecode e argumentos padrão "
          f"{'idênticos' if not erros else 'DIVERGEM'}")
    falhas += erros

    g = Grade(ns_base, mod)
    montar_grade(g, a.amostras, a.semente)
    print(f"[3/3] GRADE:   {g.total} chamadas comparadas, {len(g.divergencias)} divergência(s) "
          f"(compute_monthly_forecast: {g.por_funcao.get('compute_monthly_forecast', 0)} cenários, "
          f"{len(g.por_funcao)} funções cobertas)")
    for nome, args, kw, rb, rn in g.divergencias:
        falhas.append(f"{nome}{args}{kw}: baseline={rb!r} novo={rn!r}")

    sem_grade = sorted(k for k, v in ns_base.items() if isinstance(v, types.FunctionType)
                       and v.__module__ == "baseline_calc" and k not in g.por_funcao)
    if sem_grade:
        print("      (cobertas só por texto/bytecode, sem grade própria:", ", ".join(sem_grade) + ")")

    print()
    if falhas:
        print("COMPARAÇÃO: REPROVADA")
        for f in falhas[:15]:
            print("  -", str(f)[:300])
        return 1
    print("COMPARAÇÃO: APROVADA — baseline e novo são equivalentes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
