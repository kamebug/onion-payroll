"""Base visual compartilhada — Onion Payroll (Fase 6.0 do PLANO-REESTRUTURACAO).

Cores/tokens, escala global (`scaled`/`set_scale`) e os 4 helpers de layout
(`card`, `divider`, `yen`, `section_header`) que TODAS as abas usam. Movido
do main.py sem reescrever. O main.py reexporta os mesmos nomes.

ATENCAO (build): este arquivo precisa constar na lista de copia do deploy.ps1
(o run_checks.py verifica).

SCALE era um global do main.py alterado dentro de main(); agora vive aqui e
main() chama `set_scale(...)`. `scaled()` le SCALE a cada chamada, como antes.
"""

import flet as ft

# ─────────────────────────────────────
#  TOKENS
# ─────────────────────────────────────

# ── Sistema de Cores — Onion Payroll ─────────────────────────────
#
# ESCALA DE CINZA WCAG
GRAY_50   = "#F9F9F9"
GRAY_100  = "#F0F0F0"
GRAY_200  = "#E0E0E0"
GRAY_300  = "#D1D1D1"
GRAY_400  = "#BDBDBD"
GRAY_600  = "#757575"
GRAY_800  = "#424242"
GRAY_900  = "#212121"

# CALENDÁRIO — domingo trabalhado (único token que só existia no 1º bloco)
CAL_SUNDAY_WORK = "#C62828"  # Domingo trabalhado — vermelho escuro

# As demais cores (fundo, acentos, calendário, texto, semânticas, header/nav)
# são definidas UMA vez, abaixo. (Fase 4: o 1º bloco duplicado, que era
# sobrescrito por este, foi removido; os valores efetivos não mudaram.)

# FUNDO DO APP
BG_DEEP        = "#2c2c2a"   # Fundo principal — cinza escuro quente
BG_CARD        = "#404040"   # Cards — escuro como campo do chat
BG_SURFACE     = "#4a4a4a"   # Inputs — ligeiramente mais claro que o card

# ACENTOS
ACCENT         = "#00C2A8"   # Turquesa principal
ACCENT_LITE    = "#5EEAD4"   # Turquesa claro (sobre escuro)
ACCENT_DARK    = "#007A6E"   # Turquesa escuro

# CALENDÁRIO — cores dos dias
WORK_COLOR     = "#0F9D58"   # Trabalho — verde escuro saturado
OFF_COLOR      = "#4285F4"   # Folga — azul escuro saturado
HOL_COLOR      = "#DB4437"   # Feriado nacional — Tomato, vermelho Google vibrante (era escuro e quase invisível)

# TEXTO (sobre fundo escuro #2c2c2a)
TEXT_PRIMARY   = "#F9F9F9"   # Cinza 50 — máximo contraste
TEXT_SECONDARY = "#BDBDBD"   # Cinza 400 — legível e suave
TEXT_MUTED     = "#BDBDBD"   # Cinza 400 — dicas e hints (sobre fundo escuro)

# SEMÂNTICAS
SUCCESS        = "#34D399"   # Verde claro
WARNING        = "#FBB940"   # Âmbar claro
DANGER         = "#F87171"   # Vermelho claro
YEN_GOLD       = "#F0C040"   # Dourado — salário líquido

# HEADER E NAV
HEADER_BG      = "#212121"   # Cinza 900
NAV_BG         = "#212121"   # Cinza 900
NAV_BORDER     = "#00C2A8"   # Linha turquesa separadora

# CALENDÁRIO — texto e bordas
CAL_YUKYU      = "#4a2800"   # Yukyu — laranja escuro
CAL_CORP       = "#F4B400"   # Feriado corp — amarelo Google (Banana)
CAL_KYUJITSU   = "#29B6F6"   # 休日出勤 Kyūjitsu Shukkin — azul claro (Google Light Blue),
                              # distinto do azul de Folga (OFF_COLOR, mais escuro/peacock)
CAL_TEXT_KYUJITSU = "#FFFFFF"  # branco sobre azul claro
CAL_MODIF      = "#2d1a4a"   # Modificado — roxo escuro
CAL_TEXT_WORK  = "#C8F7DC"   # verde claro
CAL_TEXT_OFF   = "#DBEAFE"   # azul claro
CAL_TEXT_HOL   = "#fca5a5"   # vermelho claro
CAL_TEXT_CORP  = "#212121"   # escuro sobre amarelo (legibilidade)
CAL_TEXT_YUKYU = "#fb923c"   # laranja médio
CAL_TEXT_MODIF = "#c4b5fd"   # lilás claro
CAL_BORDER_WORK= "#7ade9f"   # verde médio
CAL_BORDER_OFF = "#a0c3ed"   # azul médio


# Escala global — ajustada conforme tamanho da janela (por main())
SCALE = 1.0

def scaled(value: int) -> int:
    """Aplica escala global a tamanhos de UI."""
    return int(value * SCALE)

def set_scale(value: float) -> None:
    """Troca a escala global (chamada por main() conforme a largura da janela)."""
    global SCALE
    SCALE = value


def card(content, padding=16, margin=8):
    return ft.Container(
        content=content, bgcolor=BG_CARD, border_radius=16,
        padding=padding, margin=margin,
        border=ft.Border.all(1, "#333333"),
    )


def divider():
    return ft.Divider(height=1, color="#333333")


def yen(amount: int) -> str:
    return f"¥{amount:,}"


def section_header(title: str):
    return ft.Container(
        content=ft.Text(title, size=scaled(13), color=ACCENT_LITE,
                        weight=ft.FontWeight.W_600,
                        style=ft.TextStyle(letter_spacing=1.2)),
        padding=ft.Padding(left=4, right=0, top=10, bottom=6),
    )
