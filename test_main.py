"""
Suite de testes automatizados — Onion Payroll
================================================
Roda os testes do motor de cálculo sem precisar abrir o app (Flet).

USO:
    python test_main.py

Roda toda vez que main.py for alterado, para garantir que nenhuma
regra de cálculo ou regra de negócio quebrou.
"""
import unittest
import os
import sys
import importlib
import importlib.util
import json
import copy
from datetime import date


def carregar_funcoes_de_calculo():
    """Importa o motor de cálculo puro (payroll_calc.py, Fase 5).

    Antes da Fase 5 o bloco era fatiado do main.py e executado com exec();
    agora é um módulo normal, sem dependência de Flet. Devolve o namespace
    do módulo como dicionário (mesma interface usada por FUNCS[...])."""
    return dict(vars(importlib.import_module("payroll_calc")))


FUNCS = carregar_funcoes_de_calculo()
calculate_shift_pay        = FUNCS["calculate_shift_pay"]
calcular_presenca_mensal   = FUNCS["calcular_presenca_mensal"]
contar_dias_mes            = FUNCS["contar_dias_mes"]
night_minutes_worked       = FUNCS["night_minutes_worked"]
night_minutes_in_range     = FUNCS["night_minutes_in_range"]
parse_hhmm                 = FUNCS["parse_hhmm"]
build_timeline_segments    = FUNCS["build_timeline_segments"]
_anchor_to_shift            = FUNCS["_anchor_to_shift"]
compute_monthly_forecast   = FUNCS["compute_monthly_forecast"]
generate_4x2_calendar      = FUNCS["generate_4x2_calendar"]
generate_weekly_calendar   = FUNCS["generate_weekly_calendar"]
generate_alternating_calendar = FUNCS["generate_alternating_calendar"]
generate_alternating_monthly_calendar = FUNCS["generate_alternating_monthly_calendar"]
calcular_yukyu              = FUNCS["calcular_yukyu"]
normalize_hhmm             = FUNCS["normalize_hhmm"]
normalize_yyyymm           = FUNCS["normalize_yyyymm"]
jikyuu_vigente_para_mes    = FUNCS["jikyuu_vigente_para_mes"]
fixed_bonus_vigente_para_mes = FUNCS["fixed_bonus_vigente_para_mes"]
monthly_allowance_vigente_para_mes = FUNCS["monthly_allowance_vigente_para_mes"]
desconto_real_para_mes     = FUNCS["desconto_real_para_mes"]
cycle_cfg_for_date         = FUNCS["cycle_cfg_for_date"]
cycle_cfg_from_settings    = FUNCS["cycle_cfg_from_settings"]
generate_cycle_for_month   = FUNCS["generate_cycle_for_month"]
backup_exportar            = FUNCS["backup_exportar"]
backup_validar             = FUNCS["backup_validar"]
backup_montar_estado       = FUNCS["backup_montar_estado"]
BACKUP_CAMPOS_LOCAIS       = FUNCS["BACKUP_CAMPOS_LOCAIS"]

JIKYUU = 1500
ANCHOR = date(2026, 1, 5)
YEAR, MONTH = 2026, 6


def base_forecast(**overrides):
    """Cria uma chamada padrão de compute_monthly_forecast, permitindo
    sobrescrever só os parâmetros necessários em cada teste."""
    cfg = dict(
        year=YEAR, month=MONTH, jikyuu=JIKYUU,
        anchor_date=ANCHOR, group="B",
        holiday_days=[], day_overrides={},
        odd_month_bonus=0, extra_bonus=0,
        deduction_mode="fixed", fixed_deduction=0,
        history_avg_deduction=0, block=1,
        shift_type_cfg="night", cfg_start="20:35",
        cfg_end="08:35", cfg_break=65, cfg_ot="06:35",
        cycle_type="4x2",
    )
    cfg.update(overrides)
    return compute_monthly_forecast(**cfg)


class TestCiclos(unittest.TestCase):
    """Valida os três tipos de ciclo de trabalho."""

    def test_4x2_gera_todos_os_dias_do_mes(self):
        cycle = generate_4x2_calendar(ANCHOR, YEAR, MONTH)
        self.assertEqual(len(cycle), 30, "Junho tem 30 dias")

    def test_4x2_so_tem_work_ou_off(self):
        cycle = generate_4x2_calendar(ANCHOR, YEAR, MONTH)
        self.assertTrue(all(v in ("work", "off") for v in cycle.values()))

    def test_5x2_fins_de_semana_sao_folga(self):
        cycle = generate_weekly_calendar(YEAR, MONTH)
        for dia, status in cycle.items():
            weekday = date(YEAR, MONTH, dia).weekday()
            esperado = "off" if weekday >= 5 else "work"
            self.assertEqual(
                status, esperado,
                f"dia {dia} (weekday={weekday}) deveria ser {esperado}"
            )

    def test_alternado_cada_semana_tem_turno_unico(self):
        cycle = generate_alternating_calendar(ANCHOR, YEAR, MONTH)
        semanas = {}
        for dia, (status, turno) in cycle.items():
            semana_idx = (date(YEAR, MONTH, dia) - date(YEAR, MONTH, 1)).days // 7
            semanas.setdefault(semana_idx, set()).add(turno)
        for semana, turnos in semanas.items():
            self.assertEqual(
                len(turnos), 1,
                f"semana {semana} deveria ter um único turno, tem {turnos}"
            )

    def test_alternado_alterna_entre_semanas_consecutivas(self):
        cycle = generate_alternating_calendar(ANCHOR, YEAR, MONTH)
        turno_semana_0 = cycle[1][1]   # turno do dia 1
        turno_semana_1 = cycle[8][1]   # turno do dia 8 (semana seguinte)
        self.assertNotEqual(turno_semana_0, turno_semana_1)


class TestCalculoHoraExtra(unittest.TestCase):
    """Valida a regra de hora extra (残業) — incluindo o bug histórico
    de saída antecipada calculando OT errado."""

    def test_saida_antes_do_limite_nao_gera_hora_extra(self):
        pay = calculate_shift_pay(
            jikyuu=1500, shift_type="night",
            start_str="20:35", end_str="02:00",
            break_min=65, block=1,
        )
        self.assertEqual(
            pay["overtime_pay"], 0,
            "Saída às 02:00 é antes do limite de OT (06:35) — não deveria gerar hora extra"
        )

    def test_turno_completo_gera_hora_extra(self):
        pay = calculate_shift_pay(
            jikyuu=1500, shift_type="night",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1,
        )
        self.assertGreater(pay["overtime_pay"], 0)

    def test_saida_pouco_apos_limite_calcula_minutos_corretos(self):
        pay = calculate_shift_pay(
            jikyuu=1500, shift_type="night",
            start_str="20:35", end_str="07:00",
            break_min=65, block=1,
        )
        # Limite OT é 06:35, saiu às 07:00 → 25 minutos de OT
        self.assertGreater(pay["overtime_pay"], 0)

    def test_turno_diurno_sem_ot_antes_do_limite(self):
        pay = calculate_shift_pay(
            jikyuu=1500, shift_type="day",
            start_str="08:35", end_str="15:00",
            break_min=65, block=1,
        )
        self.assertEqual(pay["overtime_pay"], 0)


class TestAdicionalNoturno(unittest.TestCase):
    """Valida o cálculo de 深夜手当 (22:00-05:00)."""

    def test_turno_completo_tem_noturno(self):
        pay = calculate_shift_pay(
            jikyuu=1500, shift_type="night",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1,
        )
        self.assertGreater(pay["night_pay"], 0)


class TestFeriadoEDomingo(unittest.TestCase):
    """Valida as regras de 休出手当 (+35%) e domingo (法定休日)."""

    def test_feriado_tem_adicional_35_porcento(self):
        pay = calculate_shift_pay(
            jikyuu=1500, shift_type="holiday",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1, is_holiday=True,
        )
        self.assertGreater(pay["holiday_pay"], 0)

    def test_domingo_trabalhado_conta_separado_de_dia_normal(self):
        resultado = base_forecast(day_overrides={
            "14": {"status": "normal", "start": "20:35",
                   "end": "08:35", "break_min": 65},
        })
        self.assertGreater(
            resultado["legal_holiday_pay"], 0,
            "Domingo 14 trabalhado deveria gerar legal_holiday_pay"
        )

    def test_domingo_sem_registro_nao_conta(self):
        # Dia 2/jun/2026 é folga real no modo pessoal (default a partir da
        # v2.12) com ANCHOR=5/jan/2026 — confirmado por generate_4x2_calendar
        resultado_com = base_forecast(day_overrides={
            "2": {"status": "normal", "start": "20:35",
                  "end": "08:35", "break_min": 65},
        })
        resultado_sem = base_forecast(day_overrides={})
        self.assertGreater(
            resultado_com["gross"], resultado_sem["gross"],
            "Registrar dia de folga trabalhado deve aumentar o bruto"
        )


class TestFaltaEYukyu(unittest.TestCase):
    """Valida que falta reduz e yukyu calcula diferente do normal."""

    def test_falta_reduz_o_bruto(self):
        normal = base_forecast()
        com_falta = base_forecast(day_overrides={"1": {"status": "absent"}})
        self.assertLess(com_falta["gross"], normal["gross"])

    def test_yukyu_nao_gera_hora_extra(self):
        resultado = base_forecast(day_overrides={"1": {"status": "yukyu"}})
        # Não há um campo direto, mas o resultado deve ser diferente do normal
        normal = base_forecast()
        self.assertNotEqual(resultado["gross"], normal["gross"])

    def test_yukyu_usa_jornada_normal_configurada_nao_8h_fixo(self):
        # Reportado pelo usuário: turno 20:30-08:35, intervalo 65min, OT
        # às 06:35 → jornada normal real é 9h, não 8h. O Yukyu sem
        # horário explícito deve pagar 9h, não um valor fixo de 8h.
        r = calculate_shift_pay(
            jikyuu=1590, shift_type="yukyu",
            base_shift="night", ot_start_str="06:35",
            cfg_start_str="20:30", cfg_end_str="08:35",
            break_min=65,
        )
        self.assertEqual(r["net_minutes"], 540)  # 9h
        self.assertEqual(r["base_pay"], 1590 * 9)

    def test_yukyu_com_jornada_de_8h_continua_dando_8h(self):
        # Turno com jornada líquida de 8h de verdade (entrada 08:35, OT
        # às 17:40 — 8h35 depois do jikyuu extraindo 65min de intervalo,
        # equivalente a exatamente 8h líquidas)
        r = calculate_shift_pay(
            jikyuu=1590, shift_type="yukyu",
            base_shift="day", ot_start_str="17:40",
            cfg_start_str="08:35", cfg_end_str="20:35",
            break_min=65,
        )
        self.assertEqual(r["net_minutes"], 480)  # 8h
        self.assertEqual(r["base_pay"], 1590 * 8)

    def test_yukyu_sem_configuracao_cai_no_fallback_8h(self):
        # Sem base_shift/ot_start_str/cfg_start_str/cfg_end_str
        # informados (compatibilidade com chamadas antigas), continua
        # caindo no padrão diurno 08:35→18:35, que dá exatamente 8h55
        # (não mais um "8h" mágico, mas também não quebra)
        r = calculate_shift_pay(jikyuu=1590, shift_type="yukyu")
        self.assertGreater(r["base_pay"], 0)

    def test_ot_start_configurado_afeta_dia_normal_tambem(self):
        # Confirma que o bug não era só do Yukyu: o limiar de hora extra
        # configurado pelo usuário (ot_start_str) precisa afetar o
        # cálculo de um dia NORMAL de trabalho também, não só o Yukyu.
        # Turno 20:30-08:35, intervalo 65min, testando dois limiares de
        # OT diferentes — o resultado de horas extras deve mudar.
        r_ot_06h35 = calculate_shift_pay(
            jikyuu=1590, shift_type="night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35",
        )
        r_ot_07h35 = calculate_shift_pay(
            jikyuu=1590, shift_type="night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="07:35",
        )
        self.assertGreater(
            r_ot_06h35["overtime_minutes"], r_ot_07h35["overtime_minutes"],
            "Limiar de OT mais cedo (06:35) deve gerar mais minutos de "
            "hora extra do que um limiar mais tarde (07:35)"
        )


class TestDesconto(unittest.TestCase):
    """Valida que os modos de desconto não se misturam."""

    def test_desconto_fixo_usa_valor_exato(self):
        resultado = base_forecast(
            deduction_mode="fixed", fixed_deduction=45000,
            history_avg_deduction=99.0,  # não deve ser usado
        )
        self.assertEqual(resultado["deductions"], 45000)

    def test_desconto_historico_ignora_valor_fixo(self):
        resultado = base_forecast(
            deduction_mode="historical", history_avg_deduction=25.0,
            fixed_deduction=999999,  # não deve ser usado
        )
        self.assertNotEqual(resultado["deductions"], 999999)
        self.assertGreater(resultado["deductions"], 0)

    def test_desconto_zero_quando_fixo_e_zero(self):
        resultado = base_forecast(deduction_mode="fixed", fixed_deduction=0)
        self.assertEqual(resultado["deductions"], 0)


class TestAbono(unittest.TestCase):
    """Valida que o abono por dia é somado corretamente."""

    def test_abono_soma_no_total(self):
        sem_abono = base_forecast()
        com_abono = base_forecast(
            day_overrides={"1": {"status": "normal", "abono": 5000}}
        )
        diferenca = com_abono["gross"] - sem_abono["gross"]
        self.assertGreaterEqual(diferenca, 5000)


class TestNormalizacaoHorario(unittest.TestCase):
    """Valida a formatação automática de horário (HH:MM)."""

    def test_tres_digitos_vira_hhmm(self):
        self.assertEqual(normalize_hhmm("835"), "08:35")

    def test_quatro_digitos_vira_hhmm(self):
        self.assertEqual(normalize_hhmm("2035"), "20:35")

    def test_ja_formatado_mantem(self):
        self.assertEqual(normalize_hhmm("08:35"), "08:35")

    def test_um_digito_vira_hora_cheia(self):
        self.assertEqual(normalize_hhmm("8"), "08:00")

    def test_string_vazia_retorna_vazia(self):
        self.assertEqual(normalize_hhmm(""), "")


class TestCiclosNoForecast(unittest.TestCase):
    """Valida que os três tipos de ciclo produzem cálculo coerente."""

    def test_5x2_calcula_22_dias_uteis_em_junho(self):
        resultado = base_forecast(cycle_type="5x2",
                                   shift_type_cfg="day",
                                   cfg_start="08:35", cfg_end="20:35",
                                   cfg_ot="18:35")
        self.assertEqual(resultado["days_normal"], 22)

    def test_alternado_tem_noturno_em_alguma_semana(self):
        resultado = base_forecast(
            cycle_type="alternating",
            alt_start_day="08:35", alt_end_day="20:35",
            alt_start_night="20:35", alt_end_night="08:35",
        )
        self.assertGreater(resultado["night_pay"], 0)



    """Valida que feriados corporativos (marcados na aba 🏭) afetam
    o cálculo do forecast quando o usuário trabalha nesse dia,
    não só a cor visual da célula no calendário."""

    def test_feriado_corporativo_trabalhado_gera_adicional_35(self):
        # Simula: dia 10 marcado como feriado corporativo na aba 🏭,
        # e o usuário registrou que trabalhou nesse dia.
        # v2.54: corp_holiday_days precisa ser passado explicitamente.
        resultado = base_forecast(
            holiday_days=[10], corp_holiday_days=[10],
            day_overrides={
                "10": {"status": "normal", "start": "20:35",
                       "end": "08:35", "break_min": 65}
            },
        )
        self.assertGreater(
            resultado["holiday_pay"], 0,
            "Trabalhar em feriado corporativo deveria gerar +35% (休出手当)"
        )

    def test_feriado_corporativo_sem_registro_nao_conta(self):
        # Dia marcado como feriado corp, mas SEM horário registrado
        # (o funcionário não foi trabalhar) — não deve contar nada.
        # v2.54: corp_holiday_days precisa ser passado explicitamente —
        # holiday_days sozinho agora só representa feriado NACIONAL
        # (sem efeito no cálculo), is_corp_hol vem de corp_holiday_days.
        com_feriado_sem_trabalho = base_forecast(
            holiday_days=[10], corp_holiday_days=[10], day_overrides={},
        )
        sem_feriado = base_forecast(holiday_days=[], day_overrides={})
        # Como dia 10 normalmente seria "work" no ciclo 4x2, marcá-lo
        # como feriado CORPORATIVO sem horário registrado faz o app
        # pular esse dia (não conta nem como trabalho normal nem feriado)
        self.assertLessEqual(
            com_feriado_sem_trabalho["gross"], sem_feriado["gross"]
        )


class TestAdicionalFixoMensal(unittest.TestCase):
    """Valida o adicional fixo mensal (ex: função de líder) configurado
    em Config, que deve ser somado automaticamente todo mês."""

    def test_adicional_fixo_soma_no_bruto(self):
        sem_adicional = base_forecast(fixed_monthly_bonus=0)
        com_adicional = base_forecast(fixed_monthly_bonus=10000)
        diferenca = com_adicional["gross"] - sem_adicional["gross"]
        self.assertEqual(diferenca, 10000)

    def test_adicional_fixo_aparece_no_retorno(self):
        resultado = base_forecast(fixed_monthly_bonus=15000)
        self.assertEqual(resultado.get("fixed_monthly_bonus"), 15000)

    def test_adicional_fixo_persiste_em_todos_os_meses(self):
        # Diferente do bônus de mês ímpar, este deve aparecer
        # tanto em meses pares quanto ímpares
        r_par   = base_forecast(fixed_monthly_bonus=8000)  # YEAR/MONTH padrão = junho (par)
        r_impar = compute_monthly_forecast(
            year=YEAR, month=7, jikyuu=JIKYUU,
            anchor_date=ANCHOR, group="B",
            holiday_days=[], day_overrides={},
            odd_month_bonus=0, extra_bonus=0,
            deduction_mode="fixed", fixed_deduction=0,
            history_avg_deduction=0, block=1,
            shift_type_cfg="night", cfg_start="20:35",
            cfg_end="08:35", cfg_break=65, cfg_ot="06:35",
            cycle_type="4x2", fixed_monthly_bonus=8000,
        )

        self.assertEqual(r_par.get("fixed_monthly_bonus"), 8000)
        self.assertEqual(r_impar.get("fixed_monthly_bonus"), 8000)


# CONJUNTO-OURO — INTOCÁVEL (ver docs-internos/CONJUNTO_OURO.md)
class TestBugTurnoNoturnoEmFeriado(unittest.TestCase):
    """Bug 1 (corrigido): quando shift_type='holiday' (domingo/feriado
    trabalhado), o código assumia SEMPRE turno diurno para calcular
    horários — mesmo no turno NOTURNO. Corrigido com base_shift.

    Bug 2 (corrigido, validado com holerites reais de fev/2026 e
    mar/2026): o domingo trabalhado estava SOMANDO holiday(+35%) +
    night(+25%) + overtime(+25%) separadamente, gerando ~13% a mais
    que o valor real. A empresa aplica APENAS +35% sobre o total de
    horas, sem empilhar os outros adicionais. Validado matematicamente:
    2 domingos = ¥47,784 e 4 domingos = ¥95,568 no holerite real,
    ambos batendo com ¥23,892 por domingo = horas × jikyuu × 1.35."""

    def test_domingo_soma_noturno_separado_nao_zerado(self):
        # v2.50 — night_pay NÃO é mais zerado em domingo/feriado. É uma
        # linha SEPARADA e independente (深夜手当) no holerite real,
        # somando as horas noturnas de TODOS os dias — inclusive
        # domingo — sem misturar com a taxa de 1,35x do domingo em si.
        # Corrigido depois de confirmar com holerite real: 深夜手当 de
        # fev/2026 (¥45.338) só bate incluindo as horas noturnas dos 2
        # domingos, não só dos 16 dias normais.
        pay = calculate_shift_pay(
            jikyuu=1590, shift_type="holiday",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1, is_holiday=True,
            base_shift="night",
        )
        self.assertEqual(pay["overtime_pay"], 0,
            "Domingo/feriado não deve somar hora extra separada")
        self.assertGreater(pay["night_pay"], 0,
            "Domingo/feriado DEVE somar noturno, como linha separada")
        self.assertGreater(pay["holiday_pay"], 0,
            "Domingo/feriado deve ter o premium de 35%")

    def test_domingo_bate_com_holerite_real(self):
        # Validado com holerite real de fev/2026: jikyuu=1590, adicional
        # de líder=3000, 168h, turno 20:30-08:35 — holiday_pay (só a
        # parcela de domingo, sem noturno misturado) = ¥23.892/domingo,
        # batendo exato com 法定休出 do holerite real.
        pay = calculate_shift_pay(
            jikyuu=1590, shift_type="holiday",
            start_str="20:30", end_str="08:35",
            break_min=65, block=1, is_holiday=True,
            base_shift="night",
            use_leader_addon=True, leader_addon_amount=3000, leader_addon_hours=168,
        )
        self.assertEqual(pay["holiday_pay"], 23892)

    def test_sem_base_shift_usa_comportamento_antigo_dia(self):
        # Compatibilidade: sem base_shift, não deve gerar erro
        pay = calculate_shift_pay(
            jikyuu=1500, shift_type="holiday",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1, is_holiday=True,
        )
        self.assertIsNotNone(pay["overtime_pay"])

    def test_forecast_domingo_noturno_bate_com_calculo_manual(self):
        # v2.50 — o motor de cálculo mensal agora soma MINUTOS e
        # arredonda uma vez só no final (evita resíduo de arredondamento
        # acumulado), em vez de somar valores já arredondados de cada
        # dia individual. Isso significa que multiplicar um único dia
        # de exemplo pela quantidade de dias (método antigo deste teste)
        # pode divergir por poucos yens do total real do mês — o mesmo
        # tipo de resíduo que a correção de hoje eliminou. Tolerância de
        # 0,1% cobre isso sem esconder um bug de verdade (diferença
        # grande continuaria falhando).
        resultado = base_forecast(
            cycle_type="4x2",
            day_overrides={
                "7":  {"status": "normal", "start": "20:35",
                       "end": "08:35", "break_min": 65},
            },
        )
        pay_domingo = calculate_shift_pay(
            jikyuu=JIKYUU, shift_type="holiday",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1, is_holiday=True,
            base_shift="night",
        )
        pay_normal = calculate_shift_pay(
            jikyuu=JIKYUU, shift_type="night",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1,
        )
        esperado = (pay_normal["total_gross"] * resultado["days_normal"]
                    + pay_domingo["total_gross"] * resultado["days_legal"])
        diferenca_pct = abs(resultado["gross"] - esperado) / esperado
        self.assertLess(diferenca_pct, 0.001,
            f"Diferença de {diferenca_pct*100:.3f}% maior que o esperado (<0,1%)")


# CONJUNTO-OURO — INTOCÁVEL (ver docs-internos/CONJUNTO_OURO.md)
class TestAcrescimoLiderModoArredondamento(unittest.TestCase):
    """v2.49 — substitui a antiga Taxa de Referência (descontinuada:
    premium_allowances_monthly/standard_monthly_hours/night_addon_extra
    não existem mais). Novo sistema: use_leader_addon + leader_addon_
    amount + leader_addon_hours, com jikyuu e o acréscimo arredondados
    SEPARADAMENTE (não somados numa taxa única antes de arredondar).

    Validado contra holerite real de fev/2026: jikyuu=1590,
    adicional de líder=3000, 168h padrão, modo 'up' (sempre pra cima):
    taxa extra=¥2.011/h, taxa noturno=¥403/h, taxa domingo=¥2.172/h —
    33h extra=¥66.363, 112,5h noturno=¥45.338, 22h domingo=¥47.784."""

    def _dia(self, is_holiday=False, wage_round_mode="up"):
        return calculate_shift_pay(
            1590, "night", base_shift="night",
            start_str="20:35", end_str="08:35", break_min=65,
            ot_start_str="06:35", is_holiday=is_holiday,
            use_leader_addon=True, leader_addon_amount=3000,
            leader_addon_hours=168, wage_round_mode=wage_round_mode,
        )

    def test_default_zero_nao_afeta_calculo_existente(self):
        # Sem informar os novos parâmetros, comportamento idêntico a
        # não usar adicional de líder nenhum (compatibilidade retroativa).
        pay = calculate_shift_pay(
            jikyuu=1590, shift_type="night",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1,
        )
        self.assertGreater(pay["overtime_pay"], 0)
        self.assertGreater(pay["night_pay"], 0)

    def test_acrescimo_eleva_taxas_proporcionalmente(self):
        sem = calculate_shift_pay(
            jikyuu=1590, shift_type="night",
            start_str="20:35", end_str="08:35", break_min=65,
            ot_start_str="06:35",
        )
        com = self._dia()
        self.assertGreater(com["overtime_pay"], sem["overtime_pay"])
        self.assertGreater(com["night_pay"], sem["night_pay"])

    def test_taxa_extra_bate_com_holerite_real(self):
        r = self._dia()
        self.assertEqual(r["_ot_rate_full"], 2011)

    def test_taxa_noturno_bate_com_holerite_real(self):
        r = self._dia()
        self.assertEqual(r["_night_rate_increment"], 403)

    def test_taxa_domingo_bate_com_holerite_real(self):
        r = self._dia(is_holiday=True)
        self.assertEqual(r["_holiday_rate_full"], 2172)

    def test_holiday_soma_noturno_separado_nao_zera(self):
        # v2.50 — night_pay NÃO é mais zerado em domingo/feriado, é uma
        # linha separada e independente (深夜手当), somada por cima da
        # taxa de domingo (que não inclui noturno misturado dentro dela).
        r = self._dia(is_holiday=True)
        self.assertEqual(r["base_pay"], 0)
        self.assertEqual(r["overtime_pay"], 0)
        self.assertGreater(r["night_pay"], 0)   # NÃO mais zero
        self.assertGreater(r["holiday_pay"], 0)

    def test_modo_regra_do_05_disponivel_como_alternativa(self):
        # "half_up" (0,5 sempre sobe) continua disponível, resultado
        # pode diferir do modo "up" (sempre pra cima) dependendo do
        # centavo — aqui só confere que não quebra e retorna um valor
        # coerente (>0), não trava a alternativa.
        r = self._dia(wage_round_mode="half_up")
        self.assertGreater(r["overtime_pay"], 0)


# CONJUNTO-OURO — INTOCÁVEL (ver docs-internos/CONJUNTO_OURO.md)
class TestBaseExtraDomingoSeparados(unittest.TestCase):
    """Trava a correção da v2.39 — base_pay usava net_min (horas
    regulares + horas de hora extra somadas), com overtime_pay/
    holiday_pay mostrando só o incremento (+25%/+35%), em vez da taxa
    CHEIA. Dava um total aproximadamente certo, mas a divisão entre
    'Salário Base' e 'Hora Extra'/'Domingo' saía muito diferente do
    holerite real, que separa essas categorias sem sobreposição.

    v2.50 — atualizado para o novo sistema de Adicional de Líder
    (Taxa de Referência antiga descontinuada) e para night_pay não
    mais zerado em domingo/feriado. Validado contra holerite real de
    fev/2026: jikyuu=1590, adicional de líder=3000, 168h, 16 dias
    normais + 2 domingos → Base=¥222.208 (16×¥13.888) e
    Domingo=¥47.784, batendo ¥0 de diferença."""

    def _dia(self, is_holiday=False):
        return calculate_shift_pay(
            1590, "night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35", is_holiday=is_holiday,
            use_leader_addon=True, leader_addon_amount=3000,
            leader_addon_hours=168,
        )

    def test_base_pay_usa_so_horas_regulares_nao_net_min(self):
        r = self._dia()
        # regular_minutes=540 (9h) — base_pay NÃO deve incluir as 2h de
        # hora extra (net_minutes=660) dentro desse valor
        self.assertEqual(r["base_pay"], round(1590 / 60 * 540))
        self.assertNotEqual(r["base_pay"], round(1590 / 60 * r["net_minutes"]))

    def test_overtime_pay_usa_taxa_cheia_nao_incremento(self):
        r = self._dia()
        self.assertEqual(r["overtime_pay"], 2011 * 2)  # 2h de OT

    def test_holiday_pay_usa_taxa_cheia_domingo_separada_do_noturno(self):
        r = self._dia(is_holiday=True)
        self.assertEqual(r["base_pay"], 0)
        self.assertEqual(r["overtime_pay"], 0)
        self.assertEqual(r["holiday_pay"], 2172 * 11)  # 660min=11h, só domingo
        self.assertGreater(r["night_pay"], 0)          # separado, não zero

    def test_fevereiro_2026_16_dias_normais_2_domingos_bate_holerite_real(self):
        r_normal = self._dia()
        r_domingo = self._dia(is_holiday=True)
        base_total = r_normal["base_pay"] * 16
        domingo_total = r_domingo["holiday_pay"] * 2
        self.assertEqual(base_total, round(1590 / 60 * 540) * 16)
        self.assertEqual(domingo_total, 47784)


class TestGrupoABC(unittest.TestCase):
    """Valida o deslocamento de 2 dias entre turmas (Grupo A/B/C) no
    ciclo 4x2, usando o mecanismo `anchor_group` (v2.13): a data digitada
    é sempre o dia 1 do grupo que estava selecionado NAQUELE momento
    (`anchor_group`). Trocar de grupo depois, sem tocar na data, desloca
    o calendário automaticamente pela relação de 2 dias entre turmas —
    sem precisar de nenhum switch/modo configurável.

    - `anchor_group == group` (ou não informado): sem deslocamento — a
      data é o dia 1 do próprio grupo visualizado. Corrige o bug em que
      um usuário do Grupo B/C que digitava seu próprio primeiro dia de
      trabalho tinha o calendário deslocado incorretamente (v2.12).
    - `anchor_group != group`: desloca pela relação A=0/B=2/C=4 — valida
      contra a planilha real de escala da fábrica (v2.11), agora
      expressa como "o usuário definiu a data com Grupo X selecionado e
      depois trocou para Grupo Y".
    """

    ANCHOR_GRUPO = date(2026, 6, 1)  # referência = "dia 1" da planilha

    # dias 1-7 da planilha real, True=work / False=off
    PADRAO_A = [True, True, True, True, False, False, True]
    PADRAO_B = [False, False, True, True, True, True, False]
    PADRAO_C = [True, True, False, False, True, True, True]

    def test_grupo_a_bate_com_planilha_real(self):
        # anchor_group="A" (data definida com Grupo A selecionado)
        cal = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "A", anchor_group="A")
        for i, esperado in enumerate(self.PADRAO_A):
            dia = self.ANCHOR_GRUPO.day + i
            self.assertEqual((cal.get(dia) == "work"), esperado,
                              f"Grupo A, dia {i+1}")

    def test_grupo_b_bate_com_planilha_real_apos_trocar_de_grupo(self):
        # Data foi definida com Grupo A selecionado (anchor_group="A"),
        # usuário troca para Grupo B depois — deve deslocar +2 dias
        cal = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "B", anchor_group="A")
        for i, esperado in enumerate(self.PADRAO_B):
            dia = self.ANCHOR_GRUPO.day + i
            self.assertEqual((cal.get(dia) == "work"), esperado,
                              f"Grupo B, dia {i+1}")

    def test_grupo_c_bate_com_planilha_real_apos_trocar_de_grupo(self):
        cal = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "C", anchor_group="A")
        for i, esperado in enumerate(self.PADRAO_C):
            dia = self.ANCHOR_GRUPO.day + i
            self.assertEqual((cal.get(dia) == "work"), esperado,
                              f"Grupo C, dia {i+1}")

    def test_nunca_dois_grupos_de_folga_no_mesmo_dia(self):
        cal_a = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "A", anchor_group="A")
        cal_b = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "B", anchor_group="A")
        cal_c = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "C", anchor_group="A")
        for dia in cal_a:
            folgas = [g for g, cal in (("A", cal_a), ("B", cal_b), ("C", cal_c))
                      if cal.get(dia) == "off"]
            self.assertLessEqual(len(folgas), 1,
                                  f"Dia {dia}: mais de 1 grupo de folga ({folgas})")

    def test_sem_anchor_group_mantem_compatibilidade_retroativa(self):
        # Chamar sem anchor_group (código antigo/v2.12) deve continuar
        # funcionando, equivalente a anchor_group=group (sem deslocamento)
        cal_default = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "B")
        cal_explicito = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "B", anchor_group="B")
        self.assertEqual(cal_default, cal_explicito)

    def test_data_digitada_e_sempre_dia_1_do_grupo_selecionado_no_momento(self):
        # Bug reportado pelo usuário: um usuário do Grupo B que digita
        # "hoje é meu 1o dia de trabalho" COM O GRUPO B JÁ SELECIONADO
        # deve ter esse dia como "work", SEM deslocamento algum.
        for grupo in ("A", "B", "C"):
            cal = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, grupo,
                                         anchor_group=grupo)
            self.assertEqual(cal.get(self.ANCHOR_GRUPO.day), "work",
                              f"Grupo {grupo}: dia digitado como início deveria ser 'work'")

    def test_trocar_grupo_sem_mudar_data_ajusta_automaticamente(self):
        # Cenário completo do usuário: seleciona Grupo B, digita a data
        # (anchor_group="B"), depois clica em Grupo A SEM mudar a data.
        # O calendário do Grupo A deve se ajustar sozinho (-2 dias).
        cal_como_B = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "B", anchor_group="B")
        cal_trocado_para_A = generate_4x2_calendar(self.ANCHOR_GRUPO, 2026, 6, "A", anchor_group="B")
        # O dia digitado (dia 1) é "work" para B (quem definiu a data)...
        self.assertEqual(cal_como_B.get(self.ANCHOR_GRUPO.day), "work")
        # ...mas ao trocar para A sem mudar a data, o calendário se
        # ajusta corretamente (não fica igual ao de B)
        self.assertNotEqual(cal_como_B, cal_trocado_para_A)

    def test_forecast_usa_anchor_group_corretamente(self):
        # Dia 1/jun/2026 definido com Grupo A selecionado (anchor_group="A").
        # Forecast do Grupo B (trocado depois) deve dar bruto diferente
        # do forecast do Grupo A (mesmo anchor_date).
        forecast_a = base_forecast(anchor_date=self.ANCHOR_GRUPO, group="A", anchor_group="A")
        forecast_b = base_forecast(anchor_date=self.ANCHOR_GRUPO, group="B", anchor_group="A")
        self.assertNotEqual(forecast_a["gross"], forecast_b["gross"],
                             "Grupos diferentes do anchor_group devem gerar brutos diferentes")

    def test_forecast_mesmo_grupo_do_anchor_sem_deslocamento(self):
        # Se o grupo atual É o mesmo que definiu a data, não há
        # deslocamento — comportamento idêntico independente do grupo
        forecast_b = base_forecast(anchor_date=self.ANCHOR_GRUPO, group="B", anchor_group="B")
        forecast_a = base_forecast(anchor_date=self.ANCHOR_GRUPO, group="A", anchor_group="A")
        self.assertEqual(forecast_a["gross"], forecast_b["gross"],
                          "Cada grupo com sua própria data (sem troca) gera o mesmo bruto")


class TestAlternadoMensal(unittest.TestCase):
    """Valida o novo ciclo Alternado Mensal (v2.15): 1 mês inteiro em um
    turno, próximo mês no outro, com padrão de folga configurável (5×2
    fim de semana, ou 4×2 com Grupo A/B/C)."""

    def test_mes_da_ancora_e_diurno(self):
        shift_anchor = date(2026, 1, 15)
        cal = generate_alternating_monthly_calendar(shift_anchor, 2026, 1, rest_pattern="5x2")
        _, turno = next(iter(cal.values()))
        self.assertEqual(turno, "day")

    def test_alterna_mes_a_mes(self):
        shift_anchor = date(2026, 1, 15)
        turnos = []
        for mes in range(1, 5):
            cal = generate_alternating_monthly_calendar(shift_anchor, 2026, mes, rest_pattern="5x2")
            _, turno = next(iter(cal.values()))
            turnos.append(turno)
        self.assertEqual(turnos, ["day", "night", "day", "night"])

    def test_5x2_folga_fim_de_semana(self):
        shift_anchor = date(2026, 1, 15)
        cal = generate_alternating_monthly_calendar(shift_anchor, 2026, 6, rest_pattern="5x2")
        for dia, (status, _) in cal.items():
            d = date(2026, 6, dia)
            esperado = "off" if d.weekday() >= 5 else "work"
            self.assertEqual(status, esperado, f"dia {dia}")

    def test_4x2_respeita_grupo(self):
        shift_anchor = date(2026, 1, 15)
        rest_anchor = date(2026, 6, 1)
        cal_a = generate_alternating_monthly_calendar(
            shift_anchor, 2026, 6, rest_pattern="4x2",
            rest_anchor_date=rest_anchor, group="A", anchor_group="A")
        cal_b = generate_alternating_monthly_calendar(
            shift_anchor, 2026, 6, rest_pattern="4x2",
            rest_anchor_date=rest_anchor, group="B", anchor_group="A")
        status_a = {d: s for d, (s, _) in cal_a.items()}
        status_b = {d: s for d, (s, _) in cal_b.items()}
        self.assertNotEqual(status_a, status_b,
                             "Grupos diferentes devem ter folgas diferentes mesmo no alternado mensal")

    def test_4x2_e_5x2_sao_independentes_do_turno(self):
        # O padrão de folga (4x2 ou 5x2) não deve mudar por causa do mês
        # ser diurno ou noturno — só o turno muda, a folga é a mesma regra
        shift_anchor = date(2026, 1, 15)
        cal_jan = generate_alternating_monthly_calendar(shift_anchor, 2026, 1, rest_pattern="5x2")
        cal_fev = generate_alternating_monthly_calendar(shift_anchor, 2026, 2, rest_pattern="5x2")
        turno_jan = next(iter(cal_jan.values()))[1]
        turno_fev = next(iter(cal_fev.values()))[1]
        self.assertNotEqual(turno_jan, turno_fev)

    def test_forecast_integra_alternado_mensal_5x2(self):
        resultado = base_forecast(
            cycle_type="alternating_monthly",
            alt_monthly_rest_pattern="5x2",
            shift_anchor_date=date(2026, 6, 1),
            alt_start_day="08:35", alt_end_day="20:35",
            alt_start_night="20:35", alt_end_night="08:35",
        )
        self.assertGreater(resultado["gross"], 0)

    def test_forecast_integra_alternado_mensal_4x2_com_grupo(self):
        resultado = base_forecast(
            cycle_type="alternating_monthly",
            alt_monthly_rest_pattern="4x2",
            shift_anchor_date=date(2026, 6, 1),
            group="B", anchor_group="B",
            alt_start_day="08:35", alt_end_day="20:35",
            alt_start_night="20:35", alt_end_night="08:35",
        )
        self.assertGreater(resultado["gross"], 0)


class TestYukyu(unittest.TestCase):
    """Valida o cálculo de direito a Yukyu (有給休暇), Art. 39 da Lei
    Trabalhista Japonesa, com concessão progressiva e expiração de 2
    anos (Art. 115) — v2.19."""

    def test_antes_de_6_meses_sem_direito(self):
        r = calcular_yukyu(date(2026, 1, 1), date(2026, 6, 1), [])
        self.assertEqual(r["saldo_disponivel"], 0)

    def test_6_meses_concede_10_dias(self):
        r = calcular_yukyu(date(2025, 11, 1), date(2026, 7, 3), [])
        self.assertEqual(r["saldo_disponivel"], 10)
        self.assertEqual(r["proxima_concessao_dias"], 11)

    def test_progressao_completa_ate_20_dias(self):
        # 7 anos e meio de empresa — já passou de todos os marcos fixos
        r = calcular_yukyu(date(2019, 1, 1), date(2026, 7, 3), [])
        self.assertEqual(r["total_concedido"], 121)  # 10+11+12+14+16+18+20+20
        self.assertEqual(r["proxima_concessao_dias"], 20)

    def test_uso_valido_desconta_do_saldo(self):
        usos = [date(2026, 5, 20), date(2026, 6, 5)]
        r = calcular_yukyu(date(2025, 11, 1), date(2026, 7, 3), usos)
        self.assertEqual(r["saldo_disponivel"], 8)
        self.assertEqual(r["total_usado"], 2)
        self.assertEqual(r["usos_invalidos"], [])

    def test_uso_antes_da_concessao_e_invalido(self):
        # Concessão só ocorre em 2026-05-01 (6 meses); usos antes disso
        # não devem descontar o saldo
        usos = [date(2026, 3, 10), date(2026, 4, 5)]
        r = calcular_yukyu(date(2025, 11, 1), date(2026, 7, 3), usos)
        self.assertEqual(r["saldo_disponivel"], 10)
        self.assertEqual(len(r["usos_invalidos"]), 2)

    def test_uso_alem_do_saldo_e_invalido(self):
        # 10 dias concedidos, 11 usados — o 11º deve ficar como inválido
        usos = [date(2026, 5, d) for d in range(1, 12)]
        r = calcular_yukyu(date(2025, 11, 1), date(2026, 7, 3), usos)
        self.assertEqual(r["saldo_disponivel"], 0)
        self.assertEqual(len(r["usos_invalidos"]), 1)

    def test_expiracao_apos_2_anos(self):
        # Concessão de 2019-07-01 (10 dias) expira em 2021-07-01 —
        # não deve contar no saldo de hoje (muito depois)
        r = calcular_yukyu(date(2019, 1, 1), date(2026, 7, 3), [])
        detalhe = r["detalhe_concessoes"][0]  # primeira concessão (6 meses)
        self.assertEqual(detalhe["grant_date"], date(2019, 7, 1))
        self.assertEqual(detalhe["expiry"], date(2021, 7, 1))
        self.assertGreater(r["total_expirado"], 0)

    def test_add_months_ajusta_dia_invalido(self):
        # 31/jan + 1 mês não pode virar 31/fev (não existe) — deve
        # ajustar para o último dia válido do mês de destino
        _add_months = FUNCS["_add_months"]
        self.assertEqual(_add_months(date(2026, 1, 31), 1), date(2026, 2, 28))




class TestIntervalosDetalhados(unittest.TestCase):
    """Valida a exclusão de intervalos/pausas do cálculo de adicional
    noturno (v2.33) — recurso opcional, pedido pelo usuário pra empresas
    com pausas curtas (ex: 10min a cada 2h) dentro do turno noturno."""

    def test_sem_intervalos_comportamento_identico_ao_antigo(self):
        r = calculate_shift_pay(
            jikyuu=1590, shift_type="night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35",
        )
        self.assertEqual(r["night_minutes"], 420)

    def test_intervalos_dentro_do_periodo_noturno_sao_excluidos(self):
        r = calculate_shift_pay(
            jikyuu=1590, shift_type="night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35",
            break_periods=[("22:30", "22:40"), ("00:30", "00:40"),
                           ("02:30", "02:40"), ("04:30", "04:40")],
        )
        # 420min (sem exclusão) - 40min (4 pausas de 10min) = 380min
        self.assertEqual(r["night_minutes"], 380)

    def test_intervalo_fora_do_periodo_noturno_nao_afeta(self):
        # Pausa às 20:45 (antes das 22h) não deve mudar nada no adicional
        # noturno, já que está fora do período 22h-05h
        r = calculate_shift_pay(
            jikyuu=1590, shift_type="night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35",
            break_periods=[("20:45", "20:55")],
        )
        self.assertEqual(r["night_minutes"], 420)

    def test_intervalo_apos_meia_noite_ancora_no_dia_seguinte(self):
        # Turno cruza a meia-noite — uma pausa "01:00" deve ser ancorada
        # no dia seguinte ao início do turno (20:30), não confundida
        # com 01:00 do mesmo dia (que seria antes do turno começar)
        periodos = night_minutes_worked
        r_com = calculate_shift_pay(
            jikyuu=1590, shift_type="night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35",
            break_periods=[("01:00", "01:15")],
        )
        r_sem = calculate_shift_pay(
            jikyuu=1590, shift_type="night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35",
        )
        self.assertEqual(r_sem["night_minutes"] - r_com["night_minutes"], 15)

    def test_night_minutes_worked_sem_periodos_igual_a_night_minutes_in_range(self):
        s = parse_hhmm("20:30")
        e = parse_hhmm("08:35")
        self.assertEqual(night_minutes_worked(s, e, None),
                          night_minutes_in_range(s, e))
        self.assertEqual(night_minutes_worked(s, e, []),
                          night_minutes_in_range(s, e))


# CONJUNTO-OURO — INTOCÁVEL (ver docs-internos/CONJUNTO_OURO.md)
class TestEngineLinhaDoTempo(unittest.TestCase):
    """Valida a engine de segmentação temporal (v2.38), sugerida por
    auditoria externa do projeto — resolve casos que a fórmula antiga
    (baseada em totais) não conseguia tratar corretamente: intervalo
    parcialmente noturno, intervalo dentro da janela de hora extra,
    múltiplos intervalos. Só é usada quando a POSIÇÃO do intervalo é
    conhecida (break_periods) — sem isso, mantém a fórmula antiga
    intacta (validada contra 5 holerites reais, ¥0 de diferença)."""

    def test_segmentos_cobrem_o_turno_sem_lacuna_nem_sobreposicao(self):
        start = parse_hhmm("20:30")
        end = parse_hhmm("08:35")
        ot = _anchor_to_shift(start, "06:35")
        segs = build_timeline_segments(start, end, ot, [])
        total = sum(s["minutes"] for s in segs)
        self.assertEqual(total, 725)  # 12h05min gross

    def test_intervalo_parcialmente_noturno_e_dividido_na_fronteira(self):
        start = parse_hhmm("20:30")
        end = parse_hhmm("08:35")
        ot = _anchor_to_shift(start, "06:35")
        bp_start = _anchor_to_shift(start, "21:45")
        bp_end = _anchor_to_shift(bp_start, "22:15")
        segs = build_timeline_segments(start, end, ot, [(bp_start, bp_end)])
        breaks = [s for s in segs if s["is_break"]]
        self.assertEqual(len(breaks), 2, "intervalo deveria dividir em 2 na fronteira das 22h")
        self.assertEqual(breaks[0]["minutes"], 15)
        self.assertFalse(breaks[0]["is_night"])
        self.assertEqual(breaks[1]["minutes"], 15)
        self.assertTrue(breaks[1]["is_night"])

    def test_sem_break_periods_usa_formula_antiga_sem_mudanca(self):
        # Mesmo cenário, com e sem break_periods=None explícito — deve
        # dar EXATAMENTE o mesmo resultado (retrocompatibilidade total)
        r1 = calculate_shift_pay(1590, "night", base_shift="night",
                                  start_str="20:35", end_str="08:35", break_min=65,
                                  ot_start_str="06:35")
        r2 = calculate_shift_pay(1590, "night", base_shift="night",
                                  start_str="20:35", end_str="08:35", break_min=65,
                                  ot_start_str="06:35", break_periods=None)
        self.assertEqual(r1, r2)

    def test_intervalo_multiplo_soma_minutos_corretamente(self):
        r = calculate_shift_pay(
            1590, "night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35",
            break_periods=[("21:45", "22:15"), ("01:00", "01:15"), ("06:00", "06:20")],
        )
        self.assertEqual(r["net_minutes"], 660)       # 725 - 65
        self.assertEqual(r["overtime_minutes"], 120)  # 06:35-08:35, sem intervalo nesse trecho
        self.assertEqual(r["regular_minutes"], 540)
        self.assertEqual(r["night_minutes"], 390)     # 420 brutos - 30min de intervalo noturno

    def test_intervalo_dentro_da_hora_extra_reduz_overtime_minutes(self):
        # Caso que a fórmula ANTIGA calculava errado: intervalo dentro
        # da janela de hora extra não reduzia o overtime_minutes, só
        # limitava o teto via min(raw_ot_min, net_min) — sem efeito
        # quando raw_ot_min já era menor que net_min
        r = calculate_shift_pay(
            1590, "night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=15,
            ot_start_str="06:35",
            break_periods=[("07:00", "07:15")],
        )
        self.assertEqual(r["overtime_minutes"], 105)  # 120 brutos - 15min de intervalo
        self.assertEqual(r["net_minutes"], 710)
        self.assertEqual(r["regular_minutes"], 605)

    def test_soma_dos_segmentos_trabalhados_bate_com_net_minutes(self):
        # Verificação de consistência interna: a soma dos segmentos NÃO
        # marcados como intervalo deve ser exatamente igual a net_minutes
        start = parse_hhmm("20:30")
        end = parse_hhmm("08:35")
        ot = _anchor_to_shift(start, "06:35")
        bp1 = (_anchor_to_shift(start, "22:30"), _anchor_to_shift(start, "23:15"))
        segs = build_timeline_segments(start, end, ot, [bp1])
        trabalhados = sum(s["minutes"] for s in segs if not s["is_break"])
        r = calculate_shift_pay(
            1590, "night", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=45,
            ot_start_str="06:35", break_periods=[("22:30", "23:15")],
        )
        self.assertEqual(trabalhados, r["net_minutes"])


class TestExtraMinutesEmDomingo(unittest.TestCase):
    """v2.50 — trava o bug crítico onde 延長 (minutos extras) registrado
    num domingo/feriado não entrava no cálculo mensal: a fórmula
    calculava o valor certo dentro de calculate_shift_pay, mas jogava
    em overtime_pay/overtime_minutes — que compute_monthly_forecast
    NUNCA lê para dias de domingo (só holiday_pay/night_pay são
    acumulados nesse caso). O minuto extra era calculado e descartado
    em silêncio. Corrigido: 延長 em domingo entra nas HORAS DE DOMINGO,
    à taxa de 1,35x (não 1,25x de hora extra genérica)."""

    def test_extra_minutes_em_domingo_soma_taxa_1_35(self):
        sem_extra = calculate_shift_pay(
            jikyuu=1590, shift_type="holiday",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1, is_holiday=True,
            base_shift="night",
        )
        com_extra = calculate_shift_pay(
            jikyuu=1590, shift_type="holiday",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1, is_holiday=True,
            base_shift="night", extra_minutes=30,
        )
        # holiday_pay deve aumentar — os 30min extras entram nele
        self.assertGreater(com_extra["holiday_pay"], sem_extra["holiday_pay"])
        # overtime_pay continua zero — não vai pra hora extra genérica
        self.assertEqual(com_extra["overtime_pay"], 0)

    def test_extra_minutes_em_dia_normal_continua_taxa_1_25(self):
        # Comportamento inalterado pra dia normal (não feriado)
        sem_extra = calculate_shift_pay(
            jikyuu=1590, shift_type="night",
            start_str="20:35", end_str="08:35",
            break_min=65, ot_start_str="06:35", block=1,
        )
        com_extra = calculate_shift_pay(
            jikyuu=1590, shift_type="night",
            start_str="20:35", end_str="08:35",
            break_min=65, ot_start_str="06:35", block=1, extra_minutes=30,
        )
        self.assertGreater(com_extra["overtime_pay"], sem_extra["overtime_pay"])


class TestDomingoFeriadoCorporativoIndependentes(unittest.TestCase):
    """v2.52 — trava o comportamento CORRETO (depois de uma primeira
    tentativa de correção que inverteu a prioridade errada — ver
    PROBLEMAS_RECORRENTES.md) para um domingo TAMBÉM marcado como
    feriado corporativo/nacional (ex: dia 3 de maio/2026, que é
    憲法記念日 E cai num domingo E era, no caso real relatado, feriado
    da fábrica também):

    - Feriado (nacional/corporativo) SEM horário registrado → fábrica
      fechada, dia NÃO conta como trabalhado, mesmo caindo num domingo
      escalado pra trabalho. Confirmado com caso real: o usuário
      esperava 2 domingos trabalhados naquele mês (não 3), porque o
      dia 3 era feriado — a fábrica não abriu.
    - Feriado COM horário registrado (trabalhou mesmo com a fábrica
      fechada) → conta normalmente, taxa cheia 1,35x.
    - SEM feriado nenhum marcado, domingo escalado pra trabalho →
      conta como domingo trabalhado normalmente (esse era o bug
      original: esse caso caía errado no ramo de 'dia normal')."""

    def test_domingo_com_feriado_corporativo_sem_registro_nao_conta(self):
        # Caso real: dia 3 de maio/2026, domingo + feriado corporativo,
        # SEM horário registrado — fábrica fechada, não deveria contar.
        # v2.54: corp_holiday_days precisa ser passado explicitamente.
        resultado_sem_feriado = base_forecast(
            year=2026, month=5, cycle_type="4x2",
            anchor_date=date(2026, 5, 1),
            holiday_days=[], day_overrides={},
        )
        resultado_com_feriado_no_domingo = base_forecast(
            year=2026, month=5, cycle_type="4x2",
            anchor_date=date(2026, 5, 1),
            holiday_days=[3], corp_holiday_days=[3], day_overrides={},   # 03/05/2026 é domingo
        )
        # Marcar feriado corporativo no domingo deve REDUZIR days_legal
        # em 1 (o dia deixa de contar), não manter igual.
        if resultado_sem_feriado["days_legal"] > 0:
            self.assertEqual(
                resultado_com_feriado_no_domingo["days_legal"],
                resultado_sem_feriado["days_legal"] - 1,
            )
            self.assertLess(
                resultado_com_feriado_no_domingo["gross"],
                resultado_sem_feriado["gross"],
            )

    def test_domingo_com_feriado_corporativo_e_horario_registrado_conta(self):
        # Mesmo cenário, mas com horário registrado no dia 3 — trabalhou
        # mesmo com a fábrica marcada como fechada, deve contar normal.
        resultado_sem_feriado = base_forecast(
            year=2026, month=5, cycle_type="4x2",
            anchor_date=date(2026, 5, 1),
            holiday_days=[], day_overrides={},
        )
        resultado_com_registro = base_forecast(
            year=2026, month=5, cycle_type="4x2",
            anchor_date=date(2026, 5, 1),
            holiday_days=[3], corp_holiday_days=[3],
            day_overrides={"3": {"status": "normal", "start": "20:35",
                                  "end": "08:35", "break_min": 65}},
        )
        if resultado_sem_feriado["days_legal"] > 0:
            self.assertEqual(
                resultado_com_registro["days_legal"],
                resultado_sem_feriado["days_legal"],
            )

    def test_feriado_corporativo_em_dia_util_continua_nao_remunerado(self):
        # Comportamento inalterado: feriado corporativo num dia de
        # semana normal (não domingo) continua não remunerado por
        # padrão, sem horário registrado.
        resultado = base_forecast(
            year=2026, month=5, cycle_type="5x2",
            anchor_date=date(2026, 5, 1),
            holiday_days=[4],   # 04/05/2026 é segunda-feira
            day_overrides={},
        )
        # Não trava valor exato (depende de vários fatores do cenário
        # base), só confirma que não quebra e o resultado é coerente.
        self.assertIsNotNone(resultado["gross"])

    def test_status_saida_antecipada_em_feriado_corporativo_conta_como_trabalhado(self):
        # v2.54 — bug real: dia com status "early" (Saída Antecipada)
        # mas sem os campos de horário explicitamente preenchidos (só
        # o status selecionado) caía em "feriado corporativo sem
        # registro → não trabalhou", mesmo o usuário tendo marcado o
        # dia deliberadamente. status="early" sozinho já deve contar
        # como "trabalhou apesar do feriado corporativo", igual
        # has_time. Precisa ser feriado CORPORATIVO especificamente —
        # feriado nacional sozinho não tem esse problema (não afeta a
        # decisão de jeito nenhum, ver TestFeriadoNacionalNaoAfetaCalculo).
        resultado_sem_feriado = base_forecast(
            year=2026, month=4, cycle_type="4x2",
            anchor_date=date(2026, 4, 1),
            holiday_days=[],
            day_overrides={"29": {"status": "early"}},
        )
        resultado_com_feriado = base_forecast(
            year=2026, month=4, cycle_type="4x2",
            anchor_date=date(2026, 4, 1),
            holiday_days=[29], corp_holiday_days=[29],
            day_overrides={"29": {"status": "early"}},
        )
        # O bruto do mês não deve cair por causa do feriado, já que o
        # dia foi marcado como trabalhado (status="early") de qualquer
        # forma — só a categoria/taxa pode mudar (vira feriado 1,35x
        # em vez de dia normal), não o fato de ter sido contado.
        self.assertGreater(resultado_com_feriado["gross"], 0)
        self.assertGreaterEqual(
            resultado_com_feriado["days_holiday"] + resultado_com_feriado["days_legal"],
            1,
        )


class TestFeriadoNacionalNaoAfetaCalculo(unittest.TestCase):
    """v2.54 — trava o bug crítico onde feriado NACIONAL sozinho (sem
    feriado corporativo marcado em cima) estava sendo tratado como
    "fábrica fechada por padrão", igual feriado corporativo — um dia
    normal de trabalho escalado, sem nenhuma marcação manual, que
    calhava de também ser feriado nacional, virava "não trabalhou"
    (¥0), inflando pra baixo o Salário Base do mês inteiro. Confirmado
    com caso real: 29/04/2026 é 昭和の日 (feriado nacional) e dia normal
    de trabalho na escala do usuário — sua fábrica funciona normal em
    feriado nacional, só fecha quando o feriado CORPORATIVO é
    explicitamente marcado. Feriado nacional agora é só informativo
    (bandeira + borda no calendário), sem nenhum efeito no cálculo."""

    def test_feriado_nacional_sozinho_nao_muda_dias_trabalhados(self):
        resultado_sem_feriado = base_forecast(
            year=2026, month=4, cycle_type="4x2",
            anchor_date=date(2026, 4, 1),
            holiday_days=[], day_overrides={},
        )
        resultado_com_feriado_nacional = base_forecast(
            year=2026, month=4, cycle_type="4x2",
            anchor_date=date(2026, 4, 1),
            holiday_days=[29], day_overrides={},   # 29/04 é feriado nacional
        )
        # Sem corp_holiday_days, feriado nacional sozinho não deve
        # mudar NADA no cálculo — nem dias, nem bruto.
        self.assertEqual(
            resultado_com_feriado_nacional["days_normal"],
            resultado_sem_feriado["days_normal"],
        )
        self.assertEqual(
            resultado_com_feriado_nacional["gross"],
            resultado_sem_feriado["gross"],
        )

    def test_feriado_nacional_em_domingo_ainda_conta_como_domingo(self):
        # Feriado nacional que TAMBÉM cai num domingo escalado pra
        # trabalho continua contando como domingo trabalhado
        # normalmente (regra do is_sunday, independente do nacional).
        resultado_sem_feriado = base_forecast(
            year=2026, month=5, cycle_type="4x2",
            anchor_date=date(2026, 5, 1),
            holiday_days=[], day_overrides={},
        )
        resultado_com_feriado_nacional = base_forecast(
            year=2026, month=5, cycle_type="4x2",
            anchor_date=date(2026, 5, 1),
            holiday_days=[3], day_overrides={},   # 03/05 é domingo E feriado nacional
        )
        if resultado_sem_feriado["days_legal"] > 0:
            self.assertEqual(
                resultado_com_feriado_nacional["days_legal"],
                resultado_sem_feriado["days_legal"],
            )
            self.assertEqual(
                resultado_com_feriado_nacional["gross"],
                resultado_sem_feriado["gross"],
            )

    def test_feriado_nacional_nao_vai_pra_categoria_feriado_na_agregacao(self):
        # v2.54 (2ª rodada) — bug real: a DECISÃO de shift_type já
        # tratava feriado nacional sozinho como dia normal
        # corretamente, mas um bloco de AGREGAÇÃO separado (que soma
        # os totais do mês por categoria) ainda usava is_holiday
        # mesclado (nacional+corporativo) numa condição própria —
        # fazendo o dia cair em "days_holiday"/"total_holiday" mesmo
        # com shift_type já corretamente "não é holiday". Terceira vez
        # que esse padrão de bug aparece nessa mesma área (decisão vs.
        # agregação divergindo) — corrigido de vez usando shift_type
        # diretamente na agregação, eliminando a duplicata de lógica.
        resultado = base_forecast(
            year=2026, month=4, cycle_type="4x2",
            anchor_date=date(2026, 4, 1),
            holiday_days=[29], day_overrides={},   # 29/04 é feriado nacional, dia normal de trabalho
        )
        self.assertEqual(resultado["days_holiday"], 0,
            "Feriado nacional sozinho não deve contar como 'dia de feriado trabalhado'")
        self.assertGreater(resultado["days_normal"], 0,
            "Feriado nacional sozinho deve contar como dia normal de trabalho")


class TestJikyuuVigentePorMes(unittest.TestCase):
    """v2.52 — trava jikyuu_vigente_para_mes(): permite registrar
    aumentos de 時給 no Histórico sem afetar retroativamente a previsão
    de meses passados não registrados."""

    def test_sem_historico_usa_default(self):
        self.assertEqual(jikyuu_vigente_para_mes("2026-05", [], 1500), 1500)

    def test_sem_marco_algum_usa_default(self):
        hist = [{"month": "2026-01", "deductions": 40000}]  # sem jikyuu_effective
        self.assertEqual(jikyuu_vigente_para_mes("2026-05", hist, 1500), 1500)

    def test_mes_antes_do_primeiro_marco_usa_default(self):
        hist = [{"month": "2026-06", "jikyuu_effective": 1650}]
        self.assertEqual(jikyuu_vigente_para_mes("2026-01", hist, 1500), 1500)

    def test_mes_exatamente_no_marco(self):
        hist = [{"month": "2026-01", "jikyuu_effective": 1590}]
        self.assertEqual(jikyuu_vigente_para_mes("2026-01", hist, 1500), 1590)

    def test_mes_entre_dois_marcos_usa_o_anterior(self):
        hist = [
            {"month": "2026-01", "jikyuu_effective": 1590},
            {"month": "2026-06", "jikyuu_effective": 1650},
        ]
        self.assertEqual(jikyuu_vigente_para_mes("2026-03", hist, 1500), 1590)

    def test_mes_depois_do_ultimo_marco_usa_o_mais_recente(self):
        hist = [
            {"month": "2026-01", "jikyuu_effective": 1590},
            {"month": "2026-06", "jikyuu_effective": 1650},
        ]
        self.assertEqual(jikyuu_vigente_para_mes("2026-12", hist, 1500), 1650)

    def test_marcos_fora_de_ordem_no_historico_ainda_funciona(self):
        # Histórico normalmente vem ordenado reverse, mas a função não
        # deve depender disso
        hist = [
            {"month": "2026-06", "jikyuu_effective": 1650},
            {"month": "2026-01", "jikyuu_effective": 1590},
        ]
        self.assertEqual(jikyuu_vigente_para_mes("2026-03", hist, 1500), 1590)
        self.assertEqual(jikyuu_vigente_para_mes("2026-12", hist, 1500), 1650)


class TestFixedBonusEAbonoVigentePorMes(unittest.TestCase):
    """v2.60 — trava fixed_bonus_vigente_para_mes()/
    monthly_allowance_vigente_para_mes(): mesma proteção do jikyuu, mas
    pro Adicional Fixo Mensal e Abono Mensal — permite registrar
    mudanças desses dois valores no Histórico sem afetar
    retroativamente a previsão de meses passados não registrados."""

    # ── Adicional Fixo Mensal ──────────────────────────────────────
    def test_fixed_bonus_sem_historico_usa_default(self):
        self.assertEqual(fixed_bonus_vigente_para_mes("2026-05", [], 30000), 30000)

    def test_fixed_bonus_sem_marco_algum_usa_default(self):
        hist = [{"month": "2026-01", "deductions": 40000}]  # sem o campo
        self.assertEqual(fixed_bonus_vigente_para_mes("2026-05", hist, 30000), 30000)

    def test_fixed_bonus_mes_antes_do_primeiro_marco_usa_default(self):
        hist = [{"month": "2026-06", "fixed_monthly_bonus_effective": 50000}]
        self.assertEqual(fixed_bonus_vigente_para_mes("2026-01", hist, 30000), 30000)

    def test_fixed_bonus_mes_entre_dois_marcos_usa_o_anterior(self):
        hist = [
            {"month": "2026-01", "fixed_monthly_bonus_effective": 30000},
            {"month": "2026-06", "fixed_monthly_bonus_effective": 50000},
        ]
        self.assertEqual(fixed_bonus_vigente_para_mes("2026-03", hist, 0), 30000)

    def test_fixed_bonus_mes_depois_do_ultimo_marco_usa_o_mais_recente(self):
        hist = [
            {"month": "2026-01", "fixed_monthly_bonus_effective": 30000},
            {"month": "2026-06", "fixed_monthly_bonus_effective": 50000},
        ]
        self.assertEqual(fixed_bonus_vigente_para_mes("2026-12", hist, 0), 50000)

    def test_fixed_bonus_marco_zero_explicito_e_respeitado(self):
        # Diferença chave em relação ao jikyuu: 0 é um valor VÁLIDO de
        # marco (ex: parou de ser líder a partir de um mês), não deve
        # cair no default como se o marco não existisse.
        hist = [{"month": "2026-06", "fixed_monthly_bonus_effective": 0}]
        self.assertEqual(fixed_bonus_vigente_para_mes("2026-08", hist, 30000), 0)

    def test_fixed_bonus_marco_zero_nao_confunde_com_ausencia(self):
        hist = [
            {"month": "2026-01", "fixed_monthly_bonus_effective": 30000},
            {"month": "2026-06", "fixed_monthly_bonus_effective": 0},
        ]
        self.assertEqual(fixed_bonus_vigente_para_mes("2026-03", hist, 0), 30000)
        self.assertEqual(fixed_bonus_vigente_para_mes("2026-08", hist, 0), 0)

    # ── Abono Mensal ────────────────────────────────────────────────
    def test_allowance_sem_historico_usa_default(self):
        self.assertEqual(monthly_allowance_vigente_para_mes("2026-05", [], 5000), 5000)

    def test_allowance_mes_exatamente_no_marco(self):
        hist = [{"month": "2026-01", "monthly_allowance_effective": 8000}]
        self.assertEqual(monthly_allowance_vigente_para_mes("2026-01", hist, 5000), 8000)

    def test_allowance_marco_zero_explicito_e_respeitado(self):
        hist = [{"month": "2026-06", "monthly_allowance_effective": 0}]
        self.assertEqual(monthly_allowance_vigente_para_mes("2026-08", hist, 8000), 0)

    def test_allowance_marcos_fora_de_ordem_ainda_funciona(self):
        hist = [
            {"month": "2026-06", "monthly_allowance_effective": 8000},
            {"month": "2026-01", "monthly_allowance_effective": 5000},
        ]
        self.assertEqual(monthly_allowance_vigente_para_mes("2026-03", hist, 0), 5000)
        self.assertEqual(monthly_allowance_vigente_para_mes("2026-12", hist, 0), 8000)


class TestFixedBonusEAbonoIntegradoNoForecast(unittest.TestCase):
    """v2.60 — integração ponta a ponta: exatamente o padrão de uso real
    em build_holerite_tab() — resolve o marco vigente PRIMEIRO
    (fixed_bonus_vigente_para_mes/monthly_allowance_vigente_para_mes),
    só DEPOIS passa o valor já resolvido pra compute_monthly_forecast()
    (que não conhece Histórico/marcos, só recebe o valor final —
    mesma arquitetura já usada pro jikyuu)."""

    def test_mes_sem_marco_usa_valor_atual_de_config(self):
        efetivo = fixed_bonus_vigente_para_mes("2026-06", [], 40000)
        r = base_forecast(fixed_monthly_bonus=efetivo)
        self.assertEqual(r["fixed_monthly_bonus"], 40000)

    def test_mes_passado_nao_muda_com_marco_futuro(self):
        # Marco registrado só a partir de julho — junho (mês do
        # base_forecast, YEAR-MONTH = 2026-06) tem que continuar usando
        # o valor ANTIGO, não o novo marco futuro.
        hist = [{"month": "2026-07", "fixed_monthly_bonus_effective": 60000}]
        efetivo = fixed_bonus_vigente_para_mes("2026-06", hist, 40000)
        r = base_forecast(fixed_monthly_bonus=efetivo)
        self.assertEqual(r["fixed_monthly_bonus"], 40000)

    def test_mes_atingido_pelo_marco_usa_o_novo_valor(self):
        hist = [{"month": "2026-06", "fixed_monthly_bonus_effective": 60000}]
        efetivo = fixed_bonus_vigente_para_mes("2026-06", hist, 40000)
        r = base_forecast(fixed_monthly_bonus=efetivo)
        self.assertEqual(r["fixed_monthly_bonus"], 60000)

    def test_monthly_allowance_marco_zero_integrado(self):
        hist = [{"month": "2026-06", "monthly_allowance_effective": 0}]
        efetivo = monthly_allowance_vigente_para_mes("2026-06", hist, 8000)
        r = base_forecast(monthly_allowance=efetivo)
        self.assertEqual(r["monthly_allowance"], 0)



    """v2.52 — trava desconto_real_para_mes(): mês com holerite real
    registrado no Histórico usa o valor de desconto REAL, não a
    previsão (Média Histórica/Fixo)."""

    def test_sem_registro_retorna_none(self):
        self.assertIsNone(desconto_real_para_mes("2026-05", []))

    def test_mes_sem_registro_correspondente_retorna_none(self):
        hist = [{"month": "2026-01", "deductions": 40000}]
        self.assertIsNone(desconto_real_para_mes("2026-05", hist))

    def test_mes_com_registro_retorna_valor_real(self):
        hist = [{"month": "2026-02", "deductions": 44283}]
        self.assertEqual(desconto_real_para_mes("2026-02", hist), 44283)

    def test_registro_com_desconto_zero_retorna_none(self):
        # Desconto 0 é tratado como "não preenchido ainda", não como um
        # valor real válido de ¥0 — evita mostrar "Registro real: ¥0"
        # em holerites que só têm outros campos preenchidos.
        hist = [{"month": "2026-02", "deductions": 0}]
        self.assertIsNone(desconto_real_para_mes("2026-02", hist))


class TestNormalizeYyyymm(unittest.TestCase):
    """v2.52 — trava o preenchimento automático do campo de mês na aba
    Histórico, mesmo padrão dos campos de hora/data já existentes."""

    def test_seis_digitos_sem_separador(self):
        self.assertEqual(normalize_yyyymm("202602"), "2026-02")

    def test_com_barra(self):
        self.assertEqual(normalize_yyyymm("2026/2"), "2026-02")

    def test_com_ponto(self):
        self.assertEqual(normalize_yyyymm("2026.02"), "2026-02")

    def test_ja_no_formato_correto(self):
        self.assertEqual(normalize_yyyymm("2026-02"), "2026-02")

    def test_mes_invalido_devolve_como_veio(self):
        self.assertEqual(normalize_yyyymm("2026-13"), "2026-13")

    def test_vazio_retorna_vazio(self):
        self.assertEqual(normalize_yyyymm(""), "")


class TestYukyuNaoTravaComKeyError(unittest.TestCase):
    """v2.50 — trava o bug crítico onde qualquer dia marcado como Yukyu
    fazia compute_monthly_forecast travar com KeyError('_ot_rate_full').
    calculate_shift_pay tinha um `return` antecipado no caminho do
    Yukyu, que pulava o bloco (mais abaixo na função) onde as taxas
    eram expostas no resultado. Corrigido: as taxas agora são
    calculadas logo no início da função, antes de qualquer return
    antecipado (absent, yukyu, shift_type inválido, etc.)."""

    def test_mes_com_yukyu_nao_trava(self):
        # Antes desse fix, isso lançava KeyError e derrubava o app
        resultado = base_forecast(
            day_overrides={"10": {"status": "yukyu"}},
        )
        self.assertIsNotNone(resultado["gross"])
        self.assertGreaterEqual(resultado["yukyu_pay"], 0)


class TestYukyuEmFeriadoUsaJornadaConfigurada(unittest.TestCase):
    """Trava a correção da v2.40 — o toggle 'yukyu_on_holiday' (有休 em
    Feriado Corporativo) usava sempre jikyuu×8 fixo, inconsistente com
    o resto do sistema, que já usa a jornada normal configurada em todo
    lugar (v2.32). Reportado pelo usuário: 'não tem mais nada fixo pois
    depende da configuração do usuário'."""

    def test_toggle_usa_jornada_normal_nao_8h_fixo(self):
        r = calculate_shift_pay(
            1590, "holiday", base_shift="night",
            is_holiday=True, yukyu_on_holiday=True,
            break_min=65, ot_start_str="06:35",
            cfg_start_str="20:30", cfg_end_str="08:35",
        )
        self.assertEqual(r["net_minutes"], 540)  # 9h, não 480 (8h)
        self.assertEqual(r["base_pay"], round(1590 / 60 * 540))

    def test_toggle_e_yukyu_normal_dao_o_mesmo_resultado(self):
        # Mesma jornada configurada — o toggle "em feriado" e o status
        # "yukyu" comum devem dar exatamente o mesmo valor, já que os
        # dois usam a mesma lógica de jornada normal agora
        r_toggle = calculate_shift_pay(
            1590, "holiday", base_shift="night",
            is_holiday=True, yukyu_on_holiday=True,
            break_min=65, ot_start_str="06:35",
            cfg_start_str="20:30", cfg_end_str="08:35",
        )
        r_normal = calculate_shift_pay(
            1590, "yukyu", base_shift="night",
            break_min=65, ot_start_str="06:35",
            cfg_start_str="20:30", cfg_end_str="08:35",
        )
        self.assertEqual(r_toggle["base_pay"], r_normal["base_pay"])
        self.assertEqual(r_toggle["net_minutes"], r_normal["net_minutes"])


class TestYukyuComHorarioLimitadoPelaJornadaNormal(unittest.TestCase):
    """Trava a correção reportada pelo usuário: '9 horas vezes 1590 é
    igual a 14310. O cálculo me dá 17490.' — informar o horário
    INTEIRO do turno (ex: 20:30-08:35, igual a um dia normal) no Yukyu
    contava até a janela de hora extra também (11h), pagando mais do
    que a jornada normal (9h) permitiria. Corrigido com um teto: nunca
    paga mais que a jornada normal, mesmo com horário informado."""

    def test_horario_igual_ao_turno_inteiro_e_limitado_a_9h(self):
        r = calculate_shift_pay(
            1590, "yukyu", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35", cfg_start_str="20:30", cfg_end_str="08:35",
        )
        self.assertEqual(r["net_minutes"], 540)  # 9h, não 660 (11h)
        self.assertEqual(r["base_pay"], 14310)   # não 17490

    def test_horario_genuinamente_parcial_nao_e_afetado(self):
        # 4h reais, bem menor que a jornada normal de 9h — não deve
        # ser limitado nem inflado, paga exatamente as 4h informadas
        r = calculate_shift_pay(
            1590, "yukyu", base_shift="night",
            start_str="20:30", end_str="00:30", break_min=0,
            ot_start_str="06:35", cfg_start_str="20:30", cfg_end_str="08:35",
        )
        self.assertEqual(r["net_minutes"], 240)  # 4h
        self.assertEqual(r["base_pay"], 6360)

    def test_sem_horario_continua_igual_ao_com_horario_no_teto(self):
        # Sem horário (jornada normal cheia) e com horário igual ao
        # turno inteiro devem dar exatamente o mesmo resultado agora
        r_sem = calculate_shift_pay(
            1590, "yukyu", base_shift="night", break_min=65,
            ot_start_str="06:35", cfg_start_str="20:30", cfg_end_str="08:35",
        )
        r_com = calculate_shift_pay(
            1590, "yukyu", base_shift="night",
            start_str="20:30", end_str="08:35", break_min=65,
            ot_start_str="06:35", cfg_start_str="20:30", cfg_end_str="08:35",
        )
        self.assertEqual(r_sem["base_pay"], r_com["base_pay"])
        self.assertEqual(r_sem["net_minutes"], r_com["net_minutes"])


class TestPresencaMensal(unittest.TestCase):
    """Valida o cálculo de % de presença pro 精皆勤手当 (adicional de
    assiduidade opcional por empresa) — isolado do motor de pagamento,
    só falta de dia inteiro desconta (confirmado pelo usuário)."""

    def setUp(self):
        self.cycle = generate_4x2_calendar(date(2026, 6, 1), 2026, 3, "B")
        self.dias_trabalho = [d for d, s in self.cycle.items() if s == "work"]

    def test_sem_falta_100_por_cento(self):
        r = calcular_presenca_mensal(self.cycle, {})
        self.assertEqual(r["percentual"], 100.0)
        self.assertEqual(r["faltas"], 0)

    def test_uma_falta_desconta_proporcionalmente(self):
        dia = self.dias_trabalho[0]
        r = calcular_presenca_mensal(self.cycle, {str(dia): {"status": "absent"}})
        self.assertEqual(r["faltas"], 1)
        esperado = (r["dias_programados"] - 1) / r["dias_programados"] * 100
        self.assertAlmostEqual(r["percentual"], esperado)

    def test_yukyu_nao_desconta(self):
        dia = self.dias_trabalho[0]
        r = calcular_presenca_mensal(self.cycle, {str(dia): {"status": "yukyu"}})
        self.assertEqual(r["percentual"], 100.0)
        self.assertEqual(r["faltas"], 0)

    def test_domingo_feriado_trabalhado_nao_desconta(self):
        dia = self.dias_trabalho[0]
        r = calcular_presenca_mensal(self.cycle, {str(dia): {"status": "legal"}})
        self.assertEqual(r["percentual"], 100.0)

    def test_feriado_da_empresa_nao_entra_no_denominador(self):
        dia = self.dias_trabalho[0]
        r_sem_feriado = calcular_presenca_mensal(self.cycle, {})
        r_com_feriado = calcular_presenca_mensal(self.cycle, {}, month_holidays=[dia])
        self.assertEqual(r_com_feriado["dias_programados"],
                          r_sem_feriado["dias_programados"] - 1)

    def test_mes_sem_dias_programados_retorna_100(self):
        r = calcular_presenca_mensal({}, {})
        self.assertEqual(r["percentual"], 100.0)
        self.assertEqual(r["dias_programados"], 0)


class TestKyujitsuShukkinTaxaCalculateShiftPay(unittest.TestCase):
    """Valida holiday_kind/kyujitsu_rate_mode direto em calculate_shift_pay."""

    def _dia(self, **kw):
        base = dict(
            jikyuu=1500, shift_type="holiday",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1, is_holiday=True,
        )
        base.update(kw)
        return calculate_shift_pay(**base)

    def test_default_holiday_kind_legal_preserva_1_35_fixo(self):
        # Sem informar holiday_kind (default "legal") — comportamento
        # idêntico a qualquer versão anterior à v2.56, mesmo passando
        # kyujitsu_rate_mode="1.25" (que só deve valer p/ "kyujitsu").
        pay = self._dia(kyujitsu_rate_mode="1.25")
        pay_ref = self._dia()
        self.assertEqual(pay["holiday_pay"], pay_ref["holiday_pay"])
        self.assertGreater(pay["holiday_pay"], 0)

    def test_kyujitsu_1_35_igual_ao_comportamento_antigo(self):
        pay_kyujitsu = self._dia(holiday_kind="kyujitsu", kyujitsu_rate_mode="1.35")
        pay_legal    = self._dia(holiday_kind="legal")
        self.assertEqual(pay_kyujitsu["holiday_pay"], pay_legal["holiday_pay"])

    def test_kyujitsu_1_25_reduz_o_valor(self):
        pay_135 = self._dia(holiday_kind="kyujitsu", kyujitsu_rate_mode="1.35")
        pay_125 = self._dia(holiday_kind="kyujitsu", kyujitsu_rate_mode="1.25")
        self.assertLess(pay_125["holiday_pay"], pay_135["holiday_pay"])
        self.assertGreater(pay_125["holiday_pay"], 0)

    def test_kyujitsu_integral_soma_noturno_igual_domingo(self):
        # Regra explícita: taxa integral de 休日出勤 (1,35x OU 1,25x) tem
        # que seguir a MESMA regra do domingo quanto ao adicional
        # noturno — 深夜手当 continua somado à parte, como linha
        # independente (não é zerado nem embutido dentro do premium de
        # feriado). Só a hora extra genérica que fica absorvida.
        pay_domingo = self._dia(holiday_kind="legal",
                                 base_shift="night", ot_start_str="06:35")
        pay_kyujitsu_135 = self._dia(holiday_kind="kyujitsu", kyujitsu_rate_mode="1.35",
                                      base_shift="night", ot_start_str="06:35")
        pay_kyujitsu_125 = self._dia(holiday_kind="kyujitsu", kyujitsu_rate_mode="1.25",
                                      base_shift="night", ot_start_str="06:35")
        self.assertGreater(pay_domingo["night_pay"], 0)
        self.assertEqual(pay_domingo["night_pay"], pay_kyujitsu_135["night_pay"])
        self.assertEqual(pay_domingo["night_pay"], pay_kyujitsu_125["night_pay"])
        # E o noturno tem que estar de fato somado dentro do total_gross,
        # não só calculado e descartado
        for pay in (pay_domingo, pay_kyujitsu_135, pay_kyujitsu_125):
            self.assertEqual(
                pay["total_gross"],
                pay["base_pay"] + pay["overtime_pay"] + pay["night_pay"] + pay["holiday_pay"],
            )

    def test_kyujitsu_normal_zera_holiday_pay_e_usa_base_mais_extra(self):
        pay_normal = self._dia(holiday_kind="kyujitsu", kyujitsu_rate_mode="normal",
                                base_shift="night", ot_start_str="06:35")
        self.assertEqual(pay_normal["holiday_pay"], 0)
        self.assertGreater(pay_normal["base_pay"], 0)
        # dia comum: base_pay + overtime_pay + night_pay, sem holiday_pay
        self.assertEqual(
            pay_normal["total_gross"],
            pay_normal["base_pay"] + pay_normal["overtime_pay"] + pay_normal["night_pay"],
        )

    def test_kyujitsu_normal_bate_com_dia_comum_equivalente(self):
        # Mesmo horário, mesmo turno-base — 休日出勤 "normal" deve dar
        # EXATAMENTE o mesmo resultado que um dia comum de trabalho
        # (não é só multiplicador zerado, é a MESMA ramificação de
        # cálculo).
        pay_kyujitsu_normal = self._dia(
            holiday_kind="kyujitsu", kyujitsu_rate_mode="normal",
            base_shift="night", ot_start_str="06:35",
        )
        pay_dia_comum = calculate_shift_pay(
            jikyuu=1500, shift_type="night",
            start_str="20:35", end_str="08:35",
            break_min=65, block=1, is_holiday=False,
            base_shift="night", ot_start_str="06:35",
        )
        self.assertEqual(pay_kyujitsu_normal["base_pay"], pay_dia_comum["base_pay"])
        self.assertEqual(pay_kyujitsu_normal["overtime_pay"], pay_dia_comum["overtime_pay"])
        self.assertEqual(pay_kyujitsu_normal["night_pay"], pay_dia_comum["night_pay"])
        self.assertEqual(pay_kyujitsu_normal["total_gross"], pay_dia_comum["total_gross"])

    def test_extra_minutes_em_kyujitsu_normal_vira_hora_extra_1_25(self):
        pay_normal = self._dia(holiday_kind="kyujitsu", kyujitsu_rate_mode="normal",
                                base_shift="night", ot_start_str="06:35",
                                extra_minutes=30)
        pay_135 = self._dia(holiday_kind="kyujitsu", kyujitsu_rate_mode="1.35",
                             extra_minutes=30)
        # No modo "normal", 延長 soma em overtime_minutes (dia comum);
        # no modo 1,35x, soma dentro das horas de feriado (net_minutes).
        self.assertGreaterEqual(pay_normal["overtime_minutes"], 30)
        self.assertEqual(pay_135["overtime_minutes"], 0)


class TestKyujitsuShukkinTaxaForecastMensal(unittest.TestCase):
    """Valida kyujitsu_rate_mode em compute_monthly_forecast — inclusive
    o cenário de mês misto (domingo + 休日出勤) que exercita a separação
    de _rate_legal/_rate_kyujitsu (bug real evitado na implementação)."""

    def test_default_1_35_preserva_comportamento_antigo(self):
        # Dia 2/jun/2026 é folga real (não domingo) no ciclo 4x2 padrão
        # — mesmo dia já usado em TestFeriadoEDomingo.
        r_default = base_forecast(day_overrides={
            "2": {"status": "normal", "start": "20:35",
                  "end": "08:35", "break_min": 65},
        })
        r_explicito = base_forecast(day_overrides={
            "2": {"status": "normal", "start": "20:35",
                  "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="1.35")
        self.assertEqual(r_default["holiday_pay"], r_explicito["holiday_pay"])
        self.assertGreater(r_default["holiday_pay"], 0)

    def test_1_25_reduz_o_holiday_pay_do_mes(self):
        r_135 = base_forecast(day_overrides={
            "2": {"status": "normal", "start": "20:35",
                  "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="1.35")
        r_125 = base_forecast(day_overrides={
            "2": {"status": "normal", "start": "20:35",
                  "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="1.25")
        self.assertLess(r_125["holiday_pay"], r_135["holiday_pay"])
        self.assertGreater(r_125["holiday_pay"], 0)

    def test_normal_zera_holiday_pay_e_soma_em_base_extra(self):
        r_normal = base_forecast(day_overrides={
            "2": {"status": "normal", "start": "20:35",
                  "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="normal")
        r_sem_registro = base_forecast(day_overrides={})
        self.assertEqual(r_normal["holiday_pay"], 0)
        self.assertEqual(r_normal["days_holiday"], 0)
        self.assertGreater(r_normal["days_normal"], r_sem_registro["days_normal"])
        # Bruto ainda deve subir em relação a não ter trabalhado nada
        self.assertGreater(r_normal["gross"], r_sem_registro["gross"])

    def test_domingo_continua_1_35_independente_da_config_kyujitsu(self):
        r_135 = base_forecast(day_overrides={
            "14": {"status": "normal", "start": "20:35",
                   "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="1.35")
        r_125 = base_forecast(day_overrides={
            "14": {"status": "normal", "start": "20:35",
                   "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="1.25")
        r_normal = base_forecast(day_overrides={
            "14": {"status": "normal", "start": "20:35",
                   "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="normal")
        # Domingo (dia 14) NUNCA lê kyujitsu_rate_mode — sempre 1,35x
        self.assertEqual(r_135["legal_holiday_pay"], r_125["legal_holiday_pay"])
        self.assertEqual(r_135["legal_holiday_pay"], r_normal["legal_holiday_pay"])
        self.assertGreater(r_135["legal_holiday_pay"], 0)

    def test_status_legal_explicito_ignora_kyujitsu_rate_mode(self):
        # status="legal" marcado manualmente (não é domingo de verdade)
        # também deve ficar sempre em 1,35x, nunca ler kyujitsu_rate_mode.
        r_135 = base_forecast(day_overrides={
            "3": {"status": "legal", "start": "20:35",
                  "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="1.35")
        r_normal = base_forecast(day_overrides={
            "3": {"status": "legal", "start": "20:35",
                  "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="normal")
        self.assertEqual(r_135["legal_holiday_pay"], r_normal["legal_holiday_pay"])
        self.assertGreater(r_135["legal_holiday_pay"], 0)

    def test_mes_misto_domingo_e_kyujitsu_nao_diverge(self):
        # Cenário exato que exercita o bug real evitado na implementação:
        # domingo (dia 14, sempre 1,35x) E 休日出勤 (dia 2, configurado
        # 1,25x) no MESMO mês — com uma única _rate_holiday compartilhada
        # (arquitetura anterior à v2.56), o valor de UM dos dois sairia
        # errado, usando a taxa do último dia iterado pelo loop.
        r_misto = base_forecast(day_overrides={
            "2":  {"status": "normal", "start": "20:35",
                   "end": "08:35", "break_min": 65},
            "14": {"status": "normal", "start": "20:35",
                   "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="1.25")

        # Referências isoladas — cada categoria calculada sozinha no mês,
        # pra comparar exatamente com a parcela correspondente do misto.
        r_so_kyujitsu = base_forecast(day_overrides={
            "2": {"status": "normal", "start": "20:35",
                  "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="1.25")
        r_so_domingo = base_forecast(day_overrides={
            "14": {"status": "normal", "start": "20:35",
                   "end": "08:35", "break_min": 65},
        }, kyujitsu_rate_mode="1.25")

        self.assertEqual(r_misto["holiday_pay"], r_so_kyujitsu["holiday_pay"],
                          "休日出勤 (1,25x) não pode ser afetado por domingo coexistir no mês")
        self.assertEqual(r_misto["legal_holiday_pay"], r_so_domingo["legal_holiday_pay"],
                          "Domingo (1,35x) não pode ser afetado por 休日出勤 coexistir no mês")
        # E os dois têm que ser DIFERENTES entre si (taxas diferentes)
        self.assertNotEqual(
            r_misto["holiday_pay"] / max(r_misto.get("holiday_hours", 1) or 1, 0.0001),
            r_misto["legal_holiday_pay"] / max(r_misto.get("legal_hours", 1) or 1, 0.0001),
        )



class TestErasDeEscala(unittest.TestCase):
    """v2.61 — a escala nova só vale a partir da data; o passado não muda."""

    def _cfg(self, group, anchor=ANCHOR, ctype="4x2", agroup=None):
        return {"cycle_type": ctype, "group": group,
                "anchor_date": anchor.isoformat(), "anchor_group": agroup,
                "alt_monthly_rest_pattern": "5x2", "shift_anchor_date": None}

    def test_sem_eras_igual_ao_gerador_direto(self):
        cur = self._cfg("B")
        cycle, alt = generate_cycle_for_month(YEAR, MONTH, cur, [])
        self.assertEqual(cycle, generate_4x2_calendar(ANCHOR, YEAR, MONTH, "B", None))
        self.assertEqual(alt, {})

    def test_limite_da_data_e_exclusivo_na_era(self):
        era = dict(self._cfg("A"), until="2026-06-16")
        cur = self._cfg("B")
        self.assertIs(cycle_cfg_for_date(date(2026, 6, 15), cur, [era]), era)
        self.assertIs(cycle_cfg_for_date(date(2026, 6, 16), cur, [era]), cur)

    def test_mes_cortado_no_meio_usa_cada_escala_no_seu_periodo(self):
        era = dict(self._cfg("A"), until="2026-06-16")
        cur = self._cfg("B")
        cycle, _ = generate_cycle_for_month(YEAR, MONTH, cur, [era])
        velho = generate_4x2_calendar(ANCHOR, YEAR, MONTH, "A", None)
        novo = generate_4x2_calendar(ANCHOR, YEAR, MONTH, "B", None)
        for d in range(1, 16):
            self.assertEqual(cycle[d], velho[d], f"dia {d}")
        for d in range(16, 31):
            self.assertEqual(cycle[d], novo[d], f"dia {d}")

    def test_mes_anterior_a_data_fica_identico_ao_historico(self):
        antigo = base_forecast(group="A")
        era = dict(self._cfg("A"), until="2026-07-01")
        depois = base_forecast(group="C", anchor_date=date(2026, 3, 9),
                               cycle_eras=[era])
        self.assertEqual(antigo["gross"], depois["gross"])
        self.assertEqual(antigo["days_normal"], depois["days_normal"])

    def test_mes_depois_da_data_usa_so_a_escala_nova(self):
        era = dict(self._cfg("A"), until="2026-05-01")
        com_era = base_forecast(group="C", cycle_eras=[era])
        sem_era = base_forecast(group="C")
        self.assertEqual(com_era["gross"], sem_era["gross"])

    def test_varias_eras_em_ordem_qualquer(self):
        e1 = dict(self._cfg("A"), until="2026-03-01")
        e2 = dict(self._cfg("B"), until="2026-06-01")
        cur = self._cfg("C")
        eras = [e2, e1]
        self.assertIs(cycle_cfg_for_date(date(2026, 2, 10), cur, eras), e1)
        self.assertIs(cycle_cfg_for_date(date(2026, 4, 10), cur, eras), e2)
        self.assertIs(cycle_cfg_for_date(date(2026, 6, 1), cur, eras), cur)

    def test_era_invalida_e_ignorada(self):
        cur = self._cfg("B")
        lixo = dict(self._cfg("A"), until="nao-e-data")
        self.assertIs(cycle_cfg_for_date(date(2026, 1, 1), cur, [lixo]), cur)

    def test_turno_alternado_so_nos_dias_da_era_alternada(self):
        era = dict(self._cfg("B", ctype="alternating"), until="2026-06-16")
        cur = self._cfg("B")
        _, alt = generate_cycle_for_month(YEAR, MONTH, cur, [era])
        self.assertTrue(alt)
        self.assertTrue(all(d < 16 for d in alt))

    def test_cfg_from_settings_pega_so_campos_de_escala(self):
        cfg = cycle_cfg_from_settings({"group": "A", "jikyuu": 1500, "anchor_date": "2026-01-05"})
        self.assertEqual(cfg["group"], "A")
        self.assertNotIn("jikyuu", cfg)

# ─────────────────────────────────────────────
#  BACKUP DO USUÁRIO — exportar / importar (Fase 3, v2.62.0)
#  Dados 100% FICTÍCIOS (estruturais): mesma forma do que a 2.61.1 grava,
#  nenhum dado real de usuário.
# ─────────────────────────────────────────────

def _carregar_default_settings():
    """Lê o DEFAULT_SETTINGS REAL do main.py (não uma cópia dos testes)."""
    with open("main.py", encoding="utf-8") as f:
        src = f.read()
    ini = src.index("\nDEFAULT_SETTINGS = {")
    fim = src.index("\n}\n", ini) + 3
    ns = {"date": date}
    exec(src[ini:fim], ns)
    return ns["DEFAULT_SETTINGS"]


DEFAULTS_BACKUP = _carregar_default_settings()


def _estado_2_61_1():
    """Estado realista de um aparelho na 2.61.1, com PIN ativo."""
    settings = {
        **DEFAULTS_BACKUP,
        "jikyuu": 1590, "group": "A", "anchor_date": "2026-01-05",
        "anchor_group": "A", "cycle_type": "4x2", "cycle_type_confirmed": True,
        "cycle_eras": [{"until": "2026-03-01", "cycle_type": "4x2", "group": "B",
                        "anchor_date": "2025-06-02", "anchor_group": None,
                        "alt_monthly_rest_pattern": "5x2", "shift_anchor_date": None}],
        "fixed_monthly_bonus": 12000, "monthly_allowance": 5000,
        "hire_date": "2021-04-01", "round_mode": "truncate", "wage_round_mode": "up",
        # credenciais e consentimento DESTE aparelho
        "pin_enabled": True, "pin_salt": "SAL-FICTICIO", "pin_hash": "HASH-FICTICIO-SEGREDO",
        "pin_recovery_method": "code", "pin_recovery_salt": "SAL2-FICTICIO",
        "pin_recovery_hash": "HASH2-FICTICIO-SEGREDO",
        "disclaimer_accepted": True, "disclaimer_accepted_at": "2026-01-02T09:00:00",
    }
    entrada = lambda mes, bruto: {
        "month": mes, "gross": bruto, "deductions": 52000, "net": bruto - 52000,
        "dias_uteis": 20, "dias_kyujitsu": 2, "dias_hokyu": 0, "dias_falta": 1,
        "dias_yukyu": 1, "dias_tokyu": 0, "dias_chikoku": 0, "dias_kyugyo": 0,
        "h_shonai": 150.5, "h_shogai": 12.0, "h_hochgai": 0, "h_shinya": 40.5,
        "h_kyushu": 8.0, "h_hokyu": 0, "h_60": 0, "h_yukyu": 8.0, "h_jitsuro": 160.5,
        "h_kojo": 0, "kihon": 238500, "shonai_k": 0, "shogai_k": 21000, "zangyo": 21000,
        "yakin": 15000, "kyushutsu": 9000, "kanri": 0, "gijutsu": 0, "leader": 0,
        "seisan": 0, "hosho": 0, "tsukkin": 12000, "ta_teate": 0, "ikkin": 0,
        "teate_60": 0, "kenpo": 14000, "kaigo": 0, "nenkin": 25000, "koyo": 1800,
        "shotoku": 6000, "jumin": 5200, "ta_kojo": 0,
        "jikyuu_effective": 1590, "fixed_monthly_bonus_effective": 12000,
        "monthly_allowance_effective": 5000,
    }
    history = [entrada("2026-04", 330000), entrada("2026-05", 342500)]
    overrides = {
        "2026-06": {
            "3": {"status": "absent"},
            "5": {"status": "yukyu"},
            "8": {"status": "normal", "start": "20:35", "end": "09:35",
                  "break_min": 65, "abono": 3000, "extra_minutes": 30},
            "14": {"status": "early", "end": "04:00"},
            "21": {"status": "holiday", "yukyu_on_holiday": False},
            "28": {"status": "legal", "start": "20:35", "end": "08:35"},
        },
        "2026-05": {"12": {"status": "absent"}},
    }
    return {
        "settings": settings, "history": history, "overrides": overrides,
        "holidays": {}, "holidays_corp": {"2026-06": [12, 13], "2026-08": [13]},
    }


def _exportar(e, quando="2026-12-07T10:00:00", versao="2.61.1"):
    return backup_exportar(e["settings"], e["history"], e["overrides"],
                           e["holidays"], e["holidays_corp"], quando, versao)


def _forecast_do_estado(settings, overrides, holidays_corp):
    """Previsão do mês 2026-06 a partir de settings/overrides, como o app faz."""
    s = settings
    return compute_monthly_forecast(
        year=2026, month=6, jikyuu=int(s["jikyuu"]),
        anchor_date=date.fromisoformat(s["anchor_date"]), group=s["group"],
        holiday_days=[], day_overrides=overrides.get("2026-06", {}),
        odd_month_bonus=int(s["odd_bonus"]), extra_bonus=int(s["extra_bonus"]),
        deduction_mode="fixed", fixed_deduction=int(s["fixed_deduction"]),
        history_avg_deduction=0, block=int(s["block"]),
        shift_type_cfg=s["shift_type"], cfg_start=s["shift_start"],
        cfg_end=s["shift_end"], cfg_break=int(s["shift_break"]), cfg_ot=s["shift_ot"],
        corp_holiday_days=holidays_corp.get("2026-06", []),
        cycle_type=s["cycle_type"], anchor_group=s["anchor_group"],
        fixed_monthly_bonus=int(s["fixed_monthly_bonus"]),
        monthly_allowance=int(s["monthly_allowance"]),
        round_mode=s["round_mode"], wage_round_mode=s["wage_round_mode"],
        use_leader_addon=s["use_leader_addon"],
        leader_addon_hours=s["leader_addon_hours"],
        cycle_eras=s["cycle_eras"], kyujitsu_rate_mode=s["kyujitsu_rate_mode"],
    )


class TestBackupExportar(unittest.TestCase):

    def test_formato_do_arquivo(self):
        obj = json.loads(_exportar(_estado_2_61_1()))
        self.assertEqual(obj["app"], "onion-payroll")
        self.assertEqual(obj["schema"], 1)
        self.assertEqual(obj["exported_at"], "2026-12-07T10:00:00")
        for chave in ("settings", "history", "overrides", "holidays", "holidays_corp"):
            self.assertIn(chave, obj)

    def test_nunca_inclui_pin_nem_recuperacao(self):
        """Decisão definitiva do Kame (plano §11.3)."""
        texto = _exportar(_estado_2_61_1())
        obj = json.loads(texto)
        for campo in ("pin_enabled", "pin_salt", "pin_hash", "pin_recovery_method",
                      "pin_recovery_salt", "pin_recovery_hash"):
            self.assertNotIn(campo, obj["settings"])
        self.assertNotIn("SEGREDO", texto)
        self.assertNotIn("SAL-FICTICIO", texto)

    def test_nao_inclui_aceite_legal_do_aparelho(self):
        obj = json.loads(_exportar(_estado_2_61_1()))
        self.assertNotIn("disclaimer_accepted", obj["settings"])
        self.assertNotIn("disclaimer_accepted_at", obj["settings"])

    def test_exportar_nao_altera_o_estado_original(self):
        e = _estado_2_61_1()
        antes = copy.deepcopy(e)
        _exportar(e)
        self.assertEqual(e, antes)
        self.assertIn("pin_hash", e["settings"])

    def test_exporta_dados_de_usuario_sem_perda(self):
        e = _estado_2_61_1()
        obj = json.loads(_exportar(e))
        self.assertEqual(obj["history"], e["history"])
        self.assertEqual(obj["overrides"], e["overrides"])
        self.assertEqual(obj["holidays_corp"], e["holidays_corp"])
        self.assertEqual(obj["settings"]["cycle_eras"], e["settings"]["cycle_eras"])


class TestBackupRoundTrip(unittest.TestCase):

    def _importar(self, e, settings_do_aparelho):
        ok, erros, dados, resumo = backup_validar(_exportar(e), DEFAULTS_BACKUP)
        self.assertTrue(ok, erros)
        return backup_montar_estado(dados, settings_do_aparelho, DEFAULTS_BACKUP), resumo

    def test_round_trip_no_mesmo_aparelho_reproduz_tudo(self):
        e = _estado_2_61_1()
        novo, _ = self._importar(e, e["settings"])
        self.assertEqual(novo["settings"], e["settings"])
        self.assertEqual(novo["history"], e["history"])
        self.assertEqual(novo["overrides"], e["overrides"])
        self.assertEqual(novo["holidays_corp"], e["holidays_corp"])

    def test_round_trip_em_aparelho_novo_traz_os_dados_sem_o_pin(self):
        e = _estado_2_61_1()
        aparelho_novo = {**DEFAULTS_BACKUP, "disclaimer_accepted": True,
                         "disclaimer_accepted_at": "2026-12-07T11:00:00"}
        novo, _ = self._importar(e, aparelho_novo)
        esperado = {k: v for k, v in e["settings"].items()
                    if k not in BACKUP_CAMPOS_LOCAIS}
        for k, v in esperado.items():
            self.assertEqual(novo["settings"][k], v, k)
        self.assertEqual(novo["history"], e["history"])
        self.assertEqual(novo["overrides"], e["overrides"])
        self.assertFalse(novo["settings"]["pin_enabled"])
        self.assertNotIn("pin_hash", novo["settings"])
        self.assertNotIn("pin_salt", novo["settings"])
        self.assertTrue(novo["settings"]["disclaimer_accepted"])
        self.assertEqual(novo["settings"]["disclaimer_accepted_at"], "2026-12-07T11:00:00")

    def test_import_preserva_o_pin_do_aparelho_de_destino(self):
        e = _estado_2_61_1()
        destino = {**DEFAULTS_BACKUP, "pin_enabled": True, "pin_salt": "OUTRO",
                   "pin_hash": "HASH-DESTINO", "disclaimer_accepted": True}
        novo, _ = self._importar(e, destino)
        self.assertTrue(novo["settings"]["pin_enabled"])
        self.assertEqual(novo["settings"]["pin_hash"], "HASH-DESTINO")
        self.assertEqual(novo["settings"]["pin_salt"], "OUTRO")

    def test_calculo_do_mes_confere_yen_a_yen_apos_restaurar(self):
        """Teste de upgrade (plano §0.1.3), parte do cálculo: o mês calculado
        com os dados restaurados é IDÊNTICO ao calculado antes do backup."""
        e = _estado_2_61_1()
        antes = _forecast_do_estado(e["settings"], e["overrides"], e["holidays_corp"])
        novo, _ = self._importar(e, {**DEFAULTS_BACKUP, "disclaimer_accepted": True})
        depois = _forecast_do_estado(novo["settings"], novo["overrides"], novo["holidays_corp"])
        self.assertEqual(antes, depois)
        self.assertGreater(antes["gross"], 0)

    def test_resumo_conta_os_dados(self):
        _, resumo = self._importar(_estado_2_61_1(), {})
        self.assertEqual(resumo["meses_historico"], 2)
        self.assertEqual(resumo["dias_ajustados"], 7)
        self.assertEqual(resumo["feriados_corp"], 3)
        self.assertEqual(resumo["exported_at"], "2026-12-07T10:00:00")
        self.assertEqual(resumo["app_version"], "2.61.1")
        self.assertFalse(resumo["tinha_credenciais"])

    def test_migracao_do_ciclo_confirmado_como_no_boot(self):
        e = _estado_2_61_1()
        del e["settings"]["cycle_type_confirmed"]
        novo, _ = self._importar(e, {})
        self.assertTrue(novo["settings"]["cycle_type_confirmed"])

    def test_backup_antigo_sem_campos_novos_completa_com_padroes(self):
        e = _estado_2_61_1()
        for k in ("cycle_eras", "kyujitsu_rate_mode", "wage_round_mode"):
            del e["settings"][k]
        novo, _ = self._importar(e, {})
        self.assertEqual(novo["settings"]["cycle_eras"], DEFAULTS_BACKUP["cycle_eras"])
        self.assertEqual(novo["settings"]["kyujitsu_rate_mode"], DEFAULTS_BACKUP["kyujitsu_rate_mode"])

    def test_feriados_legados_vao_e_voltam(self):
        e = _estado_2_61_1()
        e["holidays"] = {"2026-06": [1, 2]}
        novo, _ = self._importar(e, {})
        self.assertEqual(novo["holidays"], {"2026-06": [1, 2]})

    def test_campos_extras_desconhecidos_sao_preservados(self):
        e = _estado_2_61_1()
        e["settings"]["campo_de_versao_antiga"] = "x"
        novo, _ = self._importar(e, {})
        self.assertEqual(novo["settings"]["campo_de_versao_antiga"], "x")


class TestBackupImportarInvalido(unittest.TestCase):
    """Import inválido recusa e NÃO devolve dados (logo, nada é gravado)."""

    def _recusa(self, texto):
        ok, erros, dados, resumo = backup_validar(texto, DEFAULTS_BACKUP)
        self.assertFalse(ok, f"deveria recusar: {str(texto)[:60]!r}")
        self.assertTrue(erros)
        self.assertIsNone(dados)
        self.assertIsNone(resumo)

    def _alterado(self, mutar):
        obj = json.loads(_exportar(_estado_2_61_1()))
        mutar(obj)
        return json.dumps(obj, ensure_ascii=False)

    def test_vazio_e_lixo(self):
        for t in ("", "   \n", None, 123, "texto qualquer", "{", "[]", "null", "42", '"x"'):
            self._recusa(t)

    def test_arquivo_truncado_em_qualquer_ponto_e_recusado(self):
        texto = _exportar(_estado_2_61_1())
        for corte in range(1, len(texto), max(1, len(texto) // 60)):
            self._recusa(texto[:corte])

    def test_app_ou_schema_errado(self):
        self._recusa(self._alterado(lambda o: o.update(app="outro-app")))
        self._recusa(self._alterado(lambda o: o.pop("app")))
        self._recusa(self._alterado(lambda o: o.update(schema=2)))
        self._recusa(self._alterado(lambda o: o.update(schema=0)))
        self._recusa(self._alterado(lambda o: o.update(schema="1")))
        self._recusa(self._alterado(lambda o: o.update(schema=True)))
        self._recusa(self._alterado(lambda o: o.pop("schema")))

    def test_secao_ausente_ou_com_forma_errada(self):
        for sec in ("settings", "history", "overrides"):
            self._recusa(self._alterado(lambda o, s=sec: o.pop(s)))
        self._recusa(self._alterado(lambda o: o.update(settings=[])))
        self._recusa(self._alterado(lambda o: o.update(history={})))
        self._recusa(self._alterado(lambda o: o.update(overrides=[])))
        self._recusa(self._alterado(lambda o: o.update(holidays_corp=[])))
        self._recusa(self._alterado(lambda o: o.update(holidays=5)))

    def test_history_com_item_invalido(self):
        self._recusa(self._alterado(lambda o: o["history"].append("lixo")))
        self._recusa(self._alterado(lambda o: o["history"][0].update(month="2026-13")))
        self._recusa(self._alterado(lambda o: o["history"][0].update(month="26-05")))
        self._recusa(self._alterado(lambda o: o["history"][0].pop("month")))
        self._recusa(self._alterado(lambda o: o["history"][0].update(gross=[1, 2])))
        self._recusa(self._alterado(lambda o: o["history"][0].update(gross={"a": 1})))

    def test_overrides_com_forma_invalida(self):
        self._recusa(self._alterado(lambda o: o["overrides"].update({"2026-13": {}})))
        self._recusa(self._alterado(lambda o: o["overrides"]["2026-06"].update({"32": {}})))
        self._recusa(self._alterado(lambda o: o["overrides"]["2026-06"].update({"x": {}})))
        self._recusa(self._alterado(lambda o: o["overrides"]["2026-06"].update({"4": "absent"})))
        self._recusa(self._alterado(lambda o: o["overrides"]["2026-06"]["3"].update(status=7)))

    def test_feriados_com_dias_invalidos(self):
        self._recusa(self._alterado(lambda o: o["holidays_corp"].update({"2026-06": [32]})))
        self._recusa(self._alterado(lambda o: o["holidays_corp"].update({"2026-06": ["12"]})))
        self._recusa(self._alterado(lambda o: o["holidays_corp"].update({"2026-06": [True]})))
        self._recusa(self._alterado(lambda o: o["holidays_corp"].update({"junho": [1]})))

    def test_settings_com_tipo_errado_que_poderia_travar_o_app(self):
        self._recusa(self._alterado(lambda o: o["settings"].update(jikyuu="mil e quinhentos")))
        self._recusa(self._alterado(lambda o: o["settings"].update(jikyuu=True)))
        self._recusa(self._alterado(lambda o: o["settings"].update(cycle_eras="x")))
        self._recusa(self._alterado(lambda o: o["settings"].update(use_leader_addon="sim")))
        self._recusa(self._alterado(lambda o: o["settings"].update(group=5)))

    def test_texto_gigante_e_recusado(self):
        self._recusa("{" + " " * 6_000_000 + "}")

    def test_recusar_nao_altera_nada(self):
        e = _estado_2_61_1()
        antes = copy.deepcopy(e)
        backup_validar(_exportar(e)[:-20], DEFAULTS_BACKUP)
        self.assertEqual(e, antes)


class TestBackupSeguranca(unittest.TestCase):

    def test_credencial_injetada_no_arquivo_e_ignorada(self):
        """Um arquivo adulterado com pin_hash/pin_enabled não cria PIN."""
        obj = json.loads(_exportar(_estado_2_61_1()))
        obj["settings"].update(pin_enabled=True, pin_hash="INJETADO", pin_salt="X",
                               disclaimer_accepted=True,
                               disclaimer_accepted_at="1999-01-01")
        ok, erros, dados, resumo = backup_validar(json.dumps(obj), DEFAULTS_BACKUP)
        self.assertTrue(ok, erros)
        self.assertTrue(resumo["tinha_credenciais"])
        self.assertNotIn("pin_hash", dados["settings"])
        self.assertNotIn("pin_enabled", dados["settings"])
        destino = {**DEFAULTS_BACKUP, "disclaimer_accepted": False}
        novo = backup_montar_estado(dados, destino, DEFAULTS_BACKUP)
        self.assertFalse(novo["settings"]["pin_enabled"])
        self.assertNotIn("pin_hash", novo["settings"])
        self.assertFalse(novo["settings"]["disclaimer_accepted"])
        self.assertNotEqual(novo["settings"]["disclaimer_accepted_at"], "1999-01-01")

    def test_montar_estado_nao_inventa_campos_de_credencial(self):
        ok, _, dados, _ = backup_validar(_exportar(_estado_2_61_1()), DEFAULTS_BACKUP)
        novo = backup_montar_estado(dados, {}, DEFAULTS_BACKUP)
        for campo in ("pin_salt", "pin_hash", "pin_recovery_method",
                      "pin_recovery_salt", "pin_recovery_hash"):
            self.assertNotIn(campo, novo["settings"])

    def test_montar_estado_nao_altera_os_dados_validados(self):
        ok, _, dados, _ = backup_validar(_exportar(_estado_2_61_1()), DEFAULTS_BACKUP)
        antes = copy.deepcopy(dados)
        backup_montar_estado(dados, {"pin_hash": "X"}, DEFAULTS_BACKUP)
        self.assertEqual(dados, antes)


# ─────────────────────────────────────────────
#  PIN / RECUPERAÇÃO — PBKDF2 (Fase 7, v2.63.0)
#  Dados 100% FICTÍCIOS. O hash "antigo" é gerado pelo hash_pin atual.
# ─────────────────────────────────────────────

import hashlib
from unittest import mock

hash_pin = FUNCS["hash_pin"]
hash_pin_pbkdf2 = FUNCS["hash_pin_pbkdf2"]
_pbkdf2_puro = FUNCS["_pbkdf2_sha256_puro"]
verificar_credencial = FUNCS["verificar_credencial"]
pin_verificar = FUNCS["pin_verificar"]
pin_definir = FUNCS["pin_definir"]
pin_remover = FUNCS["pin_remover"]
pin_migrar_se_preciso = FUNCS["pin_migrar_se_preciso"]
recuperacao_verificar = FUNCS["recuperacao_verificar"]
recuperacao_definir = FUNCS["recuperacao_definir"]
recuperacao_migrar_se_preciso = FUNCS["recuperacao_migrar_se_preciso"]
PIN_ITER = FUNCS["PIN_PBKDF2_ITERACOES"]


def _settings_antigo():
    """Aparelho da 2.62.0: PIN e código de recuperação em SHA-256 (sem pin_algo)."""
    return {
        **DEFAULTS_BACKUP,
        "jikyuu": 1590, "group": "A",
        "pin_enabled": True,
        "pin_salt": "sal-fake-1", "pin_hash": hash_pin("4821", "sal-fake-1"),
        "pin_recovery_method": "code",
        "pin_recovery_salt": "sal-fake-2", "pin_recovery_hash": hash_pin("12345678", "sal-fake-2"),
    }


class TestPbkdf2Primitiva(unittest.TestCase):
    def test_vetor_rfc7914_primeiros_32_bytes(self):
        """PBKDF2-HMAC-SHA256, P="passwd", S="salt", c=1 (RFC 7914 §11)."""
        esperado = "55ac046e56e3089fec1691c22544b605f94185216dde0465e68b9d57c20dacbc"
        self.assertEqual(_pbkdf2_puro(b"passwd", b"salt", 1).hex(), esperado)
        self.assertEqual(hash_pin_pbkdf2("passwd", "salt", 1), esperado)

    def test_implementacao_pura_igual_a_hashlib(self):
        for senha, sal, n in (("4821", "abc", 1), ("0000", "x" * 32, 2), ("12345678", "s", 5000)):
            with self.subTest(n=n):
                self.assertEqual(_pbkdf2_puro(senha.encode(), sal.encode(), n),
                                 hashlib.pbkdf2_hmac("sha256", senha.encode(), sal.encode(), n))

    def test_fallback_sem_pbkdf2_hmac_da_hashlib_da_o_mesmo_hash(self):
        normal = hash_pin_pbkdf2("4821", "sal", 3000)
        with mock.patch.object(hashlib, "pbkdf2_hmac", None):
            self.assertEqual(hash_pin_pbkdf2("4821", "sal", 3000), normal)

    def test_hash_depende_de_pin_salt_e_iteracoes(self):
        base = hash_pin_pbkdf2("4821", "sal", 1000)
        self.assertNotEqual(base, hash_pin_pbkdf2("4822", "sal", 1000))
        self.assertNotEqual(base, hash_pin_pbkdf2("4821", "sal2", 1000))
        self.assertNotEqual(base, hash_pin_pbkdf2("4821", "sal", 1001))
        self.assertNotEqual(base, hash_pin("4821", "sal"))

    def test_verificar_credencial_nunca_levanta_e_rejeita_entradas_ruins(self):
        h = hash_pin_pbkdf2("4821", "sal", 1000)
        ruins = [
            ("4821", "sal", "", "pbkdf2", 1000),          # hash vazio
            ("4821", None, h, "pbkdf2", 1000),            # salt ausente
            ("4821", "sal", None, "pbkdf2", 1000),
            ("4821", "sal", h, "pbkdf2", None),           # iterações ausentes
            ("4821", "sal", h, "pbkdf2", 0),
            ("4821", "sal", h, "pbkdf2", -5),
            ("4821", "sal", h, "pbkdf2", "1000"),
            ("4821", "sal", h, "pbkdf2", True),
            ("4821", "sal", h, "pbkdf2", 10 ** 12),       # teto anti-travamento
            ("4821", "sal", h, "argon2", 1000),           # algoritmo desconhecido
        ]
        for args in ruins:
            with self.subTest(args=args):
                self.assertFalse(verificar_credencial(*args))
        self.assertTrue(verificar_credencial("4821", "sal", h, "pbkdf2", 1000))


class TestPinMigracaoSilenciosa(unittest.TestCase):
    def test_hash_antigo_ainda_verifica_e_errado_nao(self):
        st = _settings_antigo()
        self.assertTrue(pin_verificar(st, "4821"))
        self.assertFalse(pin_verificar(st, "4822"))
        self.assertFalse(pin_verificar(st, ""))

    def test_pin_certo_migra_para_pbkdf2_mantendo_salt_e_resto(self):
        st = _settings_antigo()
        antes = copy.deepcopy(st)
        self.assertTrue(pin_verificar(st, "4821"))
        self.assertTrue(pin_migrar_se_preciso(st, "4821"))
        self.assertEqual(st["pin_algo"], "pbkdf2")
        self.assertEqual(st["pin_iter"], PIN_ITER)
        self.assertEqual(st["pin_salt"], antes["pin_salt"])          # reaproveita o salt
        self.assertNotEqual(st["pin_hash"], antes["pin_hash"])
        self.assertEqual(st["pin_hash"], hash_pin_pbkdf2("4821", "sal-fake-1", PIN_ITER))
        # nenhum OUTRO campo foi tocado (nem a recuperação)
        mudaram = {k for k in set(st) | set(antes) if st.get(k) != antes.get(k)}
        self.assertEqual(mudaram, {"pin_hash", "pin_algo", "pin_iter"})

    def test_depois_de_migrar_o_pin_continua_valendo_no_formato_novo(self):
        st = _settings_antigo()
        pin_migrar_se_preciso(st, "4821")
        self.assertTrue(pin_verificar(st, "4821"))
        self.assertFalse(pin_verificar(st, "4822"))

    def test_migrar_duas_vezes_nao_regrava(self):
        st = _settings_antigo()
        self.assertTrue(pin_migrar_se_preciso(st, "4821"))
        antes = copy.deepcopy(st)
        self.assertFalse(pin_migrar_se_preciso(st, "4821"))
        self.assertEqual(st, antes)

    def test_pin_errado_nao_altera_nada(self):
        st = _settings_antigo()
        antes = copy.deepcopy(st)
        self.assertFalse(pin_verificar(st, "0000"))
        self.assertEqual(st, antes)

    def test_migracao_nao_exige_recriar_o_pin_nem_a_recuperacao(self):
        st = _settings_antigo()
        pin_migrar_se_preciso(st, "4821")
        # a recuperação continua no formato antigo e continua funcionando
        self.assertNotIn("pin_recovery_algo", st)
        self.assertTrue(recuperacao_verificar(st, "12345678"))


class TestRecuperacaoMigracao(unittest.TestCase):
    def test_codigo_antigo_verifica_migra_e_passa_a_verificar_no_novo(self):
        st = _settings_antigo()
        antes = copy.deepcopy(st)
        self.assertTrue(recuperacao_verificar(st, "12345678"))
        self.assertFalse(recuperacao_verificar(st, "87654321"))
        self.assertTrue(recuperacao_migrar_se_preciso(st, "12345678"))
        self.assertEqual(st["pin_recovery_algo"], "pbkdf2")
        self.assertEqual(st["pin_recovery_iter"], PIN_ITER)
        self.assertEqual(st["pin_recovery_salt"], antes["pin_recovery_salt"])
        self.assertTrue(recuperacao_verificar(st, "12345678"))
        self.assertFalse(recuperacao_verificar(st, "87654321"))
        mudaram = {k for k in set(st) | set(antes) if st.get(k) != antes.get(k)}
        self.assertEqual(mudaram, {"pin_recovery_hash", "pin_recovery_algo", "pin_recovery_iter"})
        self.assertFalse(recuperacao_migrar_se_preciso(st, "12345678"))


class TestPinNovoEDesativar(unittest.TestCase):
    def test_pin_novo_ja_nasce_em_pbkdf2(self):
        st = {**DEFAULTS_BACKUP}
        pin_definir(st, "7359", "salt-novo")
        self.assertEqual((st["pin_algo"], st["pin_iter"], st["pin_salt"]), ("pbkdf2", PIN_ITER, "salt-novo"))
        self.assertTrue(pin_verificar(st, "7359"))
        self.assertFalse(pin_verificar(st, "7358"))
        self.assertNotEqual(st["pin_hash"], hash_pin("7359", "salt-novo"))

    def test_codigo_de_recuperacao_novo_ja_nasce_em_pbkdf2(self):
        st = {**DEFAULTS_BACKUP}
        recuperacao_definir(st, "11223344", "salt-rec")
        self.assertTrue(recuperacao_verificar(st, "11223344"))
        self.assertFalse(recuperacao_verificar(st, "11223345"))
        self.assertEqual(st["pin_recovery_algo"], "pbkdf2")

    def test_remover_pin_limpa_os_campos_incluindo_algo_e_iter(self):
        st = _settings_antigo()
        pin_migrar_se_preciso(st, "4821")
        pin_remover(st)
        for k in ("pin_hash", "pin_salt", "pin_algo", "pin_iter"):
            self.assertNotIn(k, st)
        self.assertEqual(st["jikyuu"], 1590)       # o resto fica


class TestPinFioNaInterface(unittest.TestCase):
    """O main.py e a aba Config só podem usar as funções novas, nunca o hash antigo."""

    def test_nenhum_fluxo_usa_hash_pin_direto(self):
        for arq in ("main.py", "tab_config.py"):
            with open(arq, encoding="utf-8") as f:
                src = f.read()
            with self.subTest(arquivo=arq):
                self.assertNotIn("hash_pin(", src)

    def test_campos_novos_do_pin_nunca_entram_no_backup(self):
        for campo in ("pin_algo", "pin_iter", "pin_recovery_algo", "pin_recovery_iter"):
            self.assertIn(campo, BACKUP_CAMPOS_LOCAIS)
        st = _settings_antigo()
        pin_migrar_se_preciso(st, "4821")
        recuperacao_migrar_se_preciso(st, "12345678")
        e = _estado_2_61_1()
        texto = backup_exportar(st, e["history"], e["overrides"], {}, e["holidays_corp"],
                                "2026-12-07T00:00:00", "2.63.0")
        exportado = json.loads(texto)["settings"]
        for campo in ("pin_enabled", "pin_salt", "pin_hash", "pin_algo", "pin_iter",
                      "pin_recovery_salt", "pin_recovery_hash",
                      "pin_recovery_algo", "pin_recovery_iter"):
            self.assertNotIn(campo, exportado)


# ─────────────────────────────────────────────
#  AVISO LEGAL COM VERSÃO + CONSENTIMENTO DO ANALYTICS (Fase 8, v2.64.0)
# ─────────────────────────────────────────────

disclaimer_vigente = FUNCS["disclaimer_vigente"]
DISCLAIMER_VERSAO = FUNCS["DISCLAIMER_VERSAO"]


class TestDisclaimerVigente(unittest.TestCase):
    def test_sem_aceite_nao_vale(self):
        self.assertFalse(disclaimer_vigente({}))
        self.assertFalse(disclaimer_vigente({"disclaimer_accepted": False}))
        self.assertFalse(disclaimer_vigente({"disclaimer_accepted": False, "disclaimer_version": 2}))

    def test_aceite_antigo_sem_versao_nao_cobre_o_analytics(self):
        """Quem aceitou antes da Fase 8 vê o aviso novo uma vez (mudança de termos)."""
        self.assertFalse(disclaimer_vigente({"disclaimer_accepted": True}))
        self.assertFalse(disclaimer_vigente({"disclaimer_accepted": True, "disclaimer_version": 1}))

    def test_aceite_na_versao_atual_vale(self):
        self.assertTrue(disclaimer_vigente({"disclaimer_accepted": True,
                                            "disclaimer_version": DISCLAIMER_VERSAO}))
        self.assertTrue(disclaimer_vigente({"disclaimer_accepted": True,
                                            "disclaimer_version": DISCLAIMER_VERSAO + 1}))

    def test_versao_invalida_nunca_vale(self):
        for v in (None, "2", 2.0, True, [2], {}):
            with self.subTest(v=v):
                self.assertFalse(disclaimer_vigente({"disclaimer_accepted": True,
                                                      "disclaimer_version": v}))

    def test_versao_do_aviso_e_do_consentimento_andam_juntas(self):
        self.assertEqual(FUNCS["GA_CONSENT_VALOR"], f"v{DISCLAIMER_VERSAO}")


class TestBackupNaoLevaOAceite(unittest.TestCase):
    def test_disclaimer_version_e_campo_local_e_nunca_exportado(self):
        self.assertIn("disclaimer_version", BACKUP_CAMPOS_LOCAIS)
        st = {**DEFAULTS_BACKUP, "disclaimer_accepted": True, "disclaimer_version": 2}
        e = _estado_2_61_1()
        texto = backup_exportar(st, e["history"], e["overrides"], {}, e["holidays_corp"],
                                "2026-12-07T00:00:00", "2.64.0")
        self.assertNotIn("disclaimer_version", json.loads(texto)["settings"])

    def test_importar_backup_nao_concede_nem_remove_o_aceite_do_aparelho(self):
        ok, _, dados, _ = backup_validar(_exportar(_estado_2_61_1()), DEFAULTS_BACKUP)
        destino = {**DEFAULTS_BACKUP, "disclaimer_accepted": True, "disclaimer_version": 2}
        novo = backup_montar_estado(dados, destino, DEFAULTS_BACKUP)
        self.assertEqual(novo["settings"]["disclaimer_version"], 2)
        sem_aceite = backup_montar_estado(dados, {**DEFAULTS_BACKUP}, DEFAULTS_BACKUP)
        self.assertNotIn("disclaimer_version", sem_aceite["settings"])
        self.assertFalse(disclaimer_vigente(sem_aceite["settings"]))


# ---------------------------------------------------------------------------
# Fase 9 — montagem do site na CI (tools/montar_site.py, tools/comparar_site.py)
# ---------------------------------------------------------------------------
def _carregar_ferramenta(nome):
    spec = importlib.util.spec_from_file_location(nome, os.path.join("tools", nome + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


_MS = _carregar_ferramenta("montar_site")
_CS = _carregar_ferramenta("comparar_site")

_INDEX_FLET = (
    '<!DOCTYPE html><html><head>\r\n  <base href="/onion-payroll/">\r\n'
    '  <meta name="theme-color" content="#0175C2">\r\n'
    '  <meta name="viewport" content="width=device-width, initial-scale=1.0, '
    'maximum-scale=1.0, user-scalable=no">\r\n  <title>Onion Payroll</title>\r\n'
    '</head>\r\n<body>\r\n  <script src="flutter_bootstrap.js" async></script>\r\n</body></html>'
)


def _ler_site(nome):
    with open(os.path.join("site", nome), encoding="utf-8") as f:
        return f.read()


def _site_falso(destino, build_id="2612071500", main_extra=""):
    """Monta uma pasta com a cara do resultado de montar_site, sem rodar o Flet."""
    import zipfile
    os.makedirs(os.path.join(destino, "assets", "app"), exist_ok=True)
    os.makedirs(os.path.join(destino, "icons"), exist_ok=True)
    html = _MS.injetar_html(_INDEX_FLET.replace("\r\n", "\n"),
                            _ler_site("head_injection.html"), _ler_site("body_injection.html"))
    with open(os.path.join(destino, "index.html"), "w", encoding="utf-8", newline="") as f:
        f.write(html)
    for extra in _MS.EXTRAS + ["icons/Icon-192.png"]:
        with open(os.path.join(destino, extra), "wb") as f:
            f.write(b"x")
    with zipfile.ZipFile(os.path.join(destino, "assets", "app", "app.zip"), "w") as z:
        for mod in _MS.modulos_de_producao():
            texto = 'BUILD_ID       = "%s"   # x\n' % build_id if mod == "main.py" else "# " + mod + "\n"
            z.writestr(mod, texto + (main_extra if mod == "main.py" else ""))
    with open(os.path.join(destino, "version.json"), "w", encoding="utf-8") as f:
        json.dump({"version": "2.64.0"}, f)


class TestMontagemDoSiteBuildIdEModulos(unittest.TestCase):
    def test_build_id_e_gravado_uma_vez_so_na_copia(self):
        t = 'a = 1\nBUILD_ID       = "2601010101"   # antigo\nb = 2\n'
        novo = _MS.gravar_build_id(t, "2612071500")
        self.assertIn('BUILD_ID       = "2612071500"', novo)
        self.assertNotIn("2601010101", novo)
        self.assertTrue(novo.startswith("a = 1\n") and novo.endswith("b = 2\n"))

    def test_build_id_recusa_linha_ausente_duplicada_ou_id_invalido(self):
        with self.assertRaises(_MS.ErroMontagem):
            _MS.gravar_build_id("x = 1\n", "2612071500")
        dupla = 'BUILD_ID = "1"\nBUILD_ID = "2"\n'
        with self.assertRaises(_MS.ErroMontagem):
            _MS.gravar_build_id(dupla, "2612071500")
        with self.assertRaises(_MS.ErroMontagem):
            _MS.gravar_build_id('BUILD_ID = "1"\n', "abc")

    def test_main_do_repo_tem_exatamente_uma_linha_de_build_id(self):
        with open("main.py", encoding="utf-8") as f:
            self.assertEqual(len(_MS.RE_BUILD_ID.findall(f.read())), 1)

    def test_modulos_de_producao_cobrem_tudo_que_o_main_importa(self):
        import ast
        locais = {p[:-3] for p in os.listdir(".") if p.endswith(".py")}
        with open("main.py", encoding="utf-8") as f:
            arvore = ast.parse(f.read())
        usados = set()
        for n in ast.walk(arvore):
            if isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                usados.add(n.module.split(".")[0])
            elif isinstance(n, ast.Import):
                usados |= {a.name.split(".")[0] for a in n.names}
        prod = set(_MS.modulos_de_producao())
        for m in sorted(usados & locais):
            self.assertIn(m + ".py", prod)
        self.assertIn("main.py", prod)
        for fora in ("run_checks.py", "check_version.py", "test_main.py", "test_render.py"):
            self.assertNotIn(fora, prod)


class TestMontagemDoSiteHtml(unittest.TestCase):
    def test_site_html_injetado_tem_o_que_o_index_precisa(self):
        head, body = _ler_site("head_injection.html"), _ler_site("body_injection.html")
        for trecho in ('http-equiv="Cache-Control"', 'name="theme-color"', "banner.id = 'onion-install-banner'",
                       "beforeinstallprompt"):
            self.assertIn(trecho, head)
        self.assertIn('id="onion-splash"', body)
        self.assertIn("logo-loading.gif", body)

    def test_deploy_ps1_e_so_atalho_e_nao_publica_nada_por_conta_propria(self):
        with open("deploy.ps1", "rb") as f:
            bruto = f.read()
        self.assertTrue(all(b < 128 for b in bruto), "deploy.ps1 deve ser ASCII (PowerShell 5.1 le como ANSI)")
        d = bruto.decode("ascii")
        import re
        self.assertIsNone(re.search(r"^\s*git (push|commit|add)", d, re.MULTILINE))
        for proibido in ("Set-Content", "flet build", "FLET   ="):
            self.assertNotIn(proibido, d)
        self.assertIn("static.yml", d)

    def test_workflow_publica_o_artefato_so_na_main_e_o_portao_vem_antes(self):
        with open(os.path.join(".github", "workflows", "static.yml"), encoding="utf-8") as f:
            w = f.read()
        self.assertIn("python run_checks.py", w)
        self.assertIn("tools/montar_site.py", w)
        self.assertIn("path: ${{ runner.temp }}/site", w)
        self.assertNotIn("path: 'docs'", w)
        self.assertIn("if: github.ref == 'refs/heads/main'", w)
        with open(os.path.join(".github", "workflows", "update-holidays.yml"), encoding="utf-8") as f:
            h = f.read()
        self.assertNotIn("docs/", h)
        self.assertIn("gh workflow run static.yml", h)

    def test_docs_nao_e_mais_versionado(self):
        with open(".gitignore", encoding="utf-8") as f:
            self.assertIn("docs/", f.read().split())

    def test_injetar_html_faz_todas_as_substituicoes(self):
        html = _MS.injetar_html(_INDEX_FLET.replace("\r\n", "\n"),
                                _ler_site("head_injection.html"), _ler_site("body_injection.html"))
        self.assertEqual(html.count('name="theme-color"'), 1)
        self.assertIn('content="#00C2A8"', html)
        self.assertNotIn("#0175C2", html)
        self.assertNotIn("user-scalable=no", html)
        self.assertIn("<body>\n<div id=\"onion-splash\">", html)
        self.assertEqual(html.count("googletagmanager.com/gtag/js"), 1)
        self.assertIsNone(__import__("re").search(r'<script[^>]*src="https://www\.googletagmanager', html))

    def test_injetar_html_falha_alto_se_o_flet_mudar_o_formato(self):
        h, b = _ler_site("head_injection.html"), _ler_site("body_injection.html")
        for quebrado in (_INDEX_FLET.replace("</head>", ""),
                         _INDEX_FLET.replace("<body>", "<body class='x'>"),
                         _INDEX_FLET.replace("</head>", "</head></head>")):
            with self.subTest(quebrado=quebrado[:60]):
                with self.assertRaises(_MS.ErroMontagem):
                    _MS.injetar_html(quebrado.replace("\r\n", "\n"), h, b)
        # viewport com bloqueio de zoom num formato que a regex nao reconhece
        estranho = _INDEX_FLET.replace("maximum-scale=1.0, user-scalable=no", "user-scalable=no")
        with self.assertRaises(_MS.ErroMontagem):
            _MS.injetar_html(estranho.replace("\r\n", "\n"), h, b)


class TestContarDiasMes(unittest.TestCase):
    """v2.67: campo "Dias trabalhados" do calendário. Tem de concordar com os dias
    que o holerite (compute_monthly_forecast) trata como trabalhados."""

    def _cenario(self, year, month, ovs, nat=(), corp=()):
        cfg = cycle_cfg_from_settings({"cycle_type": "4x2", "group": "B",
                                       "anchor_date": ANCHOR.isoformat()})
        cycle, _ = generate_cycle_for_month(year, month, cfg, [])
        hols = sorted(set(nat) | set(corp))
        mine = contar_dias_mes(year, month, cycle, ovs, hols, list(corp))
        prev = base_forecast(year=year, month=month, holiday_days=hols,
                             corp_holiday_days=list(corp), day_overrides=ovs)
        return mine, prev

    def test_mes_sem_marcacoes_bate_com_o_holerite(self):
        mine, prev = self._cenario(2026, 6, {})
        self.assertEqual(mine["trabalhados"],
                         prev["days_normal"] + prev["days_holiday"] + prev["days_legal"])
        self.assertEqual(mine["faltas"], 0)

    def test_cenarios_variados_batem_com_o_holerite(self):
        import random
        rng = random.Random(2670)
        marcas = [{"status": "absent"}, {"status": "yukyu"}, {"status": "holiday", "start": "20:35", "end": "08:35"},
                  {"status": "legal", "start": "20:35", "end": "08:35"}, {"status": "early", "start": "20:35", "end": "02:00"},
                  {"start": "20:35", "end": "08:35"}, {"yukyu_on_holiday": True}, {}]
        for _ in range(60):
            year, month = rng.choice([(2026, 6), (2026, 12), (2027, 2), (2026, 4)])
            ndias = 28 if month == 2 else (30 if month in (4, 6) else 31)
            ovs = {str(d): rng.choice(marcas) for d in rng.sample(range(1, ndias + 1), rng.randint(0, 10))}
            nat = rng.sample(range(1, ndias + 1), rng.randint(0, 3))
            corp = rng.sample(range(1, ndias + 1), rng.randint(0, 4))
            with self.subTest(year=year, month=month, ovs=ovs, nat=nat, corp=corp):
                mine, prev = self._cenario(year, month, ovs, nat, corp)
                self.assertEqual(mine["trabalhados"],
                                 prev["days_normal"] + prev["days_holiday"] + prev["days_legal"])
                self.assertEqual(mine["yukyu"], prev["days_yukyu"])

    def test_falta_e_yukyu_nao_contam_como_trabalhado(self):
        base, _ = self._cenario(2026, 6, {})
        cfg = cycle_cfg_from_settings({"cycle_type": "4x2", "group": "B", "anchor_date": ANCHOR.isoformat()})
        cycle, _x = generate_cycle_for_month(2026, 6, cfg, [])
        d_trab = next(d for d, st in cycle.items() if st == "work" and date(2026, 6, d).weekday() != 6)
        r = contar_dias_mes(2026, 6, cycle, {str(d_trab): {"status": "absent"}})
        self.assertEqual(r["trabalhados"], base["trabalhados"] - 1)
        self.assertEqual(r["faltas"], 1)
        r = contar_dias_mes(2026, 6, cycle, {str(d_trab): {"status": "yukyu"}})
        self.assertEqual(r["trabalhados"], base["trabalhados"] - 1)
        self.assertEqual(r["yukyu"], 1)

    def test_kyujitsu_numa_folga_soma_um_trabalhado(self):
        cfg = cycle_cfg_from_settings({"cycle_type": "4x2", "group": "B", "anchor_date": ANCHOR.isoformat()})
        cycle, _x = generate_cycle_for_month(2026, 6, cfg, [])
        base = contar_dias_mes(2026, 6, cycle, {})
        d_folga = next(d for d, st in cycle.items() if st == "off" and date(2026, 6, d).weekday() != 6)
        r = contar_dias_mes(2026, 6, cycle, {str(d_folga): {"status": "holiday", "start": "20:35", "end": "08:35"}})
        self.assertEqual(r["trabalhados"], base["trabalhados"] + 1)
        self.assertEqual(r["kyujitsu"], base["kyujitsu"] + 1)

    def test_feriado_corporativo_fecha_a_fabrica(self):
        cfg = cycle_cfg_from_settings({"cycle_type": "4x2", "group": "B", "anchor_date": ANCHOR.isoformat()})
        cycle, _x = generate_cycle_for_month(2026, 6, cfg, [])
        base = contar_dias_mes(2026, 6, cycle, {})
        d_trab = next(d for d, st in cycle.items() if st == "work" and date(2026, 6, d).weekday() != 6)
        r = contar_dias_mes(2026, 6, cycle, {}, [d_trab], [d_trab])
        self.assertEqual(r["trabalhados"], base["trabalhados"] - 1)


class TestMontagemDoSiteConferenciaEComparacao(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.a = os.path.join(self._tmp.name, "a")
        self.b = os.path.join(self._tmp.name, "b")

    def test_site_completo_passa_na_conferencia(self):
        from pathlib import Path
        _site_falso(self.a)
        self.assertEqual(_MS.conferir_site(Path(self.a), "2612071500"), [])

    def test_conferencia_pega_cada_defeito(self):
        from pathlib import Path
        casos = {
            "imagem do splash ausente": lambda d: os.remove(os.path.join(d, "logo-loading.gif")),
            "icone do banner ausente": lambda d: os.remove(os.path.join(d, "icons", "Icon-192.png")),
            "pagina extra ausente": lambda d: os.remove(os.path.join(d, "feedback.html")),
        }
        for nome, quebrar in casos.items():
            with self.subTest(nome):
                d = os.path.join(self._tmp.name, "c_" + nome.split()[0] + nome.split()[1])
                _site_falso(d)
                quebrar(d)
                self.assertTrue(_MS.conferir_site(Path(d), "2612071500"), nome)
        _site_falso(self.b)
        self.assertTrue(_MS.conferir_site(Path(self.b), "9999999999"))   # BUILD_ID errado
        idx = os.path.join(self.b, "index.html")
        with open(idx, encoding="utf-8") as f:
            t = f.read()
        with open(idx, "w", encoding="utf-8", newline="") as f:
            f.write(t.replace("</head>", '<script async src="https://www.googletagmanager.com/gtag/js?id=X"></script></head>'))
        self.assertTrue(_MS.conferir_site(Path(self.b), "2612071500"))   # GA estatico

    def test_comparar_site_equivalente_ignora_so_o_build_id(self):
        from pathlib import Path
        _site_falso(self.a, "2612071500")
        _site_falso(self.b, "2612079999")
        erros, _ = _CS.comparar(Path(self.a), Path(self.b))
        self.assertEqual(erros, [])

    def test_comparar_site_reprova_codigo_arquivo_ou_versao_diferente(self):
        from pathlib import Path
        _site_falso(self.a)
        _site_falso(self.b, main_extra="x = 1\n")             # codigo do main.py diferente
        erros, _ = _CS.comparar(Path(self.a), Path(self.b))
        self.assertTrue(any("main.py difere" in e for e in erros), erros)
        _site_falso(self.b)
        os.remove(os.path.join(self.b, "feedback.html"))
        with open(os.path.join(self.b, "version.json"), "w", encoding="utf-8") as f:
            json.dump({"version": "2.0.0"}, f)
        erros, _ = _CS.comparar(Path(self.a), Path(self.b))
        self.assertTrue(any("feedback.html" in e for e in erros), erros)
        self.assertTrue(any("versao do app" in e for e in erros), erros)


class TestComparacaoDesfazEmojiCorrompidoDoPowerShell(unittest.TestCase):
    def test_emoji_corrompido_do_docs_nao_acusa_diferenca(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as t:
            ruim, bom = Path(t, "ruim.html"), Path(t, "bom.html")
            bom.write_text("<p>Compartilhar 📤</p>", encoding="utf-8")
            ruim.write_text("<p>Compartilhar ðŸ“¤</p>", encoding="utf-8")
            self.assertEqual(_CS._norm_texto(ruim), _CS._norm_texto(bom))


class TestIconeFonteVersionado(unittest.TestCase):
    def test_icone_fonte_do_app_esta_no_repositorio(self):
        self.assertTrue(os.path.exists(os.path.join("assets", "icon.png")))
        with self.assertRaises(_MS.ErroMontagem):
            import tempfile
            from pathlib import Path
            with tempfile.TemporaryDirectory() as r:
                Path(r, "assets").mkdir()
                _MS.preparar_build_src(Path(r), Path(r, "saida"), "2612071500")


if __name__ == "__main__":
    print("=" * 60)
    print("ONION PAYROLL — SUITE DE TESTES AUTOMATIZADOS")
    print("=" * 60)
    unittest.main(verbosity=2)
