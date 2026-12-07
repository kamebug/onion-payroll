# deploy.ps1 - Onion Payroll (atalho fino, Fase 9)
# Uso: powershell -ExecutionPolicy Bypass -File ".\deploy.ps1"
#
# O deploy NAO roda mais aqui: quem monta e publica o site e o workflow
# "Deploy do site (CI)" (.github/workflows/static.yml), que roda sozinho a
# cada push na main. Este script serve para (re)publicar a main atual sob
# demanda: confere que a copia local esta limpa e sincronizada, roda o portao
# de qualidade e dispara o workflow. Nao edita arquivo, nao faz commit, nao
# faz push. Mantenha este arquivo em ASCII (o PowerShell 5.1 le como ANSI).

$REPO = "kamebug/onion-payroll"
$ROOT = $PSScriptRoot
Set-Location $ROOT

function Falhar($msg) {
    Write-Host "ERRO: $msg" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Onion Payroll - Deploy (pela CI)" -ForegroundColor Cyan
Write-Host "--------------------------------" -ForegroundColor DarkGray

# 1. Precisa estar na main, sem alteracao pendente e igual ao GitHub
$branch = (git rev-parse --abbrev-ref HEAD).Trim()
if ($branch -ne "main") { Falhar "voce esta na branch '$branch'. O deploy publica a main: git checkout main" }
if (git status --porcelain --untracked-files=no) { Falhar "ha alteracoes nao commitadas. Commit/descarte antes (o deploy publica o que esta no GitHub)." }
git fetch origin main --quiet
if ($LASTEXITCODE -ne 0) { Falhar "git fetch falhou (sem rede?)." }
$local = (git rev-parse HEAD).Trim()
$remoto = (git rev-parse origin/main).Trim()
if ($local -ne $remoto) { Falhar "a main local difere da origin/main. Rode: git pull origin main (ou git push, se o commit e seu)." }
Write-Host "main limpa e igual a origin/main ($($local.Substring(0,7)))" -ForegroundColor Green

# 2. Portao de qualidade (os mesmos checks do CI)
$PY = if (Get-Command python -ErrorAction SilentlyContinue) { "python" } elseif (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { $null }
if (-not $PY) { Falhar "Python nao encontrado no PATH." }
& $PY "$ROOT\run_checks.py"
if ($LASTEXITCODE -ne 0) { Falhar "portao de qualidade REPROVADO - corrija antes de publicar." }

# 3. Dispara o workflow e acompanha
$url = "https://github.com/$REPO/actions/workflows/static.yml"
if (Get-Command gh -ErrorAction SilentlyContinue) {
    gh workflow run static.yml --ref main
    if ($LASTEXITCODE -ne 0) { Falhar "nao consegui disparar o workflow (gh auth login feito?). Abra: $url" }
    Start-Sleep -Seconds 6
    $id = gh run list --workflow static.yml --limit 1 --json databaseId --jq ".[0].databaseId"
    gh run watch $id --exit-status
    if ($LASTEXITCODE -ne 0) { Falhar "o workflow falhou. Veja o log: $url" }
    Write-Host ""
    Write-Host "Deploy concluido: https://kamebug.github.io/onion-payroll/" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "gh (GitHub CLI) nao esta instalado: abrindo a pagina do workflow." -ForegroundColor Yellow
    Write-Host "Clique em 'Run workflow' (branch main) e acompanhe o resultado." -ForegroundColor Yellow
    Start-Process $url
}
Write-Host ""
Write-Host "DICA: se o app nao atualizar, force refresh com Ctrl+Shift+R" -ForegroundColor Yellow
Write-Host "ou limpe o cache do navegador no celular." -ForegroundColor Yellow
