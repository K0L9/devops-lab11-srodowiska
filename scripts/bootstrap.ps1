<#
  Przygotowanie środowisk przez administratora: klaster, namespace'y, sieć, uprawnienia, sekrety, monitoring.
  Można uruchamiać wielokrotnie; istniejące hasła nie są zmieniane.
#>
. "$PSScriptRoot\lib.ps1"
Set-Location $ROOT

if ((kind get clusters 2>$null) -notcontains "lab11") {
    kind create cluster --config kind/kind-config.yaml --wait 120s; Assert-Ok "kind create cluster"
}

function New-Password { [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(20)).ToLower() }
function Test-Secret([string]$Ns, [string]$Name) {
    [bool](Invoke-Admin -n $Ns get secret $Name --ignore-not-found -o name)
}
function Set-Secret([string]$Ns, [string]$Name, [hashtable]$Data) {
    # przez stdin, żeby hasła nie pojawiły się na liście procesów ani w historii poleceń
    @{ apiVersion = "v1"; kind = "Secret"; metadata = @{ name = $Name; namespace = $Ns }; stringData = $Data } |
        ConvertTo-Json -Depth 5 | Invoke-Admin create -f -
    Assert-Ok "Secret $Ns/$Name"
}

Write-Step "Namespace'y"
foreach ($f in "k8s/platform/overlays/test/namespace.yaml", "k8s/platform/overlays/prod/namespace.yaml", "k8s/external/namespace.yaml") {
    # limity (ResourceQuota) z tego samego pliku trafią do właściwego namespace w kroku "Platforma"
    (Get-Content $f -Raw) -split "(?m)^---" | Select-Object -First 1 | Invoke-Admin apply -f -; Assert-Ok $f
}

Write-Step "Sekrety: osobne, losowe hasła i klucze dla każdego środowiska"
if (-not (Test-Secret external notify-keys)) {
    $keys = @{ sandbox = New-Password; live = New-Password }
    Set-Secret external notify-keys $keys
    Set-Secret test app-secret @{ POSTGRES_PASSWORD = New-Password; NOTIFY_API_KEY = $keys.sandbox }
    Set-Secret prod app-secret @{ POSTGRES_PASSWORD = New-Password; NOTIFY_API_KEY = $keys.live }
    foreach ($e in "test", "prod") { Set-Secret $e grafana-secret @{ ADMIN_PASSWORD = New-Password } }
}

Write-Step "Usługa zewnętrzna i platforma (NetworkPolicy, RBAC, limity, monitoring)"
Invoke-Admin apply -k k8s/external; Assert-Ok "external"
foreach ($e in "test", "prod") {
    (kubectl kustomize "k8s/platform/overlays/$e" | Out-String).Replace("__ENV__", $e.ToUpper()) | Invoke-Admin apply -f -
    Assert-Ok "platforma $e"
}

Write-Step "Kubeconfigi pipeline'u: token konta 'deployer' ważny 30 dni, tylko dla jednego środowiska"
New-Item -ItemType Directory -Force $KUBE_DIR | Out-Null
$admin = kind get kubeconfig --name lab11 | Out-String
$server = [regex]::Match($admin, "server: (\S+)").Groups[1].Value
$ca = [regex]::Match($admin, "certificate-authority-data: (\S+)").Groups[1].Value
foreach ($e in "test", "prod") {
    $token = Invoke-Admin -n $e create token deployer --duration=720h; Assert-Ok "token $e"
    @"
apiVersion: v1
kind: Config
clusters: [{ name: lab11, cluster: { server: "$server", certificate-authority-data: $ca } }]
users: [{ name: deployer-$e, user: { token: $token } }]
contexts: [{ name: $e, context: { cluster: lab11, user: deployer-$e, namespace: $e } }]
current-context: $e
"@ | Set-Content (Join-Path $KUBE_DIR "$e.kubeconfig")
}

Write-Step "Oczekiwanie na uruchomienie"
foreach ($ns in "external", "test", "prod") {
    Invoke-Admin -n $ns wait --for=condition=Available deployment --all --timeout=180s; Assert-Ok "start $ns"
}
Write-Step "Środowiska gotowe" Green
