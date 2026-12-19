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

# ── Tokens que ANTES eram cores digitadas direto nas abas (v2.66) ──────────
# Valores abaixo = os literais de sempre (tema ESCURO, idêntico ao de antes).
BORDER         = "#333333"   # bordas de cards, divisores, trilho da barra
TEXT_HINT      = "#A0A0A0"   # rótulos/labels de campos e textos auxiliares
BG_INPUT       = "#2A2A2A"   # fundo de campos de texto
TEXT_INPUT     = "#F0F0F0"   # texto digitado nos campos / legenda
ACCENT_FOCUS   = "#00D2C6"   # borda de campo em foco / hoje no calendário
BG_TINT        = "#1A2E2C"   # caixa informativa com tom turquesa
BG_PANEL       = "#1A1A1A"   # painel escuro (barra de presença, diagnóstico)
BG_CODE        = "#1C1C1C"   # bloco de código/exemplo na Ajuda
TEXT_SOFT      = "#E0E0E0"   # texto de descrição na Ajuda
TEXT_SOFT2     = "#D0D0D0"   # texto de exemplo (monoespaçado) na Ajuda
TEXT_DIM       = "#757575"   # texto discreto/itálico na Ajuda
CELL_BORDER    = "#E5E7EB"   # contorno das células do calendário
LEG_BORDER     = "#D0D0D0"   # contorno dos quadradinhos da legenda
SAT_TEXT       = "#60A5FA"   # sábado (cabeçalho do calendário / grade de feriados)
SUN_TEXT       = "#EF4444"   # domingo na grade de feriados
BG_CELL        = "#1a1a2e"   # célula de dia na grade de feriados
BG_CELL_ALT    = "#0d1520"   # célula desmarcada (após alternar) na grade
CELL_LINE      = "#2a1a3a"   # contorno da célula/mês na grade de feriados
TEXT_CELL      = "#E8EDF2"   # número do dia na grade de feriados
ACCENT_TEXT    = "#00C2A8"   # turquesa usado como COR DE TEXTO/ícone sobre cards (v2.66)
YUKYU_TEXT     = "#FFB74D"   # valor do Yukyu no holerite (texto sobre card)
SCRIM          = "#CC000000"   # fundo translúcido atrás das janelas (diálogos)
DOMINGO_TEXT   = "#EF9A9A"   # valor do Domingo (法定休出) no holerite (texto sobre card)


# Escala global — ajustada conforme tamanho da janela (por main())
SCALE = 1.0

def scaled(value: int) -> int:
    """Aplica escala global a tamanhos de UI."""
    return int(value * SCALE)

def set_scale(value: float) -> None:
    """Troca a escala global (chamada por main() conforme a largura da janela)."""
    global SCALE
    SCALE = value



# ─────────────────────────────────────
#  TEMAS (CLARO / ESCURO)
# ─────────────────────────────────────

# Tokens que mudam entre os temas. Cabeçalho, barra de navegação, cores de
# status do calendário (verde/azul/vermelho...) e GRAY_* ficam iguais nos dois.
TOKENS_TEMA = (
    "BG_DEEP", "BG_CARD", "BG_SURFACE",
    "ACCENT_LITE", "ACCENT_DARK",
    "TEXT_PRIMARY", "TEXT_SECONDARY", "TEXT_MUTED",
    "SUCCESS", "WARNING", "DANGER", "YEN_GOLD",
    "BORDER", "TEXT_HINT", "BG_INPUT", "TEXT_INPUT", "ACCENT_FOCUS",
    "BG_TINT", "BG_PANEL", "BG_CODE",
    "TEXT_SOFT", "TEXT_SOFT2", "TEXT_DIM",
    "CELL_BORDER", "LEG_BORDER", "SAT_TEXT", "SUN_TEXT",
    "BG_CELL", "BG_CELL_ALT", "CELL_LINE", "TEXT_CELL", "ACCENT_TEXT",
    "YUKYU_TEXT", "DOMINGO_TEXT", "SCRIM",
)

# Paleta ESCURA = os valores de sempre (lidos das constantes acima).
PALETA_ESCURA = {nome: globals()[nome] for nome in TOKENS_TEMA}

def _paleta(**mudancas) -> dict:
    """Paleta nova = a escura com as cores que mudam."""
    desconhecidos = set(mudancas) - set(TOKENS_TEMA)
    assert not desconhecidos, desconhecidos
    return {**PALETA_ESCURA, **mudancas}


# Paletas conhecidas (cores oficiais de cada esquema, ajustadas para texto
# legível: test_render.py exige contraste mínimo WCAG AA 4,5:1 nos pares
# texto/fundo de todas as paletas, exceto a escura original).
PALETA_CLARA = _paleta(
    BG_DEEP="#E9ECEF", BG_CARD="#FFFFFF", BG_SURFACE="#E5E7EB",
    ACCENT_LITE="#006D60", ACCENT_DARK="#007A6E", ACCENT_TEXT="#006D60",
    TEXT_PRIMARY="#111827", TEXT_SECONDARY="#4B5563", TEXT_MUTED="#4B5563",
    SUCCESS="#047857", WARNING="#92400E", DANGER="#B91C1C", YEN_GOLD="#8A5A00",
    BORDER="#D1D5DB", TEXT_HINT="#4B5563", BG_INPUT="#F3F4F6", TEXT_INPUT="#111827",
    ACCENT_FOCUS="#006D60", BG_TINT="#E0F2F1", BG_PANEL="#EEF0F3", BG_CODE="#EDEFF2",
    TEXT_SOFT="#1F2937", TEXT_SOFT2="#374151", TEXT_DIM="#5B6472",
    CELL_BORDER="#D1D5DB", LEG_BORDER="#9CA3AF", SAT_TEXT="#1D4ED8", SUN_TEXT="#B91C1C",
    BG_CELL="#EEF2FF", BG_CELL_ALT="#F3F4F6", CELL_LINE="#C7D2FE", TEXT_CELL="#1F2937",
    YUKYU_TEXT="#B45309", DOMINGO_TEXT="#9F1239",
    SCRIM="#D9E5E7EB",     # cinza bem claro translúcido
)
PALETA_NORD = _paleta(
    BG_DEEP="#2E3440", BG_CARD="#3B4252", BG_SURFACE="#434C5E",
    ACCENT_LITE="#8FBCBB", ACCENT_TEXT="#88C0D0", ACCENT_FOCUS="#88C0D0",
    TEXT_PRIMARY="#ECEFF4", TEXT_SECONDARY="#D8DEE9", TEXT_MUTED="#C0C8D8",
    SUCCESS="#A3BE8C", WARNING="#EBCB8B", DANGER="#EE9CA4", YEN_GOLD="#EBCB8B",
    BORDER="#4C566A", TEXT_HINT="#C0C8D8", BG_INPUT="#2E3440", TEXT_INPUT="#ECEFF4",
    BG_TINT="#34474D", BG_PANEL="#292E39", BG_CODE="#2A303B",
    TEXT_SOFT="#E5E9F0", TEXT_SOFT2="#D8DEE9", TEXT_DIM="#A7B0C2",
    SAT_TEXT="#8FB8E8", SUN_TEXT="#EE9CA4",
    BG_CELL="#3B4252", BG_CELL_ALT="#2E3440", CELL_LINE="#4C566A", TEXT_CELL="#ECEFF4",
)
PALETA_DRACULA = _paleta(
    BG_DEEP="#282A36", BG_CARD="#343746", BG_SURFACE="#44475A",
    ACCENT_LITE="#8BE9FD", ACCENT_TEXT="#BD93F9", ACCENT_FOCUS="#BD93F9",
    TEXT_PRIMARY="#F8F8F2", TEXT_SECONDARY="#D5D8E8", TEXT_MUTED="#BCC2DC",
    SUCCESS="#50FA7B", WARNING="#F1FA8C", DANGER="#FF8080", YEN_GOLD="#FFB86C",
    BORDER="#44475A", TEXT_HINT="#BCC2DC", BG_INPUT="#282A36", TEXT_INPUT="#F8F8F2",
    BG_TINT="#33324A", BG_PANEL="#21222C", BG_CODE="#21222C",
    TEXT_SOFT="#F8F8F2", TEXT_SOFT2="#E1E4F0", TEXT_DIM="#A4A9C6",
    SAT_TEXT="#8BE9FD", SUN_TEXT="#FF8080",
    BG_CELL="#343746", BG_CELL_ALT="#282A36", CELL_LINE="#44475A", TEXT_CELL="#F8F8F2",
)
PALETA_GRUVBOX = _paleta(
    BG_DEEP="#282828", BG_CARD="#3C3836", BG_SURFACE="#504945",
    ACCENT_LITE="#8EC07C", ACCENT_TEXT="#8EC07C", ACCENT_FOCUS="#8EC07C",
    TEXT_PRIMARY="#EBDBB2", TEXT_SECONDARY="#D5C4A1", TEXT_MUTED="#BDAE93",
    SUCCESS="#B8BB26", WARNING="#FABD2F", DANGER="#FF7A6B", YEN_GOLD="#FABD2F",
    BORDER="#504945", TEXT_HINT="#BDAE93", BG_INPUT="#282828", TEXT_INPUT="#EBDBB2",
    BG_TINT="#32392F", BG_PANEL="#1D2021", BG_CODE="#1D2021",
    TEXT_SOFT="#EBDBB2", TEXT_SOFT2="#D5C4A1", TEXT_DIM="#B3A48F",
    SAT_TEXT="#8FB5C7", SUN_TEXT="#FF7A6B",
    BG_CELL="#3C3836", BG_CELL_ALT="#282828", CELL_LINE="#504945", TEXT_CELL="#EBDBB2",
)

PALETAS = {"dark": PALETA_ESCURA, "light": PALETA_CLARA, "nord": PALETA_NORD,
           "dracula": PALETA_DRACULA, "gruvbox": PALETA_GRUVBOX}
# (id, nome mostrado) na ordem em que aparecem na janela de personalização
TEMAS_DISPONIVEIS = (("dark", "Escuro"), ("light", "Claro"), ("nord", "Nord"),
                     ("dracula", "Dracula"), ("gruvbox", "Gruvbox"))
TEMAS_CLAROS = ("light",)   # o resto é escuro (decide page.theme_mode)

# Módulos que importam os tokens "por valor" (from ui_theme import X): o
# set_theme() reatribui o nome em cada um. As abas são montadas a cada
# atualização (refresh_all), então já leem o valor novo na próxima montagem.
_MODULOS_COM_TOKENS = ("main", "__main__", "tab_ajuda", "tab_calendario",
                       "tab_config", "tab_feriados", "tab_historico", "tab_holerite")

TEMA_ESTADO = {"nome": "dark"}


def tema_valido(nome) -> str:
    """Nome de tema aceito ("dark"/"light"); qualquer outra coisa vira "dark"."""
    return nome if nome in PALETAS else "dark"


def set_theme(nome: str) -> str:
    """Aplica a paleta `nome` em ui_theme e em todos os módulos de interface.
    Devolve o nome efetivamente aplicado. Não redesenha nada: quem chama faz
    refresh_all() depois."""
    import sys
    nome = tema_valido(nome)
    paleta = PALETAS[nome]
    TEMA_ESTADO["nome"] = nome
    g = globals()
    for token, valor in paleta.items():
        g[token] = valor
    proprio = sys.modules.get(__name__)
    for mod in list(sys.modules.values()):
        if mod is None or mod is proprio:
            continue
        try:
            # módulo de interface = o que importou os tokens daqui (por nome
            # conhecido OU por ter o mesmo TOKENS_TEMA). O main.py do Flet pode ser
            # carregado com um nome de módulo qualquer, então só o nome não basta.
            conhecido = getattr(mod, "__name__", "") in _MODULOS_COM_TOKENS
            if not (conhecido or getattr(mod, "TOKENS_TEMA", None) is TOKENS_TEMA):
                continue
            for token, valor in paleta.items():
                if hasattr(mod, token):
                    setattr(mod, token, valor)
        except Exception:
            continue
    return nome


def tema_atual() -> str:
    return TEMA_ESTADO["nome"]


def tema_e_claro(nome=None) -> bool:
    return (nome or TEMA_ESTADO["nome"]) in TEMAS_CLAROS


# ─────────────────────────────────────
#  TAMANHO DA INTERFACE (fonte)
# ─────────────────────────────────────

# Passos moderados: o calendário tem 7 colunas de largura fixa e não pode crescer
# junto com o texto num celular estreito.
ESCALAS_FONTE = ((1.0, "Padrão"), (1.15, "Médio"), (1.3, "Grande"))
FONT_SCALE = 1.0


def fs(tamanho: int) -> int:
    """Tamanho de fonte/ícone já com a escolha do usuário (1.0 = idêntico)."""
    return int(round(tamanho * FONT_SCALE))


def escala_fonte_valida(valor) -> float:
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return 1.0
    return v if any(abs(v - e) < 1e-9 for e, _ in ESCALAS_FONTE) else 1.0


def set_font_scale(valor) -> float:
    global FONT_SCALE
    FONT_SCALE = escala_fonte_valida(valor)
    return FONT_SCALE


def aplicar_aparencia(settings: dict) -> None:
    """Aplica o tema e o tamanho de fonte guardados em `settings`."""
    set_theme((settings or {}).get("theme"))
    set_font_scale((settings or {}).get("ui_font_scale"))

# ─────────────────────────────────────
#  DESLIZE (SWIPE) PARA TROCAR DE MÊS/ANO
# ─────────────────────────────────────

SWIPE_VELOCIDADE_MIN = 300  # px/s — abaixo disso é arrasto lento/rolagem, não troca


def direcao_deslize(primary_velocity, limiar: float = SWIPE_VELOCIDADE_MIN) -> int:
    """Interpreta o fim de um arrasto horizontal. Retorna +1 (SEGUINTE: dedo
    foi para a esquerda), -1 (ANTERIOR: dedo foi para a direita) ou 0 (gesto
    fraco ou sem velocidade — ignora)."""
    try:
        v = float(primary_velocity)
    except (TypeError, ValueError):
        return 0
    if v <= -limiar:
        return 1
    if v >= limiar:
        return -1
    return 0


def com_deslize(conteudo, ao_voltar, ao_avancar):
    """Envolve a aba num detector de gestos: deslizar para a ESQUERDA avança
    (mês/ano seguinte) e para a DIREITA volta. Rolagem vertical e toque
    continuam funcionando. `ao_voltar`/`ao_avancar` são os MESMOS handlers
    dos botões ‹ ›."""
    def _fim_arrasto(e):
        d = direcao_deslize(getattr(e, "primary_velocity", None))
        if d > 0:
            ao_avancar(None)
        elif d < 0:
            ao_voltar(None)
    conteudo.expand = True
    return ft.GestureDetector(
        content=conteudo, expand=True,
        on_horizontal_drag_end=_fim_arrasto,
    )


def card(content, padding=16, margin=8):
    return ft.Container(
        content=content, bgcolor=BG_CARD, border_radius=16,
        padding=padding, margin=margin,
        border=ft.Border.all(1, BORDER),
    )


def divider():
    return ft.Divider(height=1, color=BORDER)


def yen(amount: int) -> str:
    return f"¥{amount:,}"


def section_header(title: str):
    return ft.Container(
        content=ft.Text(title, size=fs(scaled(13)), color=ACCENT_LITE,
                        weight=ft.FontWeight.W_600,
                        style=ft.TextStyle(letter_spacing=1.2)),
        padding=ft.Padding(left=4, right=0, top=10, bottom=6),
    )
