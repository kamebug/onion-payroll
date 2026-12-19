"""Aba CALENDÁRIO — Onion Payroll (Fase 6.5 do PLANO-REESTRUTURACAO).

Corpo movido do main.py SEM reescrever. Unica diferenca: o que morava no main.py
e a aba usa (JP_HOLIDAY_NAMES_BUILTIN, KEY_OVERRIDES, _ValueHolder, save_json) chega por parametro
keyword-only com o MESMO nome; o wrapper do main.py repassa os objetos reais.

ATENCAO (build): este arquivo precisa constar na lista de copia e no `git add`
do deploy.ps1 (o run_checks.py verifica).
"""

from datetime import date
import calendar

import flet as ft

from payroll_calc import (
    calcular_presenca_mensal,
    calculate_shift_pay,
    contar_dias_mes,
    cycle_cfg_for_date,
    cycle_cfg_from_settings,
    generate_cycle_for_month,
    normalize_hhmm,
)
from ui_theme import (
    com_deslize,
    ACCENT,
    ACCENT_LITE,
    BG_CARD,
    BG_SURFACE,
    CAL_CORP,
    CAL_KYUJITSU,
    CAL_MODIF,
    CAL_SUNDAY_WORK,
    CAL_TEXT_CORP,
    CAL_TEXT_KYUJITSU,
    CAL_TEXT_OFF,
    CAL_TEXT_WORK,
    DANGER,
    HOL_COLOR,
    OFF_COLOR,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WORK_COLOR,
    scaled,
    yen,
    ACCENT_FOCUS,
    BG_INPUT,
    BG_PANEL,
    BG_TINT,
    BORDER,
    CELL_BORDER,
    LEG_BORDER,
    SAT_TEXT,
    TEXT_HINT,
    TEXT_INPUT,
    ACCENT_TEXT,
    fs,
    SCRIM,
)


def build_calendar_tab(page: ft.Page, state: dict, refresh_all, *,
        JP_HOLIDAY_NAMES_BUILTIN, KEY_OVERRIDES, _ValueHolder, save_json):
    settings       = state["settings"]
    overrides      = state["overrides"]
    holidays       = state["holidays"]
    today          = date.today()
    view_year      = state.get("cal_year",  today.year)
    view_month     = state.get("cal_month", today.month)

    try:
        anchor = date.fromisoformat(settings["anchor_date"])
    except Exception:
        anchor = today

    _cycle_type = settings.get("cycle_type", "4x2")
    cycle, _cal_alt_map = generate_cycle_for_month(
        view_year, view_month, cycle_cfg_from_settings(settings),
        settings.get("cycle_eras") or [])
    month_key       = f"{view_year}-{view_month:02d}"
    month_overrides = overrides.get(month_key, {})
    month_holidays  = holidays.get(month_key, [])
    holidays_corp   = state.get("holidays_corp", {})
    month_hol_corp  = holidays_corp.get(month_key, [])

    # ── Day modal ────────────────────────────────────────────────────
    def open_day_modal(day_num: int):
        ov     = month_overrides.get(str(day_num), {})

        status_dd = _ValueHolder(ov.get("status", "normal"))
        # (chave, label PT principal, label JP secundário p/ localizar no
        # holerite real, descrição completa exibida abaixo)
        STATUS_OPCOES = [
            ("normal",  "Normal",             "",       "Preencha Entrada/Saída para horário real (inclusive saída antecipada)"),
            ("early",   "Saída Antecipada",   "",       "Saída Antecipada — horário real"),
            ("absent",  "Falta",              "欠勤",    "Falta 欠勤"),
            ("yukyu",   "Folga Remunerada",   "有休",    "有休 Yukyu — jornada normal, sem 残業/noturno"),
            ("holiday", "Folga Trabalhada",     "休日出勤", "休日出勤 (Kyūjitsu Shukkin) — trabalho num dia de folga que a empresa concede além do mínimo legal, não é domingo. Taxa configurável em ⚙️ Config."),
            ("legal",   "Domingo 1,35x",      "法定休出", "法定休出 Domingo/Folga Legal (taxa cheia 1,35x)"),
        ]
        status_desc = ft.Text(
            next((d for k, _, _, d in STATUS_OPCOES if k == status_dd.value), ""),
            size=fs(10), color=TEXT_MUTED,
        )
        status_label = ft.Text("Status", size=fs(12), color=TEXT_HINT)

        def _status_btn_content(pt, jp, ativo):
            cor = "#121212" if ativo else TEXT_PRIMARY
            controls = [ft.Text(pt, size=fs(12), weight=ft.FontWeight.W_600, color=cor)]
            if jp:
                controls.append(ft.Text(jp, size=fs(9), color=cor if ativo else TEXT_MUTED))
            return ft.Column(controls=controls, spacing=0, tight=True,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER)

        _status_btns = {}
        for key, pt, jp, _desc in STATUS_OPCOES:
            ativo = (key == status_dd.value)
            btn = ft.FilledButton(
                content=_status_btn_content(pt, jp, ativo), data=key,
                style=ft.ButtonStyle(bgcolor=ACCENT if ativo else BG_SURFACE),
                expand=1,
            )
            _status_btns[key] = btn
        status_grid = ft.Column(controls=[
            ft.Row([_status_btns["normal"], _status_btns["early"]], spacing=6),
            ft.Row([_status_btns["absent"], _status_btns["yukyu"]], spacing=6),
            ft.Row([_status_btns["holiday"], _status_btns["legal"]], spacing=6),
        ], spacing=6)
        start_f = ft.TextField(
            label="Entrada (HH:MM)", value=ov.get("start", ""),
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
            expand=1,
        )
        end_f = ft.TextField(
            label="Saída (HH:MM)", value=ov.get("end", ""),
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
            expand=1,
        )
        break_f = ft.TextField(
            label="Intervalo (min)", value=str(ov.get("break_min", 65)),
            keyboard_type=ft.KeyboardType.NUMBER,
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
        )
        yukyu_sw = ft.Switch(
            label="有休 em Feriado",
            value=ov.get("yukyu_on_holiday", False),
            active_color=ACCENT,
            label_text_style=ft.TextStyle(color=TEXT_SECONDARY, size=fs(11)),
        )
        extra_min_f = ft.TextField(
            label="延長 Minutos extras solicitados",
            hint_text="ex: 30",
            value=str(ov.get("extra_minutes", 0)),
            keyboard_type=ft.KeyboardType.NUMBER,
            bgcolor=BG_SURFACE, color=TEXT_PRIMARY,
            border_color=BORDER, focused_border_color=ACCENT,
            label_style=ft.TextStyle(color=TEXT_SECONDARY, size=fs(11)),
        )
        abono_f = ft.TextField(
            label="Abono / Vale / Bico extra (¥)",
            hint_text="ex: arubaito, gorjeta, vale-transporte extra",
            value=str(ov.get("abono", 0)),
            keyboard_type=ft.KeyboardType.NUMBER,
            bgcolor=BG_SURFACE, color=TEXT_PRIMARY,
            border_color=BORDER, focused_border_color=ACCENT,
            label_style=ft.TextStyle(color=TEXT_SECONDARY, size=fs(11)),
        )

        ov_ref = [None]
        preview_text = ft.Text("", size=fs(11), color=ACCENT_LITE)

        def _close(_=None):
            if ov_ref[0] in page.overlay:
                page.overlay.remove(ov_ref[0])
            page.update()

        def _update_preview(_=None):
            st      = status_dd.value or "normal"
            s       = start_f.value.strip()
            e       = end_f.value.strip()
            try:    brk = int(break_f.value or 65)
            except: brk = 65
            jikyuu  = int(state["settings"].get("jikyuu", 1500))
            grp     = state["settings"].get("group", "B")
            # Prefere o Turno explícito configurado (⚙️ Config) — a
            # heurística por grupo só entra como último recurso, igual
            # ao que compute_monthly_forecast já faz.
            stype   = state["settings"].get("shift_type") or ("night" if grp == "B" else "day")
            ot_cfg  = state["settings"].get("shift_ot") or ("06:35" if stype == "night" else "18:35")
            cfg_start = state["settings"].get("shift_start") or ("20:35" if stype == "night" else "08:35")
            cfg_end   = state["settings"].get("shift_end")   or ("08:35" if stype == "night" else "20:35")
            _wage_rm  = state["settings"].get("wage_round_mode", "up")
            _use_addon = bool(state["settings"].get("use_leader_addon", False))
            _addon_amt = int(state["settings"].get("fixed_monthly_bonus") or 0)
            _addon_hrs = float(state["settings"].get("leader_addon_hours") or 168)
            _night_int_min = int(state["settings"].get("night_interval_minutes") or 0)
            is_hol_day = day_num in month_holidays
            # v2.54: usa feriado CORPORATIVO especificamente pra decidir
            # se o dia é "sem trabalho por padrão" — feriado NACIONAL
            # sozinho não implica fábrica fechada (mesma correção do
            # motor de cálculo mensal, aqui só pro preview do modal).
            is_corp_hol_day = day_num in month_hol_corp
            cycle_st   = cycle.get(day_num, "off")
            is_off_day = (cycle_st == "off") or is_corp_hol_day
            # v2.56: mesma distinção domingo (法定休日, sempre 1,35x) vs.
            # 休日出勤 (所定休日, taxa configurável) usada em
            # compute_monthly_forecast — reaproveitada aqui pro preview
            # do modal bater com o que o cálculo mensal de fato vai
            # gerar pro mesmo dia.
            try:
                _is_sun_prev = date(view_year, view_month, day_num).weekday() == 6
            except Exception:
                _is_sun_prev = False
            _is_domingo_legal_prev = (_is_sun_prev and st != "yukyu") or st == "legal"
            _holiday_kind_prev = "legal" if _is_domingo_legal_prev else "kyujitsu"
            _kyujitsu_mode_prev = state["settings"].get("kyujitsu_rate_mode", "1.35")

            if st == "absent":
                preview_text.value = "欠勤: ¥0 — falta não remunerada"

            elif st == "yukyu":
                if s and e:
                    # Yukyu parcial: horas reais, sem 残業/noturno
                    pay = calculate_shift_pay(jikyuu, "yukyu",
                                              start_str=s, end_str=e,
                                              break_min=brk, wage_round_mode=_wage_rm)
                    preview_text.value = (
                        f"有休 parcial: {pay['net_minutes']}min → "
                        f"{yen(pay['base_pay'])} (sem 残業/noturno)"
                    )
                else:
                    # Sem horário: usa a JORNADA NORMAL configurada (não
                    # mais 8h fixo) — precisa do base_shift/ot_start_str/
                    # cfg_start_str/cfg_end_str reais pra bater com o que
                    # compute_monthly_forecast calcula de verdade.
                    pay = calculate_shift_pay(jikyuu, "yukyu",
                                              break_min=brk, base_shift=stype,
                                              ot_start_str=ot_cfg,
                                              cfg_start_str=cfg_start, cfg_end_str=cfg_end,
                                              wage_round_mode=_wage_rm)
                    _horas_yk = pay["net_minutes"] / 60
                    preview_text.value = (
                        f"有休 dia completo: {yen(pay['base_pay'])} "
                        f"({_horas_yk:g}h × ¥{jikyuu}/h, sem 残業/noturno)"
                    )

            elif is_off_day and not s:
                # Folga/feriado sem horário preenchido
                if yukyu_sw.value and is_hol_day:
                    pay = calculate_shift_pay(jikyuu, "yukyu",
                                              break_min=brk, base_shift=stype,
                                              ot_start_str=ot_cfg,
                                              cfg_start_str=cfg_start, cfg_end_str=cfg_end,
                                              wage_round_mode=_wage_rm)
                    _horas_yk = pay["net_minutes"] / 60
                    preview_text.value = f"有休 em feriado: {yen(pay['base_pay'])} ({_horas_yk:g}h base)"
                else:
                    preview_text.value = "Folga / feriado — sem trabalho registrado"

            elif is_off_day and s:
                # Trabalhou em folga/feriado → +35% holiday premium
                # base_shift = turno real do funcionário (night/day),
                # necessário para o limiar de OT correto mesmo em feriado
                pay = calculate_shift_pay(jikyuu, "holiday",
                                          start_str=s, end_str=e,
                                          break_min=brk, is_holiday=True,
                                          holiday_kind=_holiday_kind_prev,
                                          kyujitsu_rate_mode=_kyujitsu_mode_prev,
                                          base_shift=stype, ot_start_str=ot_cfg,
                                          cfg_start_str=cfg_start, cfg_end_str=cfg_end,
                                          wage_round_mode=_wage_rm,
                                          use_leader_addon=_use_addon,
                                          leader_addon_amount=_addon_amt,
                                          leader_addon_hours=_addon_hrs,
                                          night_interval_minutes=_night_int_min)
                nm = pay["net_minutes"]
                parts = [f"base {yen(pay['base_pay'])}",
                         f"休出 +{yen(pay['holiday_pay'])}"]
                if pay["overtime_pay"]:
                    parts.append(f"残業 +{yen(pay['overtime_pay'])}")
                if pay["night_pay"]:
                    parts.append(f"深夜 +{yen(pay['night_pay'])}")
                preview_text.value = (
                    f"Folga/feriado trabalhado — "
                    f"{nm}min → {' | '.join(parts)} = {yen(pay['total_gross'])}"
                )

            else:
                # Dia de trabalho normal (com ou sem horário customizado)
                try: extra_m = int(extra_min_f.value or 0)
                except: extra_m = 0
                pay = calculate_shift_pay(jikyuu, stype,
                                          start_str=s, end_str=e, break_min=brk,
                                          ot_start_str=ot_cfg,
                                          cfg_start_str=cfg_start, cfg_end_str=cfg_end,
                                          wage_round_mode=_wage_rm,
                                          use_leader_addon=_use_addon,
                                          leader_addon_amount=_addon_amt,
                                          leader_addon_hours=_addon_hrs,
                                          night_interval_minutes=_night_int_min,
                                          extra_minutes=extra_m)
                nm = pay["net_minutes"]
                parts = [f"base {yen(pay['base_pay'])}"]
                if pay["overtime_pay"]:
                    parts.append(f"残業 +{yen(pay['overtime_pay'])}")
                if pay["night_pay"]:
                    parts.append(f"深夜 +{yen(pay['night_pay'])}")
                suffix = " (saída antecipada)" if e and not pay["overtime_pay"] else ""
                if extra_m > 0:
                    suffix += f" [inclui {extra_m}min de 延長]"
                preview_text.value = (
                    f"{nm}min → {' | '.join(parts)} = {yen(pay['total_gross'])}{suffix}"
                    )
            page.update()

        def _set_status(key):
            status_dd.value = key
            status_desc.value = next((d for k, _, _, d in STATUS_OPCOES if k == key), "")
            for k, pt, jp, _desc in STATUS_OPCOES:
                btn = _status_btns[k]
                ativo = (k == key)
                btn.content = _status_btn_content(pt, jp, ativo)
                btn.style = ft.ButtonStyle(bgcolor=ACCENT if ativo else BG_SURFACE)
                btn.update()
            status_desc.update()
            _update_preview()
        for _key, _btn in _status_btns.items():
            _btn.on_click = (lambda k: lambda _: _set_status(k))(_key)

        def _norm_time(field):
            def _do(_):
                field.value = normalize_hhmm(field.value)
                field.update()
                _update_preview()
            return _do

        start_f.on_blur     = _norm_time(start_f)
        end_f.on_blur       = _norm_time(end_f)
        break_f.on_blur     = lambda _: _update_preview()
        extra_min_f.on_blur = lambda _: _update_preview()
        abono_f.on_blur     = lambda _: _update_preview()
        _update_preview()

        def _save(_=None):
            try: extra_m = int(extra_min_f.value or 0)
            except: extra_m = 0
            entry = {
                "status":           status_dd.value,
                "start":            start_f.value.strip(),
                "end":              end_f.value.strip(),
                "break_min":        int(break_f.value or 65),
                "yukyu_on_holiday": yukyu_sw.value,
                "extra_minutes":    extra_m,
                "abono":            int(abono_f.value or 0),
            }
            if month_key not in overrides:
                overrides[month_key] = {}
            overrides[month_key][str(day_num)] = entry
            save_json(page, KEY_OVERRIDES, overrides)
            _close()
            refresh_all()

        def _remove(_=None):
            if month_key in overrides and str(day_num) in overrides[month_key]:
                del overrides[month_key][str(day_num)]
                save_json(page, KEY_OVERRIDES, overrides)
            _close()
            refresh_all()

        # Verificar tipo de feriado ANTES de montar o texto de exibição —
        # hol_text tinha um bug: sempre mostrava "🏭 Feriado da Empresa",
        # mesmo quando era feriado NACIONAL, porque a distinção certa só
        # era calculada depois, pra outra coisa.
        _hol_key   = f"{view_year}-{view_month:02d}"
        _jp_hols   = state.get("holidays", {}).get(_hol_key, [])
        _corp_hols = state.get("holidays_corp", {}).get(_hol_key, [])
        _is_jp_hol   = day_num in _jp_hols
        _is_corp_hol = day_num in _corp_hols

        if _is_jp_hol:
            _hol_date_key = f"{view_year}-{view_month:02d}-{day_num:02d}"
            _hol_names = JP_HOLIDAY_NAMES_BUILTIN.get(_hol_date_key)
            if _hol_names:
                _jp_name, _romaji_name, _pt_name = _hol_names
                hol_text = ft.Container(
                    content=ft.Column(controls=[
                        ft.Text(f"🏮 {_jp_name}", size=fs(13),
                                weight=ft.FontWeight.W_700, color=HOL_COLOR),
                        ft.Text(_romaji_name, size=fs(11), color="#6B4A4A", italic=True),
                        ft.Text(_pt_name, size=fs(12), color="#3D2020",
                                weight=ft.FontWeight.W_600),
                    ], spacing=2, tight=True),
                    visible=True,
                    padding=ft.Padding(left=10, right=10, top=8, bottom=8),
                    bgcolor="#FEE2E2", border_radius=8,
                    border=ft.Border.all(1, HOL_COLOR),
                )
            else:
                # Feriado nacional buscado automaticamente (ano futuro,
                # fora do range 2025-2026 da tabela de nomes) — mostra
                # só o rótulo genérico, sem nome específico.
                hol_text = ft.Container(
                    content=ft.Text("🏮 Feriado Nacional", size=fs(11), color=DANGER),
                    visible=True,
                    padding=ft.Padding(left=8, right=8, top=4, bottom=4),
                    bgcolor="#FEE2E2", border_radius=8,
                )
        elif _is_corp_hol:
            hol_text = ft.Container(
                content=ft.Text("🏭 Feriado da Empresa", size=fs(11), color=DANGER),
                visible=True,
                padding=ft.Padding(left=8, right=8, top=4, bottom=4),
                bgcolor="#FEE2E2", border_radius=8,
            )
        else:
            hol_text = ft.Container(visible=False)

        if _is_jp_hol:
            _hol_label = " 🏮 Feriado Nacional"
        elif _is_corp_hol:
            _hol_label = " 🏭 Feriado Corporativo"
        else:
            _hol_label = ""

        panel = ft.Container(
            content=ft.Column(controls=[
                # Título
                ft.Row(controls=[
                    ft.Text(f"{view_year}/{view_month:02d}/{day_num:02d}{_hol_label} — Ponto",
                            size=fs(13), color=TEXT_PRIMARY,
                            weight=ft.FontWeight.W_700, expand=True),
                    ft.TextButton("✕", on_click=_close,
                                  style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Divider(height=1, color=BORDER),
                hol_text,
                status_label,
                status_grid,
                status_desc,
                # Entrada e Saída na mesma linha com expand
                ft.Row([start_f, end_f], spacing=8),
                break_f,
                yukyu_sw,
                extra_min_f,
                abono_f,
                # Preview
                ft.Container(
                    content=preview_text,
                    bgcolor=BG_SURFACE, border_radius=6,
                    padding=ft.Padding(left=8, right=8, top=6, bottom=6),
                ),
                ft.Divider(height=1, color=BORDER),
                ft.Row(controls=[
                    ft.TextButton("Remover", on_click=_remove,
                                  style=ft.ButtonStyle(color=DANGER)),
                    ft.FilledButton("Salvar", on_click=_save,
                                    style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ], spacing=10, tight=True),
            bgcolor=BG_CARD, border_radius=14,
            padding=ft.Padding(left=16, right=16, top=14, bottom=14),
            # Largura adaptativa baseada na escala
            width=min(380, int(((page.width or page.window_width or 420)) * 0.92)),
            border=ft.Border.all(1, BORDER),
            animate_scale=ft.Animation(200, ft.AnimationCurve.EASE_OUT),
        )
        bg = ft.Container(
            content=ft.Column(
                controls=[ft.Container(height=20), panel],
                alignment=ft.MainAxisAlignment.START,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
            ),
            bgcolor=SCRIM, expand=True, blur=ft.Blur(4, 4),
            alignment=ft.Alignment(0, -1),
        )
        ov_ref[0] = bg
        page.overlay.append(bg)
        page.update()

    # Cores do calendário novo
    C_WORK    = WORK_COLOR    # verde escuro — trabalho
    C_OFF     = OFF_COLOR     # azul escuro  — folga
    C_HOL_CO  = CAL_CORP      # marrom escuro — feriado corporativo
    C_MODIF   = CAL_MODIF     # roxo escuro — modificado
    C_TODAY_B = "#00C2A8"     # borda turquesa hoje
    C_WHITE   = "#F9F9F9"     # texto claro sobre fundo escuro
    C_RED     = "#FF5252"     # domingo — vermelho brilhante
    C_BLUE    = "#90CAF9"     # sábado — azul brilhante

    # ── Day cell ─────────────────────────────────────────────────────
    def day_cell(day_num: int):
        is_hol   = day_num in month_holidays
        cycle_st = cycle.get(day_num, "off")
        ov       = month_overrides.get(str(day_num), {})
        status   = ov.get("status", "normal")
        has_time = bool(ov.get("start") or ov.get("end"))
        yukyu_hol = ov.get("yukyu_on_holiday", False)
        day_extra_min = int(ov.get("extra_minutes", 0) or 0)  # 延長
        day_abono     = int(ov.get("abono", 0) or 0)           # abono/vale do dia

        # Dia da semana: 0=Dom,1=Seg…6=Sáb (grade começa no domingo)
        weekday_col = (date(view_year, view_month, day_num).weekday() + 1) % 7

        is_sunday   = (weekday_col == 0)
        is_saturday = (weekday_col == 6)
        is_today    = (day_num == today.day
                       and view_month == today.month
                       and view_year  == today.year)

        # ── Determinar fundo da célula por status ───────────────────
        is_corp_hol = day_num in month_hol_corp
        modified    = (status in ("absent", "yukyu", "holiday") or has_time or yukyu_hol)

        if status == "absent":
            bg = "#7B1FA2"       # 欠勤 Falta — roxo Google Grape
        elif status == "yukyu":
            bg = "#FF6D00"       # 有休 Yukyu — laranja Google Tangerine
        elif status == "holiday":
            # v2.56: 休日出勤 ganha cor própria (azul claro) — antes caía
            # no mesmo teal genérico de "horário customizado" (linha
            # abaixo), sem nenhuma distinção visual no calendário.
            # Prioridade ANTES do catch-all de has_time, senão nunca
            # seria alcançado (todo dia de 休日出勤 tem horário preenchido).
            bg = CAL_KYUJITSU     # 休日出勤 Kyūjitsu Shukkin — azul claro
        elif status == "early" or has_time or yukyu_hol:
            bg = "#00796B"       # Saiu mais cedo / horário customizado
        elif is_corp_hol:
            bg = C_HOL_CO        # Feriado corporativo — amarelo
        elif cycle_st == "off":
            bg = C_OFF           # Folga — azul (domingo de folga: número fica vermelho, ver abaixo)
        elif is_sunday:
            bg = CAL_SUNDAY_WORK # Domingo trabalhado — vermelho escuro
        else:
            bg = C_WORK          # Trabalho — verde

        # ── Cor do número — branco sobre fundos coloridos ───────────
        if is_today and not modified:
            num_color = ACCENT
        elif status == "absent":
            num_color = "#FFFFFF"
        elif status == "yukyu":
            num_color = "#FFFFFF"
        elif status == "holiday":
            num_color = CAL_TEXT_KYUJITSU
        elif has_time or yukyu_hol:
            num_color = "#FFFFFF"
        elif is_corp_hol:
            num_color = CAL_TEXT_CORP
        elif cycle_st == "off":
            if is_sunday:
                num_color = C_RED       # domingo de folga — número vermelho sobre fundo azul
            elif is_saturday:
                num_color = C_BLUE
            else:
                num_color = CAL_TEXT_OFF
        elif is_sunday and cycle_st == "work":
            num_color = "#FFFFFF"   # branco sobre vermelho escuro
        else:
            num_color = CAL_TEXT_WORK

        # ── Indicador pequeno (canto superior direito) ───────────────
        if status == "absent":
            indicator = "欠"
            ind_color  = "#EF9A9A"
        elif status == "yukyu":
            indicator = "有"
            ind_color  = "#FFE082"
        elif yukyu_hol:
            indicator = "有"
            ind_color  = "#FFE082"
        elif status == "holiday":
            indicator  = "休"
            ind_color  = "#FFFFFF"
        elif status == "early":
            indicator  = "↓"
            ind_color  = "#FFFFFF"
        elif has_time:
            indicator  = "●"
            ind_color  = "#FFFFFF"
        elif is_corp_hol:
            indicator  = "🏭"
            ind_color  = "#212121"
        else:
            indicator  = ""
            ind_color  = C_WHITE

        # v2.59.9: reportado que emoji (🏭/🎌) protegidos em caixinha
        # ficaram bons no tamanho atual — mantidos como estão. Mudanças
        # pedidas: (1) emoji voltam a empilhar na VERTICAL, coladas ao
        # número com espaçamento pequeno e FIXO (não mais
        # MainAxisAlignment.SPACE_BETWEEN esticando até a borda da
        # célula — isso, sozinho, já resolve "2 dígitos empurra o emoji
        # pra longe", sem precisar de nenhuma condição por quantidade
        # de dígitos: o grupo número+emoji fica sempre igualmente
        # compacto, 1 ou 2 dígitos); (2) os demais símbolos (kanji/
        # símbolo — status, 延, ¥) descem pra uma linha própria embaixo,
        # tamanho reduzido e cor branca uniforme, em vez de ficarem do
        # lado do número competindo por espaço/tamanho com o emoji.
        def _emoji_badge(char, box=16):
            return ft.Container(
                width=scaled(box), height=scaled(box),
                alignment=ft.Alignment(0, 0),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                content=ft.Text(char, size=scaled(box)),
                scale=0.85,
            )

        vertical_emoji = []   # 🏭 — empilha ao lado do número
        other_badges   = []   # kanji/símbolo — linha reduzida embaixo, branco

        if indicator:
            if indicator == "🏭":
                vertical_emoji.append(_emoji_badge("🏭"))
            else:
                other_badges.append(ft.Text(indicator, size=fs(scaled(7)), color="#FFFFFF"))
        # v2.59.10: 🎌 removido — feriado nacional já é sinalizado pela
        # borda vermelha ao redor da célula inteira (HOL_COLOR, ver
        # abaixo), que é independente e sempre visível; o badge era
        # redundante com ela.
        # v2.59: 延長 (minutos extras) e abono do dia também viram badge —
        # antes só apareciam vasculhando o modal dia a dia, sem NENHUM
        # sinal no calendário.
        if day_extra_min > 0:
            other_badges.append(ft.Text("延", size=fs(scaled(7)), color="#FFFFFF"))
        if day_abono != 0:
            other_badges.append(ft.Text("¥", size=fs(scaled(7)), color="#FFFFFF"))

        emoji_col = (
            ft.Column(controls=vertical_emoji, spacing=1, tight=True,
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER)
            if vertical_emoji else None
        )
        other_row = (
            ft.Row(controls=other_badges, spacing=3,
                   alignment=ft.MainAxisAlignment.START,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER,
                   height=scaled(10))
            if other_badges else None
        )

        # ── Borda cinza claro (vermelha se feriado nacional, turquesa se hoje) ─
        if is_hol:
            border = ft.Border.all(2, HOL_COLOR)
        elif is_today:
            border = ft.Border.all(2, ACCENT_FOCUS)
        else:
            border = ft.Border.all(1, CELL_BORDER)

        # No 0.85 o GestureDetector precisa de expand=True ou o Container
        # precisa de on_click direto. Usamos um ElevatedButton sem estilo
        # para garantir o tap, envolto num Container fixo.
        def _tap_handler(e, d=day_num):
            open_day_modal(d)

        # Linha de cima: número + emoji colados (spacing pequeno e FIXO,
        # não esticado) — grupo sempre igualmente compacto com 1 ou 2
        # dígitos, sem precisar de largura reservada nem lógica condicional.
        _top_row_controls = [
            ft.Text(str(day_num), size=fs(scaled(14)),
                    color=num_color, weight=ft.FontWeight.W_800),
        ]
        if emoji_col:
            _top_row_controls.append(emoji_col)
        _top_row = ft.Row(controls=_top_row_controls, spacing=3,
                           alignment=ft.MainAxisAlignment.START,
                           vertical_alignment=ft.CrossAxisAlignment.CENTER,
                           height=scaled(20))

        _cell_controls = [_top_row]
        if other_row:
            _cell_controls.append(other_row)

        return ft.Container(
            content=ft.Column(
                controls=_cell_controls,
                spacing=1, tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.START,
            ),
            bgcolor=bg, border_radius=8,
            padding=ft.Padding(left=5, right=5, top=5, bottom=5),
            border=border,
            width=scaled(46), height=scaled(48),
            on_click=_tap_handler,
            ink=True,
            ink_color="#00D2C633",
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,  # rede de segurança —
                # se algum dia tiver badges demais mesmo assim, corta
                # dentro da célula em vez de vazar pra cima da vizinha
        )

    # ── Grid — semana começa no DOMINGO ─────────────────────────────
    # Python: Mon=0 … Sun=6  →  domingo na coluna 0: offset = (weekday+1)%7
    py_weekday    = date(view_year, view_month, 1).weekday()  # 0=Mon
    first_col     = (py_weekday + 1) % 7                      # 0=Dom, 1=Seg…
    # Cores dos cabeçalhos: Dom=vermelho, Sáb=azul, resto=secundário
    day_names     = ["日", "月", "火", "水", "木", "金", "土"]
    # Dom=vermelho, Seg–Sex=branco, Sáb=azul
    day_colors    = [DANGER, TEXT_PRIMARY, TEXT_PRIMARY,
                     TEXT_PRIMARY, TEXT_PRIMARY, TEXT_PRIMARY, SAT_TEXT]
    header_row    = ft.Row(
        controls=[ft.Container(
            content=ft.Text(d, size=fs(scaled(11)), color=day_colors[i],
                            text_align=ft.TextAlign.CENTER,
                            weight=ft.FontWeight.W_700),
            width=scaled(46)) for i, d in enumerate(day_names)],
        spacing=4,
    )

    last_day_num = 28
    for d in range(28, 32):
        try:    date(view_year, view_month, d); last_day_num = d
        except ValueError: break

    weeks, current_week = [], [ft.Container(width=scaled(46), height=scaled(48))] * first_col
    for day_num in range(1, last_day_num + 1):
        current_week.append(day_cell(day_num))
        if len(current_week) == 7:
            weeks.append(ft.Row(controls=list(current_week), spacing=4))
            current_week = []
    if current_week:
        while len(current_week) < 7:
            current_week.append(ft.Container(width=scaled(46), height=scaled(48)))
        weeks.append(ft.Row(controls=current_week, spacing=4))

    def _go_prev(_):
        m, y = view_month - 1, view_year
        if m < 1: m, y = 12, y - 1
        state["cal_month"] = m
        state["cal_year"]  = y
        refresh_all()

    def _go_next(_):
        m, y = view_month + 1, view_year
        if m > 12: m, y = 1, y + 1
        state["cal_month"] = m
        state["cal_year"]  = y
        refresh_all()

    nav_row = ft.Row(
        controls=[
            ft.TextButton("‹", on_click=_go_prev, style=ft.ButtonStyle(color=ACCENT_TEXT)),
            ft.Text(f"{view_year}/{view_month:02d}", size=fs(16), color=TEXT_PRIMARY,
                    weight=ft.FontWeight.W_700, expand=True,
                    text_align=ft.TextAlign.CENTER),
            ft.TextButton("›", on_click=_go_next, style=ft.ButtonStyle(color=ACCENT_TEXT)),
        ],
    )

    def _leg(color, label):
        return ft.Row([
            ft.Container(
                width=scaled(14), height=scaled(14),
                bgcolor=color, border_radius=3,
                border=ft.Border.all(1, LEG_BORDER),
            ),
            ft.Text(label, size=fs(scaled(10)), color=TEXT_INPUT,
                    weight=ft.FontWeight.W_600),
        ], spacing=5, tight=True)


    legend = ft.Row(
        controls=[
            ft.Column(controls=[
                _leg(WORK_COLOR,      "Trabalho"),
                _leg(CAL_SUNDAY_WORK, "Domingo Trabalhado"),
                _leg("#FF6D00",       "有休 Yukyu"),
                _leg("#00796B",       "Saída Antecipada"),
            ], spacing=4, tight=True),
            ft.Column(controls=[
                _leg(OFF_COLOR,    "Folga"),
                _leg(CAL_CORP,     "Feriado Corporativo"),
                _leg("#7B1FA2",    "欠勤 Falta"),
                _leg(CAL_KYUJITSU, "Folga Trabalhada (休日出勤)"),
            ], spacing=4, tight=True),
        ],
        spacing=16,
        alignment=ft.MainAxisAlignment.CENTER,
    )

    group_badge = None
    # v2.61: o selo mostra a escala em vigor no ÚLTIMO dia do mês exibido
    # (meses antigos mostram o grupo da época, não o atual).
    _cfg_vista = cycle_cfg_for_date(
        date(view_year, view_month, calendar.monthrange(view_year, view_month)[1]),
        cycle_cfg_from_settings(settings), settings.get("cycle_eras") or [])
    _mostra_grupo = (_cfg_vista.get("cycle_type") in (None, "4x2") or
                      (_cfg_vista.get("cycle_type") == "alternating_monthly"
                       and (_cfg_vista.get("alt_monthly_rest_pattern") or "5x2") == "4x2"))
    if _mostra_grupo:
        _grupo_atual = _cfg_vista.get("group") or "A"
        _grupo_ref   = _cfg_vista.get("anchor_group")
        _badge_txt   = f"📅 Escala do Grupo {_grupo_atual}"
        if _grupo_ref and _grupo_ref != _grupo_atual:
            _badge_txt += f"  (calculada a partir do Grupo {_grupo_ref})"
        group_badge = ft.Container(
            content=ft.Text(_badge_txt, size=fs(11), color=ACCENT_TEXT, weight=ft.FontWeight.W_600),
            padding=ft.Padding(left=8, right=8, top=4, bottom=4),
            bgcolor=BG_TINT, border_radius=6,
            margin=ft.Padding(left=0, right=0, top=0, bottom=4),
        )

    # Barra de presença — 精皆勤手当 (adicional de assiduidade opcional
    # por empresa). Recalculada a cada renderização, então atualiza
    # sozinha assim que o modal do dia salva uma falta (o app já chama
    # refresh_all() depois de salvar, sem precisar de nada especial aqui).
    _presenca      = calcular_presenca_mensal(cycle, month_overrides, month_holidays)
    _limiar_pct    = float(settings.get("seikaikin_threshold_pct") or 100)
    _pct_atual     = _presenca["percentual"]
    _cor_presenca  = "#2ECC71" if _pct_atual >= _limiar_pct else "#E74C3C"
    _pct_int       = max(0, min(100, round(_pct_atual)))
    presenca_bar = ft.Container(
        content=ft.Column(controls=[
            ft.Row(controls=[
                ft.Text("📋 Assiduidade do Mês", size=fs(11), color=TEXT_SECONDARY,
                        weight=ft.FontWeight.W_600, expand=True),
                ft.Text(f"{_pct_atual:.1f}% (limite {_limiar_pct:.0f}%)",
                        size=fs(11), color=_cor_presenca, weight=ft.FontWeight.W_700),
            ]),
            ft.Container(
                height=10, border_radius=5, bgcolor=BORDER,
                content=ft.Row(controls=[
                    ft.Container(bgcolor=_cor_presenca, border_radius=5, expand=_pct_int),
                    ft.Container(expand=(100 - _pct_int)),
                ], spacing=0),
            ),
        ], spacing=4, tight=True),
        padding=ft.Padding(left=8, right=8, top=6, bottom=6),
        bgcolor=BG_PANEL, border_radius=6,
        margin=ft.Padding(left=0, right=0, top=0, bottom=4),
    )

    # v2.67 — "Dias trabalhados" ao lado do grupo. Mesma decisão do holerite
    # (contar_dias_mes é testada contra compute_monthly_forecast); acompanha o
    # mês em tela e se atualiza com as marcações (falta, Yukyu, 休日出勤...).
    _dias = contar_dias_mes(
        view_year, view_month, cycle, month_overrides,
        sorted(set(month_holidays) | set(month_hol_corp)), month_hol_corp)
    _n = _dias["trabalhados"]
    _extras = []
    if _dias["kyujitsu"]:
        _extras.append(f"休日出勤 {_dias['kyujitsu']}")
    if _dias["yukyu"]:
        _extras.append(f"Yukyu {_dias['yukyu']}")
    if _dias["faltas"]:
        _extras.append(f"Faltas {_dias['faltas']}")
    dias_chip = ft.Container(
        content=ft.Column(controls=[
            ft.Text(f"💼 {_n} {'dia trabalhado' if _n == 1 else 'dias trabalhados'}",
                    size=fs(11), color=ACCENT_TEXT, weight=ft.FontWeight.W_600),
            *([ft.Text(" · ".join(_extras), size=fs(9), color=TEXT_SECONDARY)]
              if _extras else []),
        ], spacing=0, tight=True),
        padding=ft.Padding(left=8, right=8, top=4, bottom=4),
        bgcolor=BG_TINT, border_radius=6,
        margin=ft.Padding(left=0, right=0, top=0, bottom=4),
    )
    # Grupo e dias trabalhados lado a lado; quebram em duas linhas se faltar
    # largura (celular estreito / fonte Grande).
    topo_info = ft.Row(
        controls=[*([group_badge] if group_badge else []), dias_chip],
        spacing=6, run_spacing=0, wrap=True,
    )

    return com_deslize(ft.Column(
        controls=[nav_row, topo_info,
                  presenca_bar, legend,
                  ft.Container(height=2), header_row,
                  ft.Container(height=2), *weeks],
        spacing=4,
        scroll=ft.ScrollMode.AUTO,
    ), _go_prev, _go_next)
