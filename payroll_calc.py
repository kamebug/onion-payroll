"""
payroll_calc — motor de cálculo do Onion Payroll (Fase 5 do PLANO-REESTRUTURACAO)
================================================================================
Funções PURAS: sem Flet, sem storage, sem rede. Contém o bloco que antes vivia
no `main.py` entre `shisha_gofuuu` e `show_modal` (cálculo de turno/holerite,
ciclos e escalas, vigência por mês, yukyu, backup do usuário, hash de PIN).

O corpo das funções foi MOVIDO byte a byte do `main.py` da v2.62.0, nunca
reescrito: qualquer "melhoria" aqui invalida a fase (ver CHANGELOG). O
`main.py` re-exporta todos os nomes deste módulo, então nenhum outro ponto
dele mudou. Os testes de cálculo (`test_main.py`) importam este módulo.

IMPORTANTE (deploy): o build do site (`tools/montar_site.py`) copia todo `.py` de
produção da raiz — o `run_checks.py` confere que este módulo entra. Sem ele o
app publicado não inicia.
"""
import calendar
import hashlib
import hmac
import json
import math
from datetime import date, datetime, timedelta
from typing import Optional

# ─────────────────────────────────────────────
#  BUSINESS LOGIC — Decoupled from UI
# ─────────────────────────────────────────────

def shisha_gofuuu(value: float, mode: str = "half_up") -> int:
    """Arredondamento de valores monetários.
    mode="up": sempre arredonda pra cima (ceiling) — NOVO PADRÃO do app
    mode="half_up": 四捨五入 clássico, 0,5 sempre sobe (comportamento anterior)
    """
    if mode == "up":
        return int(math.ceil(value))
    return int(math.floor(value + 0.5))


def normalize_hhmm(s: str) -> str:
    """Converte entrada livre para HH:MM.
    835 → 08:35 | 2035 → 20:35 | 8:35 → 08:35
    """
    if not s:
        return ""
    s = s.strip().replace(".", ":").replace(",", ":")
    if ":" in s:
        parts = s.split(":")
        try:
            return f"{int(parts[0]):02d}:{int(parts[1]) if len(parts)>1 else 0:02d}"
        except:
            return s
    digits = "".join(c for c in s if c.isdigit())
    try:
        if len(digits) <= 2:
            return f"{int(digits):02d}:00"
        elif len(digits) == 3:
            return f"{int(digits[0]):02d}:{int(digits[1:]):02d}"
        else:
            return f"{int(digits[:-2]):02d}:{int(digits[-2:]):02d}"
    except:
        return s


def normalize_date(s: str) -> str:
    """Converte entrada livre de data para AAAA-MM-DD, sem exigir hífen.
    20260703 → 2026-07-03 | 2026/07/03 → 2026-07-03 | 2026.7.3 → 2026-07-03
    Já em AAAA-MM-DD → mantém (só normaliza zeros à esquerda).
    Entrada inválida → devolve como veio, sem travar o campo.
    """
    if not s:
        return ""
    s = s.strip().replace("/", "-").replace(".", "-")
    if "-" in s:
        parts = s.split("-")
        if len(parts) == 3:
            try:
                ano, mes, dia = int(parts[0]), int(parts[1]), int(parts[2])
                date(ano, mes, dia)  # valida se a data existe de verdade
                return f"{ano:04d}-{mes:02d}-{dia:02d}"
            except (ValueError, IndexError):
                return s
        return s
    digits = "".join(c for c in s if c.isdigit())
    if len(digits) == 8:  # AAAAMMDD
        try:
            ano, mes, dia = int(digits[:4]), int(digits[4:6]), int(digits[6:8])
            date(ano, mes, dia)
            return f"{ano:04d}-{mes:02d}-{dia:02d}"
        except ValueError:
            return s
    return s


def jikyuu_vigente_para_mes(month_key: str, history: list, default: int) -> int:
    """時給 vigente pra um mês específico, com base nos marcos registrados
    no Histórico (campo "jikyuu_effective"). Procura o registro mais
    recente, IGUAL OU ANTERIOR ao mês sendo visto, que tenha esse campo
    preenchido — usa esse valor em vez do 時給 atual de ⚙️ Config. Sem
    nenhum marco encontrado, cai no valor default (comportamento de
    sempre, sem mudar nada pra quem não usa essa funcionalidade)."""
    marcos = [
        (e["month"], int(e["jikyuu_effective"]))
        for e in history
        if e.get("jikyuu_effective") and e.get("month", "") <= month_key
    ]
    if not marcos:
        return default
    marcos.sort(key=lambda x: x[0])
    return marcos[-1][1]


def fixed_bonus_vigente_para_mes(month_key: str, history: list, default: int) -> int:
    """Adicional Fixo Mensal vigente pra um mês específico — MESMA lógica
    de marco histórico do jikyuu_vigente_para_mes() acima (campo
    "fixed_monthly_bonus_effective" no Histórico), pra que alterar o
    valor atual em ⚙️ Config não mude retroativamente a previsão de
    meses passados já fechados/registrados."""
    marcos = [
        (e["month"], int(e["fixed_monthly_bonus_effective"]))
        for e in history
        if e.get("fixed_monthly_bonus_effective") is not None
        and e.get("month", "") <= month_key
    ]
    if not marcos:
        return default
    marcos.sort(key=lambda x: x[0])
    return marcos[-1][1]


def monthly_allowance_vigente_para_mes(month_key: str, history: list, default: int) -> int:
    """Abono Mensal (separado) vigente pra um mês específico — MESMA
    lógica de marco histórico do jikyuu_vigente_para_mes() acima (campo
    "monthly_allowance_effective" no Histórico)."""
    marcos = [
        (e["month"], int(e["monthly_allowance_effective"]))
        for e in history
        if e.get("monthly_allowance_effective") is not None
        and e.get("month", "") <= month_key
    ]
    if not marcos:
        return default
    marcos.sort(key=lambda x: x[0])
    return marcos[-1][1]


def parse_e_mesclar_feriados_corp_csv(texto: str, hols_corp: dict) -> tuple:
    """Faz o parse de um CSV de feriados corporativos (uma data por
    linha, AAAA-MM-DD) e mescla no dict hols_corp passado (mutado in
    place). Retorna (hols_corp atualizado, quantidade de dias novos).
    Compartilhado entre o botão de colar CSV manualmente e o botão de
    buscar feriados-empresa.csv publicado no repositório."""
    lines = (texto or "").strip().splitlines()
    ok = 0
    for line in lines:
        data_str = line.strip().split(",")[0].strip()
        if not data_str:
            continue
        try:
            d  = date.fromisoformat(data_str)
            mk = f"{d.year}-{d.month:02d}"
            if mk not in hols_corp: hols_corp[mk] = []
            if d.day not in hols_corp[mk]:
                hols_corp[mk].append(d.day); ok += 1
        except Exception:
            pass
    return hols_corp, ok


def desconto_real_para_mes(month_key: str, history: list) -> Optional[int]:
    """Valor de desconto REAL, se esse mês específico já tiver holerite
    registrado no Histórico (não é mais previsão, é dado conhecido).
    Retorna None se não houver registro pra esse mês exato — nesse caso,
    quem chamar deve usar a previsão normal (Média Histórica ou Fixo)."""
    registro = next((e for e in history if e.get("month") == month_key), None)
    if registro is not None and registro.get("deductions", 0) > 0:
        return int(registro["deductions"])
    return None


def hash_pin(pin: str, salt: str) -> str:
    """Hash do PIN — nunca guardado em texto puro. O salt (fixo por
    instalação, gerado uma vez) evita que dois usuários com o mesmo
    PIN tenham o mesmo hash salvo, dificultando ataques por tabela
    pré-computada. Não é criptografia de nível bancário (é um app
    local, sem servidor, sem dado sensível de terceiros) — só o
    suficiente pra não deixar o PIN em texto puro no armazenamento
    local do navegador."""
    return hashlib.sha256(f"{salt}:{pin}".encode("utf-8")).hexdigest()


# ─────────────────────────────────────────────
#  PIN / CÓDIGO DE RECUPERAÇÃO — PBKDF2 (Fase 7, v2.63.0)
#  Formato antigo: SHA-256 de "salt:pin" (hash_pin acima, mantido para
#  VERIFICAR hashes antigos). Formato novo: PBKDF2-HMAC-SHA256 com o MESMO
#  salt da instalação, marcado por `pin_algo` / `pin_recovery_algo` e com o
#  nº de iterações guardado ao lado (`pin_iter` / `pin_recovery_iter`), para
#  poder aumentá-lo no futuro sem invalidar hashes já gravados.
#  Migração silenciosa: só acontece DEPOIS de o PIN/código ser conferido
#  (nunca com PIN errado) e regrava apenas esses campos dentro de settings.
# ─────────────────────────────────────────────

PIN_ALGO_PBKDF2 = "pbkdf2"
PIN_PBKDF2_ITERACOES = 100_000
_PIN_ITER_MAX = 2_000_000   # teto: settings é editável localmente; evita travar o app


def _pbkdf2_sha256_puro(senha: bytes, salt: bytes, iteracoes: int) -> bytes:
    """PBKDF2-HMAC-SHA256 (1 bloco = 32 bytes) em Python puro. Reserva para
    quando `hashlib.pbkdf2_hmac` não existe (build do Pyodide sem OpenSSL).
    Produz exatamente a mesma saída — o teste compara com a hashlib."""
    base = hmac.new(senha, digestmod=hashlib.sha256)
    h = base.copy()
    h.update(salt + b"\x00\x00\x00\x01")
    u = h.digest()
    t = int.from_bytes(u, "big")
    for _ in range(iteracoes - 1):
        h = base.copy()
        h.update(u)
        u = h.digest()
        t ^= int.from_bytes(u, "big")
    return t.to_bytes(32, "big")


def hash_pin_pbkdf2(pin: str, salt: str, iteracoes: int = PIN_PBKDF2_ITERACOES) -> str:
    """Hash PBKDF2-HMAC-SHA256 (hex) de um PIN/código com o salt da instalação."""
    senha, sal = pin.encode("utf-8"), salt.encode("utf-8")
    fn = getattr(hashlib, "pbkdf2_hmac", None)
    if fn is not None:
        return fn("sha256", senha, sal, int(iteracoes)).hex()
    return _pbkdf2_sha256_puro(senha, sal, int(iteracoes)).hex()


def _iter_valido(it) -> bool:
    return isinstance(it, int) and not isinstance(it, bool) and 1 <= it <= _PIN_ITER_MAX


def verificar_credencial(digitado: str, salt, hash_guardado, algo=None, iteracoes=None) -> bool:
    """True se `digitado` confere com o hash guardado. `algo` ausente = formato
    antigo (SHA-256). Algoritmo desconhecido ou iterações inválidas = False
    (nunca levanta exceção)."""
    try:
        if not isinstance(hash_guardado, str) or not hash_guardado or not isinstance(salt, str):
            return False
        if algo == PIN_ALGO_PBKDF2:
            if not _iter_valido(iteracoes):
                return False
            calc = hash_pin_pbkdf2(digitado, salt, iteracoes)
        elif not algo:
            calc = hash_pin(digitado, salt)
        else:
            return False
        return hmac.compare_digest(calc, hash_guardado)
    except Exception:
        return False


def pin_verificar(settings: dict, digitado: str) -> bool:
    return verificar_credencial(digitado, settings.get("pin_salt", ""),
                                settings.get("pin_hash", ""),
                                settings.get("pin_algo"), settings.get("pin_iter"))


def recuperacao_verificar(settings: dict, codigo: str) -> bool:
    return verificar_credencial(codigo, settings.get("pin_recovery_salt", ""),
                                settings.get("pin_recovery_hash", ""),
                                settings.get("pin_recovery_algo"),
                                settings.get("pin_recovery_iter"))


def pin_definir(settings: dict, pin: str, salt: str) -> None:
    """Grava um PIN NOVO já no formato PBKDF2 (só os campos do PIN)."""
    settings["pin_salt"] = salt
    settings["pin_hash"] = hash_pin_pbkdf2(pin, salt, PIN_PBKDF2_ITERACOES)
    settings["pin_algo"] = PIN_ALGO_PBKDF2
    settings["pin_iter"] = PIN_PBKDF2_ITERACOES


def recuperacao_definir(settings: dict, codigo: str, salt: str) -> None:
    settings["pin_recovery_salt"] = salt
    settings["pin_recovery_hash"] = hash_pin_pbkdf2(codigo, salt, PIN_PBKDF2_ITERACOES)
    settings["pin_recovery_algo"] = PIN_ALGO_PBKDF2
    settings["pin_recovery_iter"] = PIN_PBKDF2_ITERACOES


def pin_remover(settings: dict) -> None:
    for k in ("pin_hash", "pin_salt", "pin_algo", "pin_iter"):
        settings.pop(k, None)


def pin_migrar_se_preciso(settings: dict, digitado: str) -> bool:
    """CHAMAR SÓ DEPOIS de `pin_verificar` ter dado True. Se o hash ainda é do
    formato antigo, regrava em PBKDF2 (mesmo salt). Devolve True se alterou
    `settings` (quem chamou deve gravar). Nunca levanta exceção."""
    try:
        if settings.get("pin_algo") == PIN_ALGO_PBKDF2:
            return False
        salt = settings.get("pin_salt", "")
        novo = hash_pin_pbkdf2(digitado, salt, PIN_PBKDF2_ITERACOES)
        settings["pin_hash"] = novo
        settings["pin_algo"] = PIN_ALGO_PBKDF2
        settings["pin_iter"] = PIN_PBKDF2_ITERACOES
        return True
    except Exception:
        return False


def recuperacao_migrar_se_preciso(settings: dict, codigo: str) -> bool:
    """Idem para o código de recuperação (chamar só após `recuperacao_verificar`)."""
    try:
        if settings.get("pin_recovery_algo") == PIN_ALGO_PBKDF2:
            return False
        salt = settings.get("pin_recovery_salt", "")
        novo = hash_pin_pbkdf2(codigo, salt, PIN_PBKDF2_ITERACOES)
        settings["pin_recovery_hash"] = novo
        settings["pin_recovery_algo"] = PIN_ALGO_PBKDF2
        settings["pin_recovery_iter"] = PIN_PBKDF2_ITERACOES
        return True
    except Exception:
        return False


# ─────────────────────────────────────────────
#  AVISO LEGAL + CONSENTIMENTO DO ANALYTICS (Fase 8, v2.64.0)
#  O Google Analytics só carrega DEPOIS do aceite. O aviso legal tem versão:
#  quem aceitou uma versão antiga vê o aviso novo UMA vez (mudança de termos —
#  nenhum consentimento é inferido). O app grava, ao aceitar, a chave abaixo no
#  armazenamento do navegador (`flutter.<chave>`); o index.html (injetado de
#  site/head_injection.html) só carrega o GA se ela existir com este valor.
# ─────────────────────────────────────────────

DISCLAIMER_VERSAO = 2                     # 2 = aviso que declara o Google Analytics
GA_CONSENT_KEY = "onion_analytics_consent"
GA_CONSENT_VALOR = "v2"                   # = DISCLAIMER_VERSAO; muda junto com os termos


def disclaimer_vigente(settings: dict) -> bool:
    """True se o usuário já aceitou o aviso legal NA VERSÃO ATUAL. Aceite antigo
    (sem `disclaimer_version`) vale como versão 1 e NÃO cobre o Analytics."""
    if not settings.get("disclaimer_accepted"):
        return False
    v = settings.get("disclaimer_version", 1)
    return isinstance(v, int) and not isinstance(v, bool) and v >= DISCLAIMER_VERSAO


def normalize_yyyymm(s: str) -> str:
    """Converte entrada livre de mês para AAAA-MM, sem exigir hífen.
    202602 → 2026-02 | 2026/02 → 2026-02 | 2026.2 → 2026-02
    Já em AAAA-MM → mantém (só normaliza zero à esquerda).
    Entrada inválida → devolve como veio, sem travar o campo.
    """
    if not s:
        return ""
    s = s.strip().replace("/", "-").replace(".", "-")
    if "-" in s:
        parts = s.split("-")
        if len(parts) == 2:
            try:
                ano, mes = int(parts[0]), int(parts[1])
                if not (1 <= mes <= 12):
                    return s
                return f"{ano:04d}-{mes:02d}"
            except (ValueError, IndexError):
                return s
        return s
    digits = "".join(c for c in s if c.isdigit())
    if len(digits) == 6:  # AAAAMM
        try:
            ano, mes = int(digits[:4]), int(digits[4:6])
            if not (1 <= mes <= 12):
                return s
            return f"{ano:04d}-{mes:02d}"
        except ValueError:
            return s
    return s


def parse_hhmm(s: str) -> Optional[datetime]:
    try:
        return datetime.strptime(s.strip(), "%H:%M")
    except ValueError:
        return None


def minutes_between(start: datetime, end: datetime) -> int:
    delta = end - start
    if delta.total_seconds() < 0:
        delta += timedelta(days=1)
    return int(delta.total_seconds() // 60)


def truncate_minutes(total_minutes: int, block: int, round_mode: str = "truncate") -> int:
    """Arredonda minutos para o bloco informado.

    round_mode="truncate" (padrão, compatível com versões anteriores):
        sempre arredonda para BAIXO (ex: 22min em blocos de 15 -> 15min).
    round_mode="nearest": arredonda para o múltiplo mais próximo
        (ex: 22min em blocos de 15 -> 15min; 23min -> 30min). Algumas
        empresas usam essa regra (confirmado contra holerites reais onde
        370min -> 375min, não 360min). Ver MHLW 昭63.3.14 基発150号.
    """
    if block <= 1:
        return total_minutes
    if round_mode == "nearest":
        resto = total_minutes % block
        if resto >= block / 2:
            return total_minutes + (block - resto)
        return total_minutes - resto
    return (total_minutes // block) * block


def night_minutes_in_range(shift_start: datetime, shift_end: datetime) -> int:
    count = 0
    cursor = shift_start
    end = shift_end
    if end <= shift_start:
        end += timedelta(days=1)
    while cursor < end:
        if cursor.hour >= 22 or cursor.hour < 5:
            count += 1
        cursor += timedelta(minutes=1)
    return count


def _anchor_to_shift(base_start: datetime, time_str: str) -> Optional[datetime]:
    """Ancora um horário HH:MM ao 'dia lógico' do turno, relativo a
    base_start — mesma convenção de virada de meia-noite já usada em
    minutes_between(): se o horário informado for numericamente
    ANTERIOR ao início de referência, assume que é no dia seguinte
    (comum em intervalos de turnos noturnos que cruzam a meia-noite,
    ex: turno 20:30→08:35 com um intervalo às 01:00)."""
    dt = parse_hhmm(time_str)
    if dt is None:
        return None
    if dt < base_start:
        dt += timedelta(days=1)
    return dt


def night_minutes_worked(shift_start: datetime, shift_end: datetime,
                          break_periods: list = None) -> int:
    """Conta minutos entre 22:00-05:00 que caem dentro do turno,
    EXCLUINDO qualquer minuto que também caia dentro de um período de
    intervalo/pausa (break_periods).

    Sem isso, empresas que aplicam vários intervalos curtos (ex: 10min
    a cada 2h) durante o turno noturno tinham o adicional noturno
    inflado — a contagem antiga (`night_minutes_in_range`) não sabia
    diferenciar minuto trabalhado de minuto de pausa, só olhava o
    relógio.

    `break_periods`: lista de tuplas (start_dt, end_dt) já ancoradas
    (ver `_anchor_to_shift`). Se None ou vazia, comportamento IDÊNTICO
    a `night_minutes_in_range` (retrocompatível — recurso opcional,
    desligado por padrão).
    """
    count = 0
    cursor = shift_start
    end = shift_end
    if end <= shift_start:
        end += timedelta(days=1)
    while cursor < end:
        is_night = cursor.hour >= 22 or cursor.hour < 5
        is_break = False
        if break_periods:
            for bp_start, bp_end in break_periods:
                if bp_start <= cursor < bp_end:
                    is_break = True
                    break
        if is_night and not is_break:
            count += 1
        cursor += timedelta(minutes=1)
    return count


def build_timeline_segments(shift_start: datetime, shift_end: datetime,
                             ot_start: datetime = None,
                             break_periods: list = None) -> list:
    """Constrói a linha do tempo do turno como segmentos contínuos,
    cortando exatamente nos pontos onde alguma classificação muda:
    início/fim de intervalo, início da hora extra, e as fronteiras do
    adicional noturno (22h e 5h de cada dia tocado pelo turno).

    Ideia central (sugerida por auditoria externa do projeto): em vez de
    calcular direto "horas noturnas" e depois subtrair intervalo (que dá
    errado quando o intervalo cai PARCIALMENTE dentro do período
    noturno, ou quando cai dentro da janela de hora extra), primeiro
    representa o turno inteiro como uma sequência de pedaços de tempo,
    cada um já classificado (intervalo? noturno? hora extra?) — só
    DEPOIS soma os minutos de cada categoria. Elimina a necessidade de
    qualquer "min(x, net_min)" como rede de segurança — a matemática já
    fecha certo por construção, porque cada minuto do turno pertence a
    exatamente um segmento.

    Retorna lista de dicts: {"start", "end", "minutes", "is_break",
    "is_night", "is_overtime"}, em ordem cronológica, cobrindo o turno
    inteiro sem lacunas nem sobreposição.

    `break_periods`: lista de tuplas (start_dt, end_dt) já ancoradas.
    `ot_start`: datetime já ancorado (ou None, se não houver hora extra
    nesse turno — turno inteiro tratado como não-extra).
    """
    end = shift_end
    if end <= shift_start:
        end += timedelta(days=1)

    pontos = {shift_start, end}
    if ot_start and shift_start < ot_start < end:
        pontos.add(ot_start)

    # Fronteiras do adicional noturno (22h e 5h) em cada dia tocado
    dia_cursor = shift_start.replace(hour=0, minute=0, second=0, microsecond=0)
    while dia_cursor <= end:
        for hora in (5, 22):
            p = dia_cursor.replace(hour=hora)
            if shift_start < p < end:
                pontos.add(p)
        dia_cursor += timedelta(days=1)

    periodos_resolvidos = []
    if break_periods:
        for bp_start, bp_end in break_periods:
            if bp_start and bp_end:
                periodos_resolvidos.append((bp_start, bp_end))
                if shift_start < bp_start < end:
                    pontos.add(bp_start)
                if shift_start < bp_end < end:
                    pontos.add(bp_end)

    ordenados = sorted(p for p in pontos if shift_start <= p <= end)
    segmentos = []
    for i in range(len(ordenados) - 1):
        seg_ini, seg_fim = ordenados[i], ordenados[i + 1]
        if seg_ini >= seg_fim:
            continue
        meio = seg_ini + (seg_fim - seg_ini) / 2
        is_break = any(bs <= seg_ini and seg_fim <= be for bs, be in periodos_resolvidos)
        is_night = (meio.hour >= 22 or meio.hour < 5)
        is_overtime = bool(ot_start and seg_ini >= ot_start)
        minutos = int(round((seg_fim - seg_ini).total_seconds() / 60))
        segmentos.append({
            "start": seg_ini, "end": seg_fim, "minutes": minutos,
            "is_break": is_break, "is_night": is_night, "is_overtime": is_overtime,
        })
    return segmentos


def calcular_presenca_mensal(cycle: dict, day_overrides: dict,
                              month_holidays: list = None) -> dict:
    """Calcula a % de presença do mês, pro adicional de assiduidade
    opcional da empresa (精皆勤手当) — DIFERENTE da regra legal dos 80%
    do Yukyu (essa é sempre por período de 6 meses/1 ano, nunca mensal).

    Totalmente ISOLADA do motor de cálculo de pagamento — só lê o mesmo
    ciclo/overrides que compute_monthly_forecast já usa, sem alterar
    nenhum valor de holerite.

    Confirmado pelo usuário: só falta de dia inteiro (status="absent")
    desconta da porcentagem — dias de Yukyu, domingo/feriado trabalhado,
    e qualquer outro status contam como presença normalmente. Dias que
    são feriado da empresa também não entram no denominador (não é dia
    que a pessoa "deveria" comparecer).

    `cycle`: dict {dia: "work"|"off"} — o mesmo gerado por
        generate_4x2_calendar/generate_weekly_calendar/etc.
    `day_overrides`: dict {dia_str: {"status": ...}} — overrides do mês.
    `month_holidays`: lista de dias (int) que são feriado da empresa
        nesse mês — excluídos do denominador.

    Retorna: {"percentual", "dias_programados", "faltas", "presentes"}.
    Se não há dias programados no mês (ex: mês todo de folga), retorna
    100% — sem dias pra faltar, não há o que descontar.
    """
    month_holidays = month_holidays or []
    dias_programados = 0
    faltas = 0
    for day_num, cycle_status in cycle.items():
        if cycle_status != "work":
            continue
        if day_num in month_holidays:
            continue
        dias_programados += 1
        ov = day_overrides.get(str(day_num), {})
        if isinstance(ov, dict) and ov.get("status") == "absent":
            faltas += 1

    if dias_programados == 0:
        return {"percentual": 100.0, "dias_programados": 0, "faltas": 0, "presentes": 0}

    presentes = dias_programados - faltas
    percentual = (presentes / dias_programados) * 100
    return {
        "percentual": percentual, "dias_programados": dias_programados,
        "faltas": faltas, "presentes": presentes,
    }


def contar_dias_mes(year: int, month: int, cycle: dict, day_overrides: dict,
                    holiday_days: list = None, corp_holiday_days: list = None) -> dict:
    """Conta os dias do mês por situação, para o campo "Dias trabalhados" do
    calendário (v2.67).

    Totalmente ISOLADA do cálculo de pagamento: só LÊ o mesmo ciclo/overrides/
    feriados e repete a MESMA decisão de compute_monthly_forecast sobre o que é
    dia trabalhado — e um teste compara as duas em muitos cenários, para uma
    não divergir da outra (ver PROBLEMAS_RECORRENTES #31).

    Retorna {"trabalhados", "normais", "domingos", "kyujitsu", "yukyu", "faltas"}
    com trabalhados = normais + domingos (法定休日) + kyujitsu (休日出勤)."""
    holiday_days = holiday_days or []
    corp_holiday_days = corp_holiday_days or []
    normais = domingos = kyujitsu = yukyu = faltas = 0
    for day_num, cycle_status in cycle.items():
        ov = day_overrides.get(str(day_num), {})
        if not isinstance(ov, dict):
            ov = {}
        status = ov.get("status", "normal")
        has_time = bool(ov.get("start", ""))
        yukyu_hol = bool(ov.get("yukyu_on_holiday", False))
        is_hol = day_num in holiday_days
        is_corp = day_num in corp_holiday_days
        try:
            is_sunday = date(year, month, day_num).weekday() == 6
        except Exception:
            is_sunday = False

        if status == "absent":
            faltas += 1
            continue
        tipo = None   # "normal" | "feriado" (domingo/休日出勤) | "yukyu"
        if status == "yukyu":
            tipo = "yukyu"
        elif status in ("holiday", "legal"):
            tipo = "feriado"
        elif cycle_status == "off":
            if has_time:
                tipo = "feriado"
            elif yukyu_hol and is_hol:
                tipo = "yukyu"
        else:
            if is_corp and (has_time or status == "early"):
                tipo = "feriado"
            elif is_corp and yukyu_hol:
                tipo = "yukyu"
            elif is_corp:
                tipo = None
            elif is_sunday:
                tipo = "feriado"
            else:
                tipo = "normal"

        if tipo == "yukyu":
            yukyu += 1
        elif tipo == "normal":
            normais += 1
        elif tipo == "feriado":
            if (is_sunday and status != "yukyu") or status == "legal":
                domingos += 1
            else:
                kyujitsu += 1
    return {"trabalhados": normais + domingos + kyujitsu, "normais": normais,
            "domingos": domingos, "kyujitsu": kyujitsu, "yukyu": yukyu, "faltas": faltas}


def calculate_shift_pay(
    jikyuu: int, shift_type: str, start_str: str = "", end_str: str = "",
    break_min: int = 65, block: int = 1, is_holiday: bool = False,
    yukyu_on_holiday: bool = False, base_shift: str = "",
    round_mode: str = "truncate",
    wage_round_mode: str = "up",
    use_leader_addon: bool = False,
    leader_addon_amount: float = 0, leader_addon_hours: float = 168,
    ot_start_str: str = "",
    cfg_start_str: str = "", cfg_end_str: str = "",
    break_periods: list = None,
    night_interval_minutes: int = 0,  # minutos de intervalo dentro da
                                       # janela 22h-5h, descontados do
                                       # bruto (420min) de forma
                                       # simplificada, sem precisar saber
                                       # a posição exata do intervalo
    extra_minutes: int = 0,  # 延長 — minutos extras solicitados além do
                              # turno, à taxa cheia de hora extra (1,25x)
    holiday_kind: str = "legal",  # v2.56: distingue os DOIS tipos de
        # is_holiday=True — "legal" (domingo, 法定休日 — folga legalmente
        # obrigatória, SEMPRE 1,35x, não é escolha da empresa) ou
        # "kyujitsu" (休日出勤/所定休日 — folga que a empresa concede além
        # do mínimo legal, empresa escolhe o adicional, lê
        # kyujitsu_rate_mode abaixo). Default "legal" preserva o
        # comportamento antigo (0,35 fixo) para qualquer chamada que não
        # informar esse parâmetro.
    kyujitsu_rate_mode: str = "1.35",  # só usado quando holiday_kind=
        # "kyujitsu": "1.35" (padrão, preserva comportamento antigo),
        # "1.25", ou "normal" (sem taxa de feriado nenhuma — desvia pro
        # cálculo de DIA COMUM inteiro: 基本給 + hora extra 1,25x só
        # acima do limiar, nada de holiday_pay).
) -> dict:
    """
    shift_type: "night"|"day"|"holiday"|"yukyu"|"absent" — determina o
        PREMIUM aplicado (+35% se holiday).
    base_shift: "night"|"day" — determina os HORÁRIOS PADRÃO e o limiar
        de hora extra. Quando shift_type="holiday" (trabalho em feriado/
        domingo), o turno real do funcionário (noturno ou diurno) deve
        ser passado aqui, pois o feriado pode cair em QUALQUER turno.
        Se não informado, assume o mesmo valor de shift_type (compatível
        com chamadas antigas que não differenciavam).
    ot_start_str: horário configurado de início da hora extra (ex:
        "06:35"). Se não informado, cai no padrão "06:35"/"18:35" por
        turno (comportamento antigo).
    cfg_start_str, cfg_end_str: horário de entrada/saída CONFIGURADO
        pelo usuário (ex: "20:30"/"08:35") — usado, junto com
        `ot_start_str`, para calcular a JORNADA NORMAL do Yukyu sem
        horário explícito (ver abaixo). Sem isso, o Yukyu sempre usava
        8h fixo E o horário hardcoded "20:35"/"08:35" do turno padrão,
        ignorando a jornada real configurada (ex: turnos de 9h como
        20:30-08:35 com intervalo de 65min e OT às 06:35 — a jornada
        normal real é 9h, não 8h).
    break_periods: lista de (start_str, end_str) — horários HH:MM de
        cada intervalo/pausa dentro do turno (ex: [("22:30","22:40"),
        ("00:30","00:40")] para pausas curtas de 10min a cada 2h).
        Recurso OPCIONAL/avançado: se None ou vazia, o adicional
        noturno conta todo o intervalo 22h-05h sem excluir pausas
        (comportamento antigo). Quando informado, minutos de pausa que
        caem dentro de 22h-05h são excluídos do adicional noturno —
        sem isso, empresas com pausas curtas durante o turno noturno
        tinham o adicional inflado (pausa contada como se fosse
        trabalhada).

    wage_round_mode: "up" (padrão, sempre arredonda pra cima) ou
        "half_up" (0,5 sempre sobe — comportamento anterior à v2.49).
        Aplicado à taxa por hora de base, extra, noturno e feriado.

    use_leader_addon: quando True, separa o cálculo da taxa cheia
        (extra/noturno/domingo) em duas parcelas arredondadas
        INDIVIDUALMENTE — jikyuu puro + acréscimo do adicional de líder
        — em vez de somar os dois numa taxa só antes de arredondar uma
        vez. Baseado em fórmula confirmada por RH real: cada parcela é
        arredondada separadamente porque a diferença muda o resultado
        final. Default False = comportamento antigo (soma antes de
        arredondar).
    leader_addon_amount: valor do adicional fixo mensal (ex: リーダー手当)
        usado na parcela do acréscimo, quando use_leader_addon=True.
        Normalmente vem do mesmo campo "Adicional Fixo Mensal — Líder"
        que já soma no bruto do mês — não precisa duplicar o valor.
    leader_addon_hours: horas padrão usadas para transformar o
        adicional fixo mensal em ¥/hora (default 168h, do exemplo real
        de RH — pode variar por empresa, sempre confirmar).
    """
    result = {
        "base_pay": 0, "overtime_pay": 0, "night_pay": 0, "holiday_pay": 0,
        "total_gross": 0, "net_minutes": 0, "overtime_minutes": 0,
        "night_minutes": 0, "regular_minutes": 0,
    }

    # Taxas expostas no resultado — calculadas AQUI, bem no início da
    # função, antes de qualquer branch/return antecipado (absent, yukyu,
    # shift_type inválido, etc.) — bug real corrigido: essas chaves só
    # eram definidas mais abaixo, dentro do bloco is_holiday/else, então
    # qualquer dia de Yukyu (que retorna antes de chegar lá) travava
    # compute_monthly_forecast com KeyError ao tentar ler
    # pay["_ot_rate_full"]. CONSTANTES o mês inteiro (dependem só de
    # jikyuu/adicional/modo de arredondamento configurados, nunca do dia
    # específico ou do shift_type).
    # v2.56: domingo (holiday_kind="legal", 法定休日) continua SEMPRE
    # 0,35 fixo — exigência legal, não é escolha da empresa. 休日出勤
    # manual (holiday_kind="kyujitsu", 所定休日) lê kyujitsu_rate_mode:
    # "1.35" (padrão, preserva comportamento antigo de QUALQUER
    # is_holiday=True), "1.25", ou "normal" (_kyujitsu_normal_day=True
    # — desvia pra ramificação de cálculo de DIA COMUM mais abaixo, não
    # é só trocar o multiplicador).
    _kyujitsu_normal_day = False
    if holiday_kind == "kyujitsu":
        if kyujitsu_rate_mode == "1.25":
            _holiday_premium_fixo = 0.25
        elif kyujitsu_rate_mode == "normal":
            _holiday_premium_fixo = 0.35  # exposto só p/ consistência, não usado nesse modo
            _kyujitsu_normal_day = True
        else:  # "1.35" (padrão)
            _holiday_premium_fixo = 0.35
    else:  # "legal" (domingo) — sempre fixo
        _holiday_premium_fixo = 0.35
    addon_per_hour = (leader_addon_amount / leader_addon_hours
                       if (use_leader_addon and leader_addon_hours > 0) else 0.0)

    def _taxa_cheia(multiplicador: float) -> int:
        # Se use_leader_addon estiver ativo, jikyuu e o acréscimo do
        # adicional de líder são arredondados EM SEPARADO, cada um por
        # si, antes de somar — confirmado por RH real que o resultado
        # muda dependendo de arredondar tudo junto ou separado. Sem isso
        # ativo, comportamento idêntico a uma taxa só (jikyuu puro).
        parte_base = shisha_gofuuu(jikyuu * multiplicador, wage_round_mode)
        if use_leader_addon and addon_per_hour > 0:
            parte_addon = shisha_gofuuu(addon_per_hour * multiplicador, wage_round_mode)
            return parte_base + parte_addon
        return parte_base

    result["_ot_rate_full"]         = _taxa_cheia(1.25)
    result["_night_rate_increment"] = _taxa_cheia(0.25)
    result["_holiday_rate_full"]    = _taxa_cheia(1.0 + _holiday_premium_fixo)
    result["_jikyuu_per_min"]       = jikyuu / 60.0

    if shift_type == "absent":
        return result

    # v2.40: o toggle "有休 em Feriado Corporativo" também usa a jornada
    # normal configurada, igual ao Yukyu comum — nada mais fica com um
    # valor fixo hardcoded (nem 8h, nem qualquer outro), tudo depende da
    # configuração real do usuário (entrada, saída, intervalo, início da
    # hora extra). Antes calculava sempre jikyuu×8, inconsistente com o
    # resto do sistema, que já usa a jornada configurada em todo lugar.
    if yukyu_on_holiday and is_holiday:
        shift_type = "yukyu"

    # Determinar o turno EFETIVO para horários/limiar de OT — calculado
    # ANTES do branch de Yukyu, pra podermos usar a JORNADA NORMAL
    # configurada (não um valor fixo) mesmo quando o Yukyu é marcado sem
    # horário explícito.
    _effective_shift = base_shift if base_shift else shift_type

    if _effective_shift == "night":
        default_start, default_end, _default_ot = "20:35", "08:35", "06:35"
    elif _effective_shift in ("day", "holiday"):
        default_start, default_end, _default_ot = "08:35", "20:35", "18:35"
    elif shift_type == "yukyu":
        # Yukyu sem base_shift informado (turno real desconhecido aqui) —
        # cai no padrão diurno só como referência neutra de jornada.
        default_start, default_end, _default_ot = "08:35", "20:35", "18:35"
    else:
        return result

    # cfg_start_str/cfg_end_str (horário CONFIGURADO pelo usuário) tem
    # prioridade sobre o horário hardcoded do turno padrão — sem isso, o
    # Yukyu sem horário explícito usava "20:35"/"08:35" fixo mesmo que o
    # usuário tivesse configurado "20:30"/"08:35" (ou qualquer outro).
    default_start = cfg_start_str if cfg_start_str else default_start
    default_end   = cfg_end_str   if cfg_end_str   else default_end

    _ot_final = ot_start_str if ot_start_str else _default_ot

    if shift_type == "yukyu":
        # Jornada normal configurada (do início do turno até o início da
        # hora extra, descontando intervalo) — usada tanto como valor
        # padrão (sem horário informado) quanto como TETO máximo (com
        # horário informado). Sem esse teto, informar o horário do turno
        # INTEIRO (ex: 20:30-08:35, igual a um dia normal) contava até a
        # janela de hora extra também, pagando mais do que a jornada
        # normal — inconsistente com o Art. 39 §9: Yukyu paga o salário
        # do dia normal de trabalho, nunca mais que isso.
        _yk_start_dt = parse_hhmm(default_start)
        _yk_ot_dt    = parse_hhmm(_ot_final)
        if _yk_start_dt and _yk_ot_dt:
            _yk_gross_min = minutes_between(_yk_start_dt, _yk_ot_dt)
            _jornada_normal_min = max(0, truncate_minutes(_yk_gross_min - break_min, block, round_mode))
        else:
            _jornada_normal_min = None

        if start_str and end_str:
            # Yukyu parcial: calcular pelo horário real, SEM OT e SEM
            # noturno — mas nunca mais que a jornada normal (teto acima).
            start_dt = parse_hhmm(start_str)
            end_dt   = parse_hhmm(end_str)
            if start_dt and end_dt:
                gross_min = minutes_between(start_dt, end_dt)
                net_min   = max(0, truncate_minutes(gross_min - break_min, block, round_mode))
                if _jornada_normal_min is not None:
                    net_min = min(net_min, _jornada_normal_min)
                result["net_minutes"] = net_min
                result["base_pay"]    = shisha_gofuuu((jikyuu / 60.0) * net_min)
                result["total_gross"] = result["base_pay"]
                return result
        # Sem horário (ou horário inválido): jornada normal cheia. Não
        # mais um valor fixo de 8h — reflete o que a pessoa realmente
        # ganharia num dia comum de trabalho.
        if _jornada_normal_min is not None:
            result["net_minutes"] = _jornada_normal_min
            result["base_pay"]    = shisha_gofuuu((jikyuu / 60.0) * _jornada_normal_min)
        else:
            # Fallback final (não deveria ocorrer com horários válidos)
            result["base_pay"] = shisha_gofuuu(jikyuu * 8)
        result["total_gross"] = result["base_pay"]
        return result

    if _effective_shift not in ("night", "day", "holiday"):
        return result

    s_str = start_str if start_str else default_start
    e_str = end_str if end_str else default_end

    start_dt = parse_hhmm(s_str)
    end_dt   = parse_hhmm(e_str)
    ot_dt    = parse_hhmm(_ot_final)

    if not start_dt or not end_dt or not ot_dt:
        return result

    # Ancorar end_dt/ot_dt ao dia certo relativo ao início do turno — a
    # fórmula antiga não precisava disso (minutes_between() já resolve
    # a virada de meia-noite internamente, via diferença relativa), mas
    # a engine de linha do tempo (v2.38) compara datas diretamente, e
    # sem ancorar corretamente, QUALQUER horário "menor" que o de início
    # (ex: 06:35 vs entrada 20:30) seria interpretado como ainda no
    # MESMO dia, marcando o turno inteiro como hora extra por engano.
    # Ancorar aqui de uma vez é seguro pros dois caminhos (minutes_between
    # continua funcionando igual com datas já ancoradas).
    if end_dt <= start_dt:
        end_dt += timedelta(days=1)
    if ot_dt <= start_dt:
        ot_dt += timedelta(days=1)

    # Resolver os intervalos informados (se houver) para datetime ancorado
    _resolved_periods = []
    if break_periods:
        for _bp_s, _bp_e in break_periods:
            _bs = _anchor_to_shift(start_dt, _bp_s)
            _be = _anchor_to_shift(_bs, _bp_e) if _bs else None
            if _bs and _be:
                _resolved_periods.append((_bs, _be))

    if _resolved_periods:
        # ── Engine de linha do tempo (v2.38) ──────────────────────
        # Quando a POSIÇÃO real do intervalo é conhecida (não só a
        # duração), constrói a linha do tempo do turno inteira, corta
        # nos pontos onde a classificação muda (intervalo, hora extra,
        # fronteiras do adicional noturno 22h/5h), e só então soma os
        # minutos de cada categoria. Isso resolve, por construção, casos
        # que a fórmula antiga (baseada em totais) não conseguia tratar
        # corretamente: intervalo parcialmente noturno, intervalo dentro
        # da janela de hora extra, múltiplos intervalos. Sugestão de
        # auditoria externa do projeto — ver PROBLEMAS_RECORRENTES.md.
        segmentos = build_timeline_segments(start_dt, end_dt, ot_dt, _resolved_periods)
        trabalhados = [s for s in segmentos if not s["is_break"]]
        net_min     = sum(s["minutes"] for s in trabalhados)
        raw_ot_min  = sum(s["minutes"] for s in trabalhados if s["is_overtime"])
        raw_night_min = sum(s["minutes"] for s in trabalhados if s["is_night"])
        result["net_minutes"] = net_min
        jikyuu_per_min = jikyuu / 60.0
        # Arredondamento por rubrica, igual ao caminho antigo — mas sem
        # precisar de nenhum "min(x, net_min)" como rede de segurança,
        # já que a soma dos segmentos nunca pode passar do total do turno
        ot_min    = truncate_minutes(raw_ot_min, block, round_mode)
        night_min = truncate_minutes(raw_night_min, block, round_mode)
        result["overtime_minutes"] = ot_min
        result["regular_minutes"]  = net_min - ot_min
        result["night_minutes"]    = night_min
    else:
        # ── Fórmula original (v2.9-v2.33) ─────────────────────────
        # Mantida INTACTA — validada contra 5 holerites reais (2021,
        # 2022, fev/mar/abr 2026) com ¥0 de diferença. Só entra aqui
        # quando não há informação de POSIÇÃO do intervalo (a maioria
        # dos usuários, que só configuram a duração) — sem essa
        # informação, a engine de linha do tempo não tem como saber
        # onde cortar, então não haveria ganho de precisão em trocar.
        gross_min = minutes_between(start_dt, end_dt)
        net_min   = max(0, truncate_minutes(gross_min - break_min, block, round_mode))

        result["net_minutes"]      = net_min
        jikyuu_per_min             = jikyuu / 60.0
        _start_to_ot  = minutes_between(start_dt, ot_dt)
        _start_to_end = minutes_between(start_dt, end_dt)
        if _start_to_end > _start_to_ot:
            raw_ot_min = _start_to_end - _start_to_ot
        else:
            raw_ot_min = 0
        # Hora extra arredondada SEPARADAMENTE a partir do valor bruto (não
        # derivada do net_min já truncado) — regra MHLW 昭63.3.14 基発150号:
        # cada rubrica é arredondada por dia, individualmente, antes de somar
        # o mês. Ainda limitada ao net_min como teto de sanidade.
        ot_min = min(truncate_minutes(raw_ot_min, block, round_mode), net_min)
        result["overtime_minutes"] = ot_min
        result["regular_minutes"]  = net_min - ot_min
        raw_night_min = night_minutes_in_range(start_dt, end_dt)
        # Desconto simplificado de intervalo dentro da janela noturna —
        # alternativa à posição exata (que exigiria a engine de linha do
        # tempo completa). Ex: 420min (7h) - 45min configurados = 375min
        # (6,25h). Default 0 = comportamento idêntico a antes.
        if night_interval_minutes > 0:
            raw_night_min = max(0, raw_night_min - night_interval_minutes)
        # Adicional noturno também arredondado separadamente a partir do bruto,
        # em vez de só herdar o cap do net_min sem arredondamento próprio.
        night_min                  = min(truncate_minutes(raw_night_min, block, round_mode), net_min)
        result["night_minutes"]    = night_min
    # IMPORTANTE: a taxa por HORA é arredondada pro yen mais próximo ANTES
    # de multiplicar pelas horas trabalhadas — não o valor total no final.
    # Confirmado com planilha de referência do usuário e validado contra
    # 5 holerites reais (2 jikyuu diferentes, 2 anos diferentes): bate
    # exato. Arredondar só no final (como antes) deixava um resíduo de
    # ~0,03%-0,14%, que parecia ruído mas era essa regra específica.
    #
    # v2.39: CORRIGIDO — base_pay usava net_min (horas regulares + horas
    # de hora extra somadas), com overtime_pay mostrando só o incremento
    # de 25%. Isso dava um TOTAL certo, mas a DIVISÃO entre "Salário
    # Base" e "Hora Extra" saía bem diferente do holerite real, que
    # separa 所定内 (só horas regulares) de 所定外 (só horas de hora
    # extra, à taxa CHEIA de 1,25x) como categorias sem sobreposição.
    # Mesma lógica pra domingo/feriado: 公出手当 no holerite real é a
    # taxa CHEIA (1,35x) sobre as horas trabalhadas nesse dia — nenhuma
    # dessas horas aparece em 基本給. Comparado direto contra os 5
    # holerites reais (fev/mar/abr 2026): confirma ¥0 de diferença tanto
    # no total quanto em cada rubrica individual, agora sim.
    # v2.56: dia de 休日出勤 configurado como "normal" (kyujitsu_rate_mode
    # ="normal") não é tratado como feriado aqui — é uma ramificação de
    # cálculo DIFERENTE, não só uma troca de multiplicador. Sem essa
    # separação explícita, bastaria zerar _holiday_premium_fixo e ainda
    # cairia no bloco de baixo (holiday_pay=taxa×horas, base_pay=0),
    # que não é o mesmo que 基本給+残業 de um dia comum.
    _treat_as_holiday = is_holiday and not _kyujitsu_normal_day
    if _treat_as_holiday:
        # holiday_pay = SÓ as horas trabalhadas × taxa cheia de domingo
        # (1,35x), sem noturno misturado dentro dessa linha — confere
        # exato com 公出手当/法定休出 do holerite real (¥23.892/domingo).
        #
        # night_pay, porém, é uma linha SEPARADA e INDEPENDENTE no
        # holerite (深夜手当) — soma as horas noturnas de TODOS os dias,
        # incluindo domingo/feriado, à taxa noturna normal (sem premium
        # de domingo misturado). NÃO deve ser zerada aqui — validado
        # contra holerite real: 2 domingos × 6,25h noturno + 16 dias
        # normais × 6,25h = 112,5h no total, batendo exato com os
        # ¥45.338 reais de 深夜手当 do mês.
        holiday_rate_full       = _taxa_cheia(1.0 + _holiday_premium_fixo)
        night_rate_increment    = _taxa_cheia(0.25)
        ot_rate_full            = _taxa_cheia(1.25)  # exposto p/ consistência, não usado hoje
        # 延長 em domingo/feriado entra NAS HORAS DE DOMINGO, à taxa de
        # 1,35x — não como hora extra genérica (1,25x). Bug real: antes
        # o 延長 sempre ia pra overtime_pay/overtime_minutes, que nem é
        # somado no total mensal em dias de domingo (só holiday_pay e
        # night_pay são lidos pra domingo em compute_monthly_forecast) —
        # o minuto extra era calculado aqui dentro e depois descartado.
        _holiday_min_total       = net_min + extra_minutes
        result["base_pay"]      = 0
        result["overtime_pay"]  = 0
        result["night_pay"]     = shisha_gofuuu(night_rate_increment * (night_min / 60.0), wage_round_mode)
        result["holiday_pay"]   = shisha_gofuuu(holiday_rate_full * (_holiday_min_total / 60.0), wage_round_mode)
        result["net_minutes"]   = _holiday_min_total
    else:
        # base_pay cobre SÓ as horas regulares — hora extra é 100%
        # coberta por overtime_pay à taxa cheia, sem sobreposição.
        result["base_pay"]      = shisha_gofuuu(jikyuu_per_min * result["regular_minutes"], wage_round_mode)
        ot_rate_full            = _taxa_cheia(1.25)
        night_rate_increment    = _taxa_cheia(0.25)
        holiday_rate_full       = _taxa_cheia(1.0 + _holiday_premium_fixo)  # exposto p/ consistência
        result["overtime_pay"]  = shisha_gofuuu(ot_rate_full * (ot_min / 60.0), wage_round_mode)
        result["night_pay"]     = shisha_gofuuu(night_rate_increment * (night_min / 60.0), wage_round_mode)
        result["holiday_pay"]   = 0

    # As chaves _ot_rate_full/_night_rate_increment/_holiday_rate_full/
    # _jikyuu_per_min já foram definidas no início da função (antes de
    # qualquer early-return) — não precisam ser reatribuídas aqui, os
    # valores são idênticos (mesma _taxa_cheia, mesmos parâmetros).

    # 延長 em dia NORMAL (não feriado) — hora extra genérica, à taxa
    # cheia de 1,25x, somada em overtime_pay/overtime_minutes.
    if extra_minutes > 0 and not _treat_as_holiday:
        _extra_rate = _taxa_cheia(1.25)
        extra_pay = shisha_gofuuu((_extra_rate / 60.0) * extra_minutes, wage_round_mode)
        result["overtime_pay"]     += extra_pay
        result["overtime_minutes"] = result.get("overtime_minutes", 0) + extra_minutes

    result["total_gross"]  = (result["base_pay"] + result["overtime_pay"]
                               + result["night_pay"] + result["holiday_pay"])
    return result


def generate_4x2_calendar(anchor_date: date, year: int, month: int, group: str = "A",
                           anchor_group: str = None) -> dict:
    """Ciclo 4x2 (4 dias trabalho + 2 folga) com 3 turmas rotativas.

    `anchor_date` é o dia 1 de trabalho do grupo `anchor_group` (o grupo
    que estava selecionado quando a data foi definida/alterada pela
    última vez). Ao trocar de grupo SEM alterar a data, o calendário do
    novo grupo é recalculado automaticamente pela relação de 2 dias entre
    turmas — confirmado contra planilha real de escala da fábrica (Grupo
    A folga qui/sex, B folga dom/sáb, C folga ter/qua, nunca duas turmas
    folgando juntas).

    Se `anchor_group` não for informado, assume igual a `group` (a data
    é o dia 1 do próprio grupo selecionado, sem deslocamento — caso mais
    comum: usuário nunca trocou de grupo depois de definir a data).
    """
    GROUP_OFFSET = {"A": 0, "B": 2, "C": 4}
    if anchor_group is None:
        anchor_group = group
    offset = GROUP_OFFSET.get(group, 0) - GROUP_OFFSET.get(anchor_group, 0)
    result, first_day, last_day = {}, date(year, month, 1), date(year, month, 28)
    for d in range(28, 32):
        try:    last_day = date(year, month, d)
        except ValueError: break
    cursor = first_day
    while cursor <= last_day:
        delta = ((cursor - anchor_date).days - offset) % 6
        if delta < 0:
            delta = (delta % 6 + 6) % 6
        result[cursor.day] = "work" if delta < 4 else "off"
        cursor += timedelta(days=1)
    return result


def generate_weekly_calendar(year: int, month: int) -> dict:
    """5x2 fixo: segunda a sexta = work, sábado/domingo = off."""
    result, first_day, last_day = {}, date(year, month, 1), date(year, month, 28)
    for d in range(28, 32):
        try:    last_day = date(year, month, d)
        except ValueError: break
    cursor = first_day
    while cursor <= last_day:
        # weekday(): 0=segunda ... 5=sábado, 6=domingo
        result[cursor.day] = "off" if cursor.weekday() >= 5 else "work"
        cursor += timedelta(days=1)
    return result


def generate_alternating_calendar(anchor_date: date, year: int, month: int) -> dict:
    """Alternado semanal: 1 semana inteira em um turno, próxima semana no outro.
    Retorna dict {day: ("work"|"off", "day"|"night")} indicando status e turno.
    Semanas contam a partir da segunda-feira da anchor_date.
    """
    result, first_day, last_day = {}, date(year, month, 1), date(year, month, 28)
    for d in range(28, 32):
        try:    last_day = date(year, month, d)
        except ValueError: break

    # Segunda-feira da semana da âncora
    anchor_monday = anchor_date - timedelta(days=anchor_date.weekday())

    cursor = first_day
    while cursor <= last_day:
        cursor_monday = cursor - timedelta(days=cursor.weekday())
        weeks_diff = (cursor_monday - anchor_monday).days // 7
        # Semana par = turno A (dia), semana ímpar = turno B (noite)
        shift = "day" if weeks_diff % 2 == 0 else "night"
        status = "off" if cursor.weekday() >= 5 else "work"
        result[cursor.day] = (status, shift)
        cursor += timedelta(days=1)
    return result


def generate_alternating_monthly_calendar(shift_anchor_date: date, year: int, month: int,
                                           rest_pattern: str = "5x2",
                                           rest_anchor_date: date = None,
                                           group: str = "A", anchor_group: str = None) -> dict:
    """Alternado mensal: 1 mês inteiro em um turno, próximo mês no outro.
    Retorna dict {day: ("work"|"off", "day"|"night")}.

    Duas datas independentes:
    - `shift_anchor_date`: qualquer dia do PRIMEIRO MÊS diurno — define a
      alternância dia/noite (meses contados a partir do mês dessa data).
    - `rest_anchor_date`: só usado quando rest_pattern="4x2" — é o
      `anchor_date` do padrão de folga 4×2 (mesmo mecanismo de Grupo A/B/C
      e `anchor_group` já usado no ciclo 4×2 puro). Se não informado,
      usa `shift_anchor_date` como referência.

    `rest_pattern`:
    - "5x2" (padrão): folga sábado/domingo, igual ao alternado semanal.
    - "4x2": folga conforme o ciclo 4×2 (4 dias trabalho + 2 folga),
      respeitando Grupo A/B/C — reaproveita `generate_4x2_calendar`.
    """
    result, first_day, last_day = {}, date(year, month, 1), date(year, month, 28)
    for d in range(28, 32):
        try:    last_day = date(year, month, d)
        except ValueError: break

    anchor_month_start = shift_anchor_date.replace(day=1)
    months_diff = (year - anchor_month_start.year) * 12 + (month - anchor_month_start.month)
    shift = "day" if months_diff % 2 == 0 else "night"

    if rest_pattern == "4x2":
        _rest_anchor = rest_anchor_date if rest_anchor_date else shift_anchor_date
        rest_cal = generate_4x2_calendar(_rest_anchor, year, month, group, anchor_group)
        cursor = first_day
        while cursor <= last_day:
            result[cursor.day] = (rest_cal.get(cursor.day, "off"), shift)
            cursor += timedelta(days=1)
    else:
        cursor = first_day
        while cursor <= last_day:
            status = "off" if cursor.weekday() >= 5 else "work"
            result[cursor.day] = (status, shift)
            cursor += timedelta(days=1)
    return result


def _add_months(d: date, months: int) -> date:
    """Soma `months` meses a uma data, ajustando o dia se o mês de
    destino for mais curto (ex: 31/jan + 1 mês = 28/fev, não erro)."""
    month_idx = d.month - 1 + months
    year = d.year + month_idx // 12
    month = month_idx % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def calcular_yukyu(hire_date: date, today: date, usage_dates: list) -> dict:
    """Calcula o saldo de 有給休暇 (Yukyu) conforme Art. 39 da Lei
    Trabalhista Japonesa (労働基準法), para trabalhador de 5+ dias/semana
    (tabela cheia — não cobre 比例付与/proporcional de part-time).

    Concessões (meses desde a admissão → dias concedidos):
    6º mês=10, 1a6m=11, 2a6m=12, 3a6m=14, 4a6m=16, 5a6m=18, 6a6m+=20
    (permanece 20/ano a cada 12 meses depois de 6a6m).

    Cada concessão expira 2 anos após ser concedida (Art. 115) — o saldo
    é consumido na ordem mais antiga primeiro (FIFO), a mesma lógica que
    a legislação usa para não desperdiçar dias prestes a vencer.

    ⚠️ NÃO verifica a regra de 80% de presença no período aquisitivo —
    assume elegibilidade. Ver aba Ajuda para essa limitação documentada.

    `usage_dates`: lista de `date` — cada uma representa 1 dia de Yukyu
    já registrado no calendário (status="yukyu").
    """
    MARCOS_MESES_DIAS = [
        (6, 10), (18, 11), (30, 12), (42, 14),
        (54, 16), (66, 18), (78, 20),
    ]

    grants = []
    for meses, dias in MARCOS_MESES_DIAS:
        gd = _add_months(hire_date, meses)
        if gd <= today:
            grants.append((gd, dias))
    # Depois de 6a6m (78 meses), continua concedendo 20 dias a cada 12 meses
    meses_extra = 78 + 12
    while True:
        gd = _add_months(hire_date, meses_extra)
        if gd > today:
            break
        grants.append((gd, 20))
        meses_extra += 12

    grants.sort(key=lambda g: g[0])
    ledger = [
        {"grant_date": gd, "dias": dias, "expiry": _add_months(gd, 24), "usado": 0}
        for gd, dias in grants
    ]

    usos_invalidos = []
    for u in sorted(usage_dates):
        alvo = None
        for g in ledger:
            if g["grant_date"] <= u < g["expiry"] and g["usado"] < g["dias"]:
                alvo = g
                break
        if alvo:
            alvo["usado"] += 1
        else:
            usos_invalidos.append(u)

    saldo_disponivel = sum(g["dias"] - g["usado"] for g in ledger if g["expiry"] > today)
    total_concedido   = sum(g["dias"] for g in ledger)
    total_usado        = sum(g["usado"] for g in ledger)
    total_expirado      = sum(g["dias"] - g["usado"] for g in ledger if g["expiry"] <= today)

    proxima_concessao = None
    if grants:
        ultimo_marco_meses = None
        for meses, _ in MARCOS_MESES_DIAS:
            if _add_months(hire_date, meses) > today:
                ultimo_marco_meses = meses
                break
        if ultimo_marco_meses is None:
            # Já passou de todos os marcos fixos; próxima é a anual de 20
            m = 78
            while _add_months(hire_date, m) <= today:
                m += 12
            proxima_concessao = (_add_months(hire_date, m), 20)
        else:
            dias_marco = next(d for m, d in MARCOS_MESES_DIAS if m == ultimo_marco_meses)
            proxima_concessao = (_add_months(hire_date, ultimo_marco_meses), dias_marco)
    else:
        # Ainda nenhuma concessão — a próxima é a primeira (6 meses)
        proxima_concessao = (_add_months(hire_date, 6), 10)

    return {
        "saldo_disponivel": saldo_disponivel,
        "total_concedido": total_concedido,
        "total_usado": total_usado,
        "total_expirado": total_expirado,
        "usos_invalidos": usos_invalidos,
        "proxima_concessao_data": proxima_concessao[0] if proxima_concessao else None,
        "proxima_concessao_dias": proxima_concessao[1] if proxima_concessao else None,
        "detalhe_concessoes": ledger,
    }


CYCLE_CFG_KEYS = ("cycle_type", "group", "anchor_date", "anchor_group",
                  "alt_monthly_rest_pattern", "shift_anchor_date")


def cycle_cfg_from_settings(s: dict) -> dict:
    """Extrai de `settings` só os campos que definem a ESCALA (ciclo/grupo/
    data-âncora). v2.61: usado para congelar a escala anterior numa 'era'."""
    return {k: s.get(k) for k in CYCLE_CFG_KEYS}


def cycle_cfg_for_date(d: date, current_cfg: dict, eras: list = None) -> dict:
    """Escala em vigor no dia `d`. `eras` = lista de escalas ANTIGAS, cada uma
    com {"until": "AAAA-MM-DD", ...campos da escala}: vale para datas
    ANTERIORES a `until` (e a partir do `until` da era anterior). Datas
    iguais ou posteriores ao maior `until` usam `current_cfg` (a escala
    atual da ⚙️ Config). Sem eras = comportamento idêntico ao de antes."""
    parsed = []
    for era in (eras or []):
        try:
            parsed.append((date.fromisoformat(str(era.get("until"))), era))
        except Exception:
            continue
    parsed.sort(key=lambda t: t[0])
    for until, era in parsed:
        if d < until:
            return era
    return current_cfg


def _generate_cycle_single(cfg: dict, year: int, month: int) -> tuple:
    """Gera (cycle, alt_shift_map) de UMA escala para o mês inteiro."""
    ctype = cfg.get("cycle_type") or "4x2"
    group = cfg.get("group") or "A"
    try:
        anchor = date.fromisoformat(str(cfg.get("anchor_date")))
    except Exception:
        anchor = date(year, month, 1)
    if ctype == "5x2":
        return generate_weekly_calendar(year, month), {}
    if ctype == "alternating":
        raw = generate_alternating_calendar(anchor, year, month)
        return ({d: st for d, (st, sh) in raw.items()},
                {d: sh for d, (st, sh) in raw.items()})
    if ctype == "alternating_monthly":
        try:
            shift_anchor = date.fromisoformat(str(cfg.get("shift_anchor_date") or cfg.get("anchor_date")))
        except Exception:
            shift_anchor = anchor
        raw = generate_alternating_monthly_calendar(
            shift_anchor, year, month,
            rest_pattern=cfg.get("alt_monthly_rest_pattern") or "5x2",
            rest_anchor_date=anchor, group=group,
            anchor_group=cfg.get("anchor_group"),
        )
        return ({d: st for d, (st, sh) in raw.items()},
                {d: sh for d, (st, sh) in raw.items()})
    return generate_4x2_calendar(anchor, year, month, group, cfg.get("anchor_group")), {}


def generate_cycle_for_month(year: int, month: int, current_cfg: dict,
                             eras: list = None) -> tuple:
    """Ciclo do mês dia a dia, respeitando as eras (v2.61). Retorna
    (cycle, alt_shift_map): `alt_shift_map` só tem os dias cuja escala
    em vigor é alternada — os demais dias NÃO entram, então o turno
    volta ao padrão da ⚙️ Config naquele dia."""
    cycle, alt_map, cache = {}, {}, {}
    for dn in range(1, calendar.monthrange(year, month)[1] + 1):
        cfg = cycle_cfg_for_date(date(year, month, dn), current_cfg, eras)
        if id(cfg) not in cache:
            cache[id(cfg)] = _generate_cycle_single(cfg, year, month)
        c, a = cache[id(cfg)]
        cycle[dn] = c.get(dn, "off")
        if dn in a:
            alt_map[dn] = a[dn]
    return cycle, alt_map


def compute_monthly_forecast(
    year: int, month: int, jikyuu: int, anchor_date: date, group: str,
    holiday_days: list, day_overrides: dict, odd_month_bonus: int, extra_bonus: int,
    deduction_mode: str, fixed_deduction: int, history_avg_deduction: float, block: int,
    shift_type_cfg: str = "", cfg_start: str = "", cfg_end: str = "",
    cfg_break: int = 65, cfg_ot: str = "",
    corp_holiday_days: list = None,
    cycle_type: str = "4x2",
    alt_start_day: str = "08:35", alt_end_day: str = "20:35",
    alt_start_night: str = "20:35", alt_end_night: str = "08:35",
    fixed_monthly_bonus: int = 0,  # adicional fixo todo mês (liderança, etc.)
    monthly_allowance: int = 0,  # abono mensal SEPARADO — nunca entra no
                                  # cálculo de arredondamento de extra/
                                  # noturno/domingo, só soma no bruto
    round_mode: str = "truncate",
    wage_round_mode: str = "up",
    use_leader_addon: bool = False, leader_addon_hours: float = 168,
    night_interval_minutes: int = 0,
    anchor_group: str = None,
    alt_monthly_rest_pattern: str = "5x2", shift_anchor_date: date = None,
    break_periods: list = None,
    cycle_eras: list = None,  # v2.61: escalas antigas congeladas (ver cycle_cfg_for_date)
    kyujitsu_rate_mode: str = "1.35",  # v2.56: taxa configurável de
        # 休日出勤 (所定休日) — "1.35" (padrão), "1.25", ou "normal" (dia
        # comum, sem taxa de feriado). Domingo (法定休日) NUNCA usa esse
        # parâmetro — continua sempre 1,35x fixo por lei, ver
        # holiday_kind="legal" abaixo.
) -> dict:
    # ── Seleção do ciclo (v2.61: dia a dia, respeitando as eras) ──
    _cur_cfg = {
        "cycle_type": cycle_type, "group": group,
        "anchor_date": anchor_date.isoformat() if anchor_date else None,
        "anchor_group": anchor_group,
        "alt_monthly_rest_pattern": alt_monthly_rest_pattern,
        "shift_anchor_date": shift_anchor_date.isoformat() if shift_anchor_date else None,
    }
    cycle, _alt_shift_map = generate_cycle_for_month(year, month, _cur_cfg, cycle_eras)

    _stype        = shift_type_cfg if shift_type_cfg else ("night" if group == "B" else "day")
    default_shift = _stype
    _start        = cfg_start if cfg_start else ("20:35" if _stype == "night" else "08:35")
    _end          = cfg_end   if cfg_end   else ("08:35" if _stype == "night" else "20:35")
    _break        = cfg_break if cfg_break else 65
    _ot           = cfg_ot    if cfg_ot    else ("06:35" if _stype == "night" else "18:35")
    total_base = total_ot = total_night = total_holiday = total_legal = total_abono = 0
    total_yukyu = 0
    total_ot_min = total_night_min = total_regular_min = 0
    total_holiday_min = total_legal_min = total_yukyu_min = 0
    # v2.56: _rate_holiday ÚNICO foi separado em _rate_legal (domingo,
    # sempre 1,35x) e _rate_kyujitsu (休日出勤, taxa configurável) — bug
    # real corrigido: com um único _rate_holiday capturado a cada
    # iteração do loop (última sobrescreve), se domingo (1,35x) e
    # 休日出勤 (ex: 1,25x) coexistissem no mesmo mês, total_holiday e
    # total_legal no final usariam QUALQUER que fosse a taxa do último
    # dia iterado, não a taxa correta de cada categoria — mesmo padrão
    # de bug "decisão vs. agregação divergindo" do PROBLEMAS_RECORRENTES
    # #31, prevenido aqui ANTES de acontecer.
    _rate_ot = _rate_night = _rate_legal = _rate_kyujitsu = _rate_base = 0
    days_normal = days_holiday = days_legal = days_yukyu = 0

    _base_shift_vars = (default_shift, _start, _end, _ot)
    for day_num, cycle_status in cycle.items():
        # v2.61: a cada dia volta ao turno-base da ⚙️ Config; só dias de
        # escala alternada (presentes no mapa) trocam de turno.
        default_shift, _start, _end, _ot = _base_shift_vars
        if day_num in _alt_shift_map:
            _day_shift = _alt_shift_map[day_num]
            default_shift = _day_shift
            if _day_shift == "day":
                _start, _end, _ot = alt_start_day, alt_end_day, (cfg_ot if cfg_ot else "18:35")
            else:
                _start, _end, _ot = alt_start_night, alt_end_night, (cfg_ot if cfg_ot else "06:35")
        ov        = day_overrides.get(str(day_num), {})
        status    = ov.get("status", "normal")   # "normal","absent","yukyu","holiday","legal"
        start_str = ov.get("start", "")
        end_str   = ov.get("end", "")
        break_min = int(ov.get("break_min", _break) or _break)
        yukyu_hol = ov.get("yukyu_on_holiday", False)
        has_time  = bool(start_str)              # tem horário registrado manualmente
        day_abono = int(ov.get("abono", 0) or 0)   # abono/vale do dia
        day_extra_min = int(ov.get("extra_minutes", 0) or 0)  # 延長 do dia
        is_holiday = day_num in holiday_days
        # Feriado CORPORATIVO especificamente — separado do is_holiday
        # mesclado (nacional+corporativo) acima. Só feriado corporativo
        # significa "fábrica fechada por decisão da empresa"; feriado
        # NACIONAL sozinho não implica isso — muitas fábricas funcionam
        # normal em feriado nacional, seguindo a escala normalmente.
        is_corp_hol = day_num in (corp_holiday_days or [])

        try:
            weekday = date(year, month, day_num).weekday()
            is_sunday = (weekday == 6)
        except Exception:
            is_sunday = False

        # ── Regras por STATUS (o que foi salvo no day_overrides) ──────
        # Reestruturado para tratar 3 sinais como INDEPENDENTES, sem
        # ordem de prioridade frágil entre eles:
        #   1. cycle_status — só a escala (4x2/5x2/alternado) decide se
        #      o dia É PREVISTO pra trabalho ou não. NUNCA alterado por
        #      feriado ou domingo.
        #   2. is_holiday / is_sunday — só CARACTERÍSTICAS do dia no
        #      calendário. NUNCA alteram a escala.
        #   3. status (override manual) — só isso define COMO calcular.
        #
        # "\"absent\"  → falta → pular (¥0)\n"
        # "\"yukyu\"   → férias → jornada normal configurada, sem OT/noturno\n"
        # "\"holiday\"/\"legal\" → marcado manualmente → taxa cheia 1,35x\n"
        # "\"normal\"  → depende SÓ da escala (cycle_status), nunca de\n"
        #              feriado sozinho:\n"
        #   escala=off  + sem registro         → não trabalhou → pular\n"
        #   escala=off  + horário/yukyu_hol    → trabalhou na folga\n"
        #   escala=work + domingo              → taxa cheia 1,35x (sempre,\n"
        #                                         independente de feriado\n"
        #                                         corporativo também marcado)\n"
        #   escala=work + feriado (sem domingo)+ sem registro → feriado\n"
        #                                         corporativo/nacional NÃO\n"
        #                                         remunerado por padrão\n"
        #   escala=work + feriado + horário    → trabalhou no feriado\n"
        #   escala=work (sem feriado/domingo)  → turno normal\n"

        if status == "absent":
            continue   # falta — ¥0, não entra no cálculo

        elif status == "yukyu":
            shift_type = "yukyu"

        elif status in ("holiday", "legal"):
            # Marcado manualmente como feriado/domingo
            shift_type = "holiday"

        elif cycle_status == "off":
            # Dia de folga na ESCALA — feriado/domingo aqui não mudam
            # nada, só um dia que já não era previsto pra trabalhar.
            if has_time:
                shift_type = "holiday"   # trabalhou na folga → +35%
            elif yukyu_hol and is_holiday:
                shift_type = "yukyu"     # yukyu em feriado
            else:
                continue   # folga sem registro → não trabalhou

        else:
            # Dia PREVISTO pra trabalho pela escala (cycle_status=="work").
            # v2.54: usa is_corp_hol especificamente, NÃO o is_holiday
            # mesclado (nacional+corporativo) — bug real corrigido:
            # feriado NACIONAL sozinho (sem feriado corporativo marcado
            # em cima) estava sendo tratado como "fábrica fechada por
            # padrão", igual feriado corporativo. Confirmado com caso
            # real: 29/04/2026 é 昭和の日 (feriado nacional) e dia normal
            # de trabalho na escala do usuário — a fábrica dele funciona
            # normal em feriado nacional, só fecha quando o feriado
            # CORPORATIVO é explicitamente marcado. Feriado nacional
            # sozinho agora é só informativo (bandeira + borda no
            # calendário), sem nenhum efeito no cálculo — segue a
            # escala normalmente, a menos que também seja domingo ou
            # tenha outra marcação (falta, yukyu, feriado corporativo).
            #
            # Feriado CORPORATIVO sem horário registrado continua vencendo
            # sobre domingo — fábrica fechada é fábrica fechada, mesmo
            # caindo num domingo. Só vira "domingo trabalhado" se tiver
            # horário registrado (trabalhou mesmo com a fábrica fechada)
            # ou status "early" (Saída Antecipada, marcado deliberadamente
            # mesmo sem preencher os campos de horário).
            if is_corp_hol and (has_time or status == "early"):
                shift_type = "holiday"   # trabalhou apesar do feriado corporativo → +35%
            elif is_corp_hol and yukyu_hol:
                shift_type = "yukyu"     # yukyu em feriado corporativo
            elif is_corp_hol:
                continue   # feriado corporativo sem registro → fábrica fechada, não trabalhou
            elif is_sunday:
                shift_type = "holiday"   # domingo trabalhado — sempre conta, feriado nacional ou não
            elif status == "early":
                shift_type = default_shift   # horário real descontado automaticamente
            else:
                shift_type = default_shift   # dia normal de trabalho (inclusive feriado nacional sozinho)


        # Horários: override manual > configuração do usuário > padrão
        eff_start = start_str if start_str else _start
        eff_end   = end_str   if end_str   else _end
        eff_break = break_min if break_min != 65 else _break
        # Taxa premium (1,35x) segue o shift_type JÁ DECIDIDO acima, não
        # um recálculo separado com is_holiday mesclado (nacional+
        # corporativo) — bug real corrigido: usar is_holiday aqui
        # forçava a taxa de feriado mesmo em dias que a decisão de
        # shift_type já tinha corretamente tratado como "dia normal"
        # (feriado nacional sozinho, sem fábrica fechada).
        is_pay_holiday = (shift_type == "holiday")
        # v2.56: domingo (法定休日) vs 休日出勤 (所定休日) — MESMA condição
        # usada na agregação abaixo (linha "if _is_domingo_legal:"),
        # calculada uma vez só aqui e reaproveitada nos dois lugares —
        # exatamente pra não repetir o bug de decisão-vs-agregação
        # divergindo uma quarta vez (ver PROBLEMAS_RECORRENTES #31).
        _is_domingo_legal = (is_sunday and status != "yukyu") or status == "legal"
        _holiday_kind_pay = "legal" if _is_domingo_legal else "kyujitsu"
        pay = calculate_shift_pay(
            jikyuu=jikyuu, shift_type=shift_type,
            start_str=eff_start, end_str=eff_end,
            break_min=eff_break, block=block,
            is_holiday=is_pay_holiday, yukyu_on_holiday=yukyu_hol,
            holiday_kind=_holiday_kind_pay,
            kyujitsu_rate_mode=kyujitsu_rate_mode,
            base_shift=default_shift,  # turno real do funcionário (night/day),
                                        # usado para horários/limiar de OT mesmo
                                        # quando shift_type="holiday"
            round_mode=round_mode,
            wage_round_mode=wage_round_mode,
            use_leader_addon=use_leader_addon,
            leader_addon_amount=fixed_monthly_bonus,
            leader_addon_hours=leader_addon_hours,
            night_interval_minutes=night_interval_minutes,
            extra_minutes=day_extra_min,
            ot_start_str=_ot,  # horário configurado de início da hora extra
            cfg_start_str=_start, cfg_end_str=_end,  # horário de entrada/saída configurado
            break_periods=break_periods,
        )
        # v2.56: 休日出勤 com kyujitsu_rate_mode="normal" não entra mais
        # aqui como feriado — calculate_shift_pay já devolveu o pay dict
        # no formato de DIA COMUM (regular_minutes/overtime_minutes
        # populados, holiday_pay=0), então a agregação precisa mandar
        # esse dia pro MESMO bucket de "dia normal" lá embaixo, senão a
        # decisão (calculate_shift_pay) e a agregação (aqui) divergem —
        # o mesmo padrão de bug do PROBLEMAS_RECORRENTES #31, dessa vez
        # prevenido antes de acontecer, não corrigido depois.
        _is_kyujitsu_normal_day = (
            shift_type == "holiday" and not _is_domingo_legal
            and kyujitsu_rate_mode == "normal"
        )
        if _is_domingo_legal:
            # total_legal recebe SÓ a parcela de domingo (holiday_pay,
            # taxa 1,35x) — não pay["total_gross"] inteiro, porque agora
            # que night_pay deixou de ser zerado em dias de domingo,
            # somar o total_gross aqui DUPLICARIA o valor do noturno
            # (uma vez aqui, outra vez em total_night logo abaixo).
            #
            # is_sunday sozinho (sem "and not is_holiday") — domingo tem
            # prioridade sobre feriado corporativo/nacional, igual à
            # decisão de shift_type acima. Bug real corrigido: a condição
            # antiga excluía um domingo TAMBÉM marcado como feriado
            # corporativo dessa agregação, e ele caía por engano no
            # bloco de "dia normal" mais abaixo, mesmo com shift_type
            # já corretamente definido como "holiday".
            total_legal_min += pay["net_minutes"]
            total_night_min += pay["night_minutes"]  # mesmo em domingo
            days_legal  += 1
            _rate_legal = pay["_holiday_rate_full"]  # sempre 1,35x (domingo)
        elif shift_type == "holiday" and not _is_kyujitsu_normal_day:
            # v2.54: usa shift_type diretamente (já decidido acima),
            # não status=="holiday" or is_holiday recalculado à parte —
            # bug real corrigido: is_holiday mesclado (nacional+
            # corporativo) fazia QUALQUER feriado nacional cair nessa
            # categoria aqui, mesmo quando a decisão de shift_type já
            # tinha corretamente tratado o dia como "normal" (feriado
            # nacional sozinho, sem fábrica fechada). Usar shift_type
            # direto elimina de vez o risco dessas duas lógicas
            # divergirem de novo no futuro.
            total_holiday_min += pay["net_minutes"]
            total_night_min += pay["night_minutes"]
            days_holiday  += 1
            _rate_kyujitsu = pay["_holiday_rate_full"]  # 1,35x ou 1,25x, conforme config
        elif shift_type == "yukyu":
            # Separado de total_base — sem isso, o valor do Yukyu ficava
            # misturado com dias normais de trabalho em "Salário Base",
            # sem como comparar com o holerite real (que mostra Yukyu
            # como rubrica própria, com dias e horas separados).
            total_yukyu_min += pay["net_minutes"]
            if pay["base_pay"] > 0:
                days_yukyu += 1
        else:
            # Inclui dia normal de trabalho E 休日出勤 com
            # kyujitsu_rate_mode="normal" (ver _is_kyujitsu_normal_day).
            total_regular_min += pay["regular_minutes"]
            total_ot_min      += pay["overtime_minutes"]
            total_night_min   += pay["night_minutes"]
            if pay["base_pay"] > 0:
                days_normal += 1
        total_abono += day_abono
        # Taxas — CONSTANTES o mês inteiro (não dependem do dia
        # específico, só de jikyuu/adicional/modo configurados).
        # Capturadas a cada iteração por simplicidade — sempre o mesmo
        # valor, sem custo real de recomputar. _rate_legal/_rate_kyujitsu
        # só são capturadas DENTRO dos branches correspondentes acima
        # (não aqui incondicionalmente) — ver comentário na declaração
        # inicial de _rate_legal/_rate_kyujitsu sobre o bug que isso evita.
        _rate_ot      = pay["_ot_rate_full"]
        _rate_night   = pay["_night_rate_increment"]
        _rate_base    = pay["_jikyuu_per_min"]

    # Totais finais — taxa (constante o mês inteiro) × MINUTOS TOTAIS do
    # mês, arredondado UMA VEZ aqui, em vez de somar valores já
    # arredondados de cada dia individual. Evita acumular resíduo de
    # poucos yens quando as horas de uma categoria ficam espalhadas em
    # vários dias — cada arredondamento "pra cima" separado soma mais do
    # que arredondar o total do mês de uma vez, exatamente como o
    # holerite real calcula (confirmado: 33h × ¥2.011/h = ¥66.363 exato,
    # não a soma de vários dias arredondados individualmente).
    total_base    = shisha_gofuuu(_rate_base * total_regular_min, wage_round_mode)
    total_ot      = shisha_gofuuu(_rate_ot * (total_ot_min / 60.0), wage_round_mode)
    total_night   = shisha_gofuuu(_rate_night * (total_night_min / 60.0), wage_round_mode)
    total_holiday = shisha_gofuuu(_rate_kyujitsu * (total_holiday_min / 60.0), wage_round_mode)
    total_legal   = shisha_gofuuu(_rate_legal * (total_legal_min / 60.0), wage_round_mode)
    total_yukyu   = shisha_gofuuu(_rate_base * total_yukyu_min, wage_round_mode)

    applied_odd = odd_month_bonus if month % 2 == 1 else 0
    gross       = (total_base + total_ot + total_night + total_holiday + total_legal
                   + total_yukyu
                   + applied_odd + extra_bonus + total_abono + fixed_monthly_bonus
                   + monthly_allowance)
    deductions  = (fixed_deduction if deduction_mode == "fixed"
                   else shisha_gofuuu(history_avg_deduction))

    return {
        "base_pay": total_base, "overtime_pay": total_ot, "night_pay": total_night,
        "holiday_pay": total_holiday, "legal_holiday_pay": total_legal,
        "yukyu_pay": total_yukyu, "days_yukyu": days_yukyu,
        "odd_bonus": applied_odd, "extra_bonus": extra_bonus,
        "gross": gross, "deductions": deductions, "net": gross - deductions,
        "days_normal": days_normal, "days_holiday": days_holiday, "days_legal": days_legal,
        "abono_total": total_abono,
        "fixed_monthly_bonus": fixed_monthly_bonus,
        "monthly_allowance": monthly_allowance,
        "regular_hours": round(total_regular_min / 60, 1),
        "overtime_hours": round(total_ot_min / 60, 1),
        "night_hours": round(total_night_min / 60, 1),
        "holiday_hours": round(total_holiday_min / 60, 1),
        "legal_hours": round(total_legal_min / 60, 1),
        "yukyu_hours": round(total_yukyu_min / 60, 1),
    }

# ─────────────────────────────────────────────
#  BACKUP DO USUÁRIO — exportar / importar (Fase 3, v2.62.0)
#  Funções PURAS (sem Flet, sem storage): ficam neste bloco para
#  serem testáveis por test_main.py como o motor de cálculo.
# ─────────────────────────────────────────────

BACKUP_APP = "onion-payroll"
BACKUP_SCHEMA = 1
# Credenciais do PIN: NUNCA entram no arquivo de backup (decisão do Kame,
# 2026-12-06, definitiva — plano §11.3). pin_enabled sai junto: um arquivo
# com pin_enabled=True e sem hash trancaria o usuário para fora.
BACKUP_CREDENCIAIS = (
    "pin_enabled", "pin_salt", "pin_hash", "pin_algo", "pin_iter",
    "pin_recovery_method", "pin_recovery_salt", "pin_recovery_hash",
    "pin_recovery_algo", "pin_recovery_iter",
)
# Campos que pertencem ao APARELHO, não aos dados: credenciais + aceite
# legal (consentimento é de cada aparelho; nenhum consentimento é inferido
# de um arquivo). Saem do export e, no import, o valor LOCAL é preservado.
BACKUP_CAMPOS_LOCAIS = BACKUP_CREDENCIAIS + ("disclaimer_accepted", "disclaimer_accepted_at",
                                              "disclaimer_version")
_BACKUP_MAX_CHARS = 5_000_000


def backup_exportar(settings, history, overrides, holidays, holidays_corp,
                    exported_at: str, app_version: str) -> str:
    """Gera o texto JSON do backup. `holidays` é o valor CRU da chave legada
    `onion_holidays` (não o dicionário mesclado em tempo de execução)."""
    st = {k: v for k, v in (settings or {}).items() if k not in BACKUP_CAMPOS_LOCAIS}
    obj = {
        "app": BACKUP_APP,
        "schema": BACKUP_SCHEMA,
        "exported_at": exported_at,
        "app_version": app_version,
        "settings": st,
        "history": history if isinstance(history, list) else [],
        "overrides": overrides if isinstance(overrides, dict) else {},
        "holidays": holidays if isinstance(holidays, dict) else {},
        "holidays_corp": holidays_corp if isinstance(holidays_corp, dict) else {},
    }
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _backup_mes_valido(s) -> bool:
    return (isinstance(s, str) and len(s) == 7 and s[4] == "-"
            and s[:4].isdigit() and s[5:].isdigit() and 1 <= int(s[5:]) <= 12)


def _backup_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _backup_tipo_ok(valor, padrao) -> bool:
    """Compara o tipo de um campo de settings com o do DEFAULT_SETTINGS."""
    if padrao is None:
        return valor is None or isinstance(valor, str)
    if isinstance(padrao, bool):
        return isinstance(valor, bool)
    if isinstance(padrao, (int, float)):
        return _backup_num(valor)
    if isinstance(padrao, str):
        return isinstance(valor, str)
    if isinstance(padrao, list):
        return isinstance(valor, list)
    if isinstance(padrao, dict):
        return isinstance(valor, dict)
    return True


def _backup_validar_feriados(nome: str, obj, erros: list) -> dict:
    if obj is None:
        return {}
    if not isinstance(obj, dict):
        erros.append(f"'{nome}' deve ser um objeto")
        return {}
    for mk, dias in obj.items():
        if not _backup_mes_valido(mk):
            erros.append(f"'{nome}': mês inválido {mk!r}")
        elif not isinstance(dias, list) or not all(
                isinstance(d, int) and not isinstance(d, bool) and 1 <= d <= 31 for d in dias):
            erros.append(f"'{nome}': dias inválidos em {mk}")
    return obj


def backup_validar(texto, defaults: dict):
    """Valida o texto de um backup SEM tocar em nada.
    Retorna (ok, erros, dados, resumo). `dados` só existe se ok=True."""
    erros: list = []
    if not isinstance(texto, str) or not texto.strip():
        return False, ["O texto está vazio."], None, None
    if len(texto) > _BACKUP_MAX_CHARS:
        return False, ["O texto é grande demais para ser um backup do Onion Payroll."], None, None
    try:
        obj = json.loads(texto)
    except Exception:
        return False, ["O texto não é um backup válido (JSON ilegível ou cortado)."], None, None
    if not isinstance(obj, dict):
        return False, ["O texto não é um backup do Onion Payroll."], None, None
    if obj.get("app") != BACKUP_APP:
        return False, ["Este arquivo não é um backup do Onion Payroll."], None, None
    schema = obj.get("schema")
    if isinstance(schema, bool) or not isinstance(schema, int):
        return False, ["Backup sem versão de formato (schema)."], None, None
    if schema > BACKUP_SCHEMA:
        return False, [f"Backup de formato mais novo (schema {schema}). Atualize o app antes de importar."], None, None
    if schema < 1:
        return False, [f"Formato de backup desconhecido (schema {schema})."], None, None

    for nome in ("settings", "history", "overrides"):
        if nome not in obj:
            erros.append(f"Falta a seção '{nome}'.")
    if erros:
        return False, erros, None, None

    # settings: objeto; campos conhecidos precisam ter o tipo do padrão
    settings = obj["settings"]
    if not isinstance(settings, dict):
        erros.append("'settings' deve ser um objeto")
    else:
        for k, padrao in defaults.items():
            if k in settings and k not in BACKUP_CAMPOS_LOCAIS and not _backup_tipo_ok(settings[k], padrao):
                erros.append(f"settings.{k}: tipo inválido")

    # history: lista de objetos com 'month' AAAA-MM e valores simples
    history = obj["history"]
    if not isinstance(history, list):
        erros.append("'history' deve ser uma lista")
    else:
        for i, e in enumerate(history):
            if not isinstance(e, dict) or not _backup_mes_valido(e.get("month")):
                erros.append(f"history[{i}]: item inválido (mês ausente ou fora de AAAA-MM)")
                continue
            for k, v in e.items():
                if isinstance(v, (list, dict)) or isinstance(v, bool):
                    erros.append(f"history[{i}].{k}: valor inválido")
                    break

    # overrides: {"AAAA-MM": {"<dia>": {...}}}
    overrides = obj["overrides"]
    if not isinstance(overrides, dict):
        erros.append("'overrides' deve ser um objeto")
    else:
        for mk, dias in overrides.items():
            if not _backup_mes_valido(mk) or not isinstance(dias, dict):
                erros.append(f"overrides: mês inválido {mk!r}")
                continue
            for d, ov in dias.items():
                if not (isinstance(d, str) and d.isdigit() and 1 <= int(d) <= 31) or not isinstance(ov, dict):
                    erros.append(f"overrides[{mk}]: dia inválido {d!r}")
                elif "status" in ov and not isinstance(ov["status"], str):
                    erros.append(f"overrides[{mk}][{d}].status inválido")

    holidays = _backup_validar_feriados("holidays", obj.get("holidays"), erros)
    holidays_corp = _backup_validar_feriados("holidays_corp", obj.get("holidays_corp"), erros)

    if erros:
        return False, erros[:8], None, None

    dados = {
        "settings": {k: v for k, v in settings.items() if k not in BACKUP_CAMPOS_LOCAIS},
        "history": history,
        "overrides": overrides,
        "holidays": holidays,
        "holidays_corp": holidays_corp,
    }
    resumo = {
        "meses_historico": len(history),
        "dias_ajustados": sum(len(d) for d in overrides.values()),
        "feriados_corp": sum(len(d) for d in holidays_corp.values()),
        "exported_at": obj.get("exported_at") if isinstance(obj.get("exported_at"), str) else "",
        "app_version": obj.get("app_version") if isinstance(obj.get("app_version"), str) else "",
        "tinha_credenciais": any(k in settings for k in BACKUP_CAMPOS_LOCAIS),
    }
    return True, [], dados, resumo


def backup_montar_estado(dados: dict, settings_atual: dict, defaults: dict) -> dict:
    """Valores finais a gravar após a confirmação. Settings importado
    completa com os padrões (como o boot faz) e PRESERVA do aparelho as
    credenciais do PIN e o aceite legal."""
    novo = {**defaults, **dados["settings"]}
    # Mesma migração do boot (v2.14): ciclo já salvo = já confirmado.
    if "cycle_type" in dados["settings"] and "cycle_type_confirmed" not in dados["settings"]:
        novo["cycle_type_confirmed"] = True
    for k in BACKUP_CAMPOS_LOCAIS:
        if isinstance(settings_atual, dict) and k in settings_atual:
            novo[k] = settings_atual[k]
        elif k in defaults:
            novo[k] = defaults[k]
        else:
            novo.pop(k, None)   # não inventa campo (ex.: pin_hash=None)
    return {
        "settings": novo,
        "history": dados["history"],
        "overrides": dados["overrides"],
        "holidays": dados["holidays"],
        "holidays_corp": dados["holidays_corp"],
    }
