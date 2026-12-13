param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('install', 'stop', 'uninstall')]
    [string]$Action
)

$ErrorActionPreference = 'Stop'
$serviceName = 'GalleyOpsPrinter'
$wrapper = Join-Path $PSScriptRoot 'GalleyPrinterService.exe'
$service = Get-Service -Name $serviceName -ErrorAction SilentlyContinue

if ($Action -eq 'stop' -or $Action -eq 'uninstall') {
    if ($service -and $service.Status -ne 'Stopped') {
        Stop-Service -Name $serviceName -ErrorAction Stop
        $service.WaitForStatus('Stopped', [TimeSpan]::FromSeconds(30))
    }
}

if ($Action -eq 'uninstall') {
    if ($service) {
        & $wrapper uninstall
        if ($LASTEXITCODE -ne 0) { throw "Falha ao remover o serviço ($LASTEXITCODE)." }
    }
    exit 0
}

if ($Action -eq 'install') {
    if (-not $service) {
        & $wrapper install
        if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar o serviço ($LASTEXITCODE)." }
    }
    Start-Service -Name $serviceName -ErrorAction Stop
    (Get-Service -Name $serviceName).WaitForStatus('Running', [TimeSpan]::FromSeconds(30))
}
