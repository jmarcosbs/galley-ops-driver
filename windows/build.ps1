param(
    [string]$ISCCPath = '',
    [string]$WinSWBinary = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$buildRoot = Join-Path $root 'build\windows'
$dist = Join-Path $buildRoot 'dist'
$package = Join-Path $buildRoot 'package'
$work = Join-Path $buildRoot 'work'
$venv = Join-Path $buildRoot 'venv'
$python = Join-Path $venv 'Scripts\python.exe'

New-Item -ItemType Directory -Force $buildRoot, $dist, $package, $work | Out-Null
if (-not (Test-Path $python)) {
    & py -3.12 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'É necessário instalar Python 3.12 x64 no computador de build.' }
}

& $python -m pip install --disable-pip-version-check -r (Join-Path $root 'requirements.txt') 'pyinstaller==6.22.3'
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências de build.' }

foreach ($target in @(@('GalleyPrinterAgent', 'agent.py', '--console'), @('GalleyPrinterConfig', 'configure.py', '--windowed'))) {
    $extra = @()
    if ($target[0] -eq 'GalleyPrinterAgent') {
        $extra = @(
            '--collect-submodules', 'uvicorn',
            '--hidden-import', 'print_bar',
            '--hidden-import', 'print_kitchen',
            '--hidden-import', 'print_bill',
            '--hidden-import', 'print_dashboard'
        )
    }
    & $python -m PyInstaller --noconfirm --clean --onedir $target[2] --hidden-import win32timezone @extra --name $target[0] --distpath $dist --workpath $work --specpath $work (Join-Path $root $target[1])
    if ($LASTEXITCODE -ne 0) { throw "Falha ao empacotar $($target[0])." }
    $destination = Join-Path $package $target[0]
    if (Test-Path $destination) { Remove-Item -Recurse -Force $destination }
    Copy-Item -Recurse -Force (Join-Path $dist $target[0]) $destination
}

$wrapperDestination = Join-Path $package 'GalleyPrinterService.exe'
if ($WinSWBinary) {
    if ([IO.Path]::GetFullPath($WinSWBinary) -ine [IO.Path]::GetFullPath($wrapperDestination)) {
        Copy-Item -Force $WinSWBinary $wrapperDestination
    }
} else {
    $url = 'https://github.com/winsw/winsw/releases/download/v2.13.0/WinSW-x64.exe_Release'
    Invoke-WebRequest -Uri $url -OutFile $wrapperDestination
    $expected = '286c5e550c606593d249bb70599be5c9013573acb290693c3717da690bab8574'
    $actual = (Get-FileHash -Algorithm SHA256 $wrapperDestination).Hash.ToLowerInvariant()
    if ($actual -ne $expected) {
        Remove-Item $wrapperDestination
        throw 'O checksum do WinSW não confere.'
    }
}

Copy-Item -Force (Join-Path $PSScriptRoot 'GalleyPrinterService.xml') (Join-Path $package 'GalleyPrinterService.xml')
Copy-Item -Force (Join-Path $PSScriptRoot 'service-control.ps1') (Join-Path $package 'service-control.ps1')
Copy-Item -Force (Join-Path $PSScriptRoot 'WinSW-LICENSE.txt') (Join-Path $package 'WinSW-LICENSE.txt')
New-Item -ItemType Directory -Force (Join-Path $package 'logs') | Out-Null

if (-not $ISCCPath) {
    $command = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($command) { $ISCCPath = $command.Source }
}
if (-not $ISCCPath) {
    $candidate = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
    if (Test-Path $candidate) { $ISCCPath = $candidate }
}
if (-not $ISCCPath) {
    $candidate = Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'
    if (Test-Path $candidate) { $ISCCPath = $candidate }
}
if (-not $ISCCPath -or -not (Test-Path $ISCCPath)) {
    throw 'Instale Inno Setup 6 ou informe -ISCCPath para gerar o instalador.'
}

& $ISCCPath "/DPackageDir=$package" (Join-Path $PSScriptRoot 'GalleyOpsPrinter.iss')
if ($LASTEXITCODE -ne 0) { throw 'Falha ao compilar o instalador.' }
Write-Host "Instalador gerado em $buildRoot\output\GalleyOpsPrinterSetup.exe"
