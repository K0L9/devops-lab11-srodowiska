<#
  Testy działającego środowiska. TEST: pełny zestaw. PROD: zawsze tylko testy smoke (bez zapisu danych).
#>
param(
    [Parameter(Mandatory)][ValidateSet("test", "prod")][string]$Environment,
    [string]$Version = ""
)
. "$PSScriptRoot\lib.ps1"
$venv = Join-Path $KUBE_DIR "venv"
if (-not (Test-Path "$venv\Scripts\pytest.exe")) {
    python -m venv $venv
    & "$venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r "$ROOT\tests\env\requirements.txt"; Assert-Ok "pip"
}
$env:BASE_URL = $ENVS[$Environment].Url
$env:EXPECTED_ENV = $ENVS[$Environment].AppEnv
$env:EXPECTED_VERSION = $Version
$select = $Environment -eq "prod" ? @("-m", "smoke") : @()
& "$venv\Scripts\python.exe" -m pytest -v -c "$ROOT\pytest.ini" --rootdir "$ROOT" "$ROOT\tests\env" @select
exit $LASTEXITCODE
