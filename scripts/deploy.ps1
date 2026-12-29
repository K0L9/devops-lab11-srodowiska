<#
  Wdrożenie jednej wersji na jedno środowisko, z automatycznym rollbackiem.
    .\scripts\deploy.ps1 -Environment test -Image ghcr.io/k0l9/devops-lab11-srodowiska:1.0.0-7
    .\scripts\deploy.ps1 -Environment prod -Image notes-app:local -Local      (obraz zbudowany lokalnie)
#>
param(
    [Parameter(Mandatory)][ValidateSet("test", "prod")][string]$Environment,
    [Parameter(Mandatory)][string]$Image,
    [switch]$Local
)
. "$PSScriptRoot\lib.ps1"
$e = $Environment

Write-Step "[$e] obraz $Image"
if (-not $Local) { docker pull -q $Image; Assert-Ok "docker pull" }
kind load docker-image $Image --name lab11 2>&1 | Out-Null; Assert-Ok "kind load"

function Get-Revision {
    $r = Invoke-Env $e get deployment notes-app --ignore-not-found -o 'jsonpath={.metadata.annotations.deployment\.kubernetes\.io/revision}'
    if ($r) { [int]$r } else { 0 }
}
$before = Get-Revision

Write-Step "[$e] kubectl apply (nakładka k8s/app/overlays/$e)"
$manifest = (kubectl kustomize "$ROOT/k8s/app/overlays/$e" | Out-String).Replace("notes-app:IMAGE_TAG", $Image)
Assert-Ok "kustomize"
$manifest | Invoke-Env $e apply -f -; Assert-Ok "kubectl apply"
$run = $env:GITHUB_RUN_NUMBER ? "pipeline #$env:GITHUB_RUN_NUMBER" : "ręcznie"
Invoke-Env $e annotate deployment/notes-app --overwrite "kubernetes.io/change-cause=$($Image.Split(':')[-1]) ($run)" | Out-Null

Write-Step "[$e] oczekiwanie na nową wersję"
Invoke-Env $e rollout status statefulset/postgres --timeout=120s; Assert-Ok "postgres"
Invoke-Env $e rollout status deployment/notes-app --timeout=120s
if ($LASTEXITCODE -ne 0) {
    Write-Host "::error::[$e] nowa wersja nie uruchomiła się poprawnie"
    $pod = Invoke-Env $e get pods -l app=notes-app --sort-by=.metadata.creationTimestamp -o name | Select-Object -Last 1
    Invoke-Env $e logs $pod --tail=6
    if ($before -gt 0) { & "$PSScriptRoot\rollback.ps1" -Environment $e -Revision $before -MarkFailed }
    exit 1
}
if ($env:GITHUB_OUTPUT) { "previous=$before" >> $env:GITHUB_OUTPUT }     # do rollbacku po nieudanych testach
Write-Step "[$e] wdrożono: $($ENVS[$e].Url)/" Green
