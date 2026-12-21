"""Aba AJUDA / MANUAL — Onion Payroll (Fase 6.1 do PLANO-REESTRUTURACAO).

Movida do main.py sem reescrever o corpo. Unicas diferencas: a assinatura ganhou
`app_version` e `build_id` (antes eram globais do main.py; o BUILD_ID continua
sendo reescrito pelo deploy.ps1 no main.py, que o repassa por um wrapper) e
as 2 ocorrencias de APP_VERSION / BUILD_ID no corpo viraram esses parametros.

ATENCAO (build): este arquivo precisa constar na lista de copia e no `git add`
do deploy.ps1 (o run_checks.py verifica).
"""

import flet as ft

from ui_theme import (
    ACCENT_DARK,
    ACCENT_LITE,
    BG_CARD,
    CAL_CORP,
    CAL_KYUJITSU,
    CAL_SUNDAY_WORK,
    OFF_COLOR,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WORK_COLOR,
    YEN_GOLD,
    ACCENT_FOCUS,
    BG_CODE,
    BG_INPUT,
    BORDER,
    TEXT_DIM,
    TEXT_HINT,
    TEXT_SOFT,
    TEXT_SOFT2,
    ACCENT_TEXT,
    fs,
    ACCENT,
    tema_atual,
)


def build_help_tab(page: ft.Page, state: dict, refresh_all, *,
                   app_version: str, build_id: str):
    # Paleta local removida (v2.18) — usava cores claras (fundo branco)
    # desalinhadas do tema escuro do resto do app. Agora herda as
    # constantes globais (ACCENT_LITE, TEXT_PRIMARY, BG_CARD, etc.),
    # iguais às usadas em todas as outras abas.

    def _title(t):
        return ft.Container(
            content=ft.Text(t, size=fs(15), color=YEN_GOLD,
                            weight=ft.FontWeight.W_800),
            padding=ft.Padding(left=0, right=0, top=12, bottom=4),
        )

    def _sec(t):
        return ft.Container(
            content=ft.Text(t, size=fs(12), color=ACCENT_LITE,
                            weight=ft.FontWeight.W_700),
            padding=ft.Padding(left=0, right=0, top=10, bottom=2),
        )

    def _p(t, color=TEXT_SECONDARY):
        return ft.Text(t, size=fs(12), color=color)

    def _item(icon, label, desc):
        return ft.Container(
            content=ft.Row(controls=[
                ft.Container(content=ft.Text(icon, size=fs(13), weight=ft.FontWeight.W_600),
                             width=100),
                ft.Column(controls=[
                    ft.Text(label, size=fs(12), color=TEXT_PRIMARY,
                            weight=ft.FontWeight.W_600),
                    ft.Text(desc, size=fs(11), color=TEXT_SOFT),
                ], spacing=1, tight=True, expand=True),
            ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.START),
            bgcolor=BG_INPUT, border_radius=8,
            padding=ft.Padding(left=10, right=10, top=8, bottom=8),
            margin=ft.Padding(left=0, right=0, top=2, bottom=2),
        )

    def _example(titulo, linhas):
        return ft.Container(
            content=ft.Column(controls=[
                ft.Text(titulo, size=fs(11), color=ACCENT_LITE, weight=ft.FontWeight.W_700),
                ft.Text("\n".join(linhas), size=fs(11), color=TEXT_SOFT2,
                        font_family="monospace", selectable=True),
            ], spacing=4, tight=True),
            bgcolor=BG_CODE, border_radius=6,
            padding=ft.Padding(left=10, right=10, top=8, bottom=8),
            margin=ft.Padding(left=0, right=0, top=2, bottom=6),
        )

    def _rule(jp, pt, calc, color=TEXT_PRIMARY):
        return ft.Container(
            content=ft.Row(controls=[
                ft.Column(controls=[
                    ft.Text(jp, size=fs(11), color=color,
                            weight=ft.FontWeight.W_700),
                    ft.Text(pt, size=fs(10), color=TEXT_SOFT),
                ], spacing=1, tight=True, expand=2),
                ft.Text(calc, size=fs(11), color=YEN_GOLD,
                        text_align=ft.TextAlign.RIGHT, expand=1),
            ]),
            bgcolor=BG_INPUT, border_radius=6,
            padding=ft.Padding(left=10, right=10, top=6, bottom=6),
            margin=ft.Padding(left=0, right=0, top=2, bottom=2),
        )

    def _color_legend(color, label, desc):
        return ft.Row(controls=[
            ft.Container(width=14, height=14, bgcolor=color,
                         border_radius=3,
                         border=ft.Border.all(1, BORDER)),
            ft.Column(controls=[
                ft.Text(label, size=fs(11), color=TEXT_PRIMARY,
                        weight=ft.FontWeight.W_600),
                ft.Text(desc, size=fs(10), color=TEXT_SECONDARY),
            ], spacing=0, tight=True, expand=True),
        ], spacing=8)

    def _symbol_legend(glyph, glyph_color, label, desc):
        # v2.59: símbolos pequenos no canto do dia (欠/有/休/↓/●/🎌/🏭/延/💰)
        # nunca tinham explicação nenhuma no manual — só a cor de fundo
        # da célula era documentada. Mesmo padrão visual do
        # _color_legend acima, trocando o quadrado de cor por um
        # círculo com o glifo de verdade, do tamanho real do calendário.
        return ft.Row(controls=[
            # Fundo fixo escuro nos DOIS temas: os glifos são brancos como no
            # calendário (sobre célula colorida); com BG_INPUT sumiam no tema Claro.
            ft.Container(width=20, height=20, bgcolor="#455A64",
                         border_radius=10,
                         border=ft.Border.all(1, "#78909C"),
                         alignment=ft.Alignment(0, 0),
                         content=ft.Text(glyph, size=fs(11), color=glyph_color)),
            ft.Column(controls=[
                ft.Text(label, size=fs(11), color=TEXT_PRIMARY,
                        weight=ft.FontWeight.W_600),
                ft.Text(desc, size=fs(10), color=TEXT_SECONDARY),
            ], spacing=0, tight=True, expand=True),
        ], spacing=8)

    # ── Seções do manual ─────────────────────────────────────────────
    APP_URL = "https://kamebug.github.io/onion-payroll/"
    FEEDBACK_URL = APP_URL + "feedback.html?build=" + build_id + "&tema=" + tema_atual()
    COMPARTILHAR_URL = APP_URL + "compartilhar.html?tema=" + tema_atual()
    # v2.37: trocado ft.Text(selectable=True) por ft.TextField(read_only=True)
    # — sugestão do usuário, ainda não testada antes nesta conversa.
    # TextField é widget de INPUT nativo (usado em dezenas de lugares
    # já comprovados no app), diferente de Text/SelectableText — pode
    # integrar melhor com o menu nativo de Copiar/Selecionar do sistema
    # operacional (Android/iOS) do que um Text simplesmente selecionável.

    share_section = ft.Container(
        content=ft.Column(controls=[
            _title("📤 Compartilhar o Onion Payroll"),
            _p("Indique pra um colega peelar o próprio contracheque também — link do app e vídeo de apresentação (30s), com botão de copiar de verdade."),
            ft.FilledButton(
                "Compartilhar",
                icon="share",
                url=COMPARTILHAR_URL,
                style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212"),
            ),
        ], spacing=8, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        padding=12, bgcolor=BG_CARD, border_radius=12,
        margin=ft.Padding(left=0, right=0, top=0, bottom=10),
    )

    sections = ft.Column(
        controls=[
            share_section,

            # ── Relatar Problema ──────────────────────────────────────
            _title("🐛 Encontrou um Problema?"),
            _p("Se algo não funcionou como esperado — cálculo estranho, tela travando, ou qualquer coisa fora do lugar — me conta. Isso ajuda a corrigir mais rápido."),
            ft.FilledButton(
                "Relatar Problema",
                icon="bug_report",
                url=FEEDBACK_URL,
                style=ft.ButtonStyle(bgcolor=ACCENT, color="#121212"),
            ),

            # ── Início rápido ────────────────────────────────────────
            _title("🚀 Início Rápido"),
            _item("1️⃣", "Configure seu perfil",
                  "Abra ⚙️ Config. → insira seu 時給 Jikyuu (Valor por Hora), escolha o Tipo de Ciclo (4×2, 5×2 ou Alternado) e a Data Início."),
            _item("2️⃣", "Importe os feriados",
                  "Feriados nacionais já vêm embutidos, e se atualizam sozinhos automaticamente quando o app tem conexão com a internet. Para feriados corporativos, acesse 🏭 Feriados — toque em \"🔄 Buscar Feriados da Empresa\" pra importar automaticamente (se o mantenedor tiver publicado uma lista), ou marque manualmente tocando nos dias."),
            _item("🔒", "Vai mudar de Grupo ou de escala depois?",
                  "Antes de trocar, trave a escala atual em ⚙️ Config. para não alterar os meses passados — passo a passo na seção \"🔒 Mudança de Escala\" mais abaixo."),
            _item("3️⃣", "Acompanhe no Calendário",
                  "A aba 📅 gera automaticamente o ciclo escolhido. Toque em qualquer dia para registrar horários, faltas ou férias."),
            _item("4️⃣", "Consulte o Holerite",
                  "A aba 📋 mostra a previsão do mês selecionado — referente ao trabalho realizado naquele mês."),
            _item("5️⃣", "Registre o holerite real",
                  "Na aba 🕐 Histórico, registre com o mês do TRABALHO, não o mês em que você recebeu o pagamento. Só o Total de Desconto é obrigatório — depois de salvo, esse mês passa a mostrar o valor real na aba 📊 Holerite, em vez da previsão."),
            _item("⚠️", "Atenção ao mês",
                  "No Japão o holerite geralmente chega no mês seguinte ao trabalho. Se você trabalhou em junho e recebeu o pagamento em julho, registre como '2026-06' no Histórico."),

            # ── Grupos de turno ──────────────────────────────────────
            _title("👥 Grupo (identificação da equipe)"),
            _p("O Grupo (A/B/C) define em QUAL DIA começa a sua folga dentro do ciclo 4×2 — cada grupo está deslocado 2 dias do outro —, então trocar de grupo muda o calendário. Já o valor do pagamento não depende do grupo: o turno (🌙/☀️) e os horários são configurados separadamente em ⚙️ Config. Mudou de grupo? Veja \"🔒 Mudança de Escala\" abaixo para não alterar os meses passados."),

                    # ── Configuração de turno ────────────────────────────────
                    _title("⚙️ Configuração de Turno"),
                    _item("Grupo + Turno 🌙☀️", "Configure em ⚙️ Config.",
                          "Grupo identifica sua equipe. Turno define os horários padrão: entrada, saída, intervalo e início de hora extra. Todos os dias sem registro usam esses horários."),

                    _title("📅 Domingo — 法定休日 Folga Legal"),
                    _p("Domingo é folga legal obrigatória pela lei japonesa. Se trabalhou, o app aplica a taxa cheia de 1,35x sobre essas horas (não soma em cima da base). Sem registro de horário = não trabalhado."),

            # ── Tipos de Ciclo ─────────────────────────────────────────
            _title("🔄 Tipos de Ciclo de Trabalho"),
            _p("Escolha em ⚙️ Config. o padrão que sua empresa usa:"),
            _item("4×2 (四勤二休)", "4 dias de trabalho + 2 dias de folga",
                  "Padrao de fabricas com turno fixo. Cicla automaticamente a partir da Data Inicio."),
            _item("5×2", "Segunda a sexta-feira, fim de semana livre",
                  "Padrao de turno comercial. Sabado e domingo sao sempre folga."),
            _item("Alternado Semanal", "1 semana inteira diurno, proxima semana inteira noturno",
                  "Configure os dois horarios (dia e noite) - o app alterna automaticamente a cada semana."),
            ft.Container(
                content=ft.Row(controls=[
                    ft.Container(content=ft.Text("T", size=fs(11),
                        color="#ffffff", text_align=ft.TextAlign.CENTER),
                        bgcolor="#1a5c1a", border_radius=4,
                        width=28, height=28, alignment=ft.Alignment(0,0)),
                    ft.Container(content=ft.Text("T", size=fs(11),
                        color="#ffffff", text_align=ft.TextAlign.CENTER),
                        bgcolor="#1a5c1a", border_radius=4,
                        width=28, height=28, alignment=ft.Alignment(0,0)),
                    ft.Container(content=ft.Text("T", size=fs(11),
                        color="#ffffff", text_align=ft.TextAlign.CENTER),
                        bgcolor="#1a5c1a", border_radius=4,
                        width=28, height=28, alignment=ft.Alignment(0,0)),
                    ft.Container(content=ft.Text("T", size=fs(11),
                        color="#ffffff", text_align=ft.TextAlign.CENTER),
                        bgcolor="#1a5c1a", border_radius=4,
                        width=28, height=28, alignment=ft.Alignment(0,0)),
                    ft.Container(content=ft.Text("F", size=fs(11),
                        color="#ffffff", text_align=ft.TextAlign.CENTER),
                        bgcolor="#1a2a4a", border_radius=4,
                        width=28, height=28, alignment=ft.Alignment(0,0)),
                    ft.Container(content=ft.Text("F", size=fs(11),
                        color="#ffffff", text_align=ft.TextAlign.CENTER),
                        bgcolor="#1a2a4a", border_radius=4,
                        width=28, height=28, alignment=ft.Alignment(0,0)),
                    ft.Text("→ repete", size=fs(11), color=TEXT_MUTED),
                ], spacing=4),
                padding=ft.Padding(left=0, right=0, top=6, bottom=6),
            ),

            # ── Mudança de escala (v2.61) ─────────────────────────────
            _title("🔒 Mudança de Escala — Travar o Passado"),
            _p("Trocar o Grupo, o Tipo de Ciclo ou a Data Início em ⚙️ Config. recalcula o calendário inteiro. Para que os meses passados NÃO mudem, use o cartão \"🔒 Travar escala anterior\" ANTES de trocar:"),
            _item("1️⃣", "Digite a data da escala nova",
                  "Campo \"Nova escala vale a partir de\" (AAAA-MM-DD). É o primeiro dia em que a escala nova vale."),
            _item("2️⃣", "Toque em \"Travar escala atual até esta data\"",
                  "O app guarda a escala de hoje (ciclo, grupo e data início) para todos os dias ANTES da data digitada. A data precisa ser posterior à última trava."),
            _item("3️⃣", "Agora troque Grupo / Ciclo / Data Início",
                  "A mudança vale só a partir da data digitada. Calendário, previsão do Holerite, barra de Assiduidade e o selo \"Escala do Grupo\" dos meses anteriores continuam como eram. Um mês que atravessa a data usa cada escala no seu período."),
            _item("↩️", "Travou por engano?",
                  "Toque em \"Remover\" na lista de escalas travadas — o período volta a seguir a escala atual."),
            _p("⚠️ Mudanças de escala feitas ANTES desta função não podem ser recuperadas automaticamente. Os horários do turno (entrada, saída, 残業) ainda valem para todos os meses; já o 時給 e os adicionais mensais têm marcos próprios no 📋 Histórico."),

            # ── Backup dos dados (v2.62) ──────────────────────────────
            _title("💾 Backup dos Meus Dados"),
            _p("Seus dados ficam só neste aparelho (no navegador). Se limpar os dados do navegador, trocar de celular ou desinstalar o app, eles somem. Por isso, faça um backup de vez em quando em ⚙️ Config. → \"Backup dos Meus Dados\"."),
            _item("1️⃣", "Exportar meus dados",
                  "Toque em \"Exportar meus dados\" e depois em \"Copiar\". Cole o texto em um lugar seguro (anotações, e-mail para você mesmo). O texto contém seus valores de pagamento — não compartilhe."),
            _item("2️⃣", "Importar meus dados",
                  "Em outro aparelho (ou depois de apagar tudo), toque em \"Importar meus dados\", cole o texto e toque em \"Verificar\". O app mostra um resumo e só grava depois que você confirmar. Texto inválido ou cortado não altera nada."),
            _p("⚠️ Importar SUBSTITUI os dados do aparelho. Exporte antes de importar em um aparelho que já tem dados. O PIN e o código de recuperação nunca entram no backup (segurança): se usava PIN, crie-o de novo em ⚙️ Config. depois de restaurar."),

            # ── Adicionais (Lei Trabalhista Japonesa) ────────────────
            _title("💴 Adicionais (Lei Trabalhista 労働基準法)"),
            _rule("残業手当 Hora Extra", "Horas após o limite do turno",
                  "Taxa cheia 1,25x (separado da base)"),
            _rule("深夜手当 Adicional Noturno", "Minutos entre 22:00 e 05:00",
                  "+25% sobre base"),
            _rule("Folga/Feriado/Domingo Trabalhado (休出手当・法定休出)",
                  "Trabalhou em dia de folga, feriado ou domingo",
                  "Domingo: sempre 1,35x. Folga Trabalhada (休日出勤, Kyūjitsu Shukkin): taxa configurável (ver abaixo)"),
            _p("⚠️ Domingo (法定休日 — folga legalmente obrigatória) SEMPRE recebe 1,35x sobre as horas trabalhadas, não é escolha da empresa. Já a Folga Trabalhada (休日出勤, Kyūjitsu Shukkin — tecnicamente 所定休日, folga que a empresa concede além do mínimo legal, ex: sábado de folga na escala) tem taxa CONFIGURÁVEL em ⚙️ Config → \"Taxa de Folga Trabalhada\": 1,35x integral (padrão), 1,25x integral, ou dia normal (sem taxa de feriado nenhuma — calcula como um dia comum de trabalho, com hora extra 残業 só acima do limiar). Nos dois casos com taxa integral, essas horas não aparecem separadamente em 'Salário Base', e a hora extra genérica (残業 1,25x) não é somada por cima — fica absorvida dentro da própria taxa integral do dia. O adicional noturno (深夜手当) segue a MESMA regra do domingo — continua sendo somado à parte, como linha independente do holerite, mesmo que o horário caia na madrugada; a Folga Trabalhada em taxa integral não muda isso. Mesma lógica para hora extra em dia normal: as horas de hora extra (残業) saem 100% da linha 'Salário Base' e vão para 'Hora Extra' à taxa cheia de 1,25x — nunca as duas linhas juntas para a mesma hora. Validado com holerites reais da empresa."),

            # ── Ponto diário ─────────────────────────────────────────
            _title("👆 Trocar de Mês Deslizando"),
            _p("Nas abas 📅 Calendário e 📊 Holerite, deslize o dedo para a ESQUERDA para ir ao mês seguinte e para a DIREITA para voltar ao mês anterior. Na aba 🏭 Feriados o deslize troca o ANO. No computador, arraste com o mouse. Os botões ‹ e › continuam funcionando. Um deslize lento ou curto é ignorado de propósito, para não trocar de mês sem querer ao rolar a tela ou tocar num dia. A aba 🕐 Histórico não tem deslize: é só uma lista de meses."),

            _title("🎨 Tema e Tamanho da Interface"),
            _p("Em ⚙️ Config., toque em 🎨 Personalizar aparência. Na janela que abre você escolhe o TEMA (Escuro, Claro, Nord, Dracula ou Gruvbox) e o TAMANHO DA INTERFACE (Padrão, Médio ou Grande). A escolha vale na hora, fica salva neste aparelho e entra no backup dos seus dados. O tamanho aumenta os textos; a tela continua rolando para baixo quando precisar, e o calendário mantém as 7 colunas. O cabeçalho e a barra de baixo ficam escuros em todos os temas. Os cálculos e os dados não mudam com o tema."),

            _title("💼 Dias Trabalhados no Mês"),
            _p("No Calendário, ao lado da Escala do Grupo, aparece quantos dias você trabalha no mês que está na tela (ele muda quando você troca de mês). A conta é a mesma do Holerite: conta os dias de trabalho da escala, o Domingo trabalhado e o 休日出勤 (Folga Trabalhada); NÃO conta Falta, Yukyu nem feriado corporativo sem registro. Quando há Faltas, Yukyu ou 休日出勤 no mês, uma linha pequena abaixo mostra quantos são. Ele se atualiza sozinho quando você marca um dia."),

            _title("📅 Registrando o Ponto"),
            _item("Trabalho Normal", "Nenhuma alteração",
                  "Deixe em branco → usa o horário configurado em ⚙️ Config."),
            _item("有休 Yukyu", "Célula laranja — jornada normal, sem extra/noturno",
                  "Com horário → paga as horas efetivas. Sem horário → usa a jornada normal configurada em ⚙️ Config (entrada até o início da hora extra, menos intervalo) — não é mais um valor fixo de 8h."),
            _item("欠勤 Falta — Célula Roxa", "¥0 — não remunerada",
                  "O campo horário é ignorado. Falta = sem pagamento."),
            _item("Saída Antecipada", "Célula verde-azulado",
                  "Preencha o horário de saída real. Hora extra = 0 se saiu antes do limite configurado."),
            _item("延長 Min. Extras", "Campo numérico no modal",
                  "Minutos além do turno que a empresa pediu. Calculado separadamente à taxa cheia de 1,25x."),
            _item("Abono / Vale / Bico extra (¥)", "Campo numérico no modal",
                  "Qualquer ganho extra do dia: vale, arubaito (バイト), gorjeta, ajuda de custo. Acumulado no holerite separadamente."),
            _item("Trabalho em Folga/Feriado", "Preencha Entrada e Saída",
                  "Domingo: sempre 1,35x. Folga Trabalhada (休日出勤, Kyūjitsu Shukkin — folga não-domingo): taxa configurável em ⚙️ Config → \"Taxa de Folga Trabalhada\"."),
            _item("有休 em Feriado Corporativo",
                  "Ative o toggle 有休 em Feriado, sem preencher horário",
                  "Usa a jornada normal configurada (igual ao Yukyu comum) — não injeta mais 8h fixo. Se preencher Entrada/Saída, conta como trabalho no feriado (taxa cheia), não Yukyu."),

            # ── Direito a Yukyu ──────────────────────────────────────
            _title("🌴 Direito a Yukyu (有給休暇)"),
            _p("Baseado no Art. 39 da Lei Trabalhista Japonesa (労働基準法). Preencha a 'Data de Admissão' em ⚙️ Config (Etapa 4) — diferente da 'Data de Início do Ciclo', que é sobre o turno, não sobre quando você foi contratado."),
            _example("Progressão dos dias concedidos (tabela cheia, 5+ dias/semana):", [
                "6 meses      → 10 dias",
                "1 ano 6m     → 11 dias",
                "2 anos 6m    → 12 dias",
                "3 anos 6m    → 14 dias",
                "4 anos 6m    → 16 dias",
                "5 anos 6m    → 18 dias",
                "6 anos 6m+   → 20 dias (teto)",
            ]),
            _item("Expiração de 2 anos", "Art. 115 da Lei Trabalhista",
                  "Cada concessão vale só 2 anos. O app consome o saldo mais antigo primeiro (FIFO), pra não desperdiçar dias prestes a vencer."),
            _item("Desconto automático", "Marque 有休 no calendário",
                  "Cada dia marcado como Yukyu (célula laranja) desconta 1 dia do saldo, automaticamente, na próxima vez que você abrir ⚙️ Config."),
            _item("Uso sem saldo disponível", "Aparece um aviso ⚠️ no resumo",
                  "Acontece se você marcar Yukyu antes de completar 6 meses, ou além do que já foi concedido — confira o histórico nesses casos."),
            _p("⚠️ Duas limitações desta versão: (1) não verifica a regra de 80% de presença no período aquisitivo — assume que você tem direito; (2) cobre só a tabela cheia (5+ dias/semana) — não calcula o proporcional (比例付与) de quem trabalha part-time."),

            # ── Assiduidade mensal (精皆勤手当) ─────────────────────────
            _title("📋 Assiduidade do Mês (精皆勤手当 — seikaikin teate)"),
            _p("Diferente da regra dos 80% do Yukyu (que é por período de 6 meses/1 ano, nunca mensal), o seikaikin teate (精皆勤手当) é um adicional OPCIONAL que cada empresa decide se paga — não existe exigência de lei. Por isso o limiar (ex: 94%) e o que conta como falta variam de empresa pra empresa."),
            _example("Fórmula usada nesta versão:", [
                "presença = trabalhados",
                "  ÷ programados no mês",
                "  × 100",
            ]),
            _item("Limiar configurável", "⚙️ Config, Etapa 4",
                  "Cada empresa define o próprio percentual mínimo — não existe um valor padrão da lei. Ajuste pro que a sua empresa usa (o app não sabe esse número sozinho)."),
            _item("Interpretação de falta é sua", "O app não define isso sozinho",
                  "Cada empresa trata 'falta' de um jeito diferente, e o app não tenta adivinhar as regras da sua empresa — ele só conta o que VOCÊ marcar como Falta no calendário. Vale confirmar com o RH o que conta oficialmente antes de marcar, principalmente se sua empresa também descontar atraso ou saída antecipada (isso o app ainda não rastreia)."),
            _item("O total de dias muda todo mês", "Não é um número fixo",
                  "O cálculo usa os dias programados DAQUELE mês específico, que variam com feriados e o seu ciclo de trabalho — então a mesma 1 falta pesa diferente dependendo do mês."),
            _example("Exemplo — a mesma 1 falta em meses diferentes:", [
                "20 dias programados:",
                "  19/20 = 95,0%",
                "15 dias programados:",
                "  14/15 = 93,3%",
            ]),
            _item("Yukyu não desconta", "Art. 136 da Lei Trabalhista",
                  "Usar férias remuneradas não pode ser tratado como falta pra esse adicional — protegido por lei, mesmo esse sendo um benefício opcional da empresa."),
            _item("Feriado da empresa", "Não entra no cálculo",
                  "Dias de feriado corporativo não contam nem como dia programado nem como falta — não é um dia que você deveria comparecer de qualquer forma."),
            _p("📅 A barra de progresso fica na aba Calendário, no topo — fica verde quando está dentro do limiar configurado, vermelha quando fica abaixo."),

            # ── Cores do calendário ──────────────────────────────────
            _title("🎨 Cores do Calendário"),
            _color_legend(WORK_COLOR, "Verde — Dia de Trabalho",
                          "Turno normal conforme o ciclo escolhido"),
            _color_legend(OFF_COLOR, "Azul — Folga",
                          "Dias de descanso do ciclo. Se cair domingo, o número do dia fica vermelho (folga legalmente obrigatória, 法定休日)"),
            _color_legend(CAL_SUNDAY_WORK, "Vermelho Escuro — Domingo Trabalhado",
                          "Taxa cheia 1,35x quando o ciclo marca domingo como trabalho"),
            _color_legend(CAL_CORP, "Amarelo — Feriado",
                          "Feriados nacionais embutidos ou marcados na aba 🏭 Feriados"),
            _color_legend("#FF6D00", "Laranja — 有休 Yukyu",
                          "Dia de férias pagas registrado"),
            _color_legend("#7B1FA2", "Roxo — 欠勤 Falta",
                          "Dia de falta registrado"),
            _color_legend(CAL_KYUJITSU, "Azul Claro — Folga Trabalhada (休日出勤, Kyūjitsu Shukkin)",
                          "Trabalho em folga/feriado não-domingo — taxa configurável em ⚙️ Config"),
            _color_legend("#00796B", "Verde-azulado — Saída Antecipada",
                          "Horário customizado registrado manualmente"),

            # ── Símbolos do calendário ────────────────────────────────
            _title("🔣 Símbolos no Canto do Dia"),
            _p("🏭 empilha ao lado do número (caixinha de tamanho fixo, protegido contra emoji renderizando maior que o pedido). Os demais símbolos (欠, 有, 休, ↓, ●, 延, ¥) ficam numa linha própria embaixo, em tamanho reduzido e cor branca."),
            _symbol_legend("欠", "#FFFFFF", "欠 — 欠勤 Falta",
                           "Falta registrada nesse dia"),
            _symbol_legend("有", "#FFFFFF", "有 — 有休 Yukyu",
                           "Férias remuneradas usadas, ou Yukyu combinado com folga/feriado trabalhado"),
            _symbol_legend("休", "#FFFFFF", "休 — Folga Trabalhada",
                           "休日出勤 (Kyūjitsu Shukkin) registrado — folga não-domingo trabalhada"),
            _symbol_legend("↓", "#FFFFFF", "↓ — Saída Antecipada",
                           "Status \"Saiu mais cedo\" selecionado no dia"),
            _symbol_legend("●", "#FFFFFF", "● — Horário Customizado",
                           "Entrada/Saída editadas manualmente, sem nenhum status especial"),
            _symbol_legend("🏭", "#212121", "🏭 — Feriado Corporativo",
                           "Marcado manualmente ou importado na aba 🏭 Feriados. Se o dia também tiver outro status (ex: trabalhado), o outro símbolo E a cor de fundo do outro status têm prioridade — o 🏭 amarelo só aparece quando o feriado corporativo não foi trabalhado"),
            _symbol_legend("延", "#FFFFFF", "延 — 延長 Minutos Extras",
                           "Minutos extras (延長) preenchidos no modal do dia, além do horário do turno"),
            _symbol_legend("¥", "#FFFFFF", "¥ — Abono/Vale do Dia",
                           "Valor de abono preenchido no modal do dia, somado ao salário do mês"),
            _p("🎌 Feriado nacional NÃO tem símbolo próprio — o dia inteiro ganha uma borda vermelha ao redor da célula (feriado embutido ou do CSV, atualiza sozinho), sempre visível independente de qualquer outro símbolo."),

            # ── Bônus e Adicionais ────────────────────────────────────
            # ── Mudança de 時給 ────────────────────────────────────────
            _title("📈 Mudança de 時給 Jikyuu — Valor por Hora (Aumento de Salário)"),
            _item("時給 Jikyuu — a partir deste mês", "Campo em 📋 Histórico, opcional.",
                  "O 時給 (Jikyuu, valor por hora) configurado em ⚙️ Config vale sempre, inclusive retroativamente pra meses passados sem registro — se você teve um aumento, a previsão de meses ANTES do aumento ficaria errada sem esse campo. A previsão de qualquer mês sem registro usa o marco mais recente IGUAL OU ANTERIOR ao mês sendo visto; se nenhum marco existir antes desse mês, cai no 時給 atual de Config. ⚠️ Por isso, pra corrigir meses passados, você precisa de DOIS marcos: um no holerite mais antigo do seu histórico com o valor ANTIGO, e outro no mês em que o aumento começou com o valor NOVO — sem o primeiro marco, meses entre o início do seu histórico e o aumento continuam usando o valor de Config (o mais recente), incorretamente."),
            _item("Desconto — Registro Real vs Previsão", "Automático, aba Holerite.",
                  "Ao registrar um holerite real no Histórico, o mês correspondente na aba Holerite deixa de usar a previsão de desconto (Média Histórica ou Fixo, conforme configurado em ⚙️ Config) e passa a mostrar o valor REAL registrado — já é um dado conhecido, não precisa mais estimar. A nota abaixo do valor muda pra \"📋 Registro real\". Meses sem registro continuam usando a previsão normalmente."),

            _title("💰 Bônus e Adicionais Mensais"),
            _item("Adicional Fixo Mensal", "Configure em ⚙️ Config.",
                  "Valor somado AUTOMATICAMENTE todo mês — ideal para função de líder, técnico ou qualquer adicional fixo recorrente. Configure uma vez e esqueça. Também pode ser usado no Arredondamento de Salário (abaixo), sem precisar duplicar o valor em outro campo. Mudou de valor no meio do caminho (ganhou/perdeu a função)? Registre um marco no Histórico do mês em que a mudança começou (seção \"Mudança de Adicional Fixo/Abono Mensal\") — meses passados continuam usando o valor antigo automaticamente, igual já funciona pro 時給."),
            _item("Abono Mensal (separado)", "Configure em ⚙️ Config.",
                  "Igual ao Adicional Fixo Mensal (soma todo mês automaticamente), mas NUNCA entra no cálculo de Extra/Noturno/Domingo, mesmo com o Arredondamento com Adicional de Líder ativado. Use pra qualquer abono fixo que não deva afetar essa taxa. Também aceita marco no Histórico, mesma lógica do Adicional Fixo Mensal acima."),
            _item("Bônus Mês Ímpar 奇数月", "Configure em ⚙️ Config.",
                  "Valor somado apenas em meses ímpares (jan, mar, mai, jul, set, nov)."),
            _item("Abono Extra", "Configure em ⚙️ Config.",
                  "Valor pontual — edite manualmente quando precisar adicionar algo fora do padrão."),

            # ── Arredondamento de Salário ──────────────────────────────
            _title("🔢 Arredondamento de Salário"),
            _item("Modo de Arredondamento", "Botões em ⚙️ Config.",
                  "\"Sempre pra Cima\" (padrão) arredonda toda taxa por hora pra cima, sem exceção. \"Regra do 0,5\" volta ao arredondamento clássico (0,5 sempre sobe, resto trunca) — troque se seu holerite bater melhor com esse modo. Afeta Salário Base, Hora Extra, Noturno e Feriado/Domingo. Não afeta a Média Histórica de desconto, que sempre usa a Regra do 0,5."),
            _p("A taxa (時給 × multiplicador) é arredondada para o yen ANTES de multiplicar pelas horas — não depois. Exemplo com o padrão \"Sempre pra Cima\":"),
            _example("Exemplo — hora extra, 時給=¥1.430, 30h trabalhadas:", [
                "Taxa: 1.430 × 1,25",
                "= 1.787,50 ¥/hora",
                "Arred. (sempre pra cima):",
                "1.788 ¥/hora",
                "Total: 1.788 × 30",
                "= ¥53.640",
            ]),
            _item("Usar Adicional de Líder no Arredondamento", "Switch em ⚙️ Config, desligado por padrão.",
                  "Quando ativado, separa o cálculo da taxa de Extra/Noturno/Domingo em duas partes — jikyuu puro e o acréscimo do Adicional Fixo Mensal — cada uma arredondada individualmente antes de somar, em vez de somar tudo numa taxa só. Regra confirmada por um RH específico — pode não valer pra toda empresa. Revela o campo \"Horas Padrão para este Cálculo\" (ex: 168h), que também varia por empresa — confirme sempre com seu RH ou compare com um holerite real."),
            _item("Minutos de Intervalo no Período Noturno", "Campo em ⚙️ Config, padrão 0.",
                  "Desconta a duração do seu intervalo (que cai dentro de 22h-5h) da janela noturna cheia de 7h, aplicado todo dia com turno noturno completo — ex: 45min de intervalo dentro do período = 6,25h de adicional noturno por dia, em vez de 7h. Não sabe a posição exata do seu intervalo? Deixe em 0 (sem desconto)."),
            _item("Abono / Vale / Bico extra", "Campo no modal de ponto, por dia",
                  "Para valores específicos de UM dia — arubaito, gorjeta, vale-transporte extra."),

            # ── Descontos ────────────────────────────────────────────
            _title("🔢 Previsão de Descontos"),
            _item("📊 Média Histórica", "Botão em ⚙️ Config.",
                  "Valor médio em ¥ calculado automaticamente a partir dos descontos reais registrados no Histórico — não é mais uma porcentagem do bruto, é a média dos valores em ienes já pagos."),
            _item("✏️ Desconto Fixo", "Botão em ⚙️ Config.",
                  "Usa o valor fixo em ¥ que você configurar, ignorando o histórico."),
            _item("⭐ Campo obrigatório", "Apenas 1 campo",
                  "Total de Desconto (控除合計 no seu holerite real) é essencial. Sem registro no mês, esse valor é usado pra calcular a média histórica de meses futuros. COM registro, o próprio mês passa a mostrar o valor real na aba 📊 Holerite (nota \"📋 Registro real\"), no lugar da previsão. Total Bruto e Salário Líquido são opcionais, só para seu registro pessoal (não entram no cálculo)."),
            _item("📅 Mês do Histórico", "Use o mês do TRABALHO",
                  "Se você recebeu o holerite em julho referente ao trabalho de junho, registre como '2026-06', não '2026-07'."),
            _item("✏️ Editar registro", "Toque em qualquer card",
                  "Abre o registro para edição. Um botão Remover aparece quando estiver editando."),

            # ── CSV de feriados ──────────────────────────────────────
            _title("📄 Formato do CSV de Feriados Corporativos"),
            _p("Feriados nacionais se atualizam sozinhos automaticamente. Esse CSV é só para feriados da sua empresa (recessos, aniversário da fábrica, etc.) — o botão \"🔄 Buscar Feriados da Empresa\" em 🏭 Feriados importa automaticamente, se o mantenedor tiver publicado uma lista. Sem isso, cole o conteúdo manualmente com o formato abaixo."),
            ft.Container(
                content=ft.Column(controls=[
                    ft.Text("2025-08-13  ← aniversário da fábrica",
                            size=fs(11), color=YEN_GOLD),
                    ft.Text("2025-12-25  ← recesso de fim de ano",
                            size=fs(11), color=YEN_GOLD),
                ], spacing=2, tight=True),
                bgcolor=BORDER, border_radius=8,
                padding=ft.Padding(left=12, right=12, top=8, bottom=8),
            ),

            # ── Privacidade ──────────────────────────────────────────
            _title("🔒 Bloqueio por PIN"),
            _item("Ativar Bloqueio por PIN", "Switch em ⚙️ Config → Segurança, desligado por padrão.",
                  "Pede um PIN de 4 dígitos toda vez que o app abrir. Ao ativar, você cria o PIN (digitado duas vezes pra confirmar) e escolhe como recuperar caso esqueça — não tem servidor nem conta, então não existe recuperação por e-mail."),
            _item("Método de recuperação", "Escolhido na hora de criar o PIN.",
                  "\"Código de Recuperação\" gera um código de 8 dígitos mostrado uma única vez — guarde em lugar seguro (papel, gerenciador de senha). Digitando esse código na tela de bloqueio, você entra sem perder nenhum dado. \"Resetar Tudo se Esquecer\" é mais simples de configurar, mas se esquecer o PIN, a única saída é apagar todos os dados salvos e começar do zero."),
            _item("Esqueci o PIN", "Link na própria tela de bloqueio.",
                  "Depois de 5 tentativas incorretas, o campo trava e só resta usar esse link. Se você configurou código de recuperação, digite ele ali — e mesmo esquecendo o código também, o botão \"Resetar Tudo\" continua disponível como última saída, sem precisar tentar (e falhar) o código primeiro."),
            _item("Desativar o Bloqueio", "Mesmo switch em ⚙️ Config.",
                  "Pede o PIN atual antes de desligar — evita que qualquer pessoa com acesso ao app desative a proteção sem saber o PIN."),

            _title("🔒 Privacidade e Dados"),
            _p("✅ Seus dados (calendário, histórico, configurações) ficam só no seu dispositivo, no localStorage do navegador."),
            _p("✅ Sem conta, sem servidor, sem nuvem: o app não envia os seus valores, horários nem holerites para lugar nenhum."),
            _p("📊 Google Analytics: depois que você aceita o Aviso Legal, o app coleta estatísticas de acesso (páginas acessadas, tipo de aparelho e navegador, localização aproximada). Antes do aceite, nada é enviado ao Google."),
            _p("📨 O formulário \"Relatar Problema\" é opcional e envia o que você escrever ao serviço externo Formspree."),
            _p("⚠️  Limpar dados do navegador apaga o histórico do app."),
            _p("💡 Use ⚙️ Config. → Apagar Dados para reset completo."),

            ft.Container(height=20),
            ft.Container(
                content=ft.Column(controls=[
                    ft.Text("⚠️  Aviso Legal", size=fs(12),
                            color="#FFB74D", weight=ft.FontWeight.W_700),
                    ft.Text(
                        "Os valores exibidos são estimativas baseadas nas "
                        "configurações inseridas por você. Este aplicativo NÃO "
                        "substitui o holerite oficial emitido pela empresa e não "
                        "é elaborado por advogado, contador ou despachante "
                        "trabalhista. Consulte o RH ou um profissional "
                        "qualificado para esclarecimentos oficiais.\n\n"
                        "O app é gratuito, sem fins lucrativos e "
                        "fornecido \"como está\", sem garantias — o desenvolvedor "
                        "não se responsabiliza por decisões tomadas com base nos "
                        "valores calculados.",
                        size=fs(11), color=TEXT_HINT,
                    ),
                    ft.Text(
                        "Estimated values, provided \"as is\" without warranties. "
                        "This app does not replace the official payslip issued "
                        "by your employer.",
                        size=fs(10), color=TEXT_DIM, italic=True,
                    ),
                    ft.Container(height=6),
                    ft.Text(
                        f"✅ Você aceitou estes termos em: "
                        f"{state.get('settings', {}).get('disclaimer_accepted_at') or '—'}",
                        size=fs(10), color=ACCENT_FOCUS,
                    ),
                    ft.Text(
                        "Projeto de código aberto sob Licença MIT — veja o "
                        "arquivo LICENSE no repositório do GitHub.",
                        size=fs(10), color=TEXT_DIM,
                    ),
                ], spacing=6, tight=True),
                bgcolor=BG_INPUT, border_radius=10,
                padding=ft.Padding(left=12, right=12, top=10, bottom=10),
                border=ft.Border.all(1, "#FFB74D"),
                margin=ft.Padding(left=0, right=0, top=8, bottom=0),
            ),
            ft.Container(height=20),
        ],
        spacing=2, tight=True,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )

    return ft.Column(
        controls=[
            ft.Row(controls=[
                ft.Text("❓  Manual de Uso", size=fs(16),
                        color=TEXT_PRIMARY, weight=ft.FontWeight.W_800,
                        expand=True),
                ft.Text(f"v{app_version}", size=fs(10), color=TEXT_MUTED),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Container(
                content=sections,
                expand=True,
            ),
        ],
        spacing=8,
        expand=True,
    )
