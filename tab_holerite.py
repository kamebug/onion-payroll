"""Aba HOLERITE — Onion Payroll (Fase 6.2 do PLANO-REESTRUTURACAO).

Movida do main.py sem reescrever nada: a assinatura e o corpo sao identicos.
Cores/helpers vem de ui_theme.py e o calculo de payroll_calc.py.

ATENCAO (build): este arquivo precisa constar na lista de copia e no `git add`
do deploy.ps1 (o run_checks.py verifica).
"""

from datetime import date

import flet as ft

from payroll_calc import (
    compute_monthly_forecast,
    desconto_real_para_mes,
    fixed_bonus_vigente_para_mes,
    jikyuu_vigente_para_mes,
    monthly_allowance_vigente_para_mes,
)
from ui_theme import (
    com_deslize,
    ACCENT,
    ACCENT_DARK,
    ACCENT_LITE,
    BG_CARD,
    DANGER,
    SUCCESS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
    YEN_GOLD,
    card,
    divider,
    scaled,
    section_header,
    yen,
    ACCENT_TEXT,
    fs,
    YUKYU_TEXT,
    DOMINGO_TEXT,
)


def build_holerite_tab(page: ft.Page, state: dict, refresh_all):
    settings     = state["settings"]
    overrides    = state["overrides"]
    holidays     = state["holidays"]
    holidays_corp = state.get("holidays_corp", {})
    history      = state["history"]
    today        = date.today()
    view_year  = state.get("hol_year",  today.year)
    view_month = state.get("hol_month", today.month)

    deducoes_hist = [e.get("deductions", 0) for e in history if e.get("deductions", 0) > 0]
    hist_avg = sum(deducoes_hist) / len(deducoes_hist) if deducoes_hist else 0.0
    hist_sem_dados = len(deducoes_hist) == 0

    try:
        anchor = date.fromisoformat(settings["anchor_date"])
    except Exception:
        anchor = today

    month_key = f"{view_year}-{view_month:02d}"

    # 時給 vigente pra esse mês — ver jikyuu_vigente_para_mes() no topo
    # do arquivo pra a lógica completa e testável isoladamente.
    _jikyuu_efetivo = jikyuu_vigente_para_mes(
        month_key, history, int(settings.get("jikyuu") or 1500))
    # Mesma proteção pro Adicional Fixo Mensal e Abono Mensal — ver
    # fixed_bonus_vigente_para_mes()/monthly_allowance_vigente_para_mes()
    # no topo do arquivo.
    _fixed_bonus_efetivo = fixed_bonus_vigente_para_mes(
        month_key, history, int(settings.get("fixed_monthly_bonus") or 0))
    _monthly_allowance_efetivo = monthly_allowance_vigente_para_mes(
        month_key, history, int(settings.get("monthly_allowance") or 0))

    # Mesclar feriados nacionais (embutidos/CSV) + corporativos da aba 🏭
    # para que ambos afetem o cálculo do holerite, não só a cor da célula
    _nat_hols  = holidays.get(month_key, [])
    _corp_hols = holidays_corp.get(month_key, [])
    _all_holidays_month = sorted(set(_nat_hols) | set(_corp_hols))
    try:
        data = compute_monthly_forecast(
            year=view_year, month=view_month,
            jikyuu=_jikyuu_efetivo,
            anchor_date=anchor, group=settings.get("group", "B"),
            holiday_days=_all_holidays_month,
            corp_holiday_days=_corp_hols,
            day_overrides=overrides.get(month_key, {}),
            odd_month_bonus=int(settings.get("odd_bonus") or 50000),
            extra_bonus=int(settings.get("extra_bonus") or 0),
            deduction_mode=settings.get("deduction_mode", "historical"),
            fixed_deduction=int(settings.get("fixed_deduction") or 0),
            history_avg_deduction=hist_avg,
            block=int(settings.get("block") or 1),
            shift_type_cfg=settings.get("shift_type", ""),
            cfg_start=settings.get("shift_start", ""),
            cfg_end=settings.get("shift_end", ""),
            cfg_break=int(settings.get("shift_break") or 65),
            cfg_ot=settings.get("shift_ot", ""),
            cycle_type=settings.get("cycle_type", "4x2"),
            alt_start_day=settings.get("shift_start_day", "08:35"),
            alt_end_day=settings.get("shift_end_day", "20:35"),
            alt_start_night=settings.get("shift_start_night", "20:35"),
            alt_end_night=settings.get("shift_end_night", "08:35"),
            fixed_monthly_bonus=_fixed_bonus_efetivo,
            monthly_allowance=_monthly_allowance_efetivo,
            round_mode=settings.get("round_mode", "truncate"),
            wage_round_mode=settings.get("wage_round_mode", "up"),
            use_leader_addon=bool(settings.get("use_leader_addon", False)),
            leader_addon_hours=float(settings.get("leader_addon_hours") or 168),
            night_interval_minutes=int(settings.get("night_interval_minutes") or 0),
            kyujitsu_rate_mode=settings.get("kyujitsu_rate_mode", "1.35"),
            anchor_group=settings.get("anchor_group"),
            cycle_eras=settings.get("cycle_eras") or [],
            alt_monthly_rest_pattern=settings.get("alt_monthly_rest_pattern", "5x2"),
            shift_anchor_date=(date.fromisoformat(settings["shift_anchor_date"])
                                if settings.get("shift_anchor_date") else None),
            break_periods=(
                [(bp.get("start", ""), bp.get("end", ""))
                 for bp in settings.get("break_periods_detailed", [])]
                if settings.get("break_periods_enabled") else None
            ),
        )
    except Exception:
        data = {"gross": 0, "deductions": 0, "net": 0,
                "base_pay": 0, "overtime_pay": 0, "night_pay": 0,
                "holiday_pay": 0, "legal_holiday_pay": 0,
                "odd_bonus": 0, "extra_bonus": 0}

    # Se esse mês específico já tem holerite real registrado no
    # Histórico, o desconto deixa de ser uma previsão e vira o valor
    # REAL conhecido — ver desconto_real_para_mes() no topo do arquivo.
    _desconto_real = desconto_real_para_mes(month_key, history)
    _eh_registro_real = _desconto_real is not None
    if _eh_registro_real:
        data["deductions"] = _desconto_real
        data["net"] = data["gross"] - data["deductions"]

    def _go_prev(_):
        m, y = view_month - 1, view_year
        if m < 1: m, y = 12, y - 1
        state["hol_month"] = m; state["hol_year"] = y
        refresh_all()

    def _go_next(_):
        m, y = view_month + 1, view_year
        if m > 12: m, y = 1, y + 1
        state["hol_month"] = m; state["hol_year"] = y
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

    month_hint = ft.Container(
        content=ft.Text(
            "📅 Previsão do trabalho realizado neste mês. "
            "Você costuma receber este valor no holerite do mês seguinte.",
            size=fs(10), color=TEXT_MUTED, text_align=ft.TextAlign.CENTER,
        ),
        padding=ft.Padding(left=8, right=8, top=2, bottom=6),
    )

    def pay_row(lbl, amt, color=TEXT_PRIMARY, small=False):
        return ft.Row(
            controls=[
                # expand=True: o rótulo ocupa o espaço que sobra e QUEBRA LINHA se
                # preciso; sem isso, com a fonte Média/Grande o rótulo longo
                # (ex.: "Adicional Noturno 深夜手当 (106.20h)") estourava a linha.
                ft.Text(lbl, size=fs(12 if small else 13), expand=True,
                        color=TEXT_SECONDARY if small else TEXT_PRIMARY),
                ft.Text(yen(amt), size=fs(12 if small else 14),
                        color=color, weight=ft.FontWeight.W_600),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            spacing=8,
        )

    modo = settings.get("deduction_mode", "historical")
    fixed_val = int(settings.get("fixed_deduction") or 0)
    if _eh_registro_real:
        deduction_note = f"📋 Registro real: {yen(data['deductions'])}"
    elif modo == "fixed":
        if fixed_val == 0:
            deduction_note = "Fixo: ¥0 (sem desconto)"
        else:
            deduction_note = f"Fixo: {yen(fixed_val)}"
    else:
        if hist_sem_dados:
            deduction_note = "Histórico: sem dados — desconto = ¥0"
        else:
            deduction_note = f"Média histórica: {yen(round(hist_avg))}"

    # Bônus lidos das configurações — editáveis em ⚙️ Config
    # sem campos duplicados aqui

    return com_deslize(ft.Column(
        controls=[
            nav_row, month_hint,
            card(ft.Column(controls=[
                section_header("支給 VENCIMENTOS"),
                pay_row(f"Salário Base 基本給 ({data.get('days_normal',0)}d, {data.get('regular_hours',0):.2f}h)",
                        data["base_pay"]),
                pay_row(f"Yukyu 有給休暇 ({data.get('days_yukyu',0)}d, {data.get('yukyu_hours',0):.2f}h)",
                        data.get("yukyu_pay", 0),     color=YUKYU_TEXT,   small=True),
                pay_row(f"Hora Extra 残業手当 ({data.get('overtime_hours',0):.2f}h)",
                        data["overtime_pay"],       color=WARNING,     small=True),
                pay_row(f"Adicional Noturno 深夜手当 ({data.get('night_hours',0):.2f}h)",
                        data["night_pay"],           color=ACCENT_LITE, small=True),
                pay_row(f"Feriado 休出手当 ({data.get('days_holiday',0)}d, {data.get('holiday_hours',0):.2f}h)",
                        data["holiday_pay"],         color=DANGER,      small=True),
                pay_row(f"Domingo 法定休出 ({data.get('days_legal',0)}d, {data.get('legal_hours',0):.2f}h)",
                        data.get("legal_holiday_pay", 0), color=DOMINGO_TEXT, small=True),
                pay_row("Bônus Mês Ímpar 奇数月",
                        data["odd_bonus"],           color=SUCCESS,     small=True),
                pay_row("Adicional Fixo Mensal",
                        data.get("fixed_monthly_bonus", 0), color=SUCCESS, small=True),
                pay_row("Abono Mensal (separado)",
                        data.get("monthly_allowance", 0), color=SUCCESS, small=True),
                pay_row("Abono Extra",
                        data["extra_bonus"],         color=SUCCESS,     small=True),
                pay_row("Abono/Vale do Dia",
                        data.get("abono_total", 0),  color=SUCCESS,     small=True),
                divider(),
                pay_row("TOTAL BRUTO 総支給額",       data["gross"],        color=YEN_GOLD),
            ], spacing=8, tight=True)),

            card(ft.Column(controls=[
                section_header("控除 DESCONTOS"),
                ft.Row(
                    controls=[
                        ft.Text(f"Total de Descontos ({settings.get('deduction_mode','historical')})",
                                size=fs(13), color=TEXT_PRIMARY, expand=True),
                        ft.Column(
                            controls=[
                                ft.Text(yen(data["deductions"]), size=fs(14),
                                        color=DANGER, weight=ft.FontWeight.W_600),
                                ft.Text(deduction_note, size=fs(10), color=TEXT_MUTED),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.END,
                            spacing=0, tight=True,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    spacing=8,
                ),
            ], spacing=8, tight=True)),

            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Text("差引支給額 SALÁRIO LÍQUIDO", size=fs(scaled(12)), color=ACCENT_LITE,
                                style=ft.TextStyle(letter_spacing=1.2),
                                text_align=ft.TextAlign.CENTER),
                        ft.Text(yen(data["net"]), size=fs(scaled(34)), color=YEN_GOLD,
                                weight=ft.FontWeight.W_900,
                                text_align=ft.TextAlign.CENTER),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4, tight=True,
                ),
                bgcolor=BG_CARD, border_radius=20, padding=20, margin=8,
                border=ft.Border.all(2, ACCENT_DARK),
                alignment=ft.Alignment(0, 0),
            ),
            ft.Container(
                content=ft.Text(
                    "⚠️ Valores estimados, fornecidos \"como está\", sem garantias. "
                    "Não substitui o holerite oficial nem consultoria profissional. "
                    "Detalhes em ❓ Ajuda.",
                    size=fs(10), color=TEXT_MUTED,
                    text_align=ft.TextAlign.CENTER,
                    italic=True,
                ),
                padding=ft.Padding(left=8, right=8, top=4, bottom=4),
            ),
        ],
        spacing=0, scroll=ft.ScrollMode.AUTO,
    ), _go_prev, _go_next)
