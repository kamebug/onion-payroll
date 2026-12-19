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
import asyncio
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
TESTES_ESPERADOS = 74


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
                nomes += [t.id for t in n.targets if isinstance(t, ast.Name) and t.id not in ("SCALE", "FONT_SCALE")]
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
        self.assertTrue(any(u and ("feedback.html?build=" + M.BUILD_ID) in u for u in urls))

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



def _percorrer_tudo(c):
    """Como `percorrer`, mas também desce nos filhos passados como argumento
    posicional (ex.: ft.Row([painel]))."""
    yield c
    for ch in getattr(c, "controls", None) or []:
        yield from _percorrer_tudo(ch)
    ct = getattr(c, "content", None)
    if ct is not None and not isinstance(ct, str):
        yield from _percorrer_tudo(ct)
    for a in getattr(c, "args", None) or ():
        for x in (a if isinstance(a, (list, tuple)) else [a]):
            if isinstance(x, FakeControl):
                yield from _percorrer_tudo(x)


class _PrefsFalsas:
    """shared_preferences em memória (mesma interface async que o app usa)."""
    def __init__(self, dados):
        self.dados = dict(dados)

    async def get(self, chave):
        return self.dados.get(chave)

    async def set(self, chave, valor):
        self.dados[chave] = valor

    async def remove(self, chave):
        self.dados.pop(chave, None)


def _pagina_com_prefs(settings):
    page = pagina_falsa()
    page.window_width = 400
    page.shared_preferences = _PrefsFalsas({M.KEY_SETTINGS: json.dumps(settings)})
    pendentes = []
    page.run_task = lambda fn, *a, **k: pendentes.append((fn, a, k))
    page._pendentes = pendentes
    return page


def _drenar(page):
    while page._pendentes:
        fn, a, k = page._pendentes.pop(0)
        asyncio.run(fn(*a, **k))


def _salvo(page):
    return json.loads(page.shared_preferences.dados[M.KEY_SETTINGS])


def _settings_legado():
    """Aparelho da 2.62.0 com PIN e código de recuperação em SHA-256."""
    return {**M.DEFAULT_SETTINGS, "disclaimer_accepted": True,
            "disclaimer_version": M.DISCLAIMER_VERSAO, "jikyuu": 1590, "group": "A",
            "pin_enabled": True,
            "pin_salt": "sal-fake-1", "pin_hash": M.hash_pin("4821", "sal-fake-1"),
            "pin_recovery_method": "code",
            "pin_recovery_salt": "sal-fake-2",
            "pin_recovery_hash": M.hash_pin("12345678", "sal-fake-2")}


def _abrir_tela_de_bloqueio(settings):
    M._mem_cache.clear()
    page = _pagina_com_prefs(settings)
    asyncio.run(M.main(page))
    raiz = [c for chamada in page.add.call_args_list for c in chamada.args]
    campos = [n for r in raiz for n in percorrer(r)]
    pin_f = next(c for c in campos if getattr(c, "label", None) == "Digite seu PIN")
    return page, pin_f, campos


class TestTelaDeBloqueioMigracao(unittest.TestCase):
    """Fase 7: dirige o main() real (Flet falso) pela tela de PIN."""

    def test_pin_errado_nao_entra_e_nao_grava_nada(self):
        page, pin_f, _ = _abrir_tela_de_bloqueio(_settings_legado())
        antes = _salvo(page)
        pin_f.value = "0000"
        pin_f.on_submit(None)
        _drenar(page)
        self.assertFalse(page.clean.called)
        self.assertEqual(_salvo(page), antes)

    def test_pin_certo_entra_e_migra_so_os_campos_do_pin(self):
        original = _settings_legado()
        page, pin_f, _ = _abrir_tela_de_bloqueio(original)
        pin_f.value = "4821"
        pin_f.on_submit(None)
        _drenar(page)
        self.assertTrue(page.clean.called)                      # entrou no app
        salvo = _salvo(page)
        self.assertEqual(salvo["pin_algo"], "pbkdf2")
        self.assertEqual(salvo["pin_iter"], M.PIN_PBKDF2_ITERACOES)
        self.assertEqual(salvo["pin_salt"], original["pin_salt"])
        self.assertNotEqual(salvo["pin_hash"], original["pin_hash"])
        # o restante do dicionário permaneceu igual (inclusive a recuperação antiga)
        pin_campos = {"pin_hash", "pin_algo", "pin_iter"}
        for k in set(salvo) | set(original):
            if k not in pin_campos:
                self.assertEqual(salvo.get(k), original.get(k), k)

    def test_segunda_abertura_usa_o_formato_novo(self):
        page, pin_f, _ = _abrir_tela_de_bloqueio(_settings_legado())
        pin_f.value = "4821"
        pin_f.on_submit(None)
        _drenar(page)
        migrado = _salvo(page)
        # reabre o app com o que foi gravado
        page2, pin2, _ = _abrir_tela_de_bloqueio(migrado)
        pin2.value = "4822"
        pin2.on_submit(None)
        self.assertFalse(page2.clean.called)
        pin2.value = "4821"
        pin2.on_submit(None)
        self.assertTrue(page2.clean.called)
        _drenar(page2)
        self.assertEqual(_salvo(page2)["pin_hash"], migrado["pin_hash"])   # não regravou

    def test_codigo_de_recuperacao_antigo_entra_e_migra(self):
        original = _settings_legado()
        page, _, campos = _abrir_tela_de_bloqueio(original)
        esqueci = next(c for c in campos if getattr(c, "text", None) == "Esqueci o PIN")
        esqueci.on_click(None)
        painel = [n for item in page.overlay for n in _percorrer_tudo(item)]
        codigo_f = next(c for c in painel if str(getattr(c, "label", "")).startswith("Digite seu código"))
        confirmar = next(c for c in painel if getattr(c, "text", None) == "Confirmar")
        codigo_f.value = "00000000"
        confirmar.on_click(None)
        self.assertFalse(page.clean.called)
        codigo_f.value = "12345678"
        confirmar.on_click(None)
        _drenar(page)
        self.assertTrue(page.clean.called)
        salvo = _salvo(page)
        self.assertEqual(salvo["pin_recovery_algo"], "pbkdf2")
        self.assertEqual(salvo["pin_recovery_salt"], original["pin_recovery_salt"])
        self.assertEqual(salvo["pin_hash"], original["pin_hash"])   # o PIN não foi tocado


def _construir_config_com_pin(settings_extra):
    """Aba Config com um aparelho cujo settings tem os campos de PIN dados."""
    st = montar_estado(**settings_extra)
    page = _pagina_com_prefs({})
    raiz = M.build_settings_tab(page, st, MagicMock())
    chave = next(c for c in percorrer(raiz)
                 if getattr(c, "on_change", None) is not None
                 and getattr(c.on_change, "__name__", "") == "_on_pin_switch_change")
    return page, st, chave


def _overlay_todos(page):
    return [n for item in page.overlay for n in _percorrer_tudo(item)]


def _mudar_switch(chave, valor):
    ev = MagicMock()
    ev.control.value = valor
    chave.on_change(ev)


class TestConfigCriarEDesativarPin(unittest.TestCase):
    """Fase 7: fluxos da aba Config (criar PIN novo / desativar) usando PBKDF2."""

    def test_criar_pin_com_codigo_grava_tudo_em_pbkdf2(self):
        page, st, sw = _construir_config_com_pin({})
        _mudar_switch(sw, True)
        campos = _overlay_todos(page)
        pin1 = next(c for c in campos if str(getattr(c, "label", "")).startswith("Digite um PIN"))
        pin2 = next(c for c in campos if getattr(c, "label", None) == "Confirme o PIN")
        pin1.value = pin2.value = "7359"
        next(c for c in campos if getattr(c, "text", None) == "Continuar").on_click(None)
        campos = _overlay_todos(page)
        next(c for c in campos if str(getattr(c, "text", "")).startswith("📝 Código")).on_click(None)
        campos = _overlay_todos(page)
        codigo = next(c.value for c in campos
                      if isinstance(getattr(c, "value", None), str) and len(c.value) == 8 and c.value.isdigit())
        next(c for c in campos if str(getattr(c, "label", "")).startswith("Já salvei")).value = True
        next(c for c in campos if getattr(c, "text", None) == "Confirmar").on_click(None)
        _drenar(page)
        salvo = _salvo(page)
        self.assertTrue(salvo["pin_enabled"])
        self.assertEqual((salvo["pin_algo"], salvo["pin_recovery_algo"]), ("pbkdf2", "pbkdf2"))
        self.assertEqual(salvo["pin_iter"], M.PIN_PBKDF2_ITERACOES)
        self.assertTrue(M.pin_verificar(salvo, "7359"))
        self.assertFalse(M.pin_verificar(salvo, "7358"))
        self.assertTrue(M.recuperacao_verificar(salvo, codigo))
        self.assertNotIn(M.hash_pin("7359", salvo["pin_salt"]), salvo.values())   # nada em SHA-256

    def test_criar_pin_com_resetar_tudo_nao_deixa_resto_de_recuperacao(self):
        page, st, sw = _construir_config_com_pin(
            {"pin_recovery_salt": "velho", "pin_recovery_hash": "velho",
             "pin_recovery_algo": "pbkdf2", "pin_recovery_iter": 5})
        _mudar_switch(sw, True)
        campos = _overlay_todos(page)
        pin1 = next(c for c in campos if str(getattr(c, "label", "")).startswith("Digite um PIN"))
        pin2 = next(c for c in campos if getattr(c, "label", None) == "Confirme o PIN")
        pin1.value = pin2.value = "1357"
        next(c for c in campos if getattr(c, "text", None) == "Continuar").on_click(None)
        next(c for c in _overlay_todos(page)
             if str(getattr(c, "text", "")).startswith("🗑️ Resetar")).on_click(None)
        _drenar(page)
        salvo = _salvo(page)
        self.assertTrue(M.pin_verificar(salvo, "1357"))
        for k in ("pin_recovery_salt", "pin_recovery_hash", "pin_recovery_algo", "pin_recovery_iter"):
            self.assertNotIn(k, salvo)

    def _desativar(self, extra, digitado):
        page, st, sw = _construir_config_com_pin(extra)
        _mudar_switch(sw, False)
        campos = _overlay_todos(page)
        next(c for c in campos if getattr(c, "label", None) == "Digite o PIN atual").value = digitado
        next(c for c in campos if getattr(c, "text", None) == "Confirmar").on_click(None)
        _drenar(page)
        return page, st

    def test_desativar_com_pin_certo_pbkdf2_limpa_os_campos(self):
        extra = {"pin_enabled": True}
        M.pin_definir(extra, "7359", "salt-x")
        page, st = self._desativar(extra, "7359")
        self.assertFalse(st["settings"]["pin_enabled"])
        for k in ("pin_hash", "pin_salt", "pin_algo", "pin_iter"):
            self.assertNotIn(k, st["settings"])
        self.assertFalse(_salvo(page)["pin_enabled"])

    def test_desativar_com_pin_errado_nao_muda_nada(self):
        extra = {"pin_enabled": True}
        M.pin_definir(extra, "7359", "salt-x")
        page, st = self._desativar(extra, "0000")
        self.assertTrue(st["settings"]["pin_enabled"])
        self.assertTrue(M.pin_verificar(st["settings"], "7359"))

    def test_desativar_aceita_pin_ainda_no_formato_antigo(self):
        extra = {"pin_enabled": True, "pin_salt": "s", "pin_hash": M.hash_pin("4821", "s")}
        page, st = self._desativar(extra, "4821")
        self.assertFalse(st["settings"]["pin_enabled"])
        self.assertNotIn("pin_hash", st["settings"])


class TestFundoDosModais(unittest.TestCase):
    """O Flet usa #AARRGGBB: '#000000CC' tem alpha 00 (transparente) e o modal
    ficava sem escurecer o fundo. O escurecimento correto é '#CC000000'."""

    def test_nenhum_fundo_usa_preto_com_alpha_no_fim(self):
        import re
        import glob
        ruins = []
        for arq in ["main.py"] + sorted(glob.glob("tab_*.py")):
            with open(arq, encoding="utf-8") as f:
                for n, linha in enumerate(f, 1):
                    if re.search(r'bgcolor="#000000[0-9A-Fa-f]{2}"', linha):
                        ruins.append(f"{arq}:{n}")
        self.assertEqual(ruins, [])

    def test_modais_de_pin_da_config_escurecem_o_fundo(self):
        page, st, sw = _construir_config_com_pin({})
        _mudar_switch(sw, True)                       # abre "Criar PIN"
        self.assertEqual(page.overlay[0].bgcolor, "#CC000000")
        page2, st2, sw2 = _construir_config_com_pin({"pin_enabled": True})
        _mudar_switch(sw2, False)                     # abre "Desativar Bloqueio"
        self.assertEqual(page2.overlay[0].bgcolor, "#CC000000")

    def test_modal_esqueci_o_pin_escurece_o_fundo(self):
        page, _, campos = _abrir_tela_de_bloqueio(_settings_legado())
        next(c for c in campos if getattr(c, "text", None) == "Esqueci o PIN").on_click(None)
        self.assertEqual(page.overlay[0].bgcolor, "#CC000000")


def _abrir_aviso(settings):
    """Abre o app com `settings` já salvos; devolve (page, controles da tela)."""
    M._mem_cache.clear()
    page = _pagina_com_prefs(settings)
    asyncio.run(M.main(page))
    raiz = [c for chamada in page.add.call_args_list for c in chamada.args]
    return page, [n for r in raiz for n in _percorrer_tudo(r)]


def _botao(controles, rotulo):
    return next((c for c in controles if getattr(c, "text", None) == rotulo), None)


def _sem_aceite():
    return {**M.DEFAULT_SETTINGS}


def _aceite_antigo():
    """Aparelho da 2.63.x: aceitou o aviso ANTES de existir versão/Analytics."""
    return {**M.DEFAULT_SETTINGS, "disclaimer_accepted": True,
            "disclaimer_accepted_at": "2026-01-01T00:00:00"}


class TestAvisoLegalEConsentimentoAnalytics(unittest.TestCase):
    """Fase 8: o GA só é liberado (chave de consentimento gravada) após o aceite."""

    def test_aparelho_novo_ve_o_aviso_e_nada_e_gravado_antes_do_aceite(self):
        page, ctrl = _abrir_aviso(_sem_aceite())
        self.assertIsNotNone(_botao(ctrl, "Aceitar e Continuar"))
        self.assertFalse(page.clean.called)
        _drenar(page)
        self.assertNotIn(M.GA_CONSENT_KEY, page.shared_preferences.dados)

    def test_recusar_nao_libera_o_analytics(self):
        page, ctrl = _abrir_aviso(_sem_aceite())
        _botao(ctrl, "Recusar").on_click(None)
        _drenar(page)
        self.assertNotIn(M.GA_CONSENT_KEY, page.shared_preferences.dados)
        self.assertFalse(json.loads(page.shared_preferences.dados[M.KEY_SETTINGS]).get("disclaimer_accepted"))

    def test_aceitar_grava_versao_e_libera_o_analytics(self):
        page, ctrl = _abrir_aviso(_sem_aceite())
        _botao(ctrl, "Aceitar e Continuar").on_click(None)
        _drenar(page)
        self.assertTrue(page.clean.called)
        self.assertEqual(page.shared_preferences.dados[M.GA_CONSENT_KEY], M.GA_CONSENT_VALOR)
        salvo = _salvo(page)
        self.assertTrue(salvo["disclaimer_accepted"])
        self.assertEqual(salvo["disclaimer_version"], M.DISCLAIMER_VERSAO)

    def test_aceite_antigo_reapresenta_o_aviso_uma_vez_sem_inferir_consentimento(self):
        page, ctrl = _abrir_aviso(_aceite_antigo())
        self.assertIsNotNone(_botao(ctrl, "Aceitar e Continuar"))      # reapresentado
        self.assertFalse(page.clean.called)                           # app não abriu
        _drenar(page)
        self.assertNotIn(M.GA_CONSENT_KEY, page.shared_preferences.dados)   # nada inferido
        _botao(ctrl, "Aceitar e Continuar").on_click(None)
        _drenar(page)
        salvo = _salvo(page)
        self.assertEqual(salvo["disclaimer_version"], M.DISCLAIMER_VERSAO)
        # "uma vez": na abertura seguinte entra direto
        page2, ctrl2 = _abrir_aviso(salvo)
        self.assertIsNone(_botao(ctrl2, "Aceitar e Continuar"))
        self.assertTrue(page2.clean.called or page2.add.called)

    def test_aceite_vigente_entra_direto_e_religa_o_sinal(self):
        vigente = {**M.DEFAULT_SETTINGS, "disclaimer_accepted": True,
                   "disclaimer_version": M.DISCLAIMER_VERSAO}
        page, ctrl = _abrir_aviso(vigente)
        self.assertIsNone(_botao(ctrl, "Aceitar e Continuar"))
        _drenar(page)
        self.assertEqual(page.shared_preferences.dados[M.GA_CONSENT_KEY], M.GA_CONSENT_VALOR)

    def test_apagar_todos_os_dados_remove_o_sinal_do_analytics(self):
        st = montar_estado()
        page = _pagina_com_prefs({})
        page.shared_preferences.dados[M.GA_CONSENT_KEY] = M.GA_CONSENT_VALOR
        raiz = M.build_settings_tab(page, st, MagicMock())
        _botao(list(_percorrer_tudo(raiz)), "Apagar Todos os Dados Locais").on_click(None)
        painel = [n for item in page.overlay for n in _percorrer_tudo(item)]
        _botao(painel, "Apagar Tudo").on_click(None)
        _drenar(page)
        self.assertNotIn(M.GA_CONSENT_KEY, page.shared_preferences.dados)


class TestResetarTudoNaTelaDeBloqueio(unittest.TestCase):
    def test_resetar_tudo_do_esqueci_o_pin_remove_o_sinal_do_analytics(self):
        page, _, campos = _abrir_tela_de_bloqueio(_settings_legado())
        page.shared_preferences.dados[M.GA_CONSENT_KEY] = M.GA_CONSENT_VALOR
        next(c for c in campos if getattr(c, "text", None) == "Esqueci o PIN").on_click(None)
        def _painel():
            return [n for item in page.overlay for n in _percorrer_tudo(item)]
        if _botao(_painel(), "Apagar Tudo e Reiniciar") is None:   # método "code": pede o código antes
            _botao(_painel(), "🗑️ Resetar Tudo").on_click(None)
        _botao(_painel(), "Apagar Tudo e Reiniciar").on_click(None)
        _drenar(page)
        self.assertNotIn(M.GA_CONSENT_KEY, page.shared_preferences.dados)


class TestGaNoDeployEmTextos(unittest.TestCase):
    """O index.html (injetado de site/head_injection.html) não pode carregar o GA sem consentimento,
    e os textos de privacidade não podem prometer o que deixou de ser verdade."""

    def _ler(self, arq):
        with open(arq, encoding="utf-8") as f:
            return f.read()

    def test_deploy_so_carrega_o_ga_apos_o_sinal_de_consentimento(self):
        import re
        d = self._ler(os.path.join("site", "head_injection.html"))
        # nenhuma tag <script src=...googletagmanager...> estática: só criada via JS
        self.assertIsNone(re.search(r'<script[^>]*src="https://www.googletagmanager', d))
        self.assertEqual(d.count("googletagmanager.com/gtag/js"), 1)
        self.assertIn("s.src = 'https://www.googletagmanager.com/gtag/js", d)
        # a chave e o valor lidos pelo JS são os mesmos que o app grava
        self.assertIn("var CHAVE = 'flutter." + M.GA_CONSENT_KEY + "';", d)
        self.assertIn("var VALOR = '" + M.GA_CONSENT_VALOR + "';", d)

    def test_textos_de_privacidade_dizem_a_mesma_coisa(self):
        import re
        arquivos = ("main.py", "tab_ajuda.py", "README.md", "feedback.html")
        for arq in arquivos:
            txt = self._ler(arq)
            with self.subTest(arquivo=arq):
                self.assertNotIn("100% offline", txt)
                self.assertIsNone(re.search(r"nenhum dado sai do( seu)? dispositivo", txt))
                self.assertIn("Google Analytics", txt)
                self.assertIn("Formspree", txt)
        # o aviso legal do app diz que antes do aceite nada vai ao Google
        self.assertIn("Antes de aceitar, nada é enviado ao Google", self._ler("main.py"))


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



class _EventoArrasto:
    """Evento mínimo de fim de arrasto horizontal (só o que o app lê)."""
    def __init__(self, v):
        self.primary_velocity = v


class TestDeslizeDeMes(unittest.TestCase):
    """Deslizar o dedo troca de mês (Calendário, Holerite) e de ano (Feriados).
    O Histórico é uma lista sem mês/ano para trocar: NÃO tem deslize."""

    @staticmethod
    def _montar(fn, **estado):
        st = montar_estado()
        st.update(estado)
        refresh = MagicMock()
        raiz = getattr(M, fn)(pagina_falsa(), st, refresh)
        return raiz, st, refresh

    @staticmethod
    def _e_detector(raiz):
        return type(raiz).__name__ == "GestureDetector"

    def test_direcao_deslize_interpreta_velocidade_e_sinal(self):
        d = importlib.import_module("ui_theme").direcao_deslize
        self.assertEqual(d(-800), 1)    # dedo para a esquerda = seguinte
        self.assertEqual(d(800), -1)    # dedo para a direita = anterior
        self.assertEqual(d(-300), 1)    # no limite conta
        self.assertEqual(d(299), 0)     # lento: ignora
        self.assertEqual(d(0), 0)
        self.assertEqual(d(None), 0)
        self.assertEqual(d("abc"), 0)

    def test_abas_com_mes_ou_ano_tem_detector_e_o_historico_nao(self):
        for fn, tem in (("build_calendar_tab", True), ("build_holerite_tab", True),
                        ("build_holidays_tab", True), ("build_history_tab", False)):
            with self.subTest(aba=fn):
                raiz, _, _ = self._montar(fn)
                self.assertEqual(self._e_detector(raiz), tem)

    def test_detector_expande_e_o_conteudo_continua_rolando(self):
        for fn in ("build_calendar_tab", "build_holerite_tab", "build_holidays_tab"):
            with self.subTest(aba=fn):
                raiz, _, _ = self._montar(fn)
                self.assertTrue(raiz.expand)
                self.assertTrue(raiz.content.expand)
                self.assertIsNotNone(raiz.content.scroll)

    def test_calendario_esquerda_avanca_direita_volta(self):
        raiz, st, refresh = self._montar("build_calendar_tab")
        raiz.on_horizontal_drag_end(_EventoArrasto(-800))
        self.assertEqual((st["cal_year"], st["cal_month"]), (2026, 7))
        refresh.assert_called_once()
        raiz, st, refresh = self._montar("build_calendar_tab")
        raiz.on_horizontal_drag_end(_EventoArrasto(800))
        self.assertEqual((st["cal_year"], st["cal_month"]), (2026, 5))

    def test_calendario_vira_o_ano_em_dezembro_e_janeiro(self):
        raiz, st, _ = self._montar("build_calendar_tab", cal_month=12)
        raiz.on_horizontal_drag_end(_EventoArrasto(-800))
        self.assertEqual((st["cal_year"], st["cal_month"]), (2027, 1))
        raiz, st, _ = self._montar("build_calendar_tab", cal_month=1)
        raiz.on_horizontal_drag_end(_EventoArrasto(800))
        self.assertEqual((st["cal_year"], st["cal_month"]), (2025, 12))

    def test_holerite_troca_de_mes_com_o_estado_proprio(self):
        raiz, st, refresh = self._montar("build_holerite_tab")
        raiz.on_horizontal_drag_end(_EventoArrasto(-800))
        self.assertEqual((st["hol_year"], st["hol_month"]), (2026, 7))
        self.assertEqual(st["cal_month"], 6)   # não mexe no mês do calendário
        refresh.assert_called_once()

    def test_feriados_troca_de_ano(self):
        raiz, st, refresh = self._montar("build_holidays_tab", hol_corp_year=2026)
        raiz.on_horizontal_drag_end(_EventoArrasto(-800))
        self.assertEqual(st["hol_corp_year"], 2027)
        raiz, st, _ = self._montar("build_holidays_tab", hol_corp_year=2026)
        raiz.on_horizontal_drag_end(_EventoArrasto(800))
        self.assertEqual(st["hol_corp_year"], 2025)

    def test_gesto_lento_ou_invalido_nao_troca_nada(self):
        for v in (0, 120, -120, None, "x"):
            for fn, chave in (("build_calendar_tab", "cal_month"),
                              ("build_holerite_tab", "hol_month")):
                with self.subTest(v=v, aba=fn):
                    raiz, st, refresh = self._montar(fn)
                    raiz.on_horizontal_drag_end(_EventoArrasto(v))
                    self.assertEqual(st[chave], 6)
                    refresh.assert_not_called()

    def test_ajuda_explica_o_deslize(self):
        raiz = construir("build_help_tab", montar_estado())
        textos = " ".join(str(getattr(c, "value", "") or "") for c in percorrer(raiz))
        self.assertIn("Trocar de Mês Deslizando", textos)

def _luminancia(hexcor: str) -> float:
    def canal(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hexcor[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def _contraste(a: str, b: str) -> float:
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class TestPaletasEPersonalizacao(unittest.TestCase):
    """v2.66: temas (claro/escuro/Nord/Dracula/Gruvbox) e tamanho da interface."""

    # (texto, fundos em que ele aparece) — mínimo WCAG AA 4,5:1
    PARES = (
        ("TEXT_PRIMARY", ("BG_DEEP", "BG_CARD", "BG_SURFACE")),
        ("TEXT_SECONDARY", ("BG_DEEP", "BG_CARD")),
        ("TEXT_MUTED", ("BG_DEEP", "BG_CARD")),
        ("TEXT_HINT", ("BG_CARD", "BG_INPUT")),
        ("TEXT_INPUT", ("BG_INPUT", "BG_CARD")),
        ("ACCENT_LITE", ("BG_DEEP", "BG_CARD")),
        ("ACCENT_TEXT", ("BG_DEEP", "BG_CARD")),
        ("SUCCESS", ("BG_DEEP", "BG_CARD")),
        ("WARNING", ("BG_DEEP", "BG_CARD")),
        ("DANGER", ("BG_DEEP", "BG_CARD")),
        ("YEN_GOLD", ("BG_DEEP", "BG_CARD")),
        ("TEXT_SOFT", ("BG_CODE", "BG_PANEL", "BG_CARD")),
        ("TEXT_SOFT2", ("BG_CODE", "BG_PANEL", "BG_CARD")),
        ("TEXT_DIM", ("BG_CODE", "BG_PANEL", "BG_CARD")),
        ("TEXT_CELL", ("BG_CELL", "BG_CELL_ALT")),
        ("SAT_TEXT", ("BG_CELL", "BG_CELL_ALT")),
        ("SUN_TEXT", ("BG_CELL", "BG_CELL_ALT")),
        ("TEXT_PRIMARY", ("BG_TINT",)),
        ("YUKYU_TEXT", ("BG_CARD",)),
        ("DOMINGO_TEXT", ("BG_CARD",)),
        ("TEXT_SECONDARY", ("BG_SURFACE",)),
    )

    def setUp(self):
        import ui_theme
        self.ui = ui_theme
        self.addCleanup(ui_theme.set_theme, "dark")
        self.addCleanup(ui_theme.set_font_scale, 1.0)

    def test_toda_paleta_tem_todos_os_tokens_em_hexadecimal(self):
        self.assertGreaterEqual(len(self.ui.PALETAS), 5)
        for nome, pal in self.ui.PALETAS.items():
            with self.subTest(tema=nome):
                self.assertEqual(set(pal), set(self.ui.TOKENS_TEMA))
                for tok, v in pal.items():
                    self.assertRegex(v, r"^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$", tok)

    def test_contraste_minimo_aa_nas_paletas_novas(self):
        for nome, pal in self.ui.PALETAS.items():
            if nome == "dark":      # a escura é a de sempre: não muda
                continue
            for texto, fundos in self.PARES:
                for fundo in fundos:
                    with self.subTest(tema=nome, texto=texto, fundo=fundo):
                        self.assertGreaterEqual(_contraste(pal[texto], pal[fundo]), 4.5)

    def test_temas_disponiveis_batem_com_as_paletas(self):
        ids = [i for i, _ in self.ui.TEMAS_DISPONIVEIS]
        self.assertEqual(set(ids), set(self.ui.PALETAS))
        self.assertEqual(ids[0], "dark")
        self.assertTrue(self.ui.tema_e_claro("light"))
        self.assertFalse(self.ui.tema_e_claro("nord"))

    def test_aplicar_aparencia_troca_e_volta(self):
        self.ui.aplicar_aparencia({"theme": "light", "ui_font_scale": 1.3})
        self.assertEqual(self.ui.tema_atual(), "light")
        self.assertEqual(self.ui.BG_CARD, "#FFFFFF")
        self.assertEqual(M.BG_CARD, "#FFFFFF")          # main.py acompanha
        self.assertEqual(self.ui.fs(14), 18)
        self.ui.aplicar_aparencia({})                   # sem campos = padrão
        self.assertEqual(self.ui.tema_atual(), "dark")
        self.assertEqual(self.ui.fs(14), 14)

    def test_valores_invalidos_caem_no_padrao(self):
        self.ui.aplicar_aparencia({"theme": "neon", "ui_font_scale": 9})
        self.assertEqual(self.ui.tema_atual(), "dark")
        self.assertEqual(self.ui.fs(10), 10)
        self.ui.aplicar_aparencia({"theme": None, "ui_font_scale": "abc"})
        self.assertEqual(self.ui.fs(10), 10)

    def test_padroes_de_settings_nao_mudam_o_app(self):
        self.assertEqual(M.DEFAULT_SETTINGS["theme"], "dark")
        self.assertEqual(M.DEFAULT_SETTINGS["ui_font_scale"], 1.0)

    def test_modulo_com_outro_nome_tambem_recebe_o_tema(self):
        """O main.py do Flet pode ser carregado com qualquer nome de módulo; o
        tema tem de chegar nele mesmo assim (bug visto no celular: fundo escuro
        com texto de tema claro)."""
        fake = types.ModuleType("flet_script_qualquer")
        fake.TOKENS_TEMA = self.ui.TOKENS_TEMA
        fake.BG_DEEP = self.ui.BG_DEEP
        sys.modules["flet_script_qualquer"] = fake
        try:
            self.ui.set_theme("light")
            self.assertEqual(fake.BG_DEEP, self.ui.PALETA_CLARA["BG_DEEP"])
            self.ui.set_theme("dark")
            self.assertEqual(fake.BG_DEEP, self.ui.PALETA_ESCURA["BG_DEEP"])
        finally:
            del sys.modules["flet_script_qualquer"]

    def test_botoes_turquesa_usam_o_padrao_dos_botoes_4x2_5x2(self):
        """Padrão único: fundo ACCENT + texto #121212 (como os botões 4×2/5×2
        selecionados). Nenhum botão usa mais o turquesa escuro ACCENT_DARK."""
        import re
        for arq in ("main.py", "tab_config.py", "tab_feriados.py", "tab_ajuda.py",
                    "tab_historico.py", "tab_holerite.py", "tab_calendario.py"):
            with open(arq, encoding="utf-8") as f:
                self.assertNotIn("ButtonStyle(bgcolor=ACCENT_DARK", f.read(), arq)

    def test_fundo_das_janelas_acompanha_o_tema(self):
        self.assertEqual(self.ui.PALETA_ESCURA["SCRIM"], "#CC000000")
        self.assertEqual(len(self.ui.PALETA_CLARA["SCRIM"]), 9)      # com transparência
        self.assertGreater(_luminancia("#" + self.ui.PALETA_CLARA["SCRIM"][3:]), 0.6)
        page = pagina_falsa()
        raiz = M.build_settings_tab(page, montar_estado(), MagicMock())
        self.ui.set_theme("light")
        try:
            achar_botao(raiz, "🎨 Personalizar aparência").on_click(None)
            self.assertEqual(page.overlay[0].bgcolor, self.ui.PALETA_CLARA["SCRIM"])
        finally:
            self.ui.set_theme("dark")

    def test_main_fora_do_sys_modules_se_atualiza_sozinho(self):
        """Bug do celular (v2.66.2): o Flet roda o main.py via runpy, fora de
        sys.modules; o set_theme() não o alcançava e o fundo ficava escuro."""
        guardados = {n: sys.modules.pop(n) for n in ("main", "__main__") if sys.modules.get(n) is M}
        try:
            self.ui.set_theme("light")
            self.assertEqual(M.BG_DEEP, self.ui.PALETA_ESCURA["BG_DEEP"])   # não alcançado
            M._sincronizar_tokens()
            self.assertEqual(M.BG_DEEP, self.ui.PALETA_CLARA["BG_DEEP"])
            self.assertEqual(M.SCRIM, self.ui.PALETA_CLARA["SCRIM"])
        finally:
            sys.modules.update(guardados)
            self.ui.set_theme("dark")
            M._sincronizar_tokens()

    def test_paginas_compartilhar_e_relatar_seguem_o_tema(self):
        """Os botões da Ajuda abrem páginas do site: o app passa ?tema= e as páginas
        pintam com a mesma paleta (bug visto no celular: ficavam sempre escuras)."""
        for arq in ("feedback.html", "compartilhar.html"):
            with open(arq, encoding="utf-8") as f:
                html = f.read()
            self.assertIn("get('tema')", html, arq)
            for tid, pal in self.ui.PALETAS.items():
                if tid == "dark":
                    continue
                self.assertIn(f"{tid}: {{", html, (arq, tid))
                for chave, cor in (("bg-deep", "BG_DEEP"), ("bg-card", "BG_CARD"),
                                   ("text-primary", "TEXT_PRIMARY")):
                    self.assertIn(f"'{chave}': '{pal[cor]}'", html, (arq, tid, chave))
        for arq in ("feedback.html",):
            with open(arq, encoding="utf-8") as f:
                self.assertIn("var(--warn-bg", f.read())

    def test_ajuda_repassa_o_tema_nos_links(self):
        for tid in ("dark", "light", "nord"):
            self.ui.set_theme(tid)
            raiz = M.build_help_tab(pagina_falsa(), montar_estado(), MagicMock())
            urls = [getattr(c, "url", None) for c in percorrer(raiz)]
            self.assertTrue(any(u and u.endswith(f"compartilhar.html?tema={tid}") for u in urls), tid)
            self.assertTrue(any(u and "feedback.html?build=" in u and u.endswith(f"&tema={tid}")
                                for u in urls), tid)

    def test_holerite_com_fonte_grande_rotulos_quebram_linha(self):
        """Fonte Média/Grande: o rótulo de cada linha do holerite tem de poder
        quebrar (expand=True) em vez de estourar a linha ao lado do valor."""
        import ui_theme
        self.addCleanup(ui_theme.set_font_scale, 1.0)
        for escala in (1.0, 1.15, 1.3):
            ui_theme.set_font_scale(escala)
            raiz = M.build_holerite_tab(pagina_falsa(), montar_estado(), MagicMock())
            linhas = [c for c in percorrer(raiz)
                      if len(getattr(c, "controls", None) or []) == 2
                      and "SPACE_BETWEEN" in str(getattr(c, "alignment", ""))
                      and type(c.controls[0]).__name__ == "Text"
                      and str(getattr(c.controls[1], "value", "")).startswith("¥")]
            self.assertGreaterEqual(len(linhas), 10, escala)
            for ln in linhas:
                self.assertTrue(ln.controls[0].expand, (escala, ln.controls[0].value))
        # títulos de seção acompanham a escala
        ui_theme.set_font_scale(1.3)
        self.assertEqual(ui_theme.section_header("X").content.size, 17)

    def test_fundo_claro_e_cinza_e_cartao_branco(self):
        pal = self.ui.PALETA_CLARA
        self.assertEqual(pal["BG_CARD"], "#FFFFFF")
        self.assertNotEqual(pal["BG_DEEP"], pal["BG_CARD"])
        self.assertGreater(_luminancia(pal["BG_DEEP"]), 0.75)

    def test_celula_de_feriado_corporativo_tem_numero_branco(self):
        raiz = M.build_holidays_tab(pagina_falsa(), montar_estado(), MagicMock())
        achados = [c for c in percorrer(raiz)
                   if getattr(c, "bgcolor", None) == "#B45309"
                   and getattr(c, "content", None) is not None]
        for c in achados:
            self.assertEqual(c.content.color, "#FFFFFF")

    def test_botao_abre_a_janela_e_escolher_tema_salva_e_repinta(self):
        st = montar_estado()
        page = pagina_falsa()
        chamadas = []
        raiz = M.build_settings_tab(page, st, lambda: chamadas.append("refresh"))
        achar_botao(raiz, "🎨 Personalizar aparência").on_click(None)
        self.assertEqual(len(page.overlay), 1)
        for rotulo in ("✓ Escuro", "Claro", "Nord", "Dracula", "Gruvbox",
                       "✓ Padrão", "Médio", "Grande"):
            achar_botao(page.overlay[0], rotulo)
        achar_botao(page.overlay[0], "Claro").on_click(None)
        self.assertEqual(st["settings"]["theme"], "light")
        self.assertEqual(chamadas, ["refresh"])
        self.assertEqual(len(page.overlay), 1)          # reaberta, sem duplicar
        achar_botao(page.overlay[0], "Grande").on_click(None)
        self.assertEqual(st["settings"]["ui_font_scale"], 1.3)
        self.assertEqual(chamadas, ["refresh", "refresh"])

    def test_escolher_o_que_ja_esta_ativo_nao_faz_nada(self):
        st = montar_estado()
        page = pagina_falsa()
        chamadas = []
        raiz = M.build_settings_tab(page, st, lambda: chamadas.append("refresh"))
        achar_botao(raiz, "🎨 Personalizar aparência").on_click(None)
        achar_botao(page.overlay[0], "✓ Escuro").on_click(None)
        self.assertEqual(chamadas, [])


class TestDiasTrabalhadosNoCalendario(unittest.TestCase):
    """v2.67: chip "💼 N dias trabalhados" ao lado do grupo."""

    def _textos(self, st):
        raiz = construir("build_calendar_tab", st)
        return [str(getattr(c, "value", "") or "") for c in percorrer(raiz)]

    def _chip(self, st):
        return [t for t in self._textos(st) if t.startswith("💼")]

    def test_mostra_a_contagem_do_mes_em_tela(self):
        st = montar_estado()
        chip = self._chip(st)
        self.assertEqual(len(chip), 1)
        cfg = M.cycle_cfg_from_settings(st["settings"])
        cycle, _ = M.generate_cycle_for_month(2026, 6, cfg, st["settings"].get("cycle_eras") or [])
        esperado = M.contar_dias_mes(2026, 6, cycle, st["overrides"].get("2026-06", {}),
                                     sorted(set(st["holidays"].get("2026-06", [])) |
                                            set(st["holidays_corp"].get("2026-06", []))),
                                     st["holidays_corp"].get("2026-06", []))["trabalhados"]
        self.assertIn(f"💼 {esperado} ", chip[0])

    def test_muda_de_mes_junto_com_a_navegacao(self):
        st = montar_estado()
        junho = self._chip(st)[0]
        st["cal_month"] = 2
        fev = self._chip(st)[0]
        self.assertTrue(junho.startswith("💼") and fev.startswith("💼"))
        # ciclo 4x2: número de dias trabalhados é diferente entre meses de tamanhos diferentes
        st["cal_month"] = 6
        self.assertEqual(self._chip(st)[0], junho)

    def test_falta_diminui_e_aparece_no_detalhe(self):
        st = montar_estado(vazio=True)
        antes = self._chip(st)[0]
        n_antes = int(antes.split()[1])
        cfg = M.cycle_cfg_from_settings(st["settings"])
        cycle, _ = M.generate_cycle_for_month(2026, 6, cfg, [])
        dia = next(d for d, v in cycle.items() if v == "work" and d != 7 and
                   __import__("datetime").date(2026, 6, d).weekday() != 6)
        st["overrides"].setdefault("2026-06", {})[str(dia)] = {"status": "absent"}
        depois = self._chip(st)[0]
        self.assertEqual(int(depois.split()[1]), n_antes - 1)
        self.assertIn("Faltas 1", self._textos(st))

    def test_aparece_tambem_sem_o_selo_do_grupo(self):
        st = montar_estado(cycle_type="5x2")
        textos = self._textos(st)
        self.assertEqual(len([t for t in textos if t.startswith("💼")]), 1)
        self.assertFalse(any(t.startswith("📅 Escala do Grupo") for t in textos))


class TestInfraTema(unittest.TestCase):
    """PR B: infraestrutura de tema. O tema escuro tem de ser identico ao antigo."""

    def setUp(self):
        import ui_theme
        self.ui = ui_theme
        self.addCleanup(ui_theme.set_theme, "dark")

    def test_paleta_escura_cobre_todos_os_tokens(self):
        self.assertEqual(set(self.ui.PALETA_ESCURA), set(self.ui.TOKENS_TEMA))
        for nome, valor in self.ui.PALETA_ESCURA.items():
            self.assertIsInstance(valor, str, nome)
            self.assertRegex(valor, r"^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$", nome)

    def test_valores_escuros_historicos(self):
        for nome, esperado in (("BORDER", "#333333"), ("TEXT_HINT", "#A0A0A0"),
                               ("BG_INPUT", "#2A2A2A"), ("BG_PANEL", "#1A1A1A")):
            self.assertEqual(getattr(self.ui, nome).lower(), esperado.lower())

    def test_set_theme_escuro_e_idempotente(self):
        antes = {n: getattr(self.ui, n) for n in self.ui.TOKENS_TEMA}
        self.ui.set_theme("dark")
        self.assertEqual(antes, {n: getattr(self.ui, n) for n in self.ui.TOKENS_TEMA})
        self.assertEqual(self.ui.tema_atual(), "dark")

    def test_tema_invalido_cai_no_escuro(self):
        self.assertEqual(self.ui.tema_valido("neon"), "dark")
        self.assertEqual(self.ui.tema_valido("dark"), "dark")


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
