"""Aba FERIADOS — Onion Payroll (Fase 6.4 do PLANO-REESTRUTURACAO).

Corpo movido do main.py SEM reescrever. Unica diferenca: o que morava no main.py
e a aba usa (fetch_feriados_empresa, save_json) chega por parametro
keyword-only com o MESMO nome; o wrapper do main.py repassa os objetos reais.

ATENCAO (build): este arquivo precisa constar na lista de copia e no `git add`
do deploy.ps1 (o run_checks.py verifica).
"""

from datetime import date

import flet as ft

from payroll_calc import (
    parse_e_mesclar_feriados_corp_csv,
)
from ui_theme import (
    com_deslize,
    ACCENT,
    ACCENT_DARK,
    ACCENT_LITE,
    BG_CARD,
    SUCCESS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    ACCENT_FOCUS,
    BG_CELL,
    BG_CELL_ALT,
    BG_INPUT,
    BORDER,
    CELL_LINE,
    SAT_TEXT,
    SUN_TEXT,
    TEXT_CELL,
    TEXT_HINT,
    TEXT_INPUT,
    ACCENT_TEXT,
    fs,
    SCRIM,
)


def build_holidays_tab(page: ft.Page, state: dict, refresh_all, *,
        fetch_feriados_empresa, save_json):
    """Gerenciador inline de feriados corporativos."""
    hols_corp  = state.get("holidays_corp", {})
    today      = date.today()
    view_year  = state.get("hol_corp_year", today.year)

    # Coletar todos os feriados do ano selecionado
    year_days = []
    for mk, days in sorted(hols_corp.items()):
        y, m = mk.split("-")
        if int(y) == view_year:
            for d in sorted(days):
                year_days.append((int(m), d))
    year_days.sort()

    ov_ref = [None]

    def _close_ov(_=None):
        if ov_ref[0] and ov_ref[0] in page.overlay:
            page.overlay.remove(ov_ref[0])
        page.update()

    def _remove_day(m, d, _=None):
        mk = f"{view_year}-{m:02d}"
        hc = state.get("holidays_corp", {})
        if mk in hc and d in hc[mk]:
            hc[mk].remove(d)
            if not hc[mk]:
                del hc[mk]
        state["holidays_corp"] = hc
        save_json(page, "onion_holidays_corp", hc)
        refresh_all()

    def _open_add(_=None):
        date_f = ft.TextField(
            label="Data (AAAA-MM-DD)",
            value=f"{view_year}-01-01",
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
        )
        note_f = ft.TextField(
            label="Descrição (opcional)",
            bgcolor=BG_INPUT, color=TEXT_INPUT,
            border_color=BORDER, focused_border_color=ACCENT_FOCUS,
            label_style=ft.TextStyle(color=TEXT_HINT),
        )
        def _save(_=None):
            try:
                d = date.fromisoformat(date_f.value.strip())
                mk = f"{d.year}-{d.month:02d}"
                hc = state.get("holidays_corp", {})
                if mk not in hc:
                    hc[mk] = []
                if d.day not in hc[mk]:
                    hc[mk].append(d.day)
                    hc[mk].sort()
                state["holidays_corp"] = hc
                save_json(page, "onion_holidays_corp", hc)
            except Exception:
                pass
            _close_ov()
            refresh_all()

        panel = ft.Container(
            content=ft.Column(controls=[
                ft.Row(controls=[
                    ft.Text("Adicionar Feriado Corporativo", size=fs(13),
                            color=TEXT_PRIMARY, weight=ft.FontWeight.W_700,
                            expand=True),
                    ft.TextButton("✕", on_click=_close_ov,
                                  style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                date_f, note_f,
                ft.Row(controls=[
                    ft.TextButton("Cancelar", on_click=_close_ov,
                                  style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                    ft.FilledButton("Adicionar", on_click=_save,
                                    style=ft.ButtonStyle(bgcolor="#F97316")),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ], spacing=10, tight=True),
            bgcolor=BG_CARD, border_radius=14, padding=16,
            width=min(320, int((page.width or 420) * 0.92)),
            border=ft.Border.all(1, "#F97316"),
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

    # ── Navegação de ano ─────────────────────────────────────────────
    def _prev_year(_):
        state["hol_corp_year"] = view_year - 1
        refresh_all()
    def _next_year(_):
        state["hol_corp_year"] = view_year + 1
        refresh_all()

    month_names_pt = ["Jan","Fev","Mar","Abr","Mai","Jun",
                      "Jul","Ago","Set","Out","Nov","Dez"]
    month_names_jp = ["1月","2月","3月","4月","5月","6月",
                      "7月","8月","9月","10月","11月","12月"]

    # ── Mini calendário mensal clicável ──────────────────────────────
    def _month_grid(m):
        mk = f"{view_year}-{m:02d}"
        hc = hols_corp.get(mk, [])
        last_d = 28
        for d in range(28, 32):
            try: date(view_year, m, d); last_d = d
            except ValueError: break

        first_col = (date(view_year, m, 1).weekday() + 1) % 7
        cells = [ft.Container(width=28, height=28)] * first_col

        for d in range(1, last_d + 1):
            is_corp = d in hc
            wc = (date(view_year, m, d).weekday() + 1) % 7
            num_c = ("#FFFFFF" if is_corp else
                     SUN_TEXT if wc == 0 else (SAT_TEXT if wc == 6 else TEXT_CELL))
            bg_c = "#B45309" if is_corp else BG_CELL

            def _toggle(e, _d=d, _m=m, _cell=None):
                _mk = f"{view_year}-{_m:02d}"
                hc2 = state.get("holidays_corp", {})
                if _mk not in hc2:
                    hc2[_mk] = []
                if _d in hc2[_mk]:
                    hc2[_mk].remove(_d)
                    _is_now_corp = False
                else:
                    hc2[_mk].append(_d)
                    hc2[_mk].sort()
                    _is_now_corp = True
                if _mk in hc2 and not hc2[_mk]:
                    del hc2[_mk]
                state["holidays_corp"] = hc2
                save_json(page, "onion_holidays_corp", hc2)
                # Atualizar só a célula clicada sem reconstruir a aba inteira
                if e.control:
                    e.control.bgcolor = "#B45309" if _is_now_corp else BG_CELL_ALT
                    e.control.border = (ft.Border.all(1, "#F59E0B") if _is_now_corp
                                        else ft.Border.all(1, BORDER))
                    if e.control.content:
                        e.control.content.color = ("#FFFFFF" if _is_now_corp
                                                    else (SUN_TEXT if (date(view_year,_m,_d).weekday()+1)%7==0
                                                    else (SAT_TEXT if (date(view_year,_m,_d).weekday()+1)%7==6
                                                    else TEXT_CELL)))
                    e.control.update()

            cells.append(ft.Container(
                content=ft.Text(str(d), size=fs(9), color=num_c,
                                text_align=ft.TextAlign.CENTER,
                                weight=ft.FontWeight.W_700 if is_corp else ft.FontWeight.NORMAL),
                bgcolor=bg_c, border_radius=4,
                width=28, height=28,
                alignment=ft.Alignment(0, 0),
                border=ft.Border.all(1, "#F97316") if is_corp else ft.Border.all(1, CELL_LINE),
                on_click=_toggle, ink=True,
            ))

        while len(cells) % 7 != 0:
            cells.append(ft.Container(width=28, height=28))

        rows = [ft.Row(controls=cells[i:i+7], spacing=2)
                for i in range(0, len(cells), 7)]

        corp_count = len(hc)
        return ft.Container(
            content=ft.Column(controls=[
                ft.Row(controls=[
                    ft.Text(f"{month_names_jp[m-1]} {month_names_pt[m-1]}",
                            size=fs(11), color=ACCENT_LITE,
                            weight=ft.FontWeight.W_700),
                    ft.Text(f"🟧 {corp_count}", size=fs(10), color="#F59E0B")
                    if corp_count else ft.Container(),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                *rows,
            ], spacing=2, tight=True),
            bgcolor=BG_CARD, border_radius=10,
            padding=ft.Padding(left=8, right=8, top=8, bottom=8),
            margin=ft.Padding(left=0, right=0, top=4, bottom=4),
            border=ft.Border.all(1, CELL_LINE),
        )

    # Instrução
    instruction = ft.Container(
        content=ft.Text(
            "Toque em qualquer dia para marcar/desmarcar como feriado corporativo 🟧",
            size=fs(11), color=TEXT_MUTED, text_align=ft.TextAlign.CENTER,
        ),
        padding=ft.Padding(left=8, right=8, top=4, bottom=4),
    )

    # ── Buscar feriados-empresa.csv publicado no repositório ──────────
    fetch_status = ft.Text("", size=fs(11), color=TEXT_MUTED,
                            text_align=ft.TextAlign.CENTER)

    def _buscar_feriados_empresa(_=None):
        async def _do_fetch():
            fetch_status.value = "Buscando..."
            fetch_status.update()
            texto = await fetch_feriados_empresa()
            if texto is None:
                fetch_status.value = ("Não foi possível buscar agora — "
                                       "sem internet, ou o arquivo ainda "
                                       "não foi publicado.")
                fetch_status.color = TEXT_MUTED
                fetch_status.update()
                return
            hc = state.get("holidays_corp", {})
            hc, novos = parse_e_mesclar_feriados_corp_csv(texto, hc)
            state["holidays_corp"] = hc
            save_json(page, "onion_holidays_corp", hc)
            fetch_status.value = f"✅ {novos} dia(s) novo(s) importado(s)."
            fetch_status.color = SUCCESS
            fetch_status.update()
            refresh_all()
        page.run_task(_do_fetch)

    fetch_empresa_btn = ft.Container(
        content=ft.Column(controls=[
            ft.FilledButton(
                "🔄 Buscar Feriados da Empresa",
                on_click=_buscar_feriados_empresa,
                style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212"),
            ),
            fetch_status,
        ], spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        padding=ft.Padding(left=8, right=8, top=4, bottom=8),
    )

    # Total do ano
    total_corp = sum(len(v) for k, v in hols_corp.items()
                     if k.startswith(str(view_year)))

    return com_deslize(ft.Column(
        controls=[
            ft.Row(controls=[
                ft.TextButton("‹", on_click=_prev_year,
                              style=ft.ButtonStyle(color=ACCENT_TEXT)),
                ft.Text(f"Feriados Corporativos {view_year}",
                        size=fs(15), color=TEXT_PRIMARY,
                        weight=ft.FontWeight.W_700, expand=True,
                        text_align=ft.TextAlign.CENTER),
                ft.TextButton("›", on_click=_next_year,
                              style=ft.ButtonStyle(color=ACCENT_TEXT)),
            ]),
            instruction,
            fetch_empresa_btn,
            ft.Container(
                content=ft.Text(f"Total: {total_corp} dia(s) em {view_year}",
                                size=fs(12), color="#F59E0B",
                                text_align=ft.TextAlign.CENTER),
                visible=total_corp > 0,
            ),
            *[_month_grid(m) for m in range(1, 13)],
        ],
        spacing=2,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    ), _prev_year, _next_year)
