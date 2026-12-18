"""Aba CONFIGURAÇÕES — Onion Payroll (Fase 6.6 do PLANO-REESTRUTURACAO).

Corpo movido do main.py SEM reescrever. Unica diferenca: o que morava no main.py
e a aba usa (APP_VERSION, DEFAULT_SETTINGS, KEY_HISTORY, KEY_HOLIDAYS, KEY_OVERRIDES, KEY_SETTINGS, _mem_cache, load_json, remove_storage, save_json) chega por parametro
keyword-only com o MESMO nome; o wrapper do main.py repassa os objetos reais.

ATENCAO (build): este arquivo precisa constar na lista de copia e no `git add`
do deploy.ps1 (o run_checks.py verifica).
"""

from datetime import date
from datetime import datetime
import secrets

import flet as ft

from payroll_calc import (
    GA_CONSENT_KEY,
    backup_exportar,
    backup_montar_estado,
    backup_validar,
    calcular_yukyu,
    cycle_cfg_from_settings,
    pin_definir,
    pin_remover,
    pin_verificar,
    recuperacao_definir,
    normalize_date,
    normalize_hhmm,
    parse_e_mesclar_feriados_corp_csv,
)
from ui_theme import (
    ACCENT,
    ACCENT_DARK,
    ACCENT_LITE,
    BG_CARD,
    BG_SURFACE,
    DANGER,
    SUCCESS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
    YEN_GOLD,
    card,
    scaled,
    section_header,
    ACCENT_FOCUS,
    BG_INPUT,
    BG_PANEL,
    BG_TINT,
    BORDER,
    TEXT_HINT,
    TEXT_INPUT,
    ACCENT_TEXT,
    TEMAS_DISPONIVEIS,
    ESCALAS_FONTE,
    tema_valido,
    escala_fonte_valida,
    fs,
    SCRIM,
)


def build_settings_tab(page: ft.Page, state: dict, refresh_all, *,
        APP_VERSION, DEFAULT_SETTINGS, KEY_HISTORY, KEY_HOLIDAYS, KEY_OVERRIDES, KEY_SETTINGS, _mem_cache, load_json, remove_storage, save_json):
    settings = state["settings"]

    # ── Diagnóstico de Storage ──────────────────────────────────────
    _diag_result = ft.Text("Toque em 'Testar Agora' para diagnosticar.",
                            size=fs(11), color=TEXT_MUTED, selectable=True)

    def _run_diagnostic(_=None):
        import datetime as _dt
        ts = _dt.datetime.now().strftime("%H:%M:%S")

        async def _do_diag():
            lines = []
            try:
                sp = page.shared_preferences
                lines.append(f"1) shared_preferences existe: {'sim' if sp is not None else 'NAO'}")
            except Exception as e:
                lines.append(f"1) shared_preferences ERRO: {e}")

            try:
                await page.shared_preferences.set("onion_diag_test", f"teste_{ts}")
                lines.append("2) shared_preferences.set(): OK")
            except Exception as e:
                lines.append(f"2) shared_preferences.set() ERRO: {e}")

            try:
                v = await page.shared_preferences.get("onion_diag_test")
                lines.append(f"3) shared_preferences.get(): '{v}'")
            except Exception as e:
                lines.append(f"3) shared_preferences.get() ERRO: {e}")

            lines.append("")
            lines.append(f"Historico em memoria: {len(state.get('history', []))} registro(s)")
            lines.append(f"Hora do teste: {ts}")

            _diag_result.value = "\n".join(lines)
            _diag_result.update()

        page.run_task(_do_diag)

    diag_content_col = ft.Column(controls=[
        ft.FilledButton(
            "Testar Agora",
            on_click=_run_diagnostic,
            style=ft.ButtonStyle(bgcolor="#444444"),
        ),
        ft.Container(
            content=_diag_result,
            bgcolor=BG_PANEL, border_radius=8,
            padding=10,
        ),
        ft.Text(
            "1) Toque em Testar Agora e leia o resultado.\n"
            "2) Feche o app/Chrome completamente.\n"
            "3) Reabra e toque em Testar Agora de novo.\n"
            "4) Se o teste 3 ou 5 mostrar valor vazio/None na "
            "segunda vez, identificamos qual storage falha.",
            size=fs(9), color=TEXT_MUTED,
        ),
    ], spacing=8, tight=True, visible=False)

    def _toggle_diag(e):
        diag_content_col.visible = e.control.value
        diag_content_col.update()
    diag_switch_toggle = ft.Switch(
        value=False, active_color=ACCENT, on_change=lambda e: _toggle_diag(e),
    )
    diag_switch = ft.Row(controls=[
        diag_switch_toggle,
        ft.Text("Mostrar ferramentas de diagnóstico (uso avançado/suporte)",
                size=fs(12), color=TEXT_SECONDARY, expand=True),
    ], spacing=8)

    def _save():
        save_json(page, KEY_SETTINGS, settings)
        # Não chama refresh_all() — evita scroll voltar ao topo

    def mk_field(label_str, key, kb=ft.KeyboardType.NUMBER):
        def _blur(e):
            v = e.control.value.strip()
            # Converter para int se for campo numérico
            if kb == ft.KeyboardType.NUMBER:
                try: v = int(v or 0)
                except: v = 0
                e.control.value = str(v)
                e.control.update()
            settings[key] = v
            save_json(page, KEY_SETTINGS, settings)
            # Sem refresh_all() — sem scroll ao topo
        return ft.TextField(
            label=label_str, value=str(settings.get(key, "")),
            keyboard_type=kb, bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
            on_blur=_blur,
        )

    _group_val = [settings.get("group", "B")]
    def _set_group(g):
        _group_val[0] = g
        settings["group"] = g
        save_json(page, KEY_SETTINGS, settings)
        for gv, btn in (("A", btn_group_a), ("B", btn_group_b), ("C", btn_group_c)):
            btn.style = ft.ButtonStyle(
                bgcolor=ACCENT if g == gv else BG_SURFACE,
                color="#121212" if g == gv else TEXT_PRIMARY,
            )
            btn.update()
        if not anchor_date_field.visible:
            anchor_date_field.visible = True
            anchor_date_hint.visible = False
            anchor_date_field.update()
            anchor_date_hint.update()
        # Sem refresh_all() — evita scroll ao topo. As outras abas
        # (Calendário, Holerite) leem `settings["group"]` fresco na
        # próxima vez que forem abertas, sem precisar forçar agora.

    _cur_group = settings.get("group", "B")
    btn_group_a = ft.FilledButton(
        "Grupo A", on_click=lambda _: _set_group("A"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_group == "A" else BG_SURFACE,
            color="#121212" if _cur_group == "A" else TEXT_PRIMARY,
        ), expand=1,
    )
    btn_group_b = ft.FilledButton(
        "Grupo B", on_click=lambda _: _set_group("B"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_group == "B" else BG_SURFACE,
            color="#121212" if _cur_group == "B" else TEXT_PRIMARY,
        ), expand=1,
    )
    btn_group_c = ft.FilledButton(
        "Grupo C", on_click=lambda _: _set_group("C"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_group == "C" else BG_SURFACE,
            color="#121212" if _cur_group == "C" else TEXT_PRIMARY,
        ), expand=1,
    )
    group_label = ft.Text("Grupo de Turno", size=fs(12), color=TEXT_HINT)
    group_row = ft.Row(controls=[btn_group_a, btn_group_b, btn_group_c], spacing=6)

    # ── Data de início do ciclo — grava automaticamente qual grupo estava
    # selecionado no momento em que a data foi definida. Trocar de grupo
    # DEPOIS, sem tocar na data, recalcula o calendário sozinho usando a
    # relação de 2 dias entre turmas — sem precisar de switch nenhum.
    def _blur_anchor_date(e):
        v = normalize_date(e.control.value.strip())
        e.control.value = v
        e.control.update()
        settings["anchor_date"] = v
        settings["anchor_group"] = settings.get("group", "A")
        save_json(page, KEY_SETTINGS, settings)

    _tem_anchor_group = settings.get("anchor_group") is not None
    anchor_date_hint = ft.Text(
        "👆 Selecione seu grupo acima primeiro — a data será o 1º dia "
        "de trabalho DESSE grupo específico.",
        size=fs(11), color=WARNING, italic=True,
        visible=not _tem_anchor_group,
    )
    anchor_date_field = ft.TextField(
        label="Data Início Ciclo 4×2 (AAAA-MM-DD)",
        value=str(settings.get("anchor_date", "")),
        keyboard_type=ft.KeyboardType.TEXT,
        bgcolor=BG_INPUT, color=TEXT_INPUT,
        border_color=BORDER, focused_border_color=ACCENT_FOCUS,
        label_style=ft.TextStyle(color=TEXT_HINT),
        on_blur=_blur_anchor_date,
        visible=_tem_anchor_group,
    )

    _shift_type_val = [settings.get("shift_type", "night")]
    def _set_shift_type(st):
        _shift_type_val[0] = st
        settings["shift_type"] = st
        save_json(page, KEY_SETTINGS, settings)
        for sv, btn in (("night", btn_shift_night), ("day", btn_shift_day)):
            btn.style = ft.ButtonStyle(
                bgcolor=ACCENT if st == sv else BG_SURFACE,
                color="#121212" if st == sv else TEXT_PRIMARY,
            )
            btn.update()

    _cur_shift_type = settings.get("shift_type", "night")
    btn_shift_night = ft.FilledButton(
        "🌙 Noturno 夜勤", on_click=lambda _: _set_shift_type("night"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_shift_type == "night" else BG_SURFACE,
            color="#121212" if _cur_shift_type == "night" else TEXT_PRIMARY,
        ), expand=1,
    )
    btn_shift_day = ft.FilledButton(
        "☀️ Diurno 昼勤", on_click=lambda _: _set_shift_type("day"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_shift_type == "day" else BG_SURFACE,
            color="#121212" if _cur_shift_type == "day" else TEXT_PRIMARY,
        ), expand=1,
    )
    shift_type_label = ft.Text("Turno 勤務", size=fs(12), color=TEXT_HINT)
    shift_type_row = ft.Row(controls=[btn_shift_night, btn_shift_day], spacing=6)

    def _tf_shift(lbl, key, hint="HH:MM", is_time=True):
        f = ft.TextField(
            label=lbl, value=str(settings.get(key, "")),
            hint_text=hint,
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
            expand=1,
        )
        def _blur(e, k=key, _is_time=is_time):
            if _is_time:
                v = normalize_hhmm(e.control.value)
                e.control.value = v
                e.control.update()
            else:
                try: v = int(e.control.value or 65)
                except: v = 65
                e.control.value = str(v)
                e.control.update()
                v = str(v)
            settings[k] = v
            save_json(page, KEY_SETTINGS, settings)
        f.on_blur = _blur
        return f


    # ── Tipo de Ciclo de Trabalho ─────────────────────────────────
    def _set_cycle_type(mode):
        settings["cycle_type"] = mode
        settings["cycle_type_confirmed"] = True
        _mem_cache[KEY_SETTINGS] = settings
        save_json(page, KEY_SETTINGS, settings)
        for m, btn in (("4x2", btn_4x2), ("5x2", btn_5x2),
                       ("alternating", btn_alt), ("alternating_monthly", btn_alt_monthly)):
            btn.style = ft.ButtonStyle(
                bgcolor=ACCENT if mode == m else BG_SURFACE,
                color="#121212" if mode == m else TEXT_PRIMARY)
            btn.update()
        # Alternar visibilidade direto, sem refresh_all() — sem scroll ao topo
        _is_alt_any = mode in ("alternating", "alternating_monthly")
        section_4x2_container.visible = not _is_alt_any
        section_alt_container.visible = _is_alt_any
        shift_type_picker_container.visible = not _is_alt_any
        rest_pattern_row_container.visible = (mode == "alternating_monthly")
        shift_anchor_date_container.visible = (mode == "alternating_monthly")
        section_4x2_container.update()
        section_alt_container.update()
        shift_type_picker_container.update()
        rest_pattern_row_container.update()
        shift_anchor_date_container.update()
        # Revela as etapas seguintes (2, 3 e 4) — etapa 3 (Grupo) só no 4×2
        # puro OU no Alternado Mensal com padrão de folga 4×2
        step2_turno_container.visible = True
        step3_grupo_container.visible = (
            mode == "4x2"
            or (mode == "alternating_monthly"
                and settings.get("alt_monthly_rest_pattern", "5x2") == "4x2")
        )
        step4_salario_container.visible = True
        step2_turno_container.update()
        step3_grupo_container.update()
        step4_salario_container.update()

    def _set_rest_pattern(pattern):
        settings["alt_monthly_rest_pattern"] = pattern
        save_json(page, KEY_SETTINGS, settings)
        for p, btn in (("4x2", btn_rest_4x2), ("5x2", btn_rest_5x2)):
            btn.style = ft.ButtonStyle(
                bgcolor=ACCENT if pattern == p else BG_SURFACE,
                color="#121212" if pattern == p else TEXT_PRIMARY)
            btn.update()
        step3_grupo_container.visible = (pattern == "4x2")
        step3_grupo_container.update()

    _cur_cycle = settings.get("cycle_type", "4x2")
    btn_4x2 = ft.FilledButton(
        "4×2", on_click=lambda _: _set_cycle_type("4x2"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_cycle == "4x2" else BG_SURFACE,
            color="#121212" if _cur_cycle == "4x2" else TEXT_PRIMARY),
        expand=1,
    )
    btn_5x2 = ft.FilledButton(
        "5×2", on_click=lambda _: _set_cycle_type("5x2"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_cycle == "5x2" else BG_SURFACE,
            color="#121212" if _cur_cycle == "5x2" else TEXT_PRIMARY),
        expand=1,
    )
    btn_alt = ft.FilledButton(
        "Alternado Semanal", on_click=lambda _: _set_cycle_type("alternating"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_cycle == "alternating" else BG_SURFACE,
            color="#121212" if _cur_cycle == "alternating" else TEXT_PRIMARY),
        expand=1,
    )
    btn_alt_monthly = ft.FilledButton(
        "Alternado Mensal", on_click=lambda _: _set_cycle_type("alternating_monthly"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_cycle == "alternating_monthly" else BG_SURFACE,
            color="#121212" if _cur_cycle == "alternating_monthly" else TEXT_PRIMARY),
        expand=1,
    )
    cycle_type_row = ft.Column(controls=[
        ft.Row([btn_4x2, btn_5x2], spacing=6),
        ft.Row([btn_alt, btn_alt_monthly], spacing=6),
    ], spacing=6)

    # Sub-escolha: padrão de folga do Alternado Mensal (só aparece nesse modo)
    _cur_rest = settings.get("alt_monthly_rest_pattern", "5x2")
    btn_rest_4x2 = ft.FilledButton(
        "Folga 4×2 (c/ Grupo)", on_click=lambda _: _set_rest_pattern("4x2"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_rest == "4x2" else BG_SURFACE,
            color="#121212" if _cur_rest == "4x2" else TEXT_PRIMARY),
        expand=1,
    )
    btn_rest_5x2 = ft.FilledButton(
        "Folga 5×2 (fim de semana)", on_click=lambda _: _set_rest_pattern("5x2"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_rest == "5x2" else BG_SURFACE,
            color="#121212" if _cur_rest == "5x2" else TEXT_PRIMARY),
        expand=1,
    )
    rest_pattern_row_container = ft.Container(
        content=ft.Column(controls=[
            ft.Text("Padrão de Folga (Alternado Mensal)", size=fs(12), color=TEXT_HINT),
            ft.Row([btn_rest_4x2, btn_rest_5x2], spacing=6),
        ], spacing=8, tight=True),
        visible=(_cur_cycle == "alternating_monthly"),
    )

    # Data de referência do mês diurno (só no Alternado Mensal)
    def _blur_shift_anchor(e):
        v = normalize_date(e.control.value.strip())
        e.control.value = v
        e.control.update()
        settings["shift_anchor_date"] = v
        save_json(page, KEY_SETTINGS, settings)
    shift_anchor_date_container = ft.Container(
        content=ft.Column(controls=[
            ft.Text(
                "Qualquer dia dentro do 1º MÊS que você trabalhou de dia "
                "— o app calcula a alternância a partir daí.",
                size=fs(11), color=TEXT_MUTED, italic=True,
            ),
            ft.TextField(
                label="Data de Referência — Mês Diurno (AAAA-MM-DD)",
                value=str(settings.get("shift_anchor_date") or ""),
                keyboard_type=ft.KeyboardType.TEXT,
                bgcolor=BG_INPUT, color=TEXT_INPUT,
                border_color=BORDER, focused_border_color=ACCENT_FOCUS,
                label_style=ft.TextStyle(color=TEXT_HINT),
                on_blur=_blur_shift_anchor,
            ),
        ], spacing=6, tight=True),
        visible=(_cur_cycle == "alternating_monthly"),
    )


    # Campos do turno alternado (dia/noite)
    alt_day_start_f = _tf_shift("☀️ Dia — Entrada", "shift_start_day", "08:35", is_time=True)
    alt_day_end_f   = _tf_shift("☀️ Dia — Saída",   "shift_end_day",   "20:35", is_time=True)
    alt_night_start_f = _tf_shift("🌙 Noite — Entrada", "shift_start_night", "20:35", is_time=True)
    alt_night_end_f   = _tf_shift("🌙 Noite — Saída",   "shift_end_night",   "08:35", is_time=True)

    shift_start_f = _tf_shift("Entrada 出勤", "shift_start", "20:35", is_time=True)
    shift_end_f   = _tf_shift("Saída 退勤",   "shift_end",   "08:35", is_time=True)
    shift_break_f = _tf_shift("Intervalo 休憩 (min)", "shift_break", "65", is_time=False)
    shift_ot_f    = _tf_shift("残業 Início Hora Extra (fim turno normal)", "shift_ot", "06:35", is_time=True)

    # v2.33 tentou adicionar "Intervalos Detalhados" (avançado) aqui —
    # removido na v2.35 porque o usuário reportou que a aba Config
    # parou de abrir depois dessa mudança, e não foi possível identificar
    # a causa exata sem acesso a teste real do Flet (só stub/mock, que
    # não pega toda classe de incompatibilidade de API). Priorizando
    # estabilidade: a aba volta a abrir garantido, sem esse recurso.
    # O motor de cálculo (calculate_shift_pay com break_periods) continua
    # funcionando — só a UI de configuração foi removida. Ver
    # PROBLEMAS_RECORRENTES.md.

    section_4x2_container = ft.Container(
        content=ft.Column(controls=[
            section_header("HORÁRIO DO TURNO 勤務時間"),
            ft.Row([shift_start_f, shift_end_f], spacing=8),
            ft.Row([shift_break_f, shift_ot_f], spacing=8),
        ], spacing=8, tight=True),
        visible=(settings.get("cycle_type", "4x2") not in ("alternating", "alternating_monthly")),
    )
    section_alt_container = ft.Container(
        content=ft.Column(controls=[
            section_header("HORÁRIOS — TURNO ALTERNADO"),
            ft.Row([alt_day_start_f, alt_day_end_f], spacing=8),
            ft.Row([alt_night_start_f, alt_night_end_f], spacing=8),
            ft.Row([shift_break_f, shift_ot_f], spacing=8),
        ], spacing=8, tight=True),
        visible=(settings.get("cycle_type", "4x2") in ("alternating", "alternating_monthly")),
    )

    # ═══ Wizard por etapas (v2.14) ═══════════════════════════════════
    # Etapa 2, 3 e 4 só aparecem depois que o usuário escolhe o tipo de
    # ciclo pela primeira vez (settings["cycle_type_confirmed"]) — força
    # a ordem de preenchimento sem incomodar quem já configurou antes.
    _cur_cycle_confirmed = bool(settings.get("cycle_type_confirmed", False))

    shift_type_picker_container = ft.Container(
        content=ft.Column(controls=[shift_type_label, shift_type_row], spacing=8, tight=True),
        visible=(settings.get("cycle_type", "4x2") not in ("alternating", "alternating_monthly")),
    )

    step2_turno_container = card(ft.Column(controls=[
        section_header("2️⃣ HORÁRIO DO TURNO"),
        shift_type_picker_container,
        section_4x2_container,
        section_alt_container,
        shift_anchor_date_container,
        ft.Container(
            content=ft.Column(controls=[
                ft.Text("💡 Como funciona o cálculo:",
                        size=fs(10), color=ACCENT_TEXT, weight=ft.FontWeight.W_700),
                ft.Text("• Entrada → Início 残業: horas normais (salário base)",
                        size=fs(10), color=TEXT_SECONDARY),
                ft.Text("• Início 残業 → Saída: hora extra à taxa de 1,25x",
                        size=fs(10), color=TEXT_SECONDARY),
                ft.Text("• No modo Alternado, a semana define automaticamente dia ou noite",
                        size=fs(10), color=TEXT_MUTED),
            ], spacing=3, tight=True),
            bgcolor=BG_SURFACE,
            border_radius=8,
            padding=ft.Padding(left=10, right=10, top=8, bottom=8),
            border=ft.Border.all(1, BORDER),
        ),
    ], spacing=12, tight=True))
    step2_turno_container.visible = _cur_cycle_confirmed

    # ── 🔒 Travar escala anterior (v2.61) ─────────────────────────
    # A escala nova só vale a partir da data digitada; tudo antes dela
    # continua com a escala antiga (calendário, previsão do Holerite e
    # barra de assiduidade). Fluxo: 1) digita a data, 2) toca em Travar
    # (guarda a escala ATUAL até a véspera), 3) muda Grupo/Ciclo/Início.
    eras_msg = ft.Text("", size=fs(11), color=WARNING, visible=False)
    eras_col = ft.Column(controls=[], spacing=6, tight=True)
    era_date_field = ft.TextField(
        label="Nova escala vale a partir de (AAAA-MM-DD)",
        hint_text="ex.: 2026-08-01",
        keyboard_type=ft.KeyboardType.TEXT,
        bgcolor=BG_INPUT, color=TEXT_INPUT,
        border_color=BORDER, focused_border_color=ACCENT_FOCUS,
        label_style=ft.TextStyle(color=TEXT_HINT),
    )

    def _era_resumo(era):
        ct = era.get("cycle_type") or "4x2"
        nome = {"4x2": "4×2", "5x2": "5×2", "alternating": "Alternado Semanal",
                "alternating_monthly": "Alternado Mensal"}.get(ct, ct)
        if ct in ("4x2", "alternating_monthly"):
            nome += f" · Grupo {era.get('group') or 'A'}"
        return nome

    def _remover_era(until):
        settings["cycle_eras"] = [e for e in (settings.get("cycle_eras") or [])
                                  if e.get("until") != until]
        _mem_cache[KEY_SETTINGS] = settings
        save_json(page, KEY_SETTINGS, settings)
        _render_eras()
        eras_col.update()

    def _render_eras():
        eras = sorted(settings.get("cycle_eras") or [], key=lambda e: e.get("until", ""))
        rows = []
        for e in eras:
            u = e.get("until", "")
            rows.append(ft.Row(controls=[
                ft.Text(f"🔒 {_era_resumo(e)} — até a véspera de {u}",
                        size=fs(11), color=TEXT_SECONDARY, expand=True),
                ft.TextButton("Remover", on_click=lambda _, _u=u: _remover_era(_u),
                              style=ft.ButtonStyle(color=DANGER)),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN))
        if not rows:
            rows.append(ft.Text("Nenhuma escala travada ainda.", size=fs(11), color=TEXT_MUTED))
        eras_col.controls = rows

    def _travar_escala(_):
        v = normalize_date((era_date_field.value or "").strip())
        era_date_field.value = v
        try:
            nova = date.fromisoformat(v)
        except Exception:
            eras_msg.value = "⚠️ Data inválida. Use AAAA-MM-DD (ex.: 2026-08-01)."
            eras_msg.color = WARNING
            eras_msg.visible = True
            page.update()
            return
        eras = settings.get("cycle_eras") or []
        ultimo = max((e.get("until", "") for e in eras), default="")
        if ultimo and v <= ultimo:
            eras_msg.value = f"⚠️ A data precisa ser depois da última trava ({ultimo})."
            eras_msg.color = WARNING
            eras_msg.visible = True
            page.update()
            return
        eras = eras + [{"until": v, **cycle_cfg_from_settings(settings)}]
        settings["cycle_eras"] = eras
        _mem_cache[KEY_SETTINGS] = settings
        save_json(page, KEY_SETTINGS, settings)
        _render_eras()
        eras_msg.value = (f"✅ Escala atual travada até a véspera de {v}. Agora mude "
                          f"Ciclo/Grupo/Data de início abaixo: a mudança vale a partir de {v}.")
        eras_msg.color = SUCCESS
        eras_msg.visible = True
        page.update()

    _render_eras()
    eras_card = card(ft.Column(controls=[
        section_header("🔒 TRAVAR ESCALA ANTERIOR"),
        ft.Text("Vai mudar de Grupo, de ciclo ou de data de início? Primeiro "
                "trave a escala atual: ela continua valendo para o passado "
                "(calendário, previsão e assiduidade) e a nova só vale a "
                "partir da data que você digitar.",
                size=fs(10), color=TEXT_MUTED),
        era_date_field,
        ft.FilledButton("🔒 Travar escala atual até esta data",
                        on_click=_travar_escala,
                        style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
        eras_msg,
        eras_col,
    ], spacing=10, tight=True))

    step3_grupo_container = card(ft.Column(controls=[
        section_header("3️⃣ GRUPO DE TURNO"),
        group_label,
        group_row,
        anchor_date_hint,
        anchor_date_field,
    ], spacing=12, tight=True))
    _cur_cycle_val = settings.get("cycle_type", "4x2")
    step3_grupo_container.visible = (
        _cur_cycle_confirmed
        and (_cur_cycle_val == "4x2"
             or (_cur_cycle_val == "alternating_monthly"
                 and settings.get("alt_monthly_rest_pattern", "5x2") == "4x2"))
    )

    def _blur_hire_date(e):
        v = normalize_date(e.control.value.strip())
        e.control.value = v
        e.control.update()
        settings["hire_date"] = v
        save_json(page, KEY_SETTINGS, settings)
        refresh_all()  # recalcula e mostra o novo saldo de Yukyu na hora

    def _computar_yukyu_saldo():
        hd = settings.get("hire_date")
        if not hd:
            return None
        try:
            hire = date.fromisoformat(hd)
        except Exception:
            return None
        usage_dates = []
        for month_key, dias in state.get("overrides", {}).items():
            try:
                ano_s, mes_s = month_key.split("-")
                ano, mes = int(ano_s), int(mes_s)
            except Exception:
                continue
            for dia_str, ov in dias.items():
                if isinstance(ov, dict) and ov.get("status") == "yukyu":
                    try:
                        usage_dates.append(date(ano, mes, int(dia_str)))
                    except Exception:
                        pass
        return calcular_yukyu(hire, date.today(), usage_dates)

    def _montar_texto_yukyu():
        _yukyu = _computar_yukyu_saldo()
        if not _yukyu:
            return "Preencha a Data de Admissão acima para calcular seu saldo."
        hoje = date.today()
        # Só concessões AINDA ATIVAS (não expiradas) — evita lista longa
        # e sem utilidade prática pra quem tem muitos anos de empresa.
        # O histórico completo de concessões já expiradas não importa
        # mais pro saldo de hoje, então não precisa poluir a tela.
        ativas = sorted(
            (g for g in _yukyu["detalhe_concessoes"] if g["expiry"] > hoje),
            key=lambda g: g["grant_date"],
        )
        _linhas = [f"Saldo disponível: {_yukyu['saldo_disponivel']} dias"]
        for g in ativas:
            _linhas.append(
                f"  • {g['grant_date'].isoformat()}: +{g['dias']}d "
                f"(usado {g['usado']}, expira {g['expiry'].isoformat()})"
            )
        if ativas:
            _prox_exp = min(ativas, key=lambda g: g["expiry"])
            _restante = _prox_exp["dias"] - _prox_exp["usado"]
            _linhas.append(
                f"Próxima expiração: {_prox_exp['expiry'].isoformat()} "
                f"({_restante} dia(s) em risco se não usados até lá)"
            )
        if _yukyu["proxima_concessao_data"]:
            _linhas.append(
                f"Próxima concessão: {_yukyu['proxima_concessao_data'].isoformat()} "
                f"(+{_yukyu['proxima_concessao_dias']} dias)"
            )
        if _yukyu["usos_invalidos"]:
            _linhas.append(
                f"⚠️ {len(_yukyu['usos_invalidos'])} dia(s) marcados como Yukyu no "
                f"calendário sem saldo disponível na época — confira o histórico."
            )
        return "\n".join(_linhas)

    def _blur_hire_date(e):
        v = normalize_date(e.control.value.strip())
        e.control.value = v
        e.control.update()
        settings["hire_date"] = v
        save_json(page, KEY_SETTINGS, settings)
        # Atualização direcionada, sem refresh_all() — evita o scroll
        # voltar ao topo (mesmo cuidado já aplicado em todo o Config)
        yukyu_texto_widget.value = _montar_texto_yukyu()
        yukyu_texto_widget.update()

    hire_date_field = ft.TextField(
        label="Data de Admissão (AAAA-MM-DD)",
        value=str(settings.get("hire_date") or ""),
        keyboard_type=ft.KeyboardType.TEXT,
        bgcolor=BG_INPUT, color=TEXT_INPUT,
        border_color=BORDER, focused_border_color=ACCENT_FOCUS,
        label_style=ft.TextStyle(color=TEXT_HINT),
        on_blur=_blur_hire_date,
    )

    yukyu_texto_widget = ft.Text(_montar_texto_yukyu(), size=fs(11), color=TEXT_SECONDARY)

    yukyu_summary = ft.Container(
        content=ft.Column(controls=[
            ft.Text("🌴 Direito a Yukyu (有給休暇)", size=fs(13), color=ACCENT_TEXT,
                    weight=ft.FontWeight.W_700),
            yukyu_texto_widget,
            ft.Text(
                "⚠️ Não verifica a regra de 80% de presença — assume que "
                "você tem direito. Ver ❓ Ajuda para detalhes.",
                size=fs(9), color=TEXT_MUTED, italic=True,
            ),
        ], spacing=4, tight=True),
        bgcolor=BG_SURFACE, border_radius=8, padding=10,
        margin=ft.Padding(left=0, right=0, top=8, bottom=0),
    )

    step4_salario_container = card(ft.Column(controls=[
        section_header("4️⃣ CONFIGURAÇÃO DE SALÁRIO"),
        mk_field("時給 Jikyuu — Valor por Hora (¥)",  "jikyuu"),
        ft.Text(
            "⚠️ Se seu 時給 (Jikyuu, valor por hora) mudou (aumento de "
            "salário), esse valor vale SEMPRE, inclusive pra meses "
            "passados sem registro. Pra manter a previsão de meses "
            "ANTERIORES ao aumento correta, você precisa de DOIS "
            "registros em 📋 Histórico: um no holerite mais antigo do "
            "seu histórico com o 時給 ANTIGO, e outro no mês em que o "
            "aumento começou com o 時給 NOVO — ambos preenchendo "
            "\"時給 Jikyuu — Valor por Hora a partir deste mês\".",
            size=fs(9), color=TEXT_MUTED,
        ),
        mk_field("Bônus Padrão Mês Ímpar (¥)",        "odd_bonus"),
        mk_field("Adicional Fixo Mensal — Líder, etc. (¥)", "fixed_monthly_bonus"),
        ft.Text(
            "Valor somado automaticamente TODO mês na previsão "
            "(ex: adicional de liderança, função técnica fixa). "
            "⚠️ Esse valor também é usado no cálculo de Extra/Noturno/"
            "Domingo se \"Usar Adicional de Líder no Arredondamento\" "
            "estiver ativo (⚙️ Config).",
            size=fs(9), color=TEXT_MUTED,
        ),
        mk_field("Abono Mensal — separado (¥)", "monthly_allowance"),
        ft.Text(
            "Outro valor somado automaticamente TODO mês, mas "
            "SEPARADO do Adicional de Líder acima — nunca entra no "
            "cálculo de Extra/Noturno/Domingo, mesmo com o "
            "arredondamento ativado. Use pra qualquer abono fixo que "
            "não deva afetar essa taxa.",
            size=fs(9), color=TEXT_MUTED,
        ),
        hire_date_field,
        yukyu_summary,
        mk_field("Limiar Assiduidade — seikaikin teate (%)", "seikaikin_threshold_pct"),
        ft.Text(
            "Percentual mínimo de presença no mês pra manter o adicional "
            "de assiduidade da sua empresa (opcional, cada empresa define "
            "o seu — não é exigência de lei). Só falta de dia inteiro "
            "desconta. Mostrado como barra na aba Calendário.",
            size=fs(9), color=TEXT_MUTED,
        ),
    ], spacing=12, tight=True))
    step4_salario_container.visible = _cur_cycle_confirmed








    # Dropdown causava o mesmo bug que o seletor de desconto tinha antes
    # de virar botão: a seleção não fixava e a página voltava ao topo.
    # Corrigido usando o mesmo padrão de botões (sem refresh_all()).
    _block_val = [int(settings.get("block", 1))]

    def _set_block(value):
        _block_val[0] = value
        settings["block"] = value
        save_json(page, KEY_SETTINGS, settings)
        for v, btn in ((1, btn_block_1), (15, btn_block_15), (30, btn_block_30)):
            btn.style = ft.ButtonStyle(
                bgcolor=ACCENT if value == v else BG_SURFACE,
                color="#121212" if value == v else TEXT_PRIMARY,
            )
            btn.update()
        round_mode_label.visible = value > 1
        round_mode_row.visible = value > 1
        round_mode_label.update()
        round_mode_row.update()

    _cur_block = int(settings.get("block", 1))
    btn_block_1 = ft.FilledButton(
        "1 min", on_click=lambda _: _set_block(1),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_block == 1 else BG_SURFACE,
            color="#121212" if _cur_block == 1 else TEXT_PRIMARY,
        ), expand=1,
    )
    btn_block_15 = ft.FilledButton(
        "15 min", on_click=lambda _: _set_block(15),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_block == 15 else BG_SURFACE,
            color="#121212" if _cur_block == 15 else TEXT_PRIMARY,
        ), expand=1,
    )
    btn_block_30 = ft.FilledButton(
        "30 min", on_click=lambda _: _set_block(30),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_block == 30 else BG_SURFACE,
            color="#121212" if _cur_block == 30 else TEXT_PRIMARY,
        ), expand=1,
    )
    block_label = ft.Text("Arredondamento do Ponto", size=fs(12), color=TEXT_HINT)
    block_row = ft.Row(controls=[btn_block_1, btn_block_15, btn_block_30], spacing=6)

    # ── Regra de arredondamento (truncar/mais próximo) — também botões ──
    def _set_round_mode(mode):
        settings["round_mode"] = mode
        save_json(page, KEY_SETTINGS, settings)
        for m, btn in (("truncate", btn_round_trunc), ("nearest", btn_round_nearest)):
            btn.style = ft.ButtonStyle(
                bgcolor=ACCENT if mode == m else BG_SURFACE,
                color="#121212" if mode == m else TEXT_PRIMARY,
            )
            btn.update()

    _cur_round = settings.get("round_mode", "truncate")
    btn_round_trunc = ft.FilledButton(
        "Truncar", on_click=lambda _: _set_round_mode("truncate"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_round == "truncate" else BG_SURFACE,
            color="#121212" if _cur_round == "truncate" else TEXT_PRIMARY,
        ), expand=1,
    )
    btn_round_nearest = ft.FilledButton(
        "Mais Próximo", on_click=lambda _: _set_round_mode("nearest"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_round == "nearest" else BG_SURFACE,
            color="#121212" if _cur_round == "nearest" else TEXT_PRIMARY,
        ), expand=1,
    )
    round_mode_label = ft.Text("Regra de Arredondamento", size=fs(12), color=TEXT_HINT,
                                visible=(_cur_block > 1))
    round_mode_row = ft.Row(
        controls=[btn_round_trunc, btn_round_nearest], spacing=6,
        visible=(_cur_block > 1),
    )

    # ── Modo de Arredondamento (geral) ────────────────────────────────
    # Afeta Salário Base, Hora Extra, Noturno e Feriado/Domingo — NÃO
    # afeta a Média Histórica de desconto (essa continua sempre na
    # regra do 0,5). Padrão "Sempre pra cima" a partir da v2.49 —
    # comportamento antigo (0,5 sobe) continua disponível pra quem
    # precisar recalibrar contra um holerite real específico.
    wage_round_help = ft.Text(
        "Como arredondar a taxa por hora (base, extra, noturno, "
        "feriado/domingo). \"Sempre pra cima\" é o padrão atual do "
        "app. Troque pra \"Regra do 0,5\" se seu holerite bater melhor "
        "com o arredondamento clássico (0,5 sempre sobe, resto trunca).",
        size=fs(11), color=TEXT_HINT, italic=True,
    )

    def _set_wage_round(mode):
        settings["wage_round_mode"] = mode
        _mem_cache[KEY_SETTINGS] = settings
        save_json(page, KEY_SETTINGS, settings)
        btn_wage_up.style = ft.ButtonStyle(
            bgcolor=ACCENT if mode == "up" else BG_SURFACE,
            color="#121212" if mode == "up" else TEXT_PRIMARY,
        )
        btn_wage_half.style = ft.ButtonStyle(
            bgcolor=ACCENT if mode == "half_up" else BG_SURFACE,
            color="#121212" if mode == "half_up" else TEXT_PRIMARY,
        )
        btn_wage_up.update()
        btn_wage_half.update()

    _cur_wage_round = settings.get("wage_round_mode", "up")
    btn_wage_up = ft.FilledButton(
        "⬆️ Sempre pra Cima",
        on_click=lambda _: _set_wage_round("up"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_wage_round == "up" else BG_SURFACE,
            color="#121212" if _cur_wage_round == "up" else TEXT_PRIMARY,
        ),
        expand=1,
    )
    btn_wage_half = ft.FilledButton(
        "🔄 Regra do 0,5",
        on_click=lambda _: _set_wage_round("half_up"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_wage_round == "half_up" else BG_SURFACE,
            color="#121212" if _cur_wage_round == "half_up" else TEXT_PRIMARY,
        ),
        expand=1,
    )
    wage_round_row = ft.Row(controls=[btn_wage_up, btn_wage_half], spacing=8)

    # ── Adicional de Líder no Arredondamento ──────────────────────────
    # Desligado por padrão. Reaproveita o campo "Adicional Fixo Mensal
    # — Líder" (que já soma no bruto) em vez de duplicar o valor —
    # quando ligado, esse mesmo valor também entra na taxa por hora de
    # extra/noturno/domingo, separado do jikyuu e arredondado
    # individualmente (conforme o Modo de Arredondamento acima).
    leader_addon_help = ft.Text(
        "⚠️ Regra confirmada por um RH específico — pode não valer pra "
        "sua empresa. \"Horas Padrão\" (ex: 168h) também varia — "
        "confirme com seu RH ou compare com um holerite real antes de "
        "confiar no resultado. Deixe desligado se não tiver certeza.",
        size=fs(11), color=TEXT_HINT, italic=True,
    )
    leader_addon_hours_f = ft.TextField(
        label="Horas Padrão para este Cálculo",
        value=str(settings.get("leader_addon_hours", 168)),
        keyboard_type=ft.KeyboardType.NUMBER,
        bgcolor=BG_INPUT, color=TEXT_INPUT,
        border_color=BORDER, focused_border_color=ACCENT_FOCUS,
        label_style=ft.TextStyle(color=TEXT_HINT),
        visible=bool(settings.get("use_leader_addon", False)),
    )
    def _save_leader_addon_hours(e):
        try:
            settings["leader_addon_hours"] = float(leader_addon_hours_f.value or 168)
        except ValueError:
            settings["leader_addon_hours"] = 168
        save_json(page, KEY_SETTINGS, settings)
    leader_addon_hours_f.on_change = _save_leader_addon_hours

    # ── Intervalo dentro da janela noturna (simplificado) ─────────────
    # Alternativa simples à posição exata do intervalo (que exigiria
    # saber HORÁRIO de início/fim de cada pausa). Aqui só a DURAÇÃO
    # total do intervalo que cai dentro de 22h-5h é descontada da
    # janela cheia (7h = 420min) — aplicado igual todo dia com turno
    # noturno completo. Default 0 = comportamento idêntico a antes
    # (desconta nada, janela cheia).
    def _calc_night_result_text(minutos: int) -> str:
        resultado_min = max(0, 420 - minutos)
        return f"7h (420min) − {minutos}min = {resultado_min/60:g}h de adicional noturno por dia"

    night_interval_result = ft.Text(
        _calc_night_result_text(int(settings.get("night_interval_minutes", 0))),
        size=fs(11), color=ACCENT_LITE,
    )
    night_interval_help = ft.Text(
        "Quantos minutos do SEU intervalo caem dentro do período "
        "noturno (22h-5h)? Descontado da janela cheia de 7h, aplicado "
        "todo dia com turno noturno completo. Não sabe a posição exata "
        "do intervalo? Deixe em 0 (sem desconto, comportamento padrão).",
        size=fs(11), color=TEXT_HINT, italic=True,
    )
    night_interval_f = ft.TextField(
        label="Minutos de Intervalo no Período Noturno",
        value=str(settings.get("night_interval_minutes", 0)),
        keyboard_type=ft.KeyboardType.NUMBER,
        bgcolor=BG_INPUT, color=TEXT_INPUT,
        border_color=BORDER, focused_border_color=ACCENT_FOCUS,
        label_style=ft.TextStyle(color=TEXT_HINT),
    )
    def _save_night_interval(e):
        try:
            minutos = int(night_interval_f.value or 0)
        except ValueError:
            minutos = 0
        settings["night_interval_minutes"] = minutos
        save_json(page, KEY_SETTINGS, settings)
        night_interval_result.value = _calc_night_result_text(minutos)
        night_interval_result.update()
    night_interval_f.on_change = _save_night_interval

    # ── Taxa de 休日出勤 (Kyūjitsu Shukkin) — v2.56 ───────────────────
    # Domingo (法定休日) NUNCA aparece aqui — continua sempre 1,35x fixo,
    # por exigência legal, não é escolha da empresa. Essa configuração
    # só afeta 休日出勤 (所定休日): trabalho numa folga que a empresa
    # concede ALÉM do mínimo legal (ex: sábado de folga na escala,
    # feriado corporativo marcado manualmente como trabalhado). A lei
    # não obriga nenhum adicional nesse caso — cada empresa decide.
    kyujitsu_help = ft.Text(
        "Domingo (法定休日 — folga obrigatória por lei) é sempre 1,35x "
        "— não aparece aqui. Isso configura só 休日出勤 (Kyūjitsu Shukkin "
        "— folga que sua empresa concede além do mínimo legal, ex: "
        "sábado de folga trabalhado). Confirme com seu RH ou compare "
        "com um holerite real antes de mudar do padrão.",
        size=fs(11), color=TEXT_HINT, italic=True,
    )

    def _set_kyujitsu_mode(mode):
        settings["kyujitsu_rate_mode"] = mode
        _mem_cache[KEY_SETTINGS] = settings
        save_json(page, KEY_SETTINGS, settings)
        for m, btn in (("1.35", btn_kyujitsu_135), ("1.25", btn_kyujitsu_125),
                       ("normal", btn_kyujitsu_normal)):
            btn.style = ft.ButtonStyle(
                bgcolor=ACCENT if mode == m else BG_SURFACE,
                color="#121212" if mode == m else TEXT_PRIMARY,
            )
            btn.update()

    _cur_kyujitsu = settings.get("kyujitsu_rate_mode", "1.35")
    btn_kyujitsu_135 = ft.FilledButton(
        "1,35x integral",
        on_click=lambda _: _set_kyujitsu_mode("1.35"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_kyujitsu == "1.35" else BG_SURFACE,
            color="#121212" if _cur_kyujitsu == "1.35" else TEXT_PRIMARY,
        ), expand=1,
    )
    btn_kyujitsu_125 = ft.FilledButton(
        "1,25x integral",
        on_click=lambda _: _set_kyujitsu_mode("1.25"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_kyujitsu == "1.25" else BG_SURFACE,
            color="#121212" if _cur_kyujitsu == "1.25" else TEXT_PRIMARY,
        ), expand=1,
    )
    btn_kyujitsu_normal = ft.FilledButton(
        "Dia normal",
        on_click=lambda _: _set_kyujitsu_mode("normal"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur_kyujitsu == "normal" else BG_SURFACE,
            color="#121212" if _cur_kyujitsu == "normal" else TEXT_PRIMARY,
        ), expand=1,
    )
    kyujitsu_row = ft.Row(
        controls=[btn_kyujitsu_135, btn_kyujitsu_125, btn_kyujitsu_normal],
        spacing=6,
    )


    def _toggle_leader_addon(e):
        settings["use_leader_addon"] = e.control.value
        save_json(page, KEY_SETTINGS, settings)
        leader_addon_hours_f.visible = e.control.value
        leader_addon_hours_f.update()
    leader_addon_switch = ft.Switch(
        value=bool(settings.get("use_leader_addon", False)), active_color=ACCENT,
        on_change=_toggle_leader_addon,
    )
    leader_addon_row = ft.Row(controls=[
        leader_addon_switch,
        ft.Text("Usar Adicional de Líder no arredondamento de extra/noturno/domingo",
                size=fs(12), color=TEXT_SECONDARY, expand=True),
    ], spacing=8)

    # Escondido por enquanto (a pedido do usuário) — código mantido
    # intacto, só não aparece na tela. Para reativar: trocar visible=False
    # por visible=True abaixo.
    hidden_advanced_container = card(ft.Column(controls=[
        section_header("AVANÇADO (desativado)"),
        block_label,
        block_row,
        round_mode_label,
        round_mode_row,
    ], spacing=12, tight=True))
    hidden_advanced_container.visible = False

    _ded_mode_val = [settings.get("deduction_mode", "historical")]

    def _set_ded_mode(mode):
        _ded_mode_val[0] = mode
        settings["deduction_mode"] = mode
        _mem_cache[KEY_SETTINGS] = settings
        save_json(page, KEY_SETTINGS, settings)
        # Atualizar visual dos botões
        btn_hist.style = ft.ButtonStyle(
            bgcolor=ACCENT if mode == "historical" else BG_SURFACE,
            color="#121212" if mode == "historical" else TEXT_PRIMARY,
        )
        btn_fix.style = ft.ButtonStyle(
            bgcolor=ACCENT if mode == "fixed" else BG_SURFACE,
            color="#121212" if mode == "fixed" else TEXT_PRIMARY,
        )
        btn_hist.update()
        btn_fix.update()
        # Esconde/mostra o campo de valor fixo conforme o modo ativo
        fixed_deduction_f.visible = (mode == "fixed")
        fixed_deduction_f.update()
        # Não chama refresh_all() — evita scroll ao topo
        # O holerite lerá o novo modo na próxima vez que abrir a aba

    _cur = settings.get("deduction_mode", "historical")
    btn_hist = ft.FilledButton(
        "📊 Média Histórica",
        on_click=lambda _: _set_ded_mode("historical"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur == "historical" else BG_SURFACE,
            color="#121212" if _cur == "historical" else TEXT_PRIMARY,
        ),
        expand=1,
    )
    btn_fix = ft.FilledButton(
        "✏️ Desconto Fixo",
        on_click=lambda _: _set_ded_mode("fixed"),
        style=ft.ButtonStyle(
            bgcolor=ACCENT if _cur == "fixed" else BG_SURFACE,
            color="#121212" if _cur == "fixed" else TEXT_PRIMARY,
        ),
        expand=1,
    )
    ded_mode_dd = ft.Row(controls=[btn_hist, btn_fix], spacing=8)
    # Só aparece quando "Desconto Fixo" está ativo — escondido em "Média
    # Histórica" pra não dar a impressão errada de que ainda está em uso
    # (o cálculo já ignorava certo, só a tela continuava mostrando).
    fixed_deduction_f = mk_field("Valor de Desconto Fixo (¥)", "fixed_deduction")
    fixed_deduction_f.visible = (_cur == "fixed")

    pin_switch = ft.Switch(
        label="Ativar Bloqueio por PIN",
        value=settings.get("pin_enabled", False),
        active_color=ACCENT,
        label_text_style=ft.TextStyle(color=TEXT_SECONDARY),
    )

    def _fechar_overlay_pin(ov):
        if ov in page.overlay:
            page.overlay.remove(ov)
        page.update()

    def _abrir_criar_pin(_=None):
        """Modal de criar PIN novo — passo 1: pede o PIN duas vezes
        (criar + confirmar); passo 2: escolhe o método de recuperação
        (código de recuperação, ou resetar tudo se esquecer)."""
        pin1_f = ft.TextField(
            label="Digite um PIN de 4 dígitos", password=True,
            keyboard_type=ft.KeyboardType.NUMBER, max_length=4,
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
        )
        pin2_f = ft.TextField(
            label="Confirme o PIN", password=True,
            keyboard_type=ft.KeyboardType.NUMBER, max_length=4,
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
        )
        erro_txt = ft.Text("", size=fs(11), color=DANGER)
        ov_ref = [None]
        panel_ref = [None]
        pin_confirmado = [None]   # guarda o PIN validado do passo 1

        def _cancelar(_=None):
            pin_switch.value = False   # reverte o switch, já que o usuário cancelou
            pin_switch.update()
            _fechar_overlay_pin(ov_ref[0])

        def _finalizar(recovery_method: str, recovery_code: str = None):
            salt = secrets.token_hex(16)
            pin_definir(settings, pin_confirmado[0], salt)   # PBKDF2 (Fase 7)
            settings["pin_enabled"] = True
            settings["pin_recovery_method"] = recovery_method   # "code" ou "wipe"
            if recovery_code:
                code_salt = secrets.token_hex(16)
                recuperacao_definir(settings, recovery_code, code_salt)
            else:
                settings.pop("pin_recovery_salt", None)
                settings.pop("pin_recovery_hash", None)
                settings.pop("pin_recovery_algo", None)
                settings.pop("pin_recovery_iter", None)
            save_json(page, KEY_SETTINGS, settings)
            _fechar_overlay_pin(ov_ref[0])

        def _escolher_codigo(_=None):
            codigo = "".join(secrets.choice("0123456789") for _ in range(8))
            salvei_cb = ft.Checkbox(label="Já salvei o código em lugar seguro", value=False)
            erro2 = ft.Text("", size=fs(11), color=DANGER)

            def _confirmar_salvou(_=None):
                if not salvei_cb.value:
                    erro2.value = "Marque a caixinha confirmando que salvou o código."
                    erro2.update()
                    return
                _finalizar("code", codigo)

            panel_ref[0].content = ft.Column(controls=[
                ft.Text("📝 Seu Código de Recuperação", size=fs(14), color=TEXT_PRIMARY,
                        weight=ft.FontWeight.W_700),
                ft.Text("Guarde esse código em lugar seguro (papel, gerenciador "
                        "de senha). Ele NÃO será mostrado de novo — se perder "
                        "o PIN e o código, só resetando tudo.",
                        size=fs(10), color=TEXT_MUTED),
                ft.Container(
                    content=ft.Text(codigo, size=fs(22), color=ACCENT_TEXT,
                                     weight=ft.FontWeight.W_800,
                                     text_align=ft.TextAlign.CENTER),
                    bgcolor=BG_TINT, border_radius=8, padding=14,
                    alignment=ft.Alignment(0, 0),
                ),
                salvei_cb, erro2,
                ft.Row(controls=[
                    ft.FilledButton("Confirmar", on_click=_confirmar_salvou,
                                    style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
                ], alignment=ft.MainAxisAlignment.END),
            ], spacing=10, tight=True)
            panel_ref[0].update()

        def _escolher_resetar(_=None):
            _finalizar("wipe")

        def _ir_pra_passo2(_=None):
            p1, p2 = (pin1_f.value or "").strip(), (pin2_f.value or "").strip()
            if len(p1) != 4 or not p1.isdigit():
                erro_txt.value = "O PIN precisa ter exatamente 4 números."
                erro_txt.update()
                return
            if p1 != p2:
                erro_txt.value = "Os dois PINs não são iguais — tenta de novo."
                erro_txt.update()
                return
            pin_confirmado[0] = p1
            panel_ref[0].content = ft.Column(controls=[
                ft.Text("🔑 Como recuperar se esquecer o PIN?", size=fs(14),
                        color=TEXT_PRIMARY, weight=ft.FontWeight.W_700),
                ft.Text("Como o app não tem servidor, escolha agora como "
                        "prefere entrar de novo caso esqueça o PIN.",
                        size=fs(10), color=TEXT_MUTED),
                ft.FilledButton(
                    "📝 Código de Recuperação (não perde dados)",
                    on_click=_escolher_codigo,
                    style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212"),
                ),
                ft.Text("Gera um código pra guardar em outro lugar — "
                        "digitando ele, você entra sem perder nada.",
                        size=fs(9), color=TEXT_MUTED),
                ft.Container(height=4),
                ft.OutlinedButton(
                    "🗑️ Resetar Tudo se Esquecer",
                    on_click=_escolher_resetar,
                ),
                ft.Text("Mais simples, mas se esquecer o PIN, a única "
                        "saída é apagar todos os dados salvos.",
                        size=fs(9), color=TEXT_MUTED),
            ], spacing=8, tight=True)
            panel_ref[0].update()

        panel = ft.Container(
            content=ft.Column(controls=[
                ft.Text("🔒 Criar PIN", size=fs(14), color=TEXT_PRIMARY,
                        weight=ft.FontWeight.W_700),
                ft.Text("Esse PIN será pedido toda vez que o app abrir.",
                        size=fs(10), color=TEXT_MUTED),
                pin1_f, pin2_f, erro_txt,
                ft.Row(controls=[
                    ft.TextButton("Cancelar", on_click=_cancelar),
                    ft.FilledButton("Continuar", on_click=_ir_pra_passo2,
                                    style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
                ], alignment=ft.MainAxisAlignment.END),
            ], spacing=10, tight=True),
            bgcolor=BG_CARD, border_radius=12, padding=16,
            width=320,
        )
        panel_ref[0] = panel
        ov = ft.Container(
            content=ft.Row([panel], alignment=ft.MainAxisAlignment.CENTER),
            alignment=ft.Alignment(0, 0),
            bgcolor=SCRIM, expand=True,
        )
        ov_ref[0] = ov
        page.overlay.append(ov)
        page.update()

    def _abrir_confirmar_desativar(_=None):
        """Pede o PIN atual antes de desativar o bloqueio — evita que
        qualquer pessoa com acesso ao app desligue a proteção sem
        saber o PIN."""
        pin_f = ft.TextField(
            label="Digite o PIN atual", password=True,
            keyboard_type=ft.KeyboardType.NUMBER, max_length=4,
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
        )
        erro_txt = ft.Text("", size=fs(11), color=DANGER)
        ov_ref = [None]

        def _cancelar(_=None):
            pin_switch.value = True   # reverte o switch, continua ativado
            pin_switch.update()
            _fechar_overlay_pin(ov_ref[0])

        def _confirmar(_=None):
            digitado = (pin_f.value or "").strip()
            if not pin_verificar(settings, digitado):
                erro_txt.value = "PIN incorreto."
                erro_txt.update()
                return
            settings["pin_enabled"] = False
            pin_remover(settings)
            save_json(page, KEY_SETTINGS, settings)
            _fechar_overlay_pin(ov_ref[0])

        panel = ft.Container(
            content=ft.Column(controls=[
                ft.Text("🔓 Desativar Bloqueio", size=fs(14), color=TEXT_PRIMARY,
                        weight=ft.FontWeight.W_700),
                pin_f, erro_txt,
                ft.Row(controls=[
                    ft.TextButton("Cancelar", on_click=_cancelar),
                    ft.FilledButton("Confirmar", on_click=_confirmar,
                                    style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
                ], alignment=ft.MainAxisAlignment.END),
            ], spacing=10, tight=True),
            bgcolor=BG_CARD, border_radius=12, padding=16,
            width=320,
        )
        ov = ft.Container(
            content=ft.Row([panel], alignment=ft.MainAxisAlignment.CENTER),
            alignment=ft.Alignment(0, 0),
            bgcolor=SCRIM, expand=True,
        )
        ov_ref[0] = ov
        page.overlay.append(ov)
        page.update()

    def _on_pin_switch_change(e):
        if e.control.value:
            _abrir_criar_pin()
        else:
            _abrir_confirmar_desativar()
    pin_switch.on_change = _on_pin_switch_change

    def _import_csv(_):
        """No PWA, FilePicker não funciona — usar textarea para colar o CSV."""
        ov_ref = [None]

        csv_field = ft.TextField(
            label="Cole o conteúdo do CSV aqui",
            multiline=True, min_lines=6, max_lines=12,
            hint_text="2025-08-13\n2025-12-25",
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
        )

        def _close(_=None):
            if ov_ref[0] in page.overlay:
                page.overlay.remove(ov_ref[0])
            page.update()

        def _mesclar_csv_texto(texto: str) -> int:
            hols_corp = state.get("holidays_corp", {})
            hols_corp, ok = parse_e_mesclar_feriados_corp_csv(texto, hols_corp)
            save_json(page, "onion_holidays_corp", hols_corp)
            state["holidays_corp"] = hols_corp
            return ok

        def _processar(_=None):
            # Só feriados corporativos aqui — os nacionais se atualizam
            # sozinhos automaticamente (busca em tempo de execução),
            # não precisam mais de importação manual via CSV.
            _mesclar_csv_texto(csv_field.value or "")
            _close()
            refresh_all()

        panel = ft.Container(
            content=ft.Column(controls=[
                ft.Row(controls=[
                    ft.Text("Importar Feriados Corporativos (CSV)", size=fs(13),
                            color=TEXT_PRIMARY, weight=ft.FontWeight.W_700,
                            expand=True),
                    ft.TextButton("✕", on_click=_close,
                                  style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Text("Cole uma data por linha (feriados nacionais já se atualizam sozinhos, não precisam ser importados):",
                        size=fs(11), color=TEXT_SECONDARY),
                ft.Container(
                    content=ft.Column(controls=[
                        ft.Text("2025-08-13  ← aniversário da fábrica",
                                size=fs(10), color=YEN_GOLD),
                        ft.Text("2025-12-25  ← recesso de fim de ano",
                                size=fs(10), color=YEN_GOLD),
                    ], spacing=2, tight=True),
                    bgcolor=BG_SURFACE, border_radius=6,
                    padding=ft.Padding(left=8, right=8, top=6, bottom=6),
                ),
                csv_field,
                ft.Row(controls=[
                    ft.TextButton("Cancelar", on_click=_close,
                                  style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                    ft.FilledButton("Importar", on_click=_processar,
                                    style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ], spacing=10, tight=True),
            bgcolor=BG_CARD, border_radius=14, padding=16,
            width=min(360, int((page.width or 420) * 0.92)),
            border=ft.Border.all(1, BORDER),
        )
        bg = ft.Container(
            content=ft.Column(controls=[panel],
                              alignment=ft.MainAxisAlignment.CENTER,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=SCRIM, expand=True, alignment=ft.Alignment(0, 0),
        )
        ov_ref[0] = bg
        page.overlay.append(bg)
        page.update()

    # ── Backup dos dados (Fase 3, v2.62.0) ───────────────────────────
    # Sem FilePicker (não funciona no PWA, ver _import_csv): o backup é um
    # TEXTO que o usuário copia/cola. Lógica pura em backup_* (testada);
    # aqui só a interface.
    def _painel_backup(controles, largura=360, borda=BORDER):
        painel = ft.Container(
            content=ft.Column(controls=controles, spacing=10, tight=True,
                              scroll=ft.ScrollMode.AUTO),
            bgcolor=BG_CARD, border_radius=14, padding=16,
            width=min(largura, int((page.width or 420) * 0.92)),
            border=ft.Border.all(1, borda),
        )
        return ft.Container(
            content=ft.Column(controls=[painel],
                              alignment=ft.MainAxisAlignment.CENTER,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=SCRIM, expand=True, alignment=ft.Alignment(0, 0),
        )

    def _campo_backup(**kw):
        return ft.TextField(
            multiline=True, min_lines=6, max_lines=10, text_size=fs(10),
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT), **kw)

    def _exportar_dados(_=None):
        ov_ref = [None]
        texto = backup_exportar(
            load_json(page, KEY_SETTINGS, {}),
            load_json(page, KEY_HISTORY, []),
            load_json(page, KEY_OVERRIDES, {}),
            load_json(page, KEY_HOLIDAYS, {}),
            load_json(page, "onion_holidays_corp", {}),
            datetime.now().isoformat(timespec="seconds"),
            APP_VERSION,
        )
        campo = _campo_backup(value=texto, read_only=True)
        msg = ft.Text("", size=fs(11), color=ACCENT_TEXT)

        def _close(_=None):
            if ov_ref[0] in page.overlay:
                page.overlay.remove(ov_ref[0])
            page.update()

        def _copiar(_=None):
            async def _do_copy():
                try:
                    cb = ft.Clipboard()
                    await cb.set(texto)
                    msg.value = "✅ Copiado! Cole em um lugar seguro (anotações, e-mail para você mesmo)."
                    msg.color = ACCENT_TEXT
                except Exception:
                    msg.value = ("Não foi possível copiar sozinho. Toque no texto, "
                                 "selecione tudo e copie manualmente.")
                    msg.color = YEN_GOLD
                page.update()
            page.run_task(_do_copy)

        ov = _painel_backup([
            ft.Row(controls=[
                ft.Text("Exportar meus dados", size=fs(14), color=TEXT_PRIMARY,
                        weight=ft.FontWeight.W_700, expand=True),
                ft.TextButton("✕", on_click=_close,
                              style=ft.ButtonStyle(color=TEXT_SECONDARY)),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Text("Copie o texto abaixo e guarde fora do app. Ele contém seus dados "
                    "de pagamento — guarde em lugar seguro.",
                    size=fs(11), color=TEXT_SECONDARY),
            ft.Text("🔒 Seu PIN e o código de recuperação NÃO entram no backup. "
                    "Depois de restaurar em outro aparelho, crie o PIN de novo em ⚙️ Config.",
                    size=fs(11), color=YEN_GOLD),
            campo,
            msg,
            ft.Row(controls=[
                ft.TextButton("Fechar", on_click=_close,
                              style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                ft.FilledButton("Copiar", icon="content_copy", on_click=_copiar,
                                style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ])
        ov_ref[0] = ov
        page.overlay.append(ov)
        page.update()

    def _importar_dados(_=None):
        ov_ref = [None]
        campo = _campo_backup(label="Cole aqui o texto do backup")
        msg = ft.Text("", size=fs(11), color=DANGER)
        corpo = ft.Column(spacing=10, tight=True)

        def _close(_=None):
            if ov_ref[0] in page.overlay:
                page.overlay.remove(ov_ref[0])
            page.update()

        def _fechar_e_atualizar(_=None):
            _close()
            refresh_all()

        def _aplicar(dados):
            novo = backup_montar_estado(
                dados, load_json(page, KEY_SETTINGS, {}), DEFAULT_SETTINGS)
            save_json(page, KEY_SETTINGS, novo["settings"])
            save_json(page, KEY_HISTORY, novo["history"])
            save_json(page, KEY_OVERRIDES, novo["overrides"])
            save_json(page, "onion_holidays_corp", novo["holidays_corp"])
            if novo["holidays"]:   # chave legada: só grava se o backup trouxe algo
                save_json(page, KEY_HOLIDAYS, novo["holidays"])
                for mk, dias in novo["holidays"].items():
                    lst = state["holidays"].setdefault(mk, [])
                    for d in dias:
                        if d not in lst:
                            lst.append(d)
            state["settings"] = novo["settings"]
            state["history"] = novo["history"]
            state["overrides"] = novo["overrides"]
            state["holidays_corp"] = novo["holidays_corp"]
            _mem_cache[KEY_SETTINGS] = novo["settings"]
            try:
                state["hol_odd_bonus"] = int(novo["settings"].get("odd_bonus", 50000))
            except Exception:
                pass

        def _tela_sucesso(resumo):
            corpo.controls = [
                ft.Text("✅ Backup restaurado", size=fs(14), color=ACCENT_TEXT,
                        weight=ft.FontWeight.W_700),
                ft.Text(f"{resumo['meses_historico']} mês(es) de histórico, "
                        f"{resumo['dias_ajustados']} dia(s) ajustado(s), "
                        f"{resumo['feriados_corp']} feriado(s) corporativo(s).",
                        size=fs(12), color=TEXT_SECONDARY),
                ft.Text("Seu PIN não faz parte do backup: se usava PIN em outro "
                        "aparelho, crie-o de novo em ⚙️ Config.",
                        size=fs(11), color=YEN_GOLD),
                ft.FilledButton("Fechar", on_click=_fechar_e_atualizar,
                                style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
            ]
            page.update()

        def _tela_confirmar(dados, resumo):
            def _sim(_=None):
                _aplicar(dados)
                _tela_sucesso(resumo)
            quando = resumo["exported_at"] or "data desconhecida"
            corpo.controls = [
                ft.Text("Substituir TODOS os dados deste aparelho?", size=fs(14),
                        color=DANGER, weight=ft.FontWeight.W_700),
                ft.Text(f"Backup de {quando}"
                        + (f" (app v{resumo['app_version']})" if resumo["app_version"] else "")
                        + f": {resumo['meses_historico']} mês(es) de histórico, "
                          f"{resumo['dias_ajustados']} dia(s) ajustado(s), "
                          f"{resumo['feriados_corp']} feriado(s) corporativo(s).",
                        size=fs(12), color=TEXT_SECONDARY),
                ft.Text("Configurações, histórico, ajustes de dia e feriados "
                        "corporativos atuais serão SUBSTITUÍDOS. Se quiser guardar "
                        "o que existe agora, cancele e use \"Exportar meus dados\" antes.",
                        size=fs(11), color=YEN_GOLD),
                ft.Text("O PIN deste aparelho (se houver) continua como está.",
                        size=fs(11), color=TEXT_MUTED),
                ft.Row(controls=[
                    ft.TextButton("Cancelar", on_click=_close,
                                  style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                    ft.FilledButton("Substituir tudo", on_click=_sim,
                                    style=ft.ButtonStyle(bgcolor=DANGER)),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ]
            page.update()

        def _verificar(_=None):
            ok, erros, dados, resumo = backup_validar(campo.value or "", DEFAULT_SETTINGS)
            if not ok:
                msg.value = "❌ Nada foi alterado.\n" + "\n".join("• " + e for e in erros)
                page.update()
                return
            _tela_confirmar(dados, resumo)

        corpo.controls = [
            ft.Row(controls=[
                ft.Text("Importar meus dados", size=fs(14), color=TEXT_PRIMARY,
                        weight=ft.FontWeight.W_700, expand=True),
                ft.TextButton("✕", on_click=_close,
                              style=ft.ButtonStyle(color=TEXT_SECONDARY)),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Text("Cole o texto de um backup feito com \"Exportar meus dados\". "
                    "Nada é alterado até você confirmar na próxima tela.",
                    size=fs(11), color=TEXT_SECONDARY),
            campo,
            msg,
            ft.Row(controls=[
                ft.TextButton("Cancelar", on_click=_close,
                              style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                ft.FilledButton("Verificar", on_click=_verificar,
                                style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ]
        ov = _painel_backup([corpo])
        ov_ref[0] = ov
        page.overlay.append(ov)
        page.update()

    def _clear_all(_):
        ov_ref = [None]
        def _close(_=None):
            if ov_ref[0] in page.overlay:
                page.overlay.remove(ov_ref[0])
            page.update()
        def _confirm(_=None):
            for k in (KEY_SETTINGS, KEY_HISTORY, KEY_OVERRIDES,
                      KEY_HOLIDAYS, "onion_holidays_corp", GA_CONSENT_KEY):
                remove_storage(page, k)
            # Bug corrigido (v2.21): refresh_all() só atualiza
            # state["settings"] se _mem_cache tiver algo — depois de
            # remove_storage() o cache fica vazio, então sem isto a tela
            # continuaria mostrando os valores ANTIGOS até um reload
            # completo do app, mesmo já tendo apagado o storage de verdade.
            state["settings"]  = dict(DEFAULT_SETTINGS)
            state["history"]   = []
            state["overrides"] = {}
            state["holidays"]  = {}
            state["holidays_corp"] = {}
            _mem_cache[KEY_SETTINGS] = state["settings"]
            _close()
            refresh_all()
        panel = ft.Container(
            content=ft.Column(controls=[
                ft.Row(controls=[
                    ft.Text("Apagar Todos os Dados?", size=fs(14),
                            color=DANGER, weight=ft.FontWeight.W_700, expand=True),
                    ft.TextButton("✕", on_click=_close,
                                  style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Text("Isso apaga permanentemente configurações, histórico e feriados.",
                        size=fs(12), color=TEXT_SECONDARY),
                ft.Row(controls=[
                    ft.TextButton("Cancelar", on_click=_close,
                                  style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                    ft.FilledButton("Apagar Tudo", on_click=_confirm,
                                    style=ft.ButtonStyle(bgcolor=DANGER)),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ], spacing=12, tight=True),
            bgcolor=BG_CARD, border_radius=14, padding=16,
            width=min(320, int((page.width or 420) * 0.92)),
            border=ft.Border.all(1, DANGER),
        )
        bg = ft.Container(
            content=ft.Column(controls=[panel],
                              alignment=ft.MainAxisAlignment.CENTER,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=SCRIM, expand=True, alignment=ft.Alignment(0, 0),
        )
        ov_ref[0] = bg
        page.overlay.append(bg)
        page.update()


    # ═══ 🎨 Personalização (v2.66): tema + tamanho da interface ═══
    def _abrir_personalizacao(_=None):
        ov_ref = [None]

        def _close(_=None):
            if ov_ref[0] in page.overlay:
                page.overlay.remove(ov_ref[0])
            page.update()

        def _escolher(chave, valor):
            def _h(_=None):
                if settings.get(chave) == valor:
                    return
                settings[chave] = valor
                _save()
                _close()
                refresh_all()                 # repinta tudo com o tema/tamanho novo
                _abrir_personalizacao()       # reabre já com as cores novas
            return _h

        def _opcao(rotulo, ativo, ao_clicar):
            if ativo:
                return ft.FilledButton("✓ " + rotulo, on_click=ao_clicar,
                                       style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212"))
            return ft.OutlinedButton(rotulo, on_click=ao_clicar)

        tema_cur = tema_valido(settings.get("theme"))
        esc_cur = escala_fonte_valida(settings.get("ui_font_scale"))
        altura = min(560, int((page.height or 720) * 0.88))
        panel = ft.Container(
            content=ft.Column(controls=[
                ft.Row(controls=[
                    ft.Text("🎨 Personalização", size=fs(15), color=TEXT_PRIMARY,
                            weight=ft.FontWeight.W_700, expand=True),
                    ft.TextButton("✕", on_click=_close,
                                  style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Text("TEMA", size=fs(10), color=ACCENT_TEXT, weight=ft.FontWeight.W_700),
                ft.Row(controls=[
                    _opcao(nome, tid == tema_cur, _escolher("theme", tid))
                    for tid, nome in TEMAS_DISPONIVEIS
                ], wrap=True, spacing=8, run_spacing=8),
                ft.Text("TAMANHO DA INTERFACE", size=fs(10), color=ACCENT_TEXT,
                        weight=ft.FontWeight.W_700),
                ft.Row(controls=[
                    _opcao(nome, abs(val - esc_cur) < 1e-9, _escolher("ui_font_scale", val))
                    for val, nome in ESCALAS_FONTE
                ], wrap=True, spacing=8, run_spacing=8),
                ft.Text("A escolha vale já e fica salva neste aparelho. Os botões ‹ › "
                        "do calendário e o gesto de deslizar não mudam.",
                        size=fs(10), color=TEXT_MUTED),
                ft.TextButton("Fechar", on_click=_close,
                              style=ft.ButtonStyle(color=TEXT_SECONDARY)),
            ], spacing=12, scroll=ft.ScrollMode.AUTO),
            bgcolor=BG_CARD, border_radius=14, padding=16,
            width=min(340, int((page.width or 420) * 0.92)),
            height=altura,
            border=ft.Border.all(1, BORDER),
        )
        bg = ft.Container(
            content=ft.Column(controls=[panel],
                              alignment=ft.MainAxisAlignment.CENTER,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=SCRIM, expand=True, alignment=ft.Alignment(0, 0),
        )
        ov_ref[0] = bg
        page.overlay.append(bg)
        page.update()

    return ft.Column(
        controls=[
            ft.Text("⚙️  Configurações", size=fs(scaled(16)),
                    color=TEXT_PRIMARY, weight=ft.FontWeight.W_700),
            ft.Container(height=4),

            # ═══ 🎨 Personalização (v2.66) ═══
            card(ft.Column(controls=[
                section_header("PERSONALIZAÇÃO"),
                ft.Text("Tema (claro, escuro e outras paletas) e tamanho da interface.",
                        size=fs(11), color=TEXT_SECONDARY),
                ft.FilledButton("🎨 Personalizar aparência",
                                on_click=_abrir_personalizacao,
                                style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
            ], spacing=10, tight=True)),

            # ═══ 🔒 Travar escala anterior (v2.61) ═══
            eras_card,

            # ═══ ETAPA 1 — Tipo de Ciclo (sempre visível, primeiro) ═══
            card(ft.Column(controls=[
                section_header("1️⃣ TIPO DE CICLO DE TRABALHO"),
                cycle_type_row,
                ft.Text(
                    "4×2: 4 dias trabalho + 2 folga (fábricas turno fixo)  |  "
                    "5×2: segunda a sexta (turno comercial)  |  "
                    "Alternado Semanal: 1 semana dia + 1 semana noite  |  "
                    "Alternado Mensal: 1 mês dia + 1 mês noite",
                    size=fs(9), color=TEXT_MUTED,
                ),
                rest_pattern_row_container,
            ], spacing=12, tight=True)),

            # ═══ ETAPA 2 — Horário do Turno (só após escolher o ciclo) ═══
            step2_turno_container,

            # ═══ ETAPA 3 — Grupo A/B/C + Data (só no ciclo 4×2) ═══
            step3_grupo_container,

            # ═══ ETAPA 4 — Configuração de Salário (só após etapa 1) ═══
            step4_salario_container,

            # ═══ Escondidos por enquanto — mantidos no código, desligados ═══
            # Arredondamento do ponto e taxa de referência elevada (v2.9/v2.10).
            # Reativar: trocar visible=False por visible=True no container
            # `hidden_advanced_container` logo abaixo.
            hidden_advanced_container,

            card(ft.Column(controls=[
                section_header("ARREDONDAMENTO DE SALÁRIO"),
                wage_round_help,
                wage_round_row,
                ft.Container(height=4),
                leader_addon_row,
                leader_addon_help,
                leader_addon_hours_f,
                ft.Container(height=4),
                night_interval_help,
                night_interval_f,
                night_interval_result,
            ], spacing=12, tight=True)),

            card(ft.Column(controls=[
                section_header("TAXA DE FOLGA TRABALHADA (休日出勤, KYŪJITSU SHUKKIN)"),
                kyujitsu_help,
                kyujitsu_row,
            ], spacing=12, tight=True)),

            card(ft.Column(controls=[
                section_header("CONFIGURAÇÃO DE DESCONTOS"),
                ded_mode_dd,
                fixed_deduction_f,
            ], spacing=12, tight=True)),

            card(ft.Column(controls=[
                section_header("SEGURANÇA"),
                pin_switch,
            ], spacing=12, tight=True)),

            card(ft.Column(controls=[
                section_header("BACKUP DOS MEUS DADOS"),
                ft.Text("Seus dados ficam só neste aparelho. Exporte uma cópia para "
                        "guardar fora do app ou levar para outro aparelho.",
                        size=fs(11), color=TEXT_SECONDARY),
                ft.FilledButton(
                    "Exportar meus dados",
                    icon="download",
                    on_click=_exportar_dados,
                    style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212"),
                ),
                ft.OutlinedButton(
                    "Importar meus dados",
                    icon="upload",
                    on_click=_importar_dados,
                ),
                ft.Text("O backup não inclui PIN nem código de recuperação.",
                        size=fs(10), color=TEXT_MUTED),
            ], spacing=10, tight=True)),

            card(ft.Column(controls=[
                section_header("GERENCIAMENTO DE DADOS"),
                ft.FilledButton(
                    "Importar Calendário da Fábrica (.csv)",
                    icon="upload",
                    on_click=_import_csv,
                    style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212"),
                ),
                ft.Text("Formato: AAAA-MM-DD por linha (feriados)",
                        size=fs(10), color=TEXT_MUTED),
                ft.Container(height=4),
                ft.OutlinedButton(
                    "Apagar Todos os Dados Locais",
                    icon="delete",
                    on_click=_clear_all,
                    style=ft.ButtonStyle(
                        color=DANGER,
                        side=ft.BorderSide(1, DANGER),   # FIX: ft.BorderSide direto
                    ),
                ),
            ], spacing=10, tight=True)),

            card(ft.Column(controls=[
                section_header("TERMOS E LICENÇA"),
                ft.Text(
                    f"✅ Termos aceitos em: {settings.get('disclaimer_accepted_at') or '—'}",
                    size=fs(11), color=TEXT_SECONDARY,
                ),
                ft.Text(
                    "Projeto distribuído sob Licença MIT — código aberto, "
                    "gratuito, fornecido \"como está\", sem garantias. Veja o "
                    "arquivo LICENSE no repositório do GitHub.",
                    size=fs(10), color=TEXT_MUTED,
                ),
            ], spacing=8, tight=True)),

            # ── Diagnóstico de Storage (temporário, para debug) ────────
            # Escondido atrás de switch — só quem está debugando um
            # problema de persistência precisa ver isso no dia a dia.
            card(ft.Column(controls=[
                section_header("🔍 DIAGNÓSTICO DE ARMAZENAMENTO"),
                diag_switch,
                diag_content_col,
            ], spacing=8, tight=True)),
        ],
        spacing=0, scroll=ft.ScrollMode.AUTO,
    )
