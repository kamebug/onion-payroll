# Conjunto-ouro de cálculo — INTOCÁVEL

> Fase 0 do plano. Estas classes de `test_main.py` validam o motor contra
> **holerites reais** (ou foram corrigidas após conferência com holerite real).
> Regra: podem ganhar companhia; **nunca** perder teste nem mudar valor
> esperado sem justificativa documentada e aprovada pelo Kame.

| Classe de teste | Referência real citada no próprio teste |
|---|---|
| `TestBugTurnoNoturnoEmFeriado` | domingos ×2 = ¥47.784 e ×4 = ¥95.568 no holerite real; 深夜手当 como linha separada; fev/2026 (jikyuu 1590) |
| `TestAcrescimoLiderModoArredondamento` | holerite real de fev/2026, jikyuu 1590 |
| `TestBaseExtraDomingoSeparados` | holerite real — categorias base/extra/noturno/domingo sem sobreposição |
| `TestEngineLinhaDoTempo` | "validada contra 5 holerites reais, ¥0 de diferença" |

Companheiros de proteção (regras já validadas, mesma proibição de alterar
expectativa): `TestKyujitsuShukkinTaxaCalculateShiftPay`,
`TestKyujitsuShukkinTaxaForecastMensal`, `TestDomingoFeriadoCorporativoIndependentes`,
`TestFeriadoNacionalNaoAfetaCalculo`, `TestJikyuuVigentePorMes`,
`TestFixedBonusEAbonoVigentePorMes`.

Os testes de `TestErasDeEscala` e `TestDeslizeDeMes` (se/quando entrarem no
repositório) são funcionalidades novas, fora do conjunto-ouro.

> Pendência para o Kame: confirmar se esta seleção cobre os cenários que ele
> considera "holerite real". Se houver outros, entram aqui.
