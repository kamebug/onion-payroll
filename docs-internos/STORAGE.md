# Inventário de storage — Onion Payroll (baseline 8591c7d, v2.61.1)

> Fase 0 do PLANO-REESTRUTURACAO. Documento de **mapa**: nenhum item aqui foi
> alterado. Gerado lendo `main.py` (linhas citadas são do baseline).
> **Portão:** Kame confere esta tabela antes da Fase 1.

## 1. Mecanismo

- API: `page.shared_preferences` (Flet 0.85.3). Cada chave guarda **uma string
  JSON** (`json.dumps`). Função única de escrita: `save_json(page, key, value)`
  (main.py ~1731); de remoção: `remove_storage(page, key)` (~1753).
- Cache em memória `_mem_cache` espelha o storage; a UI lê do cache.
  `boot_load_storage()` (~1768) lê as chaves vivas no boot e popula o cache.
- Falha de gravação é silenciosa (`except: pass`) — por isso toda fase que
  encoste aqui precisa do teste de upgrade (§0.1.3 do plano).

## 2. Chaves vivas

| Chave | Constante | Formato (JSON) | Escrita | Leitura | Observação |
|---|---|---|---|---|---|
| `onion_settings` | `KEY_SETTINGS` | objeto (dict) — ver §3 | aba Config, boot do aceite legal, PIN, travar escala (dezenas de pontos, todos via `save_json`) | boot (~5846), abas | **Contém o PIN e o aceite legal** |
| `onion_history` | `KEY_HISTORY` | lista de objetos — ver §4 | aba Histórico (~3147, ~3228) | boot (~5861), Holerite/Histórico | um item por mês, campo `month` = `AAAA-MM` |
| `onion_overrides` | `KEY_OVERRIDES` | objeto: `{"AAAA-MM": {"<dia>": {...}}}` — ver §5 | modal do dia (~2237 gravar, ~2244 limpar override) | boot (~5862) | `<dia>` é string |
| `onion_holidays` | `KEY_HOLIDAYS` | objeto: `{"AAAA-MM": [dias]}` | **nenhum ponto de escrita encontrado no baseline** | boot (~5871), mesclado em `holidays` | chave legada: lida e mesclada, nunca gravada pelo código atual |
| `onion_holidays_corp` | literal (sem constante) | objeto: `{"AAAA-MM": [dias]}` | aba Feriados (~4800, 5074, 5102, 5185, 5261) | boot (~5892) | feriados da fábrica; **não** tem `KEY_*` — extrair constante só com a mesma string |
| `onion_diag_test` | literal | string simples (`teste_<ts>`) | diagnóstico em Config (~3542) | idem | só teste do botão de diagnóstico; não é dado do usuário |

Remoção total ("Resetar tudo"/recuperação sem código): remove as **cinco**
primeiras chaves (~4862, ~6114). `onion_diag_test` não entra no reset.

## 3. Campos de `onion_settings`

Padrão vem de `DEFAULT_SETTINGS` (~1671); o app faz `{**DEFAULT_SETTINGS, **salvo}`
(~5850), então campo ausente é completado e campo extra é preservado.

**Cálculo/turno:** `jikyuu`, `group`, `anchor_date`, `anchor_group`,
`cycle_type`, `cycle_type_confirmed`, `cycle_eras` (lista; v2.61.0),
`alt_monthly_rest_pattern`, `shift_anchor_date`, `shift_type`, `shift_start`,
`shift_end`, `shift_break`, `shift_ot`, `shift_start_day`, `shift_end_day`,
`shift_start_night`, `shift_end_night`, `night_interval_minutes`,
`break_periods_enabled`, `break_periods_detailed`, `kyujitsu_rate_mode`.

**Valores monetários/regras:** `odd_bonus`, `extra_bonus`, `fixed_monthly_bonus`,
`monthly_allowance`, `deduction_mode`, `fixed_deduction`, `block`, `round_mode`,
`wage_round_mode`, `use_leader_addon`, `leader_addon_hours`,
`seikaikin_threshold_pct`, `hire_date`.

**Credenciais (sensíveis):** `pin_enabled`, `pin_salt`, `pin_hash`,
`pin_algo`, `pin_iter`, `pin_recovery_method` (`"code"`/`"wipe"`),
`pin_recovery_salt`, `pin_recovery_hash`, `pin_recovery_algo`,
`pin_recovery_iter`. Desde a v2.63.0 (Fase 7) o hash novo é
**PBKDF2-HMAC-SHA256** (`hash_pin_pbkdf2`, `pin_algo: "pbkdf2"`, iterações em
`pin_iter`, mesmo salt). Sem `pin_algo` = formato antigo (SHA-256 de
`salt:pin`, `hash_pin`), que continua sendo aceito e é regravado em PBKDF2
na primeira entrada com PIN certo (idem para o código de recuperação, com
`pin_recovery_algo`/`pin_recovery_iter`). Todos esses campos são "locais do
aparelho": nunca entram no backup (`BACKUP_CREDENCIAIS`). Contador de
tentativas do PIN **não é persistido** (só em memória, 5 tentativas por
abertura).

**Aceite legal:** `disclaimer_accepted` (bool), `disclaimer_accepted_at`
(ISO), `disclaimer_version` (int; ausente = v1; vigente = `DISCLAIMER_VERSAO`).
Os três são locais do aparelho (nunca exportados/importados).
**Consentimento do Analytics:** chave `onion_analytics_consent` = `"v2"`
(localStorage `flutter.onion_analytics_consent`), gravada no aceite vigente; o
`index.html` só carrega o GA quando ela existe. Removida em "Apagar todos os dados".

> Pendência para o Kame confirmar: esta lista foi montada de `DEFAULT_SETTINGS`
> + atribuições diretas `settings["x"] =`. Campos gravados por padrões
> dinâmicos (`settings[k] = v` nos campos de horário) já estão cobertos pelos
> nomes `shift_*`; se algum campo antigo existir só em aparelhos de
> usuários (versões muito antigas), ele aparece como "extra preservado".

## 4. Item de `onion_history` (um holerite real)

Criado em ~3163. Campos: `month` (`AAAA-MM`), `gross`, `deductions`, `net`;
frequência `dias_uteis`, `dias_kyujitsu`, `dias_hokyu`, `dias_falta`,
`dias_yukyu`, `dias_tokyu`, `dias_chikoku`, `dias_kyugyo`; horas `h_shonai`,
`h_shogai`, `h_hochgai`, `h_shinya`, `h_kyushu`, `h_hokyu`, `h_60`, `h_yukyu`,
`h_jitsuro`, `h_kojo`; vencimentos `kihon`, `shonai_k`, `shogai_k`, `zangyo`,
`yakin`, `kyushutsu`, `kanri`, `gijutsu`, `leader`, `seisan`, `hosho`,
`tsukkin`, `ta_teate`, `ikkin`, `teate_60`; descontos `kenpo`, `kaigo`,
`nenkin`, `koyo`, `shotoku`, `jumin`, `ta_kojo`; marcos `jikyuu_effective`,
`fixed_monthly_bonus_effective`, `monthly_allowance_effective`.

## 5. Item de `onion_overrides["AAAA-MM"]["<dia>"]`

Campos: `status` (`normal`/`absent`/`yukyu`/`holiday`/`legal`/`early`), `start`,
`end`, `break_min`, `abono`, `extra_minutes`, `yukyu_on_holiday`.

## 6. Fora do `shared_preferences`

- Nenhum uso de `localStorage`/`sessionStorage` direto no `main.py`
  (a Ajuda diz "localStorage do navegador" porque no build web o Flet usa isso por baixo).
- Estado só em memória (não persiste): `state[...]` de navegação (mês visto etc.).
