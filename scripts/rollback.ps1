<#
  Powrót do wcześniejszej wersji (obraz + konfiguracja). Bez -Revision: do poprzedniej.
    .\scripts\rollback.ps1 -Environment prod
#>
param(
    [Parameter(Mandatory)][ValidateSet("test", "prod")][string]$Environment,
    [int]$Revision = 0
)
. "$PSScriptRoot\lib.ps1"
$sw = [Diagnostics.Stopwatch]::StartNew()
Write-Step "[$Environment] ROLLBACK do rewizji $($Revision ? $Revision : 'poprzedniej')" Yellow
Invoke-Env $Environment rollout undo deployment/notes-app "--to-revision=$Revision"; Assert-Ok "rollout undo"
Invoke-Env $Environment rollout status deployment/notes-app --timeout=120s; Assert-Ok "rollout status"
$h = Invoke-RestMethod "$($ENVS[$Environment].Url)/health"
Write-Step ("[$Environment] działa wersja {0}, status {1}, czas rollbacku {2:n1} s" -f $h.version, $h.status, $sw.Elapsed.TotalSeconds) Green
