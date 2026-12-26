<#
Horizonte: un solo punto de entrada para instalar y operar la plataforma en Windows.
Uso:  powershell -ExecutionPolicy Bypass -File scripts\horizonte.ps1 <comando>

  verificar  revisa requisitos            base      crea e inicia PostgreSQL local
  instalar   dependencias locales         migrar    aplica migraciones
  entorno    crea .env con secretos       datos     genera y carga datos sinteticos
  importar   vuelve a cargar los CSV      entrenar  entrena los modelos
  predecir   genera pronosticos           compilar  compila la interfaz
  iniciar    base, API, tareas y web      detener   detiene lo iniciado por este script
  api | web | tareas  un servicio en esta ventana
  probar     pruebas de Python y tipos    navegador pruebas de extremo a extremo
  todo       instalacion completa (sin arrancar)
No instala nada global ni cambia la politica de ejecucion del equipo. Archivo en ASCII por compatibilidad con PowerShell 5.1.
#>
param([Parameter(Position = 0)][string]$Comando = 'ayuda')
$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent

# OneDrive bloquea o dana una base de datos en uso y subiria .env a la nube. Si el proyecto esta ahi (o se define
# HORIZONTE_HOME), el codigo se copia a una carpeta local y todo se ejecuta desde ella.
$InCloud = @($env:OneDrive, $env:OneDriveConsumer, $env:OneDriveCommercial) | Where-Object { $_ -and $Root.StartsWith("$_\", 'OrdinalIgnoreCase') }
$Work = if ($env:HORIZONTE_HOME) { $env:HORIZONTE_HOME.TrimEnd('\') } elseif ($InCloud) { Join-Path $env:USERPROFILE 'horizonte-datos' } else { $Root }
if ($Work -ne $Root) {
  $Mark = Join-Path $Work '.horizonte-copia'
  if (-not (Test-Path $Mark)) {
    if ((Test-Path $Work) -and (Get-ChildItem $Work -Force | Select-Object -First 1)) { throw "La carpeta $Work ya existe y no es de Horizonte. Defina HORIZONTE_HOME con otra ruta." }
    New-Item -ItemType Directory -Force $Work | Out-Null
    "Copia de trabajo de $Root. No edite el codigo aqui: se reemplaza." | Out-File $Mark -Encoding ascii
  }
  foreach ($d in 'raw', 'processed', 'exports', 'synthetic') { New-Item -ItemType Directory -Force (Join-Path $Work "data\$d") | Out-Null }
  # /MIR no toca lo excluido: base, secretos, dependencias, datos y modelos se conservan.
  & robocopy.exe $Root $Work /MIR /R:2 /W:2 /NJH /NJS /NDL /NFL /NP /XD "$Root\data" "$Work\data" "$Work\.runtime" "$Work\machine_learning\artifacts" .venv node_modules .next __pycache__ .pytest_cache .auth test-results /XF .env .horizonte-copia next-env.d.ts "$Work\infrastructure\postgres-local\package-lock.json" | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "No se pudo copiar el proyecto a $Work (robocopy $LASTEXITCODE)" }
  Write-Host "Carpeta de trabajo: $Work"
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Work 'scripts\horizonte.ps1') $Comando
  exit $LASTEXITCODE
}
Set-Location $Root
$env:PYTHONUTF8 = '1'
$Runtime = Join-Path $Root '.runtime'
$Py = Join-Path $Root '.venv\Scripts\python.exe'
$Next = 'node_modules\next\dist\bin\next'
$PidFile = Join-Path $Runtime 'procesos.txt'

function Invoke-Tool([string]$Exe, [string[]]$Arguments) {
  & $Exe @Arguments
  if ($LASTEXITCODE -ne 0) { throw "Fallo: $Exe $($Arguments -join ' ') (codigo $LASTEXITCODE)" }
}
function Get-Setting([string]$Name, [string]$Default) {
  $f = Join-Path $Root '.env'
  if (Test-Path $f) {
    $l = Get-Content $f | Where-Object { $_ -match "^$Name=" } | Select-Object -Last 1
    if ($l) { $v = $l.Substring($Name.Length + 1).Trim(); if ($v) { return $v } }
  }
  return $Default
}
function Find-Python {
  foreach ($c in @(@('py', '-3.13'), @('py', '-3.12'), @('python'))) {
    if (Get-Command $c[0] -ErrorAction SilentlyContinue) {
      $extra = @($c | Select-Object -Skip 1)
      $v = & $c[0] @extra -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
      if ($LASTEXITCODE -eq 0 -and [version]$v -ge [version]'3.12') { return , $c }
    }
  }
  throw 'Se requiere Python 3.12 o posterior: https://www.python.org/downloads/'
}
function Test-Requirements {
  $c = Find-Python; Write-Host "Python: $($c -join ' ')"
  if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Se requiere Node.js 20.9 o posterior: https://nodejs.org/' }
  $n = (& node -v).TrimStart('v'); Write-Host "Node: $n"
  if ([version]$n -lt [version]'20.9') { throw 'Se requiere Node.js 20.9 o posterior.' }
  $long = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -Name LongPathsEnabled -ErrorAction SilentlyContinue).LongPathsEnabled
  if ($Root.Length -gt 90 -and $long -ne 1) { throw "La ruta del proyecto tiene $($Root.Length) caracteres y Windows limita las rutas a 260. Copie el proyecto a una carpeta corta, por ejemplo C:\horizonte." }
  foreach ($p in @((Get-Setting 'DB_PORT' '5544'), (Get-Setting 'API_PORT' '8100'), (Get-Setting 'WEB_PORT' '3100'))) {
    if (Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue) { Write-Warning "El puerto $p ya esta en uso. Si no es Horizonte, cambielo en .env." }
  }
  $free = [math]::Round((Get-PSDrive (Split-Path $Root -Qualifier).TrimEnd(':')).Free / 1GB, 1); Write-Host "Disco libre: $free GB (se requieren unos 3 GB)"
  if (Get-Command docker -ErrorAction SilentlyContinue) { Write-Host 'Docker: disponible (opcional)' } else { Write-Host 'Docker: no disponible; se usara PostgreSQL local al proyecto' }
}
function Install-All {
  if (-not (Test-Path $Py)) { $c = Find-Python; $extra = @($c | Select-Object -Skip 1); Invoke-Tool $c[0] ($extra + @('-m', 'venv', '.venv')) }
  Invoke-Tool $Py @('-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-r', 'requirements.lock')
  Push-Location 'infrastructure\postgres-local'; try { Invoke-Tool 'npm.cmd' @('install', '--no-audit', '--no-fund') } finally { Pop-Location }
  $env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD = '1'
  Push-Location 'frontend'; try { Invoke-Tool 'npm.cmd' @('ci', '--no-audit', '--no-fund') } finally { Pop-Location }
}
function Set-WebEnv { $env:API_URL = "http://127.0.0.1:$(Get-Setting 'API_PORT' '8100')"; $env:NEXT_TELEMETRY_DISABLED = '1' }
function Build-Web { Set-WebEnv; Push-Location 'frontend'; try { Invoke-Tool 'node' @($Next, 'build') } finally { Pop-Location } }
function Start-Database { Invoke-Tool $Py @('scripts\localdb.py', 'init'); Invoke-Tool $Py @('scripts\localdb.py', 'start') }
function Get-Companies { @('CAFE-DEMO', 'MODA-DEMO') }
function Start-Service([string]$Name, [string]$Exe, [string[]]$Arguments, [string]$Dir) {
  $p = Start-Process -FilePath $Exe -ArgumentList $Arguments -WorkingDirectory $Dir -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $Runtime "$Name.log") -RedirectStandardError (Join-Path $Runtime "$Name.err.log")
  "$Name $($p.Id) $($p.StartTime.Ticks)" | Out-File $PidFile -Append -Encoding ascii
  Write-Host "$Name iniciado (proceso $($p.Id))"
}
function Stop-Services {
  if (-not (Test-Path $PidFile)) { Write-Host 'No hay servicios iniciados por este script.'; return }
  foreach ($l in Get-Content $PidFile) {
    $n, $id, $ticks = $l -split ' '
    $p = Get-Process -Id $id -ErrorAction SilentlyContinue
    # Windows reutiliza los identificadores: solo se detiene si tambien coincide la hora de inicio.
    if ($p -and "$($p.StartTime.Ticks)" -eq $ticks) { & taskkill.exe /T /F /PID $id | Out-Null; Write-Host "$n detenido" }
  }
  Remove-Item $PidFile
}

$ApiPort = Get-Setting 'API_PORT' '8100'; $WebPort = Get-Setting 'WEB_PORT' '3100'
$ApiArgs = @('-m', 'uvicorn', 'backend.app.main:app', '--host', '127.0.0.1', '--port', $ApiPort)
$WebArgs = @($Next, 'start', '-p', $WebPort, '-H', '127.0.0.1')

switch ($Comando) {
  'verificar' { Test-Requirements }
  'instalar' { Install-All }
  'entorno' { Invoke-Tool $Py @('scripts\init_env.py') }
  'base' { Start-Database }
  'migrar' { Invoke-Tool $Py @('-m', 'alembic', 'upgrade', 'head') }
  'datos' { Invoke-Tool $Py @('-m', 'data_engineering.load', '--reset') }
  'importar' { Invoke-Tool $Py @('-m', 'data_engineering.load', '--reset', '--skip-generate') }
  'entrenar' { foreach ($c in Get-Companies) { Invoke-Tool $Py @('-m', 'machine_learning.train', '--company', $c) } }
  'predecir' { foreach ($c in Get-Companies) { Invoke-Tool $Py @('-m', 'machine_learning.predict', '--company', $c) } }
  'compilar' { Build-Web }
  'api' { Invoke-Tool $Py $ApiArgs }
  'tareas' { Invoke-Tool $Py @('-m', 'automation.worker') }
  'web' { Set-WebEnv; Set-Location frontend; Invoke-Tool 'node' $WebArgs }
  'iniciar' {
    if (Test-Path $PidFile) { Stop-Services }
    New-Item -ItemType Directory -Force $Runtime | Out-Null
    Start-Database; Set-WebEnv
    Start-Service 'api' $Py $ApiArgs $Root
    Start-Service 'tareas' $Py @('-m', 'automation.worker') $Root
    Start-Service 'web' (Get-Command node).Source $WebArgs (Join-Path $Root 'frontend')
    $ok = $false
    for ($i = 0; $i -lt 60 -and -not $ok; $i++) {
      try { $ok = (Invoke-WebRequest "http://127.0.0.1:$ApiPort/health" -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 -and (Invoke-WebRequest "http://127.0.0.1:$WebPort/login" -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 } catch { Start-Sleep 1 }
    }
    if (-not $ok) { throw 'Los servicios no respondieron. Revise .runtime\api.err.log y .runtime\web.err.log' }
    Write-Host "Antela disponible en http://localhost:$WebPort (la clave de los usuarios de demostracion es DEMO_PASSWORD, en .env)"
  }
  'detener' { Stop-Services; Invoke-Tool $Py @('scripts\localdb.py', 'stop') }
  'probar' {
    Invoke-Tool $Py @('-m', 'pytest', 'backend/tests')
    Push-Location frontend; try { Invoke-Tool 'node' @('node_modules\typescript\bin\tsc', '--noEmit') } finally { Pop-Location }
  }
  'navegador' { $env:WEB_URL = "http://localhost:$WebPort"; Push-Location frontend; try { Invoke-Tool 'node' @('node_modules\@playwright\test\cli.js', 'test') } finally { Pop-Location } }
  'todo' {
    Test-Requirements; Install-All
    Invoke-Tool $Py @('scripts\init_env.py'); Start-Database
    Invoke-Tool $Py @('-m', 'alembic', 'upgrade', 'head')
    Invoke-Tool $Py @('-m', 'data_engineering.load', '--reset')
    foreach ($c in Get-Companies) { Invoke-Tool $Py @('-m', 'machine_learning.train', '--company', $c); Invoke-Tool $Py @('-m', 'machine_learning.predict', '--company', $c) }
    Build-Web
    Write-Host 'Instalacion completa. Ejecute el comando: iniciar'
  }
  default { Get-Content $PSCommandPath -TotalCount 17 | Select-Object -Skip 1 }
}
