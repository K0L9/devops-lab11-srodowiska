<#
  Powrót do wcześniejszej wersji (obraz + konfiguracja).
    .\scripts\rollback.ps1 -Environment prod                 # do ostatniej sprawnej wersji
    .\scripts\rollback.ps1 -Environment prod -Revision 3     # do wskazanej rewizji
  -MarkFailed oznacza bieżącą rewizję jako nieudaną, więc kolejne rollbacki będą ją pomijać.
#>
param(
    [Parameter(Mandatory)][ValidateSet("test", "prod")][string]$Environment,
    [int]$Revision = 0,
    [switch]$MarkFailed
)
. "$PSScriptRoot\lib.ps1"
$sw = [Diagnostics.Stopwatch]::StartNew()
$REV = "deployment.kubernetes.io/revision"; $FAILED = "lab11/nieudane-wdrozenie"

$current = [int](Invoke-Env $Environment get deployment notes-app -o json | ConvertFrom-Json).metadata.annotations.$REV
# każda rewizja Deploymentu to osobny ReplicaSet
$sets = (Invoke-Env $Environment get replicasets -l app=notes-app -o json | ConvertFrom-Json).items
if ($MarkFailed) {
    $bad = $sets | Where-Object { [int]$_.metadata.annotations.$REV -eq $current }
    Invoke-Env $Environment annotate replicaset $bad.metadata.name --overwrite "$FAILED=true" | Out-Null; Assert-Ok "oznaczenie rewizji"
}
if ($Revision -eq 0) {
    $Revision = $sets | Where-Object { -not $_.metadata.annotations.$FAILED } |
        ForEach-Object { [int]$_.metadata.annotations.$REV } | Where-Object { $_ -ne $current } |
        Sort-Object | Select-Object -Last 1
    if (-not $Revision) { throw "Brak wcześniejszej sprawnej wersji" }
}
Write-Step "[$Environment] ROLLBACK: rewizja $current -> $Revision" Yellow
Invoke-Env $Environment rollout undo deployment/notes-app "--to-revision=$Revision"; Assert-Ok "rollout undo"
Invoke-Env $Environment rollout status deployment/notes-app --timeout=120s; Assert-Ok "rollout status"
$h = Invoke-RestMethod "$($ENVS[$Environment].Url)/health"
Write-Step ("[$Environment] działa wersja {0}, status {1}, czas rollbacku {2:n1} s" -f $h.version, $h.status, $sw.Elapsed.TotalSeconds) Green
