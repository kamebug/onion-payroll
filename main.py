"""
Onion Payroll — Factory Shift Manager
Compatível com Flet 0.85.x
Todas as correções de API aplicadas.
"""

import flet as ft
import json
import math
import calendar
import asyncio
import hashlib
import secrets
from datetime import date, datetime, timedelta
from typing import Optional

# pyfetch só existe no modo web (Pyodide) — em modo desktop (python main.py
# local), essa importação falha e o app cai de volta pro JP_HOLIDAYS_BUILTIN
# sem tentar buscar nada pela rede. httpx NÃO é usado aqui de propósito:
# tem bugs conhecidos e reportados no próprio repositório do Flet quando
# usado dentro do Pyodide (issues #4926 e #4840).
try:
    from pyodide.http import pyfetch
except ImportError:
    pyfetch = None


class _ValueHolder:
    """Substituto mínimo para ft.Dropdown quando convertido para botões —
    mantém a mesma interface `.value` usada no resto do código, sem
    precisar reescrever todos os pontos de leitura."""
    def __init__(self, value=None):
        self.value = value

# ────────────────────────────────────
#  BUSINESS LOGIC — movida para payroll_calc.py (Fase 5)
# ────────────────────────────────────
# O motor de cálculo puro vive em payroll_calc.py (sem dependência de Flet).
# main.py reexporta os mesmos nomes, então o restante do app não muda.
# payroll_calc.py entra no build automaticamente (tools/montar_site.py copia todo .py de produção).
from payroll_calc import (
    shisha_gofuuu,
    normalize_hhmm,
    normalize_date,
    jikyuu_vigente_para_mes,
    fixed_bonus_vigente_para_mes,
    monthly_allowance_vigente_para_mes,
    parse_e_mesclar_feriados_corp_csv,
    desconto_real_para_mes,
    hash_pin,
    pin_verificar,
    pin_migrar_se_preciso,
    recuperacao_verificar,
    recuperacao_migrar_se_preciso,
    normalize_yyyymm,
    parse_hhmm,
    minutes_between,
    truncate_minutes,
    night_minutes_in_range,
    _anchor_to_shift,
    night_minutes_worked,
    build_timeline_segments,
    calcular_presenca_mensal,
    contar_dias_mes,
    calculate_shift_pay,
    generate_4x2_calendar,
    generate_weekly_calendar,
    generate_alternating_calendar,
    generate_alternating_monthly_calendar,
    _add_months,
    calcular_yukyu,
    CYCLE_CFG_KEYS,
    cycle_cfg_from_settings,
    cycle_cfg_for_date,
    _generate_cycle_single,
    generate_cycle_for_month,
    compute_monthly_forecast,
    BACKUP_APP,
    BACKUP_SCHEMA,
    BACKUP_CREDENCIAIS,
    BACKUP_CAMPOS_LOCAIS,
    _BACKUP_MAX_CHARS,
    backup_exportar,
    _backup_mes_valido,
    _backup_num,
    _backup_tipo_ok,
    _backup_validar_feriados,
    backup_validar,
    backup_montar_estado,
    PIN_ALGO_PBKDF2,
    PIN_PBKDF2_ITERACOES,
    _PIN_ITER_MAX,
    _pbkdf2_sha256_puro,
    hash_pin_pbkdf2,
    _iter_valido,
    verificar_credencial,
    pin_definir,
    recuperacao_definir,
    pin_remover,
    DISCLAIMER_VERSAO,
    GA_CONSENT_KEY,
    GA_CONSENT_VALOR,
    disclaimer_vigente,
)  # noqa: F401

# ─────────────────────────────────────────────
#  MODAL HELPER — compatível com Flet 0.85
# ─────────────────────────────────────────────

def show_modal(page: ft.Page, title: str, content: ft.Control,
               actions: list, bgcolor: str = "#FFFFFF"):
    """Exibe um modal usando page.overlay (compatível com Flet 0.85)."""
    def _close(_=None):
        if _overlay in page.overlay:
            page.overlay.remove(_overlay)
        page.update()

    # Injetar _close nos botões que têm on_click=None (marcador)
    for btn in actions:
        if hasattr(btn, '_close_marker'):
            btn.on_click = lambda _: _close()

    _panel = ft.Container(
        content=ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Text(title, size=fs(14), color="#1A2535",
                                weight=ft.FontWeight.W_700, expand=True),
                        ft.TextButton("✕", on_click=lambda _: _close(),
                                      style=ft.ButtonStyle(color="#64748B")),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Divider(height=1, color=BORDER),
                content,
                ft.Divider(height=1, color=BORDER),
                ft.Row(controls=actions,
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ],
            spacing=10, tight=True,
            scroll=ft.ScrollMode.AUTO,
        ),
        bgcolor=bgcolor,
        border_radius=16,
        padding=16,
        width=min(360, int((page.width or 420) * 0.92)),
        border=ft.Border.all(1, BORDER),
        shadow=ft.BoxShadow(blur_radius=20, color="#00000088",
                            offset=ft.Offset(0, 4)),
    )

    _overlay = ft.Container(
        content=ft.Column(
            controls=[_panel],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor="#88000000",
        expand=True,
        alignment=ft.Alignment(0, 0),
        on_click=lambda _: _close(),
    )
    # Evitar fechar ao clicar no painel
    _panel.on_click = lambda e: e.stop_propagation() if hasattr(e, 'stop_propagation') else None

    page.overlay.append(_overlay)
    page.update()
    return _close


# ─────────────────────────────────────────────
#  STORAGE
# ─────────────────────────────────────────────

KEY_SETTINGS  = "onion_settings"
KEY_HISTORY   = "onion_history"
KEY_OVERRIDES = "onion_overrides"
KEY_HOLIDAYS  = "onion_holidays"


# Feriados japoneses 2025-2026 embutidos no app
JP_HOLIDAYS_BUILTIN = {
    "2025-01": [1, 13],
    "2025-02": [11, 23, 24],
    "2025-03": [20],
    "2025-04": [29],
    "2025-05": [3, 4, 5, 6],
    "2025-07": [21],
    "2025-08": [11],
    "2025-09": [15, 23],
    "2025-10": [13],
    "2025-11": [3, 23, 24],
    "2025-12": [31],
    "2026-01": [1, 12],
    "2026-02": [11, 23],
    "2026-03": [20],
    "2026-04": [29],
    "2026-05": [3, 4, 5, 6],
    "2026-07": [20],
    "2026-08": [11],
    "2026-09": [21, 22, 23],
    "2026-10": [12],
    "2026-11": [3, 23],
    "2026-12": [31],
}

# Nomes dos feriados nacionais — jp, romaji, pt. Datas móveis calculadas
# e verificadas contra o dia da semana real (Python datetime) e fontes
# oficiais, não digitadas de memória. Cobre só 2025-2026 (mesmo range do
# JP_HOLIDAYS_BUILTIN acima) — feriados buscados automaticamente via
# fetch_updated_holidays() para anos futuros não têm nome aqui ainda; o
# modal simplesmente não mostra nome nesse caso (sem erro).
JP_HOLIDAY_NAMES_BUILTIN = {
    "2025-01-01": ("元日", "Ganjitsu", "Ano Novo"),
    "2025-01-13": ("成人の日", "Seijin no Hi", "Dia da Maioridade"),
    "2025-02-11": ("建国記念の日", "Kenkoku Kinen no Hi", "Dia da Fundação Nacional"),
    "2025-02-23": ("天皇誕生日", "Tennō Tanjōbi", "Aniversário do Imperador"),
    "2025-02-24": ("振替休日", "Furikae Kyūjitsu", "Feriado Substituto"),
    "2025-03-20": ("春分の日", "Shunbun no Hi", "Equinócio de Primavera"),
    "2025-04-29": ("昭和の日", "Shōwa no Hi", "Dia de Shōwa"),
    "2025-05-03": ("憲法記念日", "Kenpō Kinenbi", "Dia da Constituição"),
    "2025-05-04": ("みどりの日", "Midori no Hi", "Dia do Verde"),
    "2025-05-05": ("こどもの日", "Kodomo no Hi", "Dia das Crianças"),
    "2025-05-06": ("振替休日", "Furikae Kyūjitsu", "Feriado Substituto"),
    "2025-07-21": ("海の日", "Umi no Hi", "Dia do Mar"),
    "2025-08-11": ("山の日", "Yama no Hi", "Dia da Montanha"),
    "2025-09-15": ("敬老の日", "Keirō no Hi", "Dia do Respeito aos Idosos"),
    "2025-09-23": ("秋分の日", "Shūbun no Hi", "Equinócio de Outono"),
    "2025-10-13": ("スポーツの日", "Supōtsu no Hi", "Dia do Esporte"),
    "2025-11-03": ("文化の日", "Bunka no Hi", "Dia da Cultura"),
    "2025-11-23": ("勤労感謝の日", "Kinrō Kansha no Hi", "Dia de Ação de Graças pelo Trabalho"),
    "2025-11-24": ("振替休日", "Furikae Kyūjitsu", "Feriado Substituto"),
    "2025-12-31": ("大晦日", "Ōmisoka", "Véspera de Ano Novo (não é feriado oficial, uso comum)"),
    "2026-01-01": ("元日", "Ganjitsu", "Ano Novo"),
    "2026-01-12": ("成人の日", "Seijin no Hi", "Dia da Maioridade"),
    "2026-02-11": ("建国記念の日", "Kenkoku Kinen no Hi", "Dia da Fundação Nacional"),
    "2026-02-23": ("天皇誕生日", "Tennō Tanjōbi", "Aniversário do Imperador"),
    "2026-03-20": ("春分の日", "Shunbun no Hi", "Equinócio de Primavera"),
    "2026-04-29": ("昭和の日", "Shōwa no Hi", "Dia de Shōwa"),
    "2026-05-03": ("憲法記念日", "Kenpō Kinenbi", "Dia da Constituição"),
    "2026-05-04": ("みどりの日", "Midori no Hi", "Dia do Verde"),
    "2026-05-05": ("こどもの日", "Kodomo no Hi", "Dia das Crianças"),
    "2026-05-06": ("振替休日", "Furikae Kyūjitsu", "Feriado Substituto"),
    "2026-07-20": ("海の日", "Umi no Hi", "Dia do Mar"),
    "2026-08-11": ("山の日", "Yama no Hi", "Dia da Montanha"),
    "2026-09-21": ("敬老の日", "Keirō no Hi", "Dia do Respeito aos Idosos"),
    "2026-09-22": ("国民の休日", "Kokumin no Kyūjitsu", "Feriado Nacional (dia entre dois feriados)"),
    "2026-09-23": ("秋分の日", "Shūbun no Hi", "Equinócio de Outono"),
    "2026-10-12": ("スポーツの日", "Supōtsu no Hi", "Dia do Esporte"),
    "2026-11-03": ("文化の日", "Bunka no Hi", "Dia da Cultura"),
    "2026-11-23": ("勤労感謝の日", "Kinrō Kansha no Hi", "Dia de Ação de Graças pelo Trabalho"),
    "2026-12-31": ("大晦日", "Ōmisoka", "Véspera de Ano Novo (não é feriado oficial, uso comum)"),
}


async def fetch_feriados_empresa() -> Optional[str]:
    """Busca feriados-empresa.csv (publicado manualmente pelo mantenedor
    na raiz do repositório, uma data por linha) em tempo de execução.
    Mesmo padrão de fetch_updated_holidays() — só funciona no modo web
    (Pyodide), nunca lança exceção, retorna None em qualquer falha
    (offline, arquivo ainda não publicado, timeout, etc.).
    """
    if pyfetch is None:
        return None
    try:
        resp = await asyncio.wait_for(pyfetch("feriados-empresa.csv", method="GET"), timeout=5)
        if resp.status != 200:
            return None
        texto = await asyncio.wait_for(resp.string(), timeout=5)
        if not texto or not texto.strip():
            return None
        return texto
    except Exception:
        return None


async def fetch_updated_holidays() -> Optional[dict]:
    """Busca holidays.json (gerado uma vez por ano por um GitHub Action,
    a partir do CSV oficial do Gabinete do Governo japonês) em tempo de
    execução. Só funciona no modo web (Pyodide) — em desktop, ou se a
    busca falhar/der timeout por qualquer motivo (offline, primeira
    visita sem cache, arquivo ainda não existe), retorna None e quem
    chamou continua usando JP_HOLIDAYS_BUILTIN como reserva. Nunca
    lança exceção — falha sempre em silêncio, de propósito.
    """
    if pyfetch is None:
        return None
    try:
        resp = await asyncio.wait_for(pyfetch("holidays.json", method="GET"), timeout=5)
        if resp.status != 200:
            return None
        data = await asyncio.wait_for(resp.json(), timeout=5)
        if not isinstance(data, dict) or not data:
            return None
        return data
    except Exception:
        return None


DEFAULT_SETTINGS = {
    "jikyuu": 1500, "group": "B", "anchor_date": date.today().isoformat(),
    "hire_date": None,  # Data de Admissão — separada de anchor_date (turno), usada só para Yukyu
    "odd_bonus": 50000, "deduction_mode": "historical", "fixed_deduction": 45000,
    "block": 1, "round_mode": "truncate", "pin_enabled": False,
    # v2.49: Taxa de Referência (premium_allowances_monthly/
    # premium_standard_hours/night_addon_extra) DESCONTINUADA — sempre
    # ficou escondida atrás de um switch desligado, nunca exposta na
    # tela. Substituída por wage_round_mode + use_leader_addon, que
    # reaproveitam o campo fixed_monthly_bonus já existente em vez de
    # duplicar o valor num campo separado.
    "wage_round_mode": "up", "use_leader_addon": False,
    "leader_addon_hours": 168,
    "night_interval_minutes": 0,
    "kyujitsu_rate_mode": "1.35",  # v2.56: taxa de 休日出勤 (所定休日) —
        # "1.35" (padrão, preserva comportamento anterior à v2.56),
        # "1.25", ou "normal" (dia comum, sem taxa de feriado). Domingo
        # (法定休日) nunca lê essa configuração — sempre 1,35x fixo.
    "anchor_group": None,
    "cycle_eras": [],  # v2.61: escalas antigas travadas ({"until": data, ...escala})
    "cycle_type_confirmed": False,
    "disclaimer_accepted": False,
    "disclaimer_accepted_at": None,  # timestamp ISO de quando o usuário clicou Aceitar
    "break_periods_enabled": False,   # recurso avançado opcional (v2.33)
    "break_periods_detailed": [],     # lista de {"start":"HH:MM","end":"HH:MM"}
    "seikaikin_threshold_pct": 100,   # limiar do 精皆勤手当 (adicional de assiduidade, opcional por empresa)
    "shift_type": "night", "shift_start": "20:35", "shift_end": "08:35",
    "shift_break": 65, "shift_ot": "06:35", "extra_bonus": 0,
    "fixed_monthly_bonus": 0,  # adicional fixo todo mês (ex: liderança)
    "monthly_allowance": 0,  # abono mensal separado, não afeta arredondamento
    "theme": "dark",         # v2.66: "dark" | "light" | "nord" | "dracula" | "gruvbox"
    "ui_font_scale": 1.0,    # v2.66: 1.0 | 1.15 | 1.3 (tamanho da interface)
    "cycle_type": "4x2",  # "4x2" | "5x2" | "alternating" | "alternating_monthly"
    "alt_monthly_rest_pattern": "5x2",  # "5x2" | "4x2" — só usado em alternating_monthly
    "shift_anchor_date": None,  # só usado em alternating_monthly (mês de referência diurno)
    "shift_start_day": "08:35", "shift_end_day": "20:35",
    "shift_start_night": "20:35", "shift_end_night": "08:35",
}


# Cache em memória — espelha o storage persistente
_mem_cache: dict = {}


def _has_shared_prefs(page: ft.Page) -> bool:
    """Verifica se page.shared_preferences existe (Flet >= 0.80)."""
    try:
        sp = page.shared_preferences
        return sp is not None
    except Exception:
        return False


def load_json(page: ft.Page, key: str, default):
    """Lê do cache em memória (já populado no boot, de forma síncrona
    a partir dos dados carregados via shared_preferences assíncrono)."""
    if key in _mem_cache:
        return _mem_cache[key]
    return default


def save_json(page: ft.Page, key: str, value):
    """Salva no cache em memória IMEDIATAMENTE (síncrono — a UI sempre
    reflete o dado mais recente), e dispara a gravação persistente em
    segundo plano via page.shared_preferences (API atual do Flet,
    assíncrona). Isso é 'fire and forget': não bloqueia a UI, mas
    garante persistência real em disco do dispositivo."""
    _mem_cache[key] = value
    serialized = json.dumps(value)

    async def _persist():
        try:
            if _has_shared_prefs(page):
                await page.shared_preferences.set(key, serialized)
        except Exception:
            pass

    try:
        page.run_task(_persist)
    except Exception:
        pass


def gravar_consentimento_ga(page: ft.Page):
    """Grava no armazenamento do navegador o sinal que o index.html lê para
    carregar o Google Analytics (chave `flutter.<GA_CONSENT_KEY>`, valor
    GA_CONSENT_VALOR). Só é chamado DEPOIS do aceite do aviso legal vigente
    (Fase 8). Se a gravação falhar, o GA simplesmente não carrega."""
    async def _persist():
        try:
            if _has_shared_prefs(page):
                await page.shared_preferences.set(GA_CONSENT_KEY, GA_CONSENT_VALOR)
        except Exception:
            pass

    try:
        page.run_task(_persist)
    except Exception:
        pass


def remove_storage(page: ft.Page, key: str):
    _mem_cache.pop(key, None)

    async def _remove():
        try:
            if _has_shared_prefs(page):
                await page.shared_preferences.remove(key)
        except Exception:
            pass

    try:
        page.run_task(_remove)
    except Exception:
        pass


async def boot_load_storage(page: ft.Page):
    """Lê todos os dados persistidos via shared_preferences (API atual
    do Flet >= 0.80, assíncrona) e popula o cache em memória.

    Esta função é async e DEVE ser aguardada (await) antes de montar
    a UI, garantindo que os dados salvos anteriormente estejam
    disponíveis assim que o app aparecer na tela."""
    if not _has_shared_prefs(page):
        return
    for key in (KEY_SETTINGS, KEY_HISTORY, KEY_OVERRIDES,
                KEY_HOLIDAYS, "onion_holidays_corp"):
        try:
            raw = await page.shared_preferences.get(key)
        except Exception:
            raw = None

        if raw and raw not in ("null", "undefined", None, ""):
            try:
                _mem_cache[key] = json.loads(raw)
            except Exception:
                pass


# ─────────────────────────────────────────────
#  TOKENS
# ─────────────────────────────────────────────

# Cores, escala e helpers de layout moram em ui_theme.py (Fase 6.0); main.py
# reexporta os mesmos nomes. ui_theme.py entra no build automaticamente (tools/montar_site.py).
from ui_theme import (
    GRAY_50,
    GRAY_100,
    GRAY_200,
    GRAY_300,
    GRAY_400,
    GRAY_600,
    GRAY_800,
    GRAY_900,
    CAL_SUNDAY_WORK,
    BG_DEEP,
    BG_CARD,
    BG_SURFACE,
    ACCENT,
    ACCENT_LITE,
    ACCENT_DARK,
    WORK_COLOR,
    OFF_COLOR,
    HOL_COLOR,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_MUTED,
    SUCCESS,
    WARNING,
    DANGER,
    YEN_GOLD,
    HEADER_BG,
    NAV_BG,
    NAV_BORDER,
    CAL_YUKYU,
    CAL_CORP,
    CAL_KYUJITSU,
    CAL_TEXT_KYUJITSU,
    CAL_MODIF,
    CAL_TEXT_WORK,
    CAL_TEXT_OFF,
    CAL_TEXT_HOL,
    CAL_TEXT_CORP,
    CAL_TEXT_YUKYU,
    CAL_TEXT_MODIF,
    CAL_BORDER_WORK,
    CAL_BORDER_OFF,
    card,
    divider,
    yen,
    section_header,
    scaled,
    set_scale,
    SWIPE_VELOCIDADE_MIN,
    direcao_deslize,
    com_deslize,
    BORDER,
    TEXT_HINT,
    BG_INPUT,
    TEXT_INPUT,
    ACCENT_FOCUS,
    BG_TINT,
    BG_PANEL,
    BG_CODE,
    TEXT_SOFT,
    TEXT_SOFT2,
    TEXT_DIM,
    CELL_BORDER,
    LEG_BORDER,
    SAT_TEXT,
    SUN_TEXT,
    BG_CELL,
    BG_CELL_ALT,
    CELL_LINE,
    TEXT_CELL,
    TOKENS_TEMA,
    PALETA_ESCURA,
    PALETAS,
    _MODULOS_COM_TOKENS,
    TEMA_ESTADO,
    tema_valido,
    set_theme,
    tema_atual,
    ACCENT_TEXT, fs, _paleta, PALETA_CLARA, PALETA_NORD, PALETA_DRACULA,
    PALETA_GRUVBOX, TEMAS_DISPONIVEIS, TEMAS_CLAROS, tema_e_claro, ESCALAS_FONTE,
    FONT_SCALE, escala_fonte_valida, set_font_scale, aplicar_aparencia,
    YUKYU_TEXT, DOMINGO_TEXT, SCRIM,
)  # noqa: F401

# VERSÃO E BUILD
BUILD_ID       = "2612071103"   # gravado pela CI (tools/montar_site.py)
# Versão: fonte única é o pyproject.toml. `_version.py` é gerado por
# `python check_version.py --gen` (a CI e o run_checks fazem isso). NUNCA digitar aqui.
try:
    from _version import __version__ as APP_VERSION
except Exception:  # fallback seguro: app abre mesmo sem o arquivo gerado
    APP_VERSION = "?"


# ─────────────────────────────────────────────
#  TAB 1 — CALENDAR
# ─────────────────────────────────────────────

# Corpo da aba em tab_calendario.py (Fase 6.5); o que mora aqui entra por parametro.
from tab_calendario import build_calendar_tab as _build_calendar_tab_impl


def build_calendar_tab(page: ft.Page, state: dict, refresh_all):
    """Aba CALENDÁRIO (corpo em tab_calendario.py); repassa as dependencias do main.py."""
    return _build_calendar_tab_impl(
        page, state, refresh_all,
        JP_HOLIDAY_NAMES_BUILTIN=JP_HOLIDAY_NAMES_BUILTIN,
        KEY_OVERRIDES=KEY_OVERRIDES,
        _ValueHolder=_ValueHolder,
        save_json=save_json,
    )


# ─────────────────────────────────────────────
#  TAB 2 — HOLERITE
# ─────────────────────────────────────────────

# Corpo da aba em tab_holerite.py (Fase 6.2); assinatura e comportamento iguais.
from tab_holerite import build_holerite_tab  # noqa: F401

# ─────────────────────────────────────────────
#  TAB 3 — HISTORY
# ─────────────────────────────────────────────

# Corpo da aba em tab_historico.py (Fase 6.3); o que mora aqui entra por parametro.
from tab_historico import build_history_tab as _build_history_tab_impl


def build_history_tab(page: ft.Page, state: dict, refresh_all):
    """Aba HISTÓRICO (corpo em tab_historico.py); repassa as dependencias do main.py."""
    return _build_history_tab_impl(
        page, state, refresh_all,
        KEY_HISTORY=KEY_HISTORY,
        save_json=save_json,
    )


# ─────────────────────────────────────────────
#  TAB 4 — SETTINGS
# ─────────────────────────────────────────────

# Corpo da aba em tab_config.py (Fase 6.6); o que mora aqui entra por parametro.
from tab_config import build_settings_tab as _build_settings_tab_impl


def build_settings_tab(page: ft.Page, state: dict, refresh_all):
    """Aba CONFIGURAÇÕES (corpo em tab_config.py); repassa as dependencias do main.py."""
    return _build_settings_tab_impl(
        page, state, refresh_all,
        APP_VERSION=APP_VERSION,
        DEFAULT_SETTINGS=DEFAULT_SETTINGS,
        KEY_HISTORY=KEY_HISTORY,
        KEY_HOLIDAYS=KEY_HOLIDAYS,
        KEY_OVERRIDES=KEY_OVERRIDES,
        KEY_SETTINGS=KEY_SETTINGS,
        _mem_cache=_mem_cache,
        load_json=load_json,
        remove_storage=remove_storage,
        save_json=save_json,
    )


# ─────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────

# ─────────────────────────────────────────────
#  TAB 5 — FERIADOS CORPORATIVOS
# ─────────────────────────────────────────────

# Corpo da aba em tab_feriados.py (Fase 6.4); o que mora aqui entra por parametro.
from tab_feriados import build_holidays_tab as _build_holidays_tab_impl


def build_holidays_tab(page: ft.Page, state: dict, refresh_all):
    """Aba FERIADOS (corpo em tab_feriados.py); repassa as dependencias do main.py."""
    return _build_holidays_tab_impl(
        page, state, refresh_all,
        fetch_feriados_empresa=fetch_feriados_empresa,
        save_json=save_json,
    )


# ─────────────────────────────────────────────
#  TAB 6 — AJUDA / MANUAL
# ─────────────────────────────────────────────

from tab_ajuda import build_help_tab as _build_help_tab_impl  # Fase 6.1


def build_help_tab(page: ft.Page, state: dict, refresh_all):
    """Aba Ajuda (corpo em tab_ajuda.py). Repassa versao/build, que moram aqui."""
    return _build_help_tab_impl(page, state, refresh_all,
                                app_version=APP_VERSION, build_id=BUILD_ID)


def _sincronizar_tokens():
    """Copia as cores do tema atual (ui_theme) para os globais DESTE arquivo.

    O Flet pode executar o main.py com runpy: o módulo fica fora de sys.modules e
    o set_theme() não o enxerga. Aqui o main.py se atualiza sozinho (v2.66.3)."""
    import ui_theme as _u
    g = globals()
    for _t in _u.TOKENS_TEMA:
        g[_t] = getattr(_u, _t)


async def main(page: ft.Page):
    page.title            = "Onion Payroll"
    page.theme_mode       = ft.ThemeMode.DARK
    page.bgcolor          = BG_DEEP
    page.padding          = 0
    page.spacing          = 0

    # Janela redimensionável pelo usuário
    try:
        page.window_width          = 420
        page.window_height         = 760
        page.window_min_width      = 340
        page.window_min_height     = 500
        page.window_resizable      = True
        page.window_maximizable    = True
    except Exception:
        pass   # ambiente web ignora config de janela

    # Detectar se é desktop (janela grande) e ajustar escala
    try:
        w = page.window_width or 400
    except Exception:
        w = 400
    if w > 900:
        set_scale(1.8)
    elif w > 600:
        set_scale(1.4)
    else:
        set_scale(1.0)

    def _aplicar_tema_pagina():
        """Cores da página/Flet conforme o tema atual (chamada no boot e a cada
        refresh_all, depois de set_theme())."""
        _sincronizar_tokens()
        claro = tema_e_claro()
        page.theme_mode = ft.ThemeMode.LIGHT if claro else ft.ThemeMode.DARK
        page.bgcolor    = BG_DEEP
        page.theme = ft.Theme(
            color_scheme=ft.ColorScheme(
                primary=ACCENT_FOCUS,
                on_primary="#121212",
                secondary="#009E94",
                surface=BG_CARD if claro else "#1E1E1E",
                on_surface=TEXT_PRIMARY if claro else "#F0F0F0",
            ),
        )

    _aplicar_tema_pagina()

    await boot_load_storage(page)

    _raw_s   = load_json(page, KEY_SETTINGS, {})
    settings = {**DEFAULT_SETTINGS, **(_raw_s if isinstance(_raw_s, dict) else {})}
    # Migração v2.14: quem já usava o app antes do wizard por etapas não
    # deve ver as etapas 2/3/4 sumirem — se já existe um cycle_type salvo
    # de verdade (não só o default), trata como "já confirmado".
    if isinstance(_raw_s, dict) and "cycle_type" in _raw_s and "cycle_type_confirmed" not in _raw_s:
        settings["cycle_type_confirmed"] = True
    # Migração v2.36 REVERTIDA na v2.37 — aplicava ¥2.720 pra qualquer
    # usuário com o campo em 0, mas isso inclui usuários NOVOS de
    # empresas diferentes cujo valor correto de verdade É 0. Sem forma
    # confiável de diferenciar "usuário antigo desta empresa específica"
    # de "usuário novo de outra empresa" sem a tela visível, a correção
    # segura é não migrar nada — cada instalação fica com 0 (neutro) até
    # decidirmos uma forma de calibração que não dependa de hardcode.
    _mem_cache[KEY_SETTINGS] = settings
    aplicar_aparencia(settings)          # v2.66: tema + tamanho da interface salvos
    _aplicar_tema_pagina()
    history   = load_json(page, KEY_HISTORY,   [])
    overrides = load_json(page, KEY_OVERRIDES, {})
    # Feriados nacionais: tenta buscar a versão atualizada (gerada 1x/ano
    # por GitHub Action a partir do CSV oficial do governo) — se falhar
    # por qualquer motivo, cai de volta pro JP_HOLIDAYS_BUILTIN fixo.
    # Nunca bloqueia o boot do app por mais de alguns segundos (timeout
    # interno em fetch_updated_holidays).
    _updated_holidays = await fetch_updated_holidays()
    holidays = _updated_holidays if _updated_holidays else {**JP_HOLIDAYS_BUILTIN}
    # Mesclar com os feriados corporativos importados pelo usuário
    _imported = load_json(page, KEY_HOLIDAYS, {})
    for mk, days in _imported.items():
        if mk not in holidays:
            holidays[mk] = []
        for d in days:
            if d not in holidays[mk]:
                holidays[mk].append(d)

    today = date.today()
    state = {
        "settings":      settings,
        "history":       history,
        "overrides":     overrides,
        "holidays":      holidays,
        "cal_year":      today.year,
        "cal_month":     today.month,
        "hol_year":      today.year,
        "hol_month":     today.month,
        "extra_bonus":   0,
        "hol_odd_bonus": int(settings.get("odd_bonus", 50000)),
        "active_tab":    0,
        "holidays_corp": load_json(page, "onion_holidays_corp", {}),
    }

    def _iniciar_app():
        """Constrói e mostra a interface principal do app."""
        # Logo — desktop usa caminho absoluto, web usa src relativo (assets/)
        import os as _os
        _assets_dir = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "assets")
        _logo_abs   = _os.path.join(_assets_dir, "logo_icon.png")
        _is_web     = hasattr(page, "web") and page.web

        _logo_box = scaled(72)

        def _wrap_logo(img_src: str) -> ft.Container:
            """Envolve a logo num Container com cantos arredondados e um
            fundo levemente mais claro que o header, para suavizar o
            contraste contra imagens com fundo transparente."""
            return ft.Container(
                content=ft.Image(src=img_src, width=_logo_box - 12,
                                  height=_logo_box - 12, fit="contain"),
                width=_logo_box, height=_logo_box,
                border_radius=14, bgcolor=BG_CARD,
                alignment=ft.Alignment(0, 0),
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            )

        if _is_web:
            # No modo web/PWA o Flet serve assets/ automaticamente
            logo = _wrap_logo("logo_icon.png")
        elif _os.path.exists(_logo_abs):
            logo = _wrap_logo(_logo_abs)
        else:
            logo = ft.Text("🧅", size=36)
        title_col = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Text("ONION ", size=scaled(17), weight=ft.FontWeight.W_900,
                                color="#FFFFFF",
                                style=ft.TextStyle(letter_spacing=2.0)),
                        ft.Text("PAYROLL", size=scaled(17), weight=ft.FontWeight.W_900,
                                color=ACCENT,
                                style=ft.TextStyle(letter_spacing=2.0)),
                    ],
                    spacing=0, tight=True,
                ),
                ft.Row([
                    ft.Text("PEEL YOUR PAYCHECK", size=scaled(8), color=TEXT_SECONDARY,
                            style=ft.TextStyle(letter_spacing=2.5)),
                    ft.Text(f"#{BUILD_ID}", size=scaled(7), color="#444444",
                            style=ft.TextStyle(letter_spacing=1.0)),
                ], spacing=6, tight=True),
            ],
            spacing=2, tight=True,
        )
        header = ft.Container(
            content=ft.Row(controls=[ft.Row([logo, ft.Container(width=10), title_col])]),
            gradient=ft.LinearGradient(
                begin=ft.Alignment(-1, 0),
                end=ft.Alignment(1, 0),
                colors=[HEADER_BG, "#0A1A18"],
            ),
            padding=ft.Padding(left=16, right=16, top=10, bottom=10),
            border=ft.Border(bottom=ft.BorderSide(2, ACCENT)),
        )

        content_area = ft.Container(
            expand=True,
            bgcolor=BG_DEEP,
            padding=ft.Padding(left=scaled(12), right=scaled(12), top=scaled(8), bottom=scaled(8)),
        )

        tab_defs = [
            ("Calendário", "📅"),
            ("Holerite",   "📋"),
            ("Histórico",  "🕐"),
            ("Feriados",   "🏭"),
            ("Config.",    "⚙️"),
            ("Ajuda",      "❓"),
        ]
        nav_buttons = []

        def _make_nav(idx, lbl, icon):
            def _tap(_):
                state["active_tab"] = idx
                refresh_all()
            return ft.GestureDetector(
                on_tap=_tap,
                content=ft.Container(
                    content=ft.Column(
                        controls=[ft.Text(icon, size=22), ft.Text(lbl, size=10)],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=2, tight=True,
                    ),
                    alignment=ft.Alignment(0, 0),
                    expand=True,
                    padding=ft.Padding(left=0, right=0, top=4, bottom=4),
                ),
                expand=True,
            )

        for i, (lbl, ico) in enumerate(tab_defs):
            nav_buttons.append(_make_nav(i, lbl, ico))

        nav_bar = ft.Container(
            content=ft.Row(
                controls=nav_buttons,
                alignment=ft.MainAxisAlignment.SPACE_AROUND,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=NAV_BG,
            height=scaled(65),
            padding=ft.Padding(left=8, right=0, top=0, bottom=0),
            border=ft.Border(top=ft.BorderSide(2, NAV_BORDER)),
        )

        def refresh_all():
            tab = state["active_tab"]
            # tema/tamanho podem ter sido trocados na janela "Personalização"
            aplicar_aparencia(_mem_cache.get(KEY_SETTINGS) or state["settings"])
            _aplicar_tema_pagina()
            content_area.bgcolor = BG_DEEP
            # Usar settings do _mem_cache — preserva mudanças feitas via __setitem__
            _cached = _mem_cache.get(KEY_SETTINGS)
            if _cached and isinstance(_cached, dict):
                state["settings"] = _cached
            # Sempre ler diretamente do _mem_cache para garantir o dado mais
            # recente, evitando qualquer inconsistência de closures antigas
            state["history"]   = _mem_cache.get(KEY_HISTORY,   [])
            state["overrides"] = _mem_cache.get(KEY_OVERRIDES, {})
            # NÃO reler state["holidays"] de _mem_cache.get(KEY_HOLIDAYS) —
            # bug real corrigido: KEY_HOLIDAYS ("onion_holidays") nunca é
            # gravado em lugar nenhum do código atual (a importação de CSV
            # corporativa usa uma chave diferente, "onion_holidays_corp"),
            # então essa linha sempre lia um cache vazio e ZERAVA os
            # feriados nacionais (buscados/embutidos no boot do app) a
            # cada troca de aba ou ação — só os feriados corporativos
            # (armazenados em state["holidays_corp"], não afetado por essa
            # linha) continuavam aparecendo. state["holidays"] já é
            # montado corretamente uma vez no boot (main()) e não precisa
            # ser "atualizado" a partir de um cache que ninguém escreve.

            builders = [build_calendar_tab, build_holerite_tab,
                        build_history_tab,  build_holidays_tab,
                        build_settings_tab, build_help_tab]
            inner = builders[tab](page, state, refresh_all)

            if isinstance(inner, ft.Column):
                inner.expand = True

            content_area.content = inner

            for i, btn in enumerate(nav_buttons):
                try:
                    col = btn.content.content  # Container → Column
                    active = (i == tab)
                    col.controls[0].color = ACCENT if active else TEXT_MUTED
                    col.controls[1].color = ACCENT if active else "#475569"
                    col.controls[1].weight = ft.FontWeight.W_700 if active else ft.FontWeight.NORMAL
                except Exception:
                    pass

            page.update()

        main_layout = ft.Column(
            controls=[header, content_area, nav_bar],
            spacing=0,
            expand=True,
        )

        page.add(main_layout)
        refresh_all()

    def _iniciar_app_com_pin():
        """Verifica se o bloqueio por PIN está ativado antes de mostrar
        o app — se não estiver, pula direto pra _iniciar_app()."""
        if not settings.get("pin_enabled"):
            _iniciar_app()
            return

        MAX_TENTATIVAS = 5
        tentativas = [0]

        pin_f = ft.TextField(
            label="Digite seu PIN", password=True, autofocus=True,
            keyboard_type=ft.KeyboardType.NUMBER, max_length=4,
            bgcolor=BG_INPUT, color=TEXT_INPUT, text_align=ft.TextAlign.CENTER,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
            width=200,
        )
        erro_txt = ft.Text("", size=fs(12), color=DANGER)
        entrar_btn = ft.FilledButton("Entrar",
                                      style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212"))
        esqueci_link = ft.TextButton("Esqueci o PIN", style=ft.ButtonStyle(color=TEXT_MUTED))

        def _bloquear_tentativas():
            pin_f.disabled = True
            entrar_btn.disabled = True
            erro_txt.value = (f"Muitas tentativas incorretas ({MAX_TENTATIVAS}). "
                               f"Use \"Esqueci o PIN\" abaixo pra continuar.")
            pin_f.update()
            entrar_btn.update()
            erro_txt.update()

        def _tentar(_=None):
            digitado = (pin_f.value or "").strip()
            if pin_verificar(settings, digitado):
                # Fase 7: PIN certo + hash no formato antigo -> regrava em PBKDF2
                # (só os campos do PIN); falha aqui nunca impede a entrada.
                if pin_migrar_se_preciso(settings, digitado):
                    try:
                        save_json(page, KEY_SETTINGS, settings)
                    except Exception:
                        pass
                page.clean()
                _iniciar_app()
                return
            tentativas[0] += 1
            restantes = MAX_TENTATIVAS - tentativas[0]
            pin_f.value = ""
            pin_f.update()
            if restantes <= 0:
                _bloquear_tentativas()
            else:
                erro_txt.value = f"PIN incorreto — {restantes} tentativa(s) restante(s)."
                erro_txt.update()

        pin_f.on_submit = _tentar
        entrar_btn.on_click = _tentar

        def _wipe_e_reiniciar():
            for k in (KEY_SETTINGS, KEY_HISTORY, KEY_OVERRIDES,
                      KEY_HOLIDAYS, "onion_holidays_corp", GA_CONSENT_KEY):
                remove_storage(page, k)
            settings.clear()
            settings.update(DEFAULT_SETTINGS)
            _mem_cache[KEY_SETTINGS] = settings
            page.clean()
            _iniciar_app()

        def _abrir_esqueci_pin(_=None):
            metodo = settings.get("pin_recovery_method", "wipe")
            ov_ref = [None]

            def _fechar_local(ov):
                if ov in page.overlay:
                    page.overlay.remove(ov)
                page.update()

            def _fechar(_=None):
                _fechar_local(ov_ref[0])

            if metodo == "code":
                codigo_f = ft.TextField(
                    label="Digite seu código de recuperação (8 dígitos)",
                    password=True, keyboard_type=ft.KeyboardType.NUMBER,
                    max_length=8, bgcolor=BG_INPUT, color=TEXT_INPUT,
                    border_color=BORDER, focused_border_color=ACCENT_FOCUS,
                    label_style=ft.TextStyle(color=TEXT_HINT),
                )
                erro2 = ft.Text("", size=fs(11), color=DANGER)

                def _validar_codigo(_=None):
                    digitado = (codigo_f.value or "").strip()
                    if recuperacao_verificar(settings, digitado):
                        if recuperacao_migrar_se_preciso(settings, digitado):
                            try:
                                save_json(page, KEY_SETTINGS, settings)
                            except Exception:
                                pass
                        _fechar()
                        page.clean()
                        _iniciar_app()
                    else:
                        erro2.value = "Código incorreto."
                        erro2.update()

                conteudo = ft.Column(controls=[
                    ft.Text("🔑 Código de Recuperação", size=fs(14), color=TEXT_PRIMARY,
                            weight=ft.FontWeight.W_700),
                    ft.Text("Digite o código de 8 dígitos que você salvou "
                            "ao criar o PIN.", size=fs(10), color=TEXT_MUTED),
                    codigo_f, erro2,
                    ft.Row(controls=[
                        ft.TextButton("Cancelar", on_click=_fechar),
                        ft.FilledButton("Confirmar", on_click=_validar_codigo,
                                        style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
                    ], alignment=ft.MainAxisAlignment.END),
                    ft.Divider(height=1, color=BORDER),
                    ft.Text("Perdeu o código também? A única saída é "
                            "resetar tudo (apaga os dados salvos).",
                            size=fs(9), color=TEXT_MUTED),
                    ft.OutlinedButton("🗑️ Resetar Tudo", on_click=lambda _: _confirmar_wipe()),
                ], spacing=10, tight=True)
            else:
                conteudo = ft.Column(controls=[], spacing=10, tight=True)

            def _confirmar_wipe(_=None):
                aviso_f = ft.Text(
                    "⚠️ Isso vai apagar TODOS os dados salvos (calendário, "
                    "histórico, configurações) — sem volta. Confirma?",
                    size=fs(11), color=DANGER,
                )
                conteudo.controls = [
                    ft.Text("🗑️ Resetar Tudo", size=fs(14), color=TEXT_PRIMARY,
                            weight=ft.FontWeight.W_700),
                    aviso_f,
                    ft.Row(controls=[
                        ft.TextButton("Cancelar", on_click=_fechar),
                        ft.FilledButton("Apagar Tudo e Reiniciar",
                                        on_click=lambda _: (_fechar(), _wipe_e_reiniciar()),
                                        style=ft.ButtonStyle(bgcolor=DANGER)),
                    ], alignment=ft.MainAxisAlignment.END),
                ]
                conteudo.update()

            if metodo != "code":
                _confirmar_wipe()

            panel = ft.Container(
                content=conteudo, bgcolor=BG_CARD, border_radius=12,
                padding=16, width=320,
            )
            ov = ft.Container(
                content=ft.Row([panel], alignment=ft.MainAxisAlignment.CENTER),
                alignment=ft.Alignment(0, 0),
                bgcolor=SCRIM, expand=True,
            )
            ov_ref[0] = ov
            page.overlay.append(ov)
            page.update()

        esqueci_link.on_click = _abrir_esqueci_pin

        # Logo de verdade do app — mesmo padrão dual desktop/web usado
        # em _iniciar_app(), não o emoji genérico 🧅 usado antes.
        import os as _os_pin
        _assets_dir_pin = _os_pin.path.join(
            _os_pin.path.dirname(_os_pin.path.abspath(__file__)), "assets")
        _logo_abs_pin = _os_pin.path.join(_assets_dir_pin, "logo_icon.png")
        _is_web_pin = hasattr(page, "web") and page.web
        if _is_web_pin:
            _logo_src_pin = "logo_icon.png"
        elif _os_pin.path.exists(_logo_abs_pin):
            _logo_src_pin = _logo_abs_pin
        else:
            _logo_src_pin = None
        logo_pin = (
            ft.Container(
                content=ft.Image(src=_logo_src_pin, width=60, height=60, fit="contain"),
                width=72, height=72, border_radius=14, bgcolor=BG_CARD,
                alignment=ft.Alignment(0, 0),
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            ) if _logo_src_pin else ft.Text("🧅", size=fs(48))  # reserva se a logo não existir
        )

        lock_screen = ft.Container(
            content=ft.Column(
                controls=[
                    logo_pin,
                    ft.Text("Onion Payroll", size=fs(18), color=TEXT_PRIMARY,
                            weight=ft.FontWeight.W_800),
                    ft.Container(height=16),
                    ft.Text("🔒 Digite seu PIN pra continuar", size=fs(13),
                            color=TEXT_SECONDARY),
                    pin_f, erro_txt,
                    entrar_btn,
                    ft.Container(height=8),
                    esqueci_link,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=10,
            ),
            alignment=ft.Alignment(0, 0),
            bgcolor=BG_DEEP, expand=True,
        )
        page.add(lock_screen)

    # ── Disclaimer de primeiro uso (v2.29) ─────────────────────
    # "Clickwrap": só mostra 1 vez, salvo em settings. Recusar
    # bloqueia o app nesta sessão (recarregar a página = nova chance,
    # sem travar o usuário definitivamente sem saída).
    # Fase 8: o aviso agora declara o Google Analytics e tem versão. Quem aceitou
    # uma versão antiga vê o aviso novo UMA vez (mudança de termos); o GA só
    # carrega depois do aceite da versão vigente (ver index.html / site/head_injection.html).
    if disclaimer_vigente(settings):
        gravar_consentimento_ga(page)   # idempotente: religa o sinal se o navegador o perdeu
        _iniciar_app_com_pin()
        return

    def _aceitar_disclaimer(e):
        settings["disclaimer_accepted"] = True
        settings["disclaimer_accepted_at"] = datetime.now().isoformat(timespec="seconds")
        settings["disclaimer_version"] = DISCLAIMER_VERSAO
        _mem_cache[KEY_SETTINGS] = settings
        save_json(page, KEY_SETTINGS, settings)
        gravar_consentimento_ga(page)
        page.clean()
        _iniciar_app_com_pin()

    def _recusar_disclaimer(e):
        page.clean()
        page.add(
            ft.Container(
                content=ft.Column(controls=[logo_disclaimer], alignment=ft.MainAxisAlignment.CENTER,
                                   horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                alignment=ft.Alignment(0, 0), expand=True, bgcolor=BG_DEEP,
            )
        )
        page.update()

    logo_disclaimer = ft.Container(
        content=ft.Image(src="logo_icon.png", width=88, height=88, fit="contain"),
        width=100, height=100, border_radius=20, bgcolor=BG_CARD,
        alignment=ft.Alignment(0, 0), clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )
    page.add(
        ft.Container(
            expand=True, bgcolor=BG_DEEP,
            padding=ft.Padding(left=20, right=20, top=20, bottom=12),
            content=ft.Column(
                scroll=ft.ScrollMode.AUTO,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        content=ft.Image(src="logo_icon.png", width=70, height=70, fit="contain"),
                        width=80, height=80, border_radius=18, bgcolor=BG_CARD,
                        alignment=ft.Alignment(0, 0), clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    ),
                    ft.Container(height=6),
                    ft.Row(
                        controls=[
                            ft.Image(src="logo_icon.png", width=26, height=26, fit="contain"),
                            ft.Text("Onion Payroll", size=fs(22), weight=ft.FontWeight.W_800, color="#FFFFFF"),
                        ],
                        spacing=8, alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    ft.Text("Antes de continuar", size=fs(13), color=TEXT_SECONDARY),
                    ft.Container(height=8),
                    ft.Container(
                        bgcolor=BG_CARD, border_radius=12, padding=12,
                        content=ft.Column(spacing=5, controls=[
                            ft.Text("⚠️ Aviso Legal e Privacidade", size=fs(14), weight=ft.FontWeight.W_700, color=WARNING),
                            ft.Text(
                                "Os valores exibidos são estimativas baseadas nas "
                                "configurações inseridas por você. Este aplicativo "
                                "NÃO substitui o holerite oficial emitido pela empresa "
                                "e não é elaborado por advogado, contador ou despachante "
                                "trabalhista. Consulte o departamento de RH ou um "
                                "profissional qualificado para esclarecimentos oficiais "
                                "sobre sua remuneração.\n\n"
                                "O app é gratuito, sem fins lucrativos e fornecido "
                                "\"como está\", sem garantias — o desenvolvedor não se "
                                "responsabiliza por decisões tomadas com base nos "
                                "valores calculados.\n\n"
                                "🔒 Privacidade: seus dados (calendário, histórico, "
                                "configurações) ficam só no seu dispositivo; o app não "
                                "tem conta nem servidor. Ao aceitar, você concorda "
                                "também com a coleta de estatísticas de acesso pelo "
                                "Google Analytics (páginas acessadas, tipo de aparelho "
                                "e navegador, localização aproximada) — nunca os "
                                "valores, horários ou holerites que você digita. "
                                "Antes de aceitar, nada é enviado ao Google. O "
                                "formulário \"Relatar Problema\" é opcional e envia o "
                                "que você escrever ao serviço externo Formspree.",
                                size=fs(12), color=TEXT_PRIMARY,
                            ),
                        ]),
                    ),
                    ft.Container(height=10),
                    ft.FilledButton(
                        "Aceitar e Continuar", on_click=_aceitar_disclaimer,
                        style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212"),
                        width=280,
                    ),
                    ft.Container(height=4),
                    ft.TextButton(
                        "Recusar", on_click=_recusar_disclaimer,
                        style=ft.ButtonStyle(color=TEXT_MUTED),
                    ),
                ],
            ),
        )
    )

ft.app(target=main, assets_dir="assets")
