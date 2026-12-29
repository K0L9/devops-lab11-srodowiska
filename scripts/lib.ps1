# Wspólne ustawienia skryptów (dołączane przez ". lib.ps1").
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $false     # kody wyjścia sprawdzamy sami
[Console]::OutputEncoding = $OutputEncoding = [Text.UTF8Encoding]::new($false)
$ROOT = (Resolve-Path "$PSScriptRoot\..").Path
$KUBE_DIR = Join-Path $HOME ".lab11"                  # kubeconfigi środowisk, poza repozytorium
$ENVS = @{
    test = @{ Url = "http://127.0.0.1:8111"; AppEnv = "test" }
    prod = @{ Url = "http://127.0.0.1:8112"; AppEnv = "production" }
}

function Write-Step([string]$Text, [string]$Color = "Cyan") { Write-Host "==> $Text" -ForegroundColor $Color }
# Uwaga: w wywołaniach tych funkcji separator -- trzeba pisać w cudzysłowie, inaczej PowerShell go usuwa
function Assert-Ok([string]$What) { if ($LASTEXITCODE -ne 0) { throw "$What - błąd (kod $LASTEXITCODE)" } }

# kubectl jako administrator klastra (bootstrap, weryfikacja separacji)
function Invoke-Admin { $input | kubectl --context kind-lab11 @args }
# kubectl jako konto "deployer" jednego środowiska (pipeline)
function Invoke-Env([string]$Environment) {
    $input | kubectl --kubeconfig (Join-Path $KUBE_DIR "$Environment.kubeconfig") -n $Environment @args
}
