"""Aba HISTÓRICO — Onion Payroll (Fase 6.3 do PLANO-REESTRUTURACAO).

Corpo movido do main.py SEM reescrever. Unica diferenca: o que morava no main.py
e a aba usa (KEY_HISTORY, save_json) chega por parametro
keyword-only com o MESMO nome; o wrapper do main.py repassa os objetos reais.

ATENCAO (build): este arquivo precisa constar na lista de copia e no `git add`
do deploy.ps1 (o run_checks.py verifica).
"""

from datetime import date

import flet as ft

from payroll_calc import (
    normalize_yyyymm,
)
from ui_theme import (
    ACCENT,
    ACCENT_LITE,
    BG_CARD,
    DANGER,
    SUCCESS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    YEN_GOLD,
    section_header,
    yen,
    ACCENT_FOCUS,
    BG_INPUT,
    BG_TINT,
    BORDER,
    TEXT_HINT,
    TEXT_INPUT,
    ACCENT_TEXT,
    fs,
    SCRIM,
)


def build_history_tab(page: ft.Page, state: dict, refresh_all, *,
        KEY_HISTORY, save_json):
    history = state["history"]

    def open_log_modal(_, edit_entry=None):
        # Campos do holerite japonês baseados no modelo real
        # Cada campo: label JP + PT, teclado numérico
        # edit_entry: se fornecido, pré-preenche os campos para edição
        ee = edit_entry or {}

        def _tf(lbl, kb=ft.KeyboardType.NUMBER, val=""):
            return ft.TextField(
                label=lbl, value=val, keyboard_type=kb,
                bgcolor=BG_INPUT, color=TEXT_INPUT,
                border_color=BORDER, focused_border_color=ACCENT_FOCUS,
                label_style=ft.TextStyle(color=TEXT_HINT, size=fs(9)),
                text_size=fs(13), dense=True, expand=1,
            )

        def _tf_obrigatorio(lbl, kb=ft.KeyboardType.NUMBER, val=""):
            """Campo destacado — essencial para o cálculo de desconto histórico."""
            return ft.TextField(
                label=f"⭐ {lbl}", value=val, keyboard_type=kb,
                bgcolor=BG_TINT, color=TEXT_INPUT,
                border_color=ACCENT, focused_border_color=ACCENT,
                border_width=2,
                label_style=ft.TextStyle(color=ACCENT_TEXT, size=fs(9), weight=ft.FontWeight.W_700),
                text_size=fs(13), dense=True, expand=1,
            )

        def _sec(t, color=ACCENT_LITE):
            return ft.Container(
                content=ft.Text(t, size=fs(11), color=color,
                                weight=ft.FontWeight.W_700),
                padding=ft.Padding(left=0, right=0, top=8, bottom=2),
            )

        def _row(*fields):
            return ft.Row(list(fields), spacing=6)

        # ── Mês ──────────────────────────────────────────────────────
        month_f = _tf("Mês 月 (AAAA-MM)", ft.KeyboardType.TEXT,
                      ee.get("month", date.today().strftime("%Y-%m")))

        def _blur_month_f(e):
            v = normalize_yyyymm(e.control.value.strip())
            e.control.value = v
            e.control.update()
        month_f.on_blur = _blur_month_f

        def _v(key, default=""):
            v = ee.get(key, default)
            return str(v) if v else default

        def _v_opt(key):
            """Como _v(), mas mostra "0" de verdade quando o valor
            salvo for explicitamente zero, em vez de ficar em branco
            (_v() trata qualquer valor "falsy" — inclusive 0 — como
            "não preenchido"). Necessário pros marcos de Adicional
            Fixo Mensal/Abono Mensal, onde reabrir um marco de R$0 tem
            que mostrar "0", não um campo vazio enganando o usuário a
            achar que nunca foi preenchido."""
            v = ee.get(key)
            return str(v) if v is not None else ""

        # ── 勤怠 Frequência ──────────────────────────────────────────
        f_dias      = _tf("平日出勤 Dias Úteis", val=_v("dias_uteis"))
        f_kyujitsu  = _tf("所休出 Trab.Folga", val=_v("dias_kyujitsu"))
        f_hokyujitsu= _tf("法休出 Trab.Feriado", val=_v("dias_hokyu"))
        f_kekkin    = _tf("欠勤 Faltas", val=_v("dias_falta"))
        f_yukyu     = _tf("有休 Férias Pagas", val=_v("dias_yukyu"))
        f_tokyu     = _tf("特休有給 Lic.Especial", val=_v("dias_tokyu"))
        f_chikoku   = _tf("遅早 Atrasos/Saídas", val=_v("dias_chikoku"))
        f_kyugyo    = _tf("休業 Afastamento", val=_v("dias_kyugyo"))

        # ── 時間 Horas ───────────────────────────────────────────────
        f_shonai    = _tf("所定内 Hrs Normal", val=_v("h_shonai"))
        f_shogai    = _tf("所定外 Hrs Extra Pad.", val=_v("h_shogai"))
        f_hochgai   = _tf("法定外 Hrs Extra Legal", val=_v("h_hochgai"))
        f_shinyam   = _tf("深夜 Hrs Noturnas", val=_v("h_shinya"))
        f_kyushutsu = _tf("所休出 Hrs Folga Trab.", val=_v("h_kyushu"))
        f_hokyu_h   = _tf("法休出 Hrs Feriado Trab.", val=_v("h_hokyu"))
        f_60h       = _tf("60h超時間 Hrs +60h/mês", val=_v("h_60"))
        f_yukyu_h   = _tf("有休時間 Hrs Férias", val=_v("h_yukyu"))
        f_jitsuro   = _tf("実働時間 Hrs Efetivas", val=_v("h_jitsuro"))
        f_kojo_h    = _tf("控除時間 Hrs Desconto", val=_v("h_kojo"))

        # ── 支給 Vencimentos ─────────────────────────────────────────
        f_kihon     = _tf("基本給 Salário Base", val=_v("kihon"))
        f_shonai_k  = _tf("所定内金額 Val.Normal", val=_v("shonai_k"))
        f_shogai_k  = _tf("所定外手当 HE Padrão", val=_v("shogai_k"))
        f_zangyo    = _tf("残業手当 Hora Extra 1,25x", val=_v("zangyo"))
        f_yakin     = _tf("深夜手当 Ad.Noturno +25%", val=_v("yakin"))
        f_kyushu    = _tf("休出手当 Trab.Feriado 1,35x", val=_v("kyushutsu"))
        f_kanri     = _tf("管理手当 Ad.Gestão", val=_v("kanri"))
        f_gijutsu   = _tf("技術手当 Ad.Técnico", val=_v("gijutsu"))
        f_leader    = _tf("リーダー手当 Ad.Líder", val=_v("leader"))
        f_seisan    = _tf("精算金 Acerto", val=_v("seisan"))
        f_hosho     = _tf("報奨金 Bônus", val=_v("hosho"))
        f_tsukkin   = _tf("通勤手当 V.Transporte", val=_v("tsukkin"))
        f_ta_teate  = _tf("他手当 Outros Ad.", val=_v("ta_teate"))
        f_ikkin     = _tf("一時金 Gratificação", val=_v("ikkin"))
        f_60h_teate = _tf("60h超手当 Ad.+60h", val=_v("teate_60"))

        # ── 控除 Descontos ───────────────────────────────────────────
        f_kenpo     = _tf("健康保険 Plano Saúde", val=_v("kenpo"))
        f_kaigo     = _tf("介護保険 Seg.Enfermagem", val=_v("kaigo"))
        f_nenkin    = _tf("厚生年金 Previdência", val=_v("nenkin"))
        f_koyo      = _tf("雇用保険 Seg.Desemprego", val=_v("koyo"))
        f_shotoku   = _tf("所得税 Imp.de Renda", val=_v("shotoku"))
        f_jumin     = _tf("住民税 Imp.Municipal", val=_v("jumin"))
        f_ta_kojo   = _tf("他控除 Outros Desc.", val=_v("ta_kojo"))

        # ── Totais ───────────────────────────────────────────────────
        f_gross     = _tf("総支給額 Total Bruto", val=_v("gross"))
        f_ded       = _tf_obrigatorio("控除合計 Total Desc.", val=_v("deductions"))
        f_net       = _tf("差引支給額 Salário Líq.", val=_v("net"))

        # ── 時給 vigente a partir deste mês (opcional) ─────────────────
        # Marca esse mês como o início de um novo 時給 — a previsão
        # (aba Holerite) de qualquer mês SEM registro passa a usar esse
        # valor em vez do 時給 atual configurado em ⚙️ Config, contanto
        # que esse registro seja o marco mais recente igual ou anterior
        # ao mês sendo visto. Sem isso, um aumento de salário mudaria
        # retroativamente a previsão de meses passados não registrados.
        f_jikyuu_novo = _tf("時給 Jikyuu — Valor por Hora a partir deste mês (¥, opcional)",
                            val=_v("jikyuu_effective"))

        # ── Adicional Fixo Mensal / Abono Mensal vigentes a partir deste
        # mês (opcional) ─────────────────────────────────────────────
        # MESMA lógica do 時給 acima — sem isso, mudar o valor atual em
        # ⚙️ Config afetava retroativamente a previsão de TODOS os
        # meses, inclusive os já fechados/registrados no Histórico.
        # Aceita "0" explicitamente (ex: abono que deixou de existir a
        # partir de um mês) — ver _vi_opt()/_v_opt() acima.
        f_fixed_bonus_novo = _tf(
            "Adicional Fixo Mensal vigente a partir deste mês (¥, opcional)",
            val=_v_opt("fixed_monthly_bonus_effective"))
        f_monthly_allowance_novo = _tf(
            "Abono Mensal vigente a partir deste mês (¥, opcional)",
            val=_v_opt("monthly_allowance_effective"))

        ov_ref = [None]

        def _close(_=None):
            if ov_ref[0] in page.overlay:
                page.overlay.remove(ov_ref[0])
            page.update()

        def _vi(f):
            try: return int(f.value or 0)
            except: return 0

        def _vi_opt(f):
            """Como _vi(), mas retorna None se o campo estiver vazio, em
            vez de 0 — necessário pros marcos históricos de Adicional
            Fixo Mensal/Abono Mensal, onde 0 é um valor VÁLIDO e
            diferente de "não preenchido" (ex: abono que zera a partir
            de um mês específico, marco tem que registrar isso, não
            ficar indistinguível de "campo nunca usado"). jikyuu_effective
            não precisou disso porque 時給=0 nunca é um valor real."""
            s = (f.value or "").strip()
            if not s:
                return None
            try:
                return int(s)
            except Exception:
                return None

        def _vf(f):
            """Lê campo como float — para horas (ex: 155.5)"""
            try:
                v = (f.value or "0").replace(",", ".")
                return float(v)
            except: return 0.0

        def _remove_entry(_=None):
            if edit_entry:
                state["history"] = [e for e in state["history"]
                                     if e.get("month") != edit_entry.get("month")]
                save_json(page, KEY_HISTORY, state["history"])
            _close()
            refresh_all()

        def _save(_=None):
            # Validação: mês é obrigatório, sem ele o registro fica
            # invisível/inconsistente na lista do histórico
            _month_val = month_f.value.strip()
            if not _month_val:
                month_f.border_color = DANGER
                month_f.helper_text = "Campo obrigatório — formato AAAA-MM"
                month_f.update()
                return

            g, d = _vi(f_gross), _vi(f_ded)
            entry = {
                "month":        _month_val,
                "gross": g, "deductions": d,
                "net":   _vi(f_net),
                # Frequência
                "dias_uteis":    _vi(f_dias),
                "dias_kyujitsu": _vi(f_kyujitsu),
                "dias_hokyu":    _vi(f_hokyujitsu),
                "dias_falta":    _vi(f_kekkin),
                "dias_yukyu":    _vi(f_yukyu),
                "dias_tokyu":    _vi(f_tokyu),
                "dias_chikoku":  _vi(f_chikoku),
                "dias_kyugyo":   _vi(f_kyugyo),
                # Horas
                "h_shonai":   _vf(f_shonai),
                "h_shogai":   _vf(f_shogai),
                "h_hochgai":  _vi(f_hochgai),
                "h_shinya":   _vi(f_shinyam),
                "h_kyushu":   _vi(f_kyushutsu),
                "h_hokyu":    _vi(f_hokyu_h),
                "h_60":       _vi(f_60h),
                "h_yukyu":    _vi(f_yukyu_h),
                "h_jitsuro":  _vf(f_jitsuro),
                "h_kojo":     _vi(f_kojo_h),
                # Vencimentos
                "kihon":      _vi(f_kihon),
                "shonai_k":   _vi(f_shonai_k),
                "shogai_k":   _vi(f_shogai_k),
                "zangyo":     _vi(f_zangyo),
                "yakin":      _vi(f_yakin),
                "kyushutsu":  _vi(f_kyushu),
                "kanri":      _vi(f_kanri),
                "gijutsu":    _vi(f_gijutsu),
                "leader":     _vi(f_leader),
                "seisan":     _vi(f_seisan),
                "hosho":      _vi(f_hosho),
                "tsukkin":    _vi(f_tsukkin),
                "ta_teate":   _vi(f_ta_teate),
                "ikkin":      _vi(f_ikkin),
                "teate_60":   _vi(f_60h_teate),
                # Descontos
                "kenpo":      _vi(f_kenpo),
                "kaigo":      _vi(f_kaigo),
                "nenkin":     _vi(f_nenkin),
                "koyo":       _vi(f_koyo),
                "shotoku":    _vi(f_shotoku),
                "jumin":      _vi(f_jumin),
                "ta_kojo":    _vi(f_ta_kojo),
                # 時給 vigente a partir deste mês (opcional) — vazio se
                # não houve mudança de salário nesse mês
                "jikyuu_effective": _vi(f_jikyuu_novo),
                "fixed_monthly_bonus_effective": _vi_opt(f_fixed_bonus_novo),
                "monthly_allowance_effective": _vi_opt(f_monthly_allowance_novo),
            }
            # Remove tanto o mês antigo (se editando e mudou o mês) quanto
            # qualquer registro existente com o novo mês (evita duplicar)
            # Usa state["history"] (não a variável local "history") para
            # garantir que pegamos a lista mais atual, inclusive se o
            # usuário salvar múltiplos registros na mesma sessão.
            _old_month = edit_entry.get("month") if edit_entry else None
            state["history"] = [
                e for e in state["history"]
                if e.get("month") != entry["month"] and e.get("month") != _old_month
            ]
            state["history"].append(entry)
            state["history"].sort(key=lambda x: x["month"], reverse=True)
            save_json(page, KEY_HISTORY, state["history"])
            _close()
            refresh_all()

        # ── Layout do painel ─────────────────────────────────────────
        # page.width funciona no web, window_width só no desktop
        win_w = (page.width or page.window_width or 420)
        win_h = (page.height or page.window_height or 760)
        if not win_w or win_w < 100: win_w = 420
        if not win_h or win_h < 100: win_h = 760

        # Solução definitiva: padding nos campos internos + scroll na Column
        # A barra de scroll ocupa ~12px no lado direito
        # Adicionamos padding_right nos campos via wrapper por linha
        def _padded_row(*fields):
            return ft.Container(
                content=ft.Row(list(fields), spacing=4, wrap=False),
                padding=ft.Padding(left=0, right=14, top=0, bottom=0),
            )

        content = ft.Column(
            controls=[
                ft.Container(month_f,
                    padding=ft.Padding(left=0, right=14, top=6, bottom=0)),

                # ── Campo obrigatório PRIMEIRO — sem precisar rolar ────────
                ft.Container(
                    content=ft.Column(controls=[
                        ft.Text("⭐ OBRIGATÓRIO — necessário para o cálculo",
                                size=fs(10), color=ACCENT_TEXT, weight=ft.FontWeight.W_700),
                        ft.Text("É o \"控除合計\" (total de descontos) impresso "
                                "no seu holerite real. Depois de salvo, esse "
                                "valor passa a aparecer na aba 📊 Holerite "
                                "desse mês como \"📋 Registro real\", no lugar "
                                "da previsão (Média Histórica/Fixo).",
                                size=fs(9), color=TEXT_MUTED),
                        ft.Container(f_ded,
                            padding=ft.Padding(left=0, right=14, top=0, bottom=0)),
                    ], spacing=4, tight=True),
                    bgcolor=BG_TINT,
                    border_radius=10,
                    border=ft.Border.all(1, ACCENT),
                    padding=ft.Padding(left=10, right=10, top=8, bottom=8),
                    margin=ft.Padding(left=0, right=0, top=4, bottom=8),
                ),

                ft.Container(
                    content=ft.Text(
                        "Os campos abaixo são opcionais — apenas para seu registro pessoal.",
                        size=fs(10), color=TEXT_MUTED,
                    ),
                    padding=ft.Padding(left=0, right=0, top=0, bottom=6),
                ),

                _sec("💰 TOTAIS (opcional)"),
                _padded_row(f_gross, f_net),

                _sec("📈 MUDANÇA DE 時給 Jikyuu — Valor por Hora (opcional)"),
                _padded_row(f_jikyuu_novo),
                ft.Container(
                    ft.Text(
                        "Só preencha se o 時給 (Jikyuu, valor por hora) "
                        "mudou A PARTIR deste mês (ex: aumento de "
                        "salário). A previsão de qualquer mês sem "
                        "registro passa a usar o marco mais recente "
                        "IGUAL OU ANTERIOR ao mês visto — se nenhum "
                        "marco existir antes, cai no 時給 atual de "
                        "⚙️ Config. ⚠️ IMPORTANTE: pra meses passados não "
                        "mudarem quando você registrar um aumento, "
                        "preencha também UM marco no holerite mais "
                        "antigo do seu histórico, com o valor ANTIGO — "
                        "isso cobre todos os meses entre ele e o "
                        "aumento, sem precisar preencher mês a mês.",
                        size=fs(9), color=TEXT_MUTED,
                    ),
                    padding=ft.Padding(left=0, right=0, top=0, bottom=6),
                ),

                _sec("📈 MUDANÇA DE ADICIONAL FIXO / ABONO MENSAL (opcional)"),
                _padded_row(f_fixed_bonus_novo, f_monthly_allowance_novo),
                ft.Container(
                    ft.Text(
                        "Mesma lógica do 時給 acima — só preencha se o "
                        "Adicional Fixo Mensal ou o Abono Mensal (os "
                        "campos de ⚙️ Config) mudaram A PARTIR deste "
                        "mês (inclusive pra ZERAR um deles, ex: parou "
                        "de ser líder). Pode preencher \"0\" — é "
                        "diferente de deixar em branco. Sem nenhum "
                        "marco em nenhum mês, o app usa o valor atual "
                        "de ⚙️ Config pra todo mundo, como sempre foi.",
                        size=fs(9), color=TEXT_MUTED,
                    ),
                    padding=ft.Padding(left=0, right=0, top=0, bottom=6),
                ),

                _sec("勤怠 FREQUÊNCIA / DIAS"),
                _padded_row(f_dias, f_kyujitsu, f_hokyujitsu),
                _padded_row(f_kekkin, f_yukyu, f_tokyu),
                _padded_row(f_chikoku, f_kyugyo),
                _sec("時間 HORAS TRABALHADAS"),
                _padded_row(f_shonai, f_shogai, f_hochgai),
                _padded_row(f_shinyam, f_kyushutsu, f_hokyu_h),
                _padded_row(f_60h, f_yukyu_h, f_jitsuro),
                ft.Container(f_kojo_h,
                    padding=ft.Padding(left=0, right=14, top=0, bottom=0)),
                _sec("支給 VENCIMENTOS"),
                _padded_row(f_kihon, f_shonai_k, f_shogai_k),
                _padded_row(f_zangyo, f_yakin, f_kyushu),
                _padded_row(f_kanri, f_gijutsu, f_leader),
                _padded_row(f_seisan, f_hosho, f_tsukkin),
                _padded_row(f_ta_teate, f_ikkin, f_60h_teate),
                _sec("控除 DESCONTOS"),
                _padded_row(f_kenpo, f_kaigo, f_nenkin),
                _padded_row(f_koyo, f_shotoku, f_jumin),
                ft.Container(f_ta_kojo,
                    padding=ft.Padding(left=0, right=14, top=0, bottom=0)),
                ft.Container(height=40),  # espaço extra no final p/ teclado não cobrir
            ],
            spacing=5, tight=True,
            scroll=ft.ScrollMode.ALWAYS,
        )
        panel_w = min(int(win_w * 0.95), 480)
        panel_h = min(int(win_h * 0.94), 760)  # mais alto — sobra espaço quando teclado abre

        panel = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(controls=[
                        ft.Text("給与明細 Registrar Holerite Real",
                                size=fs(13), color=TEXT_PRIMARY,
                                weight=ft.FontWeight.W_700, expand=True),
                        ft.TextButton("✕", on_click=_close,
                                      style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Container(
                        content=ft.Text(
                            "⭐ Só o Total de Desconto é obrigatório para calcular o desconto histórico. "
                            "Os demais são opcionais — apenas para seu registro pessoal.",
                            size=fs(10), color=TEXT_MUTED,
                        ),
                        padding=ft.Padding(left=0, right=0, top=2, bottom=4),
                    ),
                    ft.Divider(height=1, color=BORDER),
                    ft.Container(
                        content=content,
                        expand=True,
                    ),
                    ft.Divider(height=1, color=BORDER),
                    ft.Row(controls=[
                        ft.TextButton("Remover", on_click=_remove_entry,
                                      style=ft.ButtonStyle(color=DANGER))
                        if edit_entry else ft.Container(),
                        ft.Row(controls=[
                            ft.TextButton("Cancelar", on_click=_close,
                                          style=ft.ButtonStyle(color=TEXT_SECONDARY)),
                            ft.FilledButton("Salvar", on_click=_save,
                                            style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
                        ], spacing=8),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ],
                spacing=8, tight=True, expand=True,
            ),
            bgcolor=BG_CARD,
            border_radius=14,
            padding=ft.Padding(left=16, right=16, top=14, bottom=14),
            width=panel_w,
            height=panel_h,
            border=ft.Border.all(1, BORDER),
        )

        bg = ft.Container(
            content=ft.Column(
                controls=[panel],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=SCRIM, expand=True, blur=ft.Blur(4, 4),
            alignment=ft.Alignment(0, 0),
        )
        ov_ref[0] = bg
        page.overlay.append(bg)
        page.update()

    deducoes    = [e.get("deductions", 0) for e in state["history"] if e.get("deductions", 0) > 0]
    avg_deducao = sum(deducoes) / len(deducoes) if deducoes else None

    def _history_card(e):
        g  = e.get("gross", 0)
        d  = e.get("deductions", 0)
        n  = e.get("net", g - d)
        subs = []
        for key, lbl in [("zangyo","残業"), ("yakin","深夜"),
                          ("kyushutsu","休出"), ("kihon","基本給")]:
            v = e.get(key, 0)
            if v: subs.append(f"{lbl}:{yen(v)}")
        sub_txt = "  ".join(subs) if subs else ""
        return ft.Container(
            content=ft.Column(controls=[
                ft.Row(controls=[
                    ft.Text(e.get("month",""), size=fs(13),
                            color=ACCENT_LITE, weight=ft.FontWeight.W_700),
                    ft.Text("✏️", size=fs(12), color=TEXT_MUTED),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Row(controls=[
                    ft.Column(controls=[
                        ft.Text("総支給額 Bruto", size=fs(9), color=TEXT_MUTED),
                        ft.Text(yen(g), size=fs(12), color=YEN_GOLD,
                                weight=ft.FontWeight.W_700),
                    ], spacing=1, tight=True),
                    ft.Column(controls=[
                        ft.Text("控除合計 Desc.", size=fs(9), color=TEXT_MUTED),
                        ft.Text(yen(d), size=fs(12), color=DANGER,
                                weight=ft.FontWeight.W_700),
                    ], spacing=1, tight=True,
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Column(controls=[
                        ft.Text("差引支給額 Líq.", size=fs(9), color=TEXT_MUTED),
                        ft.Text(yen(n), size=fs(12), color=SUCCESS,
                                weight=ft.FontWeight.W_700),
                    ], spacing=1, tight=True,
                      horizontal_alignment=ft.CrossAxisAlignment.END),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Text(sub_txt, size=fs(10), color=TEXT_MUTED) if sub_txt else ft.Container(height=0),
            ], spacing=4, tight=True),
            bgcolor=BG_CARD, border_radius=16,
            padding=12, margin=4,
            border=ft.Border.all(1, BORDER),
            on_click=lambda _, entry=e: open_log_modal(None, edit_entry=entry),
            ink=True, ink_color="#00D2C633",
        )
    # Usar state["history"] (não a variável local "history") para
    # garantir que a lista renderizada é sempre a mais atual
    history_cards = [_history_card(e) for e in state["history"][:24]]

    avg_widget = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text("Desconto Médio", size=fs(11), color=TEXT_SECONDARY,
                        text_align=ft.TextAlign.CENTER),
                ft.Text(
                    yen(round(avg_deducao)) if avg_deducao else "— Sem dados ainda",
                    size=fs(28), color=ACCENT_LITE, weight=ft.FontWeight.W_800,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text("Usado para prever descontos na aba Holerite", size=fs(10),
                        color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4, tight=True,
        ),
        bgcolor=BG_CARD, border_radius=16, padding=16, margin=8,
        border=ft.Border.all(1, BORDER),
        alignment=ft.Alignment(0, 0),
    )

    empty = ft.Container(
        content=ft.Text("Sem histórico ainda.\nToque em 'Registrar Holerite Real' para começar.",
                        size=fs(13), color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
        padding=32, alignment=ft.Alignment(0, 0),
    )

    return ft.Column(
        controls=[
            ft.Row(
                controls=[
                    ft.Text("給与明細 Histórico", size=fs(16), color=TEXT_PRIMARY,
                            weight=ft.FontWeight.W_700, expand=True),
                    ft.FilledButton("+ Registrar Holerite Real",
                                    on_click=open_log_modal,
                                    style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212")),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Container(
                content=ft.Text(
                    "💡 Use o mês a que se refere o trabalho (ex: o holerite "
                    "que você recebe em julho normalmente é do trabalho de junho — "
                    "registre como '2026-06').",
                    size=fs(10), color=TEXT_MUTED,
                ),
                padding=ft.Padding(left=0, right=0, top=2, bottom=6),
            ),
            avg_widget,
            section_header("MESES ANTERIORES"),
            *(history_cards if history_cards else [empty]),
        ],
        spacing=4, scroll=ft.ScrollMode.AUTO,
    )
