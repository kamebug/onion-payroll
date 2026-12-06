"""
Teste de renderização — Onion Payroll (Fase 4 do PLANO-REESTRUTURACAO)
=====================================================================
Importa o `main.py` com um Flet FALSO e EXECUTA cada `build_*_tab`
de verdade. Pega o que `py_compile` e os testes de cálculo não pegam:
`NameError`, `UnboundLocalError`, `AttributeError` em código da interface
(ex.: v2.17, aba Config que não abria; v2.14, variáveis usadas antes de
definidas). Rápido: não carrega o Flet real (o import real leva minutos
em algumas máquinas e o `main.py` chama `ft.app(...)` ao importar).

LIMITAÇÃO CONHECIDA E ACEITA: o Flet falso aceita QUALQUER atributo,
então NÃO valida se um atributo/classe existe no Flet 0.85.3 de verdade
(foi assim que o bug da v2.43, `ft.alignment.center`, escapou). Por isso
o smoke manual em produção, com o Console aberto, continua no checklist
de deploy: este teste reduz a classe de erro, não a elimina.

USO:   python test_render.py        (rodado também por run_checks.py)
"""
import copy
import importlib
import json
import os
import sys
import types
import unittest
from datetime import date
from unittest.mock import MagicMock

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

# Quantidade de testes deste arquivo. Mudou de propósito? Atualize aqui.
TESTES_ESPERADOS = 19


# ── Flet falso ────────────────────────────────────────────────────────
class _Meta(type):
    """Permite `ft.FontWeight.W_700`, `ft.Border.all(...)` etc."""
    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return _tipo(f"{cls.__name__}.{name}")


class FakeControl(metaclass=_Meta):
    def __init__(self, *args, **kw):
        self.args = args
        self.__dict__.update(kw)
        if args and isinstance(args[0], str):
            self.__dict__.setdefault("text", args[0])
            self.__dict__.setdefault("value", args[0])

    def __getattr__(self, name):          # só chamado se o atributo não existe
        if name.startswith("__"):
            raise AttributeError(name)
        return None

    def update(self, *a, **k):
        return None

    def focus(self, *a, **k):
        return None


_TIPOS: dict = {}


def _tipo(nome: str):
    if nome not in _TIPOS:
        _TIPOS[nome] = _Meta(nome, (FakeControl,), {})
    return _TIPOS[nome]


class FakeFlet(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        if name == "app":
            return lambda *a, **k: None   # main.py chama ft.app(...) ao importar
        return _tipo(name)


sys.modules["flet"] = FakeFlet("flet")
M = importlib.import_module("main")
from test_main import _estado_2_61_1   # fixture estrutural (dados fictícios)


# ── Utilitários ───────────────────────────────────────────────────────
def pagina_falsa():
    page = MagicMock()
    page.overlay = []
    page.width = 400
    page.height = 800
    page.run_task = lambda *a, **k: None
    return page


def montar_estado(vazio=False, **cfg):
    """state no formato do boot (main.py ~linha 6290), com dados fictícios."""
    e = _estado_2_61_1()
    if vazio:
        settings = dict(M.DEFAULT_SETTINGS)
        history, overrides, hcorp = [], {}, {}
    else:
        settings = dict(e["settings"])
        history, overrides, hcorp = e["history"], e["overrides"], e["holidays_corp"]
    settings.update(cfg)
    M._mem_cache.clear()
    M._mem_cache[M.KEY_SETTINGS] = settings
    M._mem_cache[M.KEY_HISTORY] = history
    M._mem_cache[M.KEY_OVERRIDES] = overrides
    M._mem_cache["onion_holidays_corp"] = hcorp
    return {
        "settings": settings, "history": history, "overrides": overrides,
        "holidays": {**M.JP_HOLIDAYS_BUILTIN}, "holidays_corp": hcorp,
        "cal_year": 2026, "cal_month": 6, "hol_year": 2026, "hol_month": 6,
        "extra_bonus": 0, "hol_odd_bonus": int(settings.get("odd_bonus", 50000)),
        "active_tab": 0,
    }


def percorrer(c):
    yield c
    for ch in getattr(c, "controls", None) or []:
        yield from percorrer(ch)
    ct = getattr(c, "content", None)
    if ct is not None and not isinstance(ct, str):
        yield from percorrer(ct)


def achar_botao(raiz, rotulo):
    for c in percorrer(raiz):
        if getattr(c, "text", None) == rotulo or getattr(c, "content", None) == rotulo:
            return c
    raise AssertionError(f"botão não encontrado: {rotulo!r}")


ABAS = [
    ("calendario", "build_calendar_tab"),
    ("holerite", "build_holerite_tab"),
    ("historico", "build_history_tab"),
    ("config", "build_settings_tab"),
    ("feriados", "build_holidays_tab"),
    ("ajuda", "build_help_tab"),
]


def construir(nome_funcao, state):
    refresh = MagicMock()
    return getattr(M, nome_funcao)(pagina_falsa(), state, refresh)


# ── Testes ────────────────────────────────────────────────────────────
class TestAbasRenderizam(unittest.TestCase):

    def test_todas_as_abas_com_dados_completos(self):
        for nome, fn in ABAS:
            with self.subTest(aba=nome):
                self.assertIsNotNone(construir(fn, montar_estado()))

    def test_todas_as_abas_sem_nenhum_dado(self):
        """Aparelho novo / depois de 'Apagar Todos os Dados Locais'."""
        for nome, fn in ABAS:
            with self.subTest(aba=nome):
                self.assertIsNotNone(construir(fn, montar_estado(vazio=True)))

    def test_calendario_e_holerite_em_cada_tipo_de_ciclo(self):
        for ciclo in ("4x2", "5x2", "alternating", "alternating_monthly"):
            for turno in ("night", "day"):
                for nome, fn in ABAS[:2]:
                    with self.subTest(ciclo=ciclo, turno=turno, aba=nome):
                        st = montar_estado(cycle_type=ciclo, shift_type=turno,
                                           shift_anchor_date="2026-01-05")
                        self.assertIsNotNone(construir(fn, st))

    def test_calendario_e_holerite_em_varios_meses(self):
        for mes in (1, 2, 3, 6, 12):
            for nome, fn in ABAS[:2]:
                with self.subTest(mes=mes, aba=nome):
                    st = montar_estado()
                    st["cal_month"] = st["hol_month"] = mes
                    self.assertIsNotNone(construir(fn, st))

    def test_config_com_e_sem_pin(self):
        for pin in (True, False):
            with self.subTest(pin=pin):
                st = montar_estado(pin_enabled=pin)
                self.assertIsNotNone(construir("build_settings_tab", st))

    def test_config_com_opcoes_avancadas(self):
        st = montar_estado(use_leader_addon=True, break_periods_enabled=True,
                           break_periods_detailed=[{"start": "00:00", "end": "00:30"}],
                           kyujitsu_rate_mode="1.25", night_interval_minutes=15,
                           round_mode="half_up", wage_round_mode="down")
        self.assertIsNotNone(construir("build_settings_tab", st))

    def test_historico_e_holerite_com_historico_longo(self):
        st = montar_estado()
        base = st["history"][0]
        st["history"] = [dict(base, month=f"2025-{m:02d}") for m in range(1, 13)] + st["history"]
        M._mem_cache[M.KEY_HISTORY] = st["history"]
        for fn in ("build_history_tab", "build_holerite_tab"):
            with self.subTest(aba=fn):
                self.assertIsNotNone(construir(fn, st))

    def test_ajuda_tem_a_secao_de_backup(self):
        raiz = construir("build_help_tab", montar_estado())
        textos = [str(getattr(c, "value", "") or "") for c in percorrer(raiz)]
        self.assertTrue(any("Backup dos Meus Dados" in t for t in textos))

    def test_aba_config_tem_os_botoes_de_backup(self):
        raiz = construir("build_settings_tab", montar_estado())
        achar_botao(raiz, "Exportar meus dados")
        achar_botao(raiz, "Importar meus dados")

    def test_registro_de_abas_cobre_todos_os_build_tab_do_main(self):
        """Se alguém criar um build_*_tab novo, este teste obriga a cobri-lo."""
        no_main = sorted(n for n in dir(M) if n.startswith("build_") and n.endswith("_tab"))
        cobertos = sorted(fn for _, fn in ABAS)
        self.assertEqual(no_main, cobertos)


class TestMotorDeCalculoReexportado(unittest.TestCase):
    """Fase 5: o motor vive em payroll_calc.py e o main.py reexporta os mesmos objetos."""

    def test_main_reexporta_exatamente_os_objetos_de_payroll_calc(self):
        import ast
        import payroll_calc
        with open("payroll_calc.py", encoding="utf-8") as f:
            topo = ast.parse(f.read()).body
        nomes = []
        for n in topo:
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
                nomes.append(n.name)
            elif isinstance(n, ast.Assign):
                nomes += [t.id for t in n.targets if isinstance(t, ast.Name)]
        self.assertGreaterEqual(len(nomes), 40)
        for nome in nomes:
            with self.subTest(nome=nome):
                self.assertIs(getattr(M, nome), getattr(payroll_calc, nome))


class TestBaseVisualReexportada(unittest.TestCase):
    """Fase 6.0: cores, escala e helpers vivem em ui_theme.py; main.py reexporta."""

    def test_main_reexporta_os_mesmos_objetos_de_ui_theme(self):
        import ast
        import ui_theme
        with open("ui_theme.py", encoding="utf-8") as f:
            topo = ast.parse(f.read()).body
        nomes = []
        for n in topo:
            if isinstance(n, ast.FunctionDef):
                nomes.append(n.name)
            elif isinstance(n, ast.Assign):
                nomes += [t.id for t in n.targets if isinstance(t, ast.Name) and t.id != "SCALE"]
        self.assertGreaterEqual(len(nomes), 45)
        for nome in nomes:
            with self.subTest(nome=nome):
                self.assertIs(getattr(M, nome), getattr(ui_theme, nome))

    def test_set_scale_muda_o_scaled_usado_pelas_abas(self):
        try:
            for esc, esperado in ((1.0, 13), (1.4, 18), (1.8, 23)):
                M.set_scale(esc)
                self.assertEqual(M.scaled(13), esperado)
                self.assertEqual(M.section_header("x").content.size, esperado)
        finally:
            M.set_scale(1.0)


class TestAbaAjudaModulo(unittest.TestCase):
    """Fase 6.1: a aba Ajuda vive em tab_ajuda.py; o main.py repassa versao e build."""

    def test_ajuda_mostra_a_versao_e_o_build_do_main(self):
        raiz = construir("build_help_tab", montar_estado())
        textos = [str(getattr(c, "value", "") or "") for c in percorrer(raiz)]
        self.assertIn(f"v{M.APP_VERSION}", textos)
        urls = [getattr(c, "url", None) for c in percorrer(raiz)]
        self.assertTrue(any(u and u.endswith("feedback.html?build=" + M.BUILD_ID) for u in urls))

    def test_modulos_de_aba_nao_dependem_de_globais_do_main(self):
        """Cada tab_*.py só pode usar flet, stdlib, ui_theme, payroll_calc e seus parâmetros."""
        import ast
        import builtins
        import glob
        arquivos = sorted(glob.glob("tab_*.py"))
        self.assertGreaterEqual(len(arquivos), 2)
        for arquivo in arquivos:
            with self.subTest(arquivo=arquivo):
                with open(arquivo, encoding="utf-8") as f:
                    arv = ast.parse(f.read())
                definidos = set(dir(builtins))
                for n in ast.walk(arv):
                    if isinstance(n, (ast.Import, ast.ImportFrom)):
                        definidos |= {(a.asname or a.name).split(".")[0] for a in n.names}
                    elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        definidos.add(n.name)
                    elif isinstance(n, ast.arg):
                        definidos.add(n.arg)
                    elif isinstance(n, ast.ExceptHandler) and n.name:
                        definidos.add(n.name)
                    elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
                        definidos.add(n.id)
                faltando = sorted({n.id for n in ast.walk(arv)
                                   if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
                                   and n.id not in definidos})
                self.assertEqual(faltando, [])

    def test_holerite_reexportado_pelo_main(self):
        import tab_holerite
        self.assertIs(M.build_holerite_tab, tab_holerite.build_holerite_tab)



class TestBackupInterface(unittest.TestCase):
    """Fluxo dos botões de backup (Fase 3) com a interface falsa."""

    def _tela(self, vazio=False, **cfg):
        st = montar_estado(vazio=vazio, **cfg)
        page = pagina_falsa()
        chamadas = []
        raiz = M.build_settings_tab(page, st, lambda: chamadas.append("refresh"))
        return st, page, raiz, chamadas

    def _texto_exportado(self, page):
        campo = next(c for c in percorrer(page.overlay[0])
                     if getattr(c, "read_only", False))
        return campo.value

    def test_exportar_mostra_texto_sem_credenciais(self):
        st, page, raiz, _ = self._tela()
        achar_botao(raiz, "Exportar meus dados").on_click(None)
        self.assertEqual(len(page.overlay), 1)
        texto = self._texto_exportado(page)
        obj = json.loads(texto)
        self.assertEqual(obj["app"], "onion-payroll")
        self.assertNotIn("pin_hash", obj["settings"])
        self.assertNotIn("pin_enabled", obj["settings"])
        self.assertNotIn("HASH-FICTICIO-SEGREDO", texto)
        self.assertEqual(obj["history"], st["history"])

    def test_importar_invalido_nao_altera_nada(self):
        st, page, raiz, chamadas = self._tela()
        achar_botao(raiz, "Exportar meus dados").on_click(None)
        texto = self._texto_exportado(page)
        page.overlay.clear()
        achar_botao(raiz, "Importar meus dados").on_click(None)
        ov = page.overlay[0]
        campo = next(c for c in percorrer(ov) if hasattr(c, "multiline") and c.multiline
                     and not getattr(c, "read_only", False))
        campo.value = texto[:-25]                       # arquivo cortado
        antes = json.dumps(M._mem_cache, sort_keys=True, default=str)
        achar_botao(ov, "Verificar").on_click(None)
        self.assertEqual(json.dumps(M._mem_cache, sort_keys=True, default=str), antes)
        self.assertEqual(chamadas, [])

    def test_importar_valido_so_grava_apos_confirmar_e_preserva_o_pin(self):
        st, page, raiz, chamadas = self._tela()
        achar_botao(raiz, "Exportar meus dados").on_click(None)
        texto = self._texto_exportado(page)
        page.overlay.clear()
        # "outro aparelho": sem dados e com um PIN próprio
        st2, page2, raiz2, chamadas2 = self._tela(
            vazio=True, pin_enabled=True, pin_hash="HASH-DO-DESTINO",
            pin_salt="SAL-DESTINO", disclaimer_accepted=True)
        achar_botao(raiz2, "Importar meus dados").on_click(None)
        ov = page2.overlay[0]
        campo = next(c for c in percorrer(ov) if hasattr(c, "multiline") and c.multiline
                     and not getattr(c, "read_only", False))
        campo.value = texto
        achar_botao(ov, "Verificar").on_click(None)
        self.assertEqual(M._mem_cache[M.KEY_HISTORY], [], "gravou antes de confirmar")
        achar_botao(ov, "Substituir tudo").on_click(None)
        self.assertEqual(len(M._mem_cache[M.KEY_HISTORY]), 2)
        novo = M._mem_cache[M.KEY_SETTINGS]
        self.assertEqual(novo["jikyuu"], 1590)
        self.assertEqual(novo["pin_hash"], "HASH-DO-DESTINO")
        self.assertNotEqual(novo["pin_hash"], "HASH-FICTICIO-SEGREDO")
        self.assertEqual(M._mem_cache["onion_holidays_corp"], st["holidays_corp"])
        achar_botao(ov, "Fechar").on_click(None)
        self.assertEqual(chamadas2, ["refresh"])
        self.assertEqual(page2.overlay, [])


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    if not res.wasSuccessful():
        sys.exit(1)
    if res.testsRun != TESTES_ESPERADOS:
        print(f"test_render: executou {res.testsRun} testes, esperado {TESTES_ESPERADOS} "
              f"(TESTES_ESPERADOS em test_render.py)")
        sys.exit(1)
    print(f"test_render: contagem confere ({res.testsRun})")
