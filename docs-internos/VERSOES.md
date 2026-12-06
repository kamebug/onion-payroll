# Inventário de versões — baseline 8591c7d

> Fase 0 do plano. Só mapa — nada alterado. A Fase 1 define a fonte única.

| Onde | Valor hoje | Quem escreve | Quem lê |
|---|---|---|---|
| `main.py` — `APP_VERSION` (~1816) | `2.61.1` | à mão, a cada release | header do app (`v{APP_VERSION}`, ~5791) |
| `main.py` — `BUILD_ID` (~1815) | `2610301026` | `deploy.ps1` (regex na linha 16) | header (`#BUILD_ID`, ~5941), link do feedback (~5417) |
| `pyproject.toml` — `version` (linha 3) | **`2.55.0`** | à mão (parou na 2.55) | `flet build` (metadados do pacote) |
| `docs/version.json` | **`2.55.0`**, build_number 1 | gerado pelo `flet build` a partir do `pyproject.toml` | PWA/Flutter (metadado) |
| `CHANGELOG.md` — última entrada | `2.61.1` | à mão | leitura humana |
| `README.md` | sem número de versão do app; **contagem de testes divergente**: "123 testes" (linhas 66 e 272) | à mão | leitura humana |
| `requirements.txt` | `flet>=0.21.0` (**solto**) | à mão | ambiente local |
| `pyproject.toml` — dependência | `flet==0.85.3` (travado) | à mão | `flet build` |
| `assets/manifest.json`, `docs/manifest.json` | sem campo de versão | — | navegador (PWA) |

Divergências reais encontradas: `pyproject`/`version.json` 2.55.0 × app 2.61.1;
`requirements.txt` solto × `pyproject` travado; README "123 testes" × suíte
real de **151** testes.

Observação: o baseline não tem `.github/workflows/test.yml` (só
`static.yml` de Pages e `update-holidays.yml`).
