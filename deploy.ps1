# deploy.ps1 - Onion Payroll
# Uso: powershell -ExecutionPolicy Bypass -File ".\deploy.ps1"

$FLET   = "C:\Users\kameo\AppData\Local\Programs\Python\Python311\Scripts\flet.exe"
$REPO   = "onion-payroll"
$ROOT   = $PSScriptRoot

Write-Host ""
Write-Host "Onion Payroll - Deploy" -ForegroundColor Cyan
Write-Host "----------------------" -ForegroundColor DarkGray

# 0. Portao de qualidade (Fase 2). Versao: fonte unica e o pyproject.toml;
# gera _version.py e roda os MESMOS checks do CI (run_checks.py): testes
# com conferencia de contagem, check_version e compilacao. Qualquer falha
# ABORTA o deploy - nada vai pra producao com portao vermelho.
$PY = Join-Path (Split-Path $FLET -Parent) "..\python.exe"
if (-not (Test-Path $PY)) { $PY = "python" }
& $PY "$ROOT\check_version.py" --gen
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERRO: nao foi possivel gerar _version.py." -ForegroundColor Red
    Read-Host "Pressione Enter para fechar"
    exit 1
}
& $PY "$ROOT\run_checks.py"
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERRO: portao de qualidade REPROVADO - corrija antes de publicar." -ForegroundColor Red
    Read-Host "Pressione Enter para fechar"
    exit 1
}

# 1. Gerar BUILD_ID com data/hora atual
$BUILD_ID = Get-Date -Format "yyMMddHHmm"
Write-Host "Build ID: $BUILD_ID" -ForegroundColor Cyan

(Get-Content "$ROOT\main.py") -replace 'BUILD_ID\s*=\s*"[0-9]*".*', "BUILD_ID       = `"$BUILD_ID`"   # atualizado automaticamente pelo deploy.ps1" | Set-Content "$ROOT\main.py"
Write-Host "BUILD_ID atualizado no main.py" -ForegroundColor Green

# 2. Limpar pastas anteriores
Write-Host ""
Write-Host "Limpando..." -ForegroundColor Yellow
Remove-Item -Recurse -Force "$ROOT\build_src" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$ROOT\docs" -ErrorAction SilentlyContinue

# 3. Criar pasta limpa
Write-Host "Criando pasta limpa..." -ForegroundColor Yellow
New-Item -ItemType Directory -Path "$ROOT\build_src" -Force | Out-Null
Copy-Item "$ROOT\main.py"          "$ROOT\build_src\"
Copy-Item "$ROOT\_version.py"      "$ROOT\build_src\"
Copy-Item "$ROOT\payroll_calc.py"  "$ROOT\build_src\"
Copy-Item "$ROOT\ui_theme.py"      "$ROOT\build_src\"
Copy-Item "$ROOT\tab_ajuda.py"     "$ROOT\build_src\"
Copy-Item "$ROOT\tab_holerite.py"   "$ROOT\build_src\"
Copy-Item "$ROOT\tab_historico.py"   "$ROOT\build_src\"
Copy-Item "$ROOT\tab_feriados.py"   "$ROOT\build_src\"
Copy-Item "$ROOT\tab_calendario.py"   "$ROOT\build_src\"
Copy-Item "$ROOT\tab_config.py"   "$ROOT\build_src\"
Copy-Item "$ROOT\requirements.txt" "$ROOT\build_src\"
Copy-Item "$ROOT\pyproject.toml"   "$ROOT\build_src\"
Copy-Item "$ROOT\assets"           "$ROOT\build_src\assets" -Recurse -Force

# 4. Build na pasta limpa
Write-Host ""
Write-Host "Gerando build web..." -ForegroundColor Cyan
Set-Location "$ROOT\build_src"
# --web-renderer html tentado na v2.33, mas essa versao do Flet so aceita
# 'auto'/'canvaskit'/'skwasm' (nao existe mais 'html') - revertido pra
# nao quebrar o deploy. O problema de selecao/clique reportado precisa
# de outra abordagem, ainda nao resolvida.
& $FLET build web --base-url /$REPO

if ($LASTEXITCODE -ne 0) {
    Set-Location $ROOT
    Write-Host "ERRO: Build falhou." -ForegroundColor Red
    Read-Host "Pressione Enter para fechar"
    exit 1
}

# 5. Verificar tamanho do app.zip
$zipSize = (Get-Item "$ROOT\build_src\build\web\assets\app\app.zip").Length / 1MB
Write-Host "app.zip: $([math]::Round($zipSize, 2)) MB" -ForegroundColor Cyan
if ($zipSize -gt 90) {
    Set-Location $ROOT
    Write-Host "ERRO: app.zip maior que 90MB!" -ForegroundColor Red
    Read-Host "Pressione Enter para fechar"
    exit 1
}

# 6. Copiar para docs/
Write-Host "Copiando para docs/..." -ForegroundColor Cyan
New-Item -ItemType Directory -Path "$ROOT\docs" -Force | Out-Null
Copy-Item -Path "$ROOT\build_src\build\web\*" -Destination "$ROOT\docs\" -Recurse -Force

# 6b. Copiar arquivos que nao fazem parte do build do Flet (paginas
# HTML extras e imagens usadas nelas) - precisam ser copiados
# manualmente toda vez que docs/ e recriado do zero
$arquivosExtras = @("feedback.html", "compartilhar.html", "qr-app.png", "logo-loading.gif", "holidays.json", "feriados-empresa.csv")
foreach ($arquivo in $arquivosExtras) {
    if (Test-Path "$ROOT\$arquivo") {
        Copy-Item "$ROOT\$arquivo" "$ROOT\docs\$arquivo" -Force
        Write-Host "$arquivo copiado para docs/" -ForegroundColor Green
    } else {
        Write-Host "AVISO: $arquivo nao encontrado na raiz do projeto - pulado." -ForegroundColor Yellow
    }
}

# 7. Adicionar Analytics + meta tags anti-cache + pop-up de instalação no index.html
$headInjection = @"
  <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
  <meta http-equiv="Pragma" content="no-cache">
  <meta http-equiv="Expires" content="0">
  <!-- Cor da status bar/barra de endereco: precisa bater com theme_color
       do assets/manifest.json (#00C2A8), senao o Flet/Flutter usa o azul
       padrao dele quando o app roda numa aba normal do navegador (nao
       instalado como PWA) -->
  <meta name="theme-color" content="#00C2A8">
  <!-- Google Analytics - Fase 8: SO carrega DEPOIS do consentimento. O app grava
       a chave flutter.onion_analytics_consent (valor "v2") no armazenamento do
       navegador quando o usuario aceita o Aviso Legal que declara o Analytics.
       Sem a chave, nenhuma requisicao ao Google e feita (nem o script). A chave
       e conferida a cada 1 s ate carregar (o app roda em Web Worker e nao alcanca
       o window; o aceite acontece sem recarregar a pagina). -->
  <script>
    (function () {
      var GA_ID = 'G-2Z4173R5NS';
      var CHAVE = 'flutter.onion_analytics_consent';
      var VALOR = 'v2';
      var carregado = false;
      function consentido() {
        try {
          var v = localStorage.getItem(CHAVE);
          if (v === null) return false;
          try { v = JSON.parse(v); } catch (e) {}
          return v === VALOR;
        } catch (e) { return false; }
      }
      function carregar() {
        if (carregado) return;
        carregado = true;
        window.dataLayer = window.dataLayer || [];
        window.gtag = function () { window.dataLayer.push(arguments); };
        window.gtag('js', new Date());
        window.gtag('config', GA_ID);
        var s = document.createElement('script');
        s.async = true;
        s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA_ID;
        document.head.appendChild(s);
      }
      function checar() { if (consentido()) { carregar(); return true; } return false; }
      if (!checar()) {
        var timer = setInterval(function () { if (checar()) clearInterval(timer); }, 1000);
      }
    })();
  </script>
  <!-- Pop-up customizado de instalacao PWA (igual ao NetMikuji) -->
  <style>
    #onion-install-banner {
      position: fixed; left: 12px; right: 12px; bottom: 12px;
      max-width: 420px; margin: 0 auto;
      background: #1E1E1E; border: 1px solid #00A896;
      border-radius: 14px; padding: 14px;
      display: flex; align-items: center; gap: 12px;
      box-shadow: 0 4px 16px rgba(0,0,0,0.4);
      z-index: 99999; font-family: sans-serif;
      animation: onion-slide-up 0.3s ease-out;
    }
    @keyframes onion-slide-up {
      from { transform: translateY(80px); opacity: 0; }
      to   { transform: translateY(0);    opacity: 1; }
    }
    #onion-install-banner img {
      width: 48px; height: 48px; border-radius: 10px; flex-shrink: 0;
    }
    #onion-install-banner .onion-install-text {
      flex: 1; display: flex; flex-direction: column; gap: 2px;
    }
    #onion-install-banner .onion-install-text strong {
      color: #F0F0F0; font-size: 14px;
    }
    #onion-install-banner .onion-install-text span {
      color: #A0A0A0; font-size: 11px; line-height: 1.3;
    }
    #onion-install-banner .onion-install-buttons {
      display: flex; flex-direction: column; gap: 6px; flex-shrink: 0;
    }
    #onion-install-banner button {
      border: none; border-radius: 8px; padding: 7px 12px;
      font-size: 12px; font-weight: 600; cursor: pointer;
      white-space: nowrap;
    }
    #onion-install-btn { background: #00A896; color: #121212; }
    #onion-install-dismiss { background: transparent; color: #757575; }
  </style>
  <!-- Tela de carregamento instantanea (HTML/CSS puro, nao depende do Flutter/Pyodide) -->
  <style>
    #onion-splash {
      position: fixed; inset: 0; z-index: 999999;
      background: #2c2c2a;
      display: flex; flex-direction: column;
      align-items: center; justify-content: center;
      transition: opacity 0.4s ease;
    }
    #onion-splash img {
      width: 160px; height: 160px;
    }
    #onion-splash p {
      color: #BDBDBD; font-family: sans-serif;
      font-size: 13px; margin-top: 4px;
    }
    #onion-splash.onion-splash-hide {
      opacity: 0; pointer-events: none;
    }
  </style>
  <script>
    (function () {
      var deferredPrompt = null;
      window.addEventListener('beforeinstallprompt', function (e) {
        e.preventDefault();
        deferredPrompt = e;
        if (localStorage.getItem('onion_install_dismissed') === '1') return;
        if (document.getElementById('onion-install-banner')) return;

        var banner = document.createElement('div');
        banner.id = 'onion-install-banner';
        banner.innerHTML =
          '<img src="icons/Icon-192.png" alt="Onion Payroll">' +
          '<div class="onion-install-text">' +
            '<strong>Instalar Onion Payroll</strong>' +
            '<span>Acesse direto da tela inicial, sem abrir o navegador.</span>' +
          '</div>' +
          '<div class="onion-install-buttons">' +
            '<button id="onion-install-btn">Instalar</button>' +
            '<button id="onion-install-dismiss">Agora n&atilde;o</button>' +
          '</div>';
        document.body.appendChild(banner);

        document.getElementById('onion-install-btn').addEventListener('click', function () {
          banner.remove();
          if (deferredPrompt) {
            deferredPrompt.prompt();
            deferredPrompt.userChoice.then(function () { deferredPrompt = null; });
          }
        });
        document.getElementById('onion-install-dismiss').addEventListener('click', function () {
          banner.remove();
          localStorage.setItem('onion_install_dismissed', '1');
        });
      });

      // iOS/Safari nao dispara beforeinstallprompt - instalacao so pelo
      // menu Compartilhar, entao mostramos instrucoes manuais em vez de
      // um botao "Instalar" (nao existe API programatica no iOS).
      function isIos() {
        return /iphone|ipad|ipod/.test(window.navigator.userAgent.toLowerCase());
      }
      function isStandalone() {
        return ('standalone' in window.navigator) && window.navigator.standalone;
      }
      window.addEventListener('load', function () {
        if (!isIos() || isStandalone()) return;
        if (localStorage.getItem('onion_ios_install_dismissed') === '1') return;
        if (document.getElementById('onion-install-banner')) return;

        var banner = document.createElement('div');
        banner.id = 'onion-install-banner';
        banner.innerHTML =
          '<img src="icons/Icon-192.png" alt="Onion Payroll">' +
          '<div class="onion-install-text">' +
            '<strong>Instalar Onion Payroll</strong>' +
            '<span>Toque em Compartilhar 📤 e depois em "Adicionar &agrave; Tela de In&iacute;cio".</span>' +
          '</div>' +
          '<div class="onion-install-buttons">' +
            '<button id="onion-ios-install-dismiss">Entendi</button>' +
          '</div>';
        document.body.appendChild(banner);

        document.getElementById('onion-ios-install-dismiss').addEventListener('click', function () {
          banner.remove();
          localStorage.setItem('onion_ios_install_dismissed', '1');
        });
      });
    })();
  </script>
"@
$html = Get-Content "$ROOT\docs\index.html" -Raw
# Remove qualquer <meta name="theme-color" ...> que o Flet ja tenha
# gerado sozinho no build -- se sobrar duplicada, o navegador usa a
# PRIMEIRA que encontrar no <head>, que ficaria antes da nossa (injetada
# perto do </head>), ignorando o #00C2A8 configurado.
$html = $html -replace '<meta\s+name="theme-color"[^>]*>\s*', ''
$html = $html -replace "</head>", "$headInjection`n</head>"

# Tela de carregamento instantanea — injetada logo apos <body>, para
# aparecer antes de qualquer script do Flutter/Pyodide rodar. Some
# sozinha quando o evento 'flutter-first-frame' dispara (o Flutter
# Web emite esse evento assim que a primeira tela e desenhada). Tem
# um fallback por timeout (8s) para o caso raro do evento nao disparar.
$bodyInjection = @"
<div id="onion-splash">
  <img src="logo-loading.gif" alt="Carregando Onion Payroll">
  <p>Carregando...</p>
</div>
<script>
  (function () {
    function esconderSplash() {
      var splash = document.getElementById('onion-splash');
      if (!splash) return;
      splash.classList.add('onion-splash-hide');
      setTimeout(function () { splash.remove(); }, 500);
    }
    window.addEventListener('flutter-first-frame', esconderSplash);
    setTimeout(esconderSplash, 8000); // fallback de seguranca
  })();
</script>
"@
$html = $html -replace "<body>", "<body>`n$bodyInjection"

# Libera pinch-to-zoom — o Flet gera o viewport com maximum-scale=1.0 e
# user-scalable=no por padrao, bloqueando o zoom nativo do navegador.
# Corrigido aqui automaticamente a cada deploy (nao precisa mais editar
# docs/index.html na mao depois de cada build).
$html = $html -replace ',\s*maximum-scale=1\.0,\s*user-scalable=no', ''

$html | Set-Content "$ROOT\docs\index.html" -Encoding UTF8
Write-Host "Analytics, meta tags anti-cache, zoom liberado e pop-up de instalacao no index.html" -ForegroundColor Green

# 8. Limpar build_src
Set-Location $ROOT
Remove-Item -Recurse -Force "$ROOT\build_src"
$docsSize = [math]::Round((Get-ChildItem "$ROOT\docs" -Recurse | Measure-Object Length -Sum).Sum / 1MB, 1)
Write-Host "docs/: $docsSize MB" -ForegroundColor Green

# 9. Git push
Write-Host ""
$MSG = Read-Host "Mensagem do commit (Enter = Deploy $BUILD_ID)"
if ([string]::IsNullOrWhiteSpace($MSG)) { $MSG = "Deploy $BUILD_ID" }

git add docs\ main.py payroll_calc.py ui_theme.py tab_ajuda.py tab_holerite.py tab_historico.py tab_feriados.py tab_calendario.py tab_config.py _version.py feedback.html compartilhar.html qr-app.png logo-loading.gif holidays.json feriados-empresa.csv
git commit -m $MSG
git push

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERRO: Push falhou." -ForegroundColor Red
    Read-Host "Pressione Enter para fechar"
    exit 1
}

Write-Host ""
Write-Host "Deploy concluido! Build: $BUILD_ID" -ForegroundColor Green
Write-Host "https://kamebug.github.io/$REPO/" -ForegroundColor Cyan
Write-Host ""
Write-Host "DICA: se o app nao atualizar, force refresh com Ctrl+Shift+R" -ForegroundColor Yellow
Write-Host "ou limpe cache do navegador no celular." -ForegroundColor Yellow
Write-Host ""
Read-Host "Pressione Enter para fechar"
