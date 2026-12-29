<#
  Dowód separacji: środowisko TEST nie może odczytać ani zmienić danych PROD.
  Uruchamia administrator, bo pipeline TEST nie ma żadnych praw do PROD.
#>
. "$PSScriptRoot\lib.ps1"
$script:failed = 0
function Check([string]$Name, [bool]$Ok, [string]$Detail = "") {
    if (-not $Ok) { $script:failed++ }
    Write-Host ("  [{0}] {1}" -f ($Ok ? "OK" : "BŁĄD"), $Name) -ForegroundColor ($Ok ? "Green" : "Red") -NoNewline
    Write-Host ($Detail ? "  ($Detail)" : "") -ForegroundColor DarkGray
}
# odcisk całej tabeli: zmiana choćby jednego znaku zmienia sumę md5
function Get-ProdFingerprint {
    $sql = "SELECT count(*) || ' notatek, md5 ' || md5(coalesce(string_agg(n::text, '|' ORDER BY id), '')) FROM notes n"
    Invoke-Admin -n prod exec postgres-0 '--' psql -U notes_prod_user -d notes_prod -tAc $sql
}
# próba połączenia TCP z wnętrza poda aplikacji
function Test-Tcp([string]$Ns, [string]$Target, [int]$Port) {
    $py = "import socket; socket.create_connection(('$Target', $Port), 3).close()"
    Invoke-Admin -n $Ns exec deploy/notes-app '--' python -c $py 2>&1 | Out-Null
    return $LASTEXITCODE -eq 0
}

Write-Step "1. Dane: pełne testy z czyszczeniem bazy na TEST"
$a = Get-ProdFingerprint; Write-Host "  PROD przed: $a"
$tests = & "$PSScriptRoot\test-env.ps1" -Environment test; $testsOk = $LASTEXITCODE -eq 0
$b = Get-ProdFingerprint; Write-Host "  PROD po:    $b"
Check "testy na TEST wykonane" $testsOk ("$($tests | Select-Object -Last 1)".Trim("= "))
Check "dane PROD bez zmian" ($a -and $a -eq $b)

Write-Step "2. Sieć (NetworkPolicy)"
Check "TEST -> baza TEST: dostęp" (Test-Tcp test "postgres.test" 5432)
Check "TEST -> baza PROD: zablokowane" (-not (Test-Tcp test "postgres.prod" 5432))
Check "TEST -> aplikacja PROD: zablokowane" (-not (Test-Tcp test "notes-app.prod" 5000))
Check "TEST -> notify-sandbox: dostęp" (Test-Tcp test "notify-sandbox.external" 8080)
Check "TEST -> notify-live: zablokowane" (-not (Test-Tcp test "notify-live.external" 8080))
Check "PROD -> baza PROD: dostęp" (Test-Tcp prod "postgres.prod" 5432)
Check "PROD -> baza TEST: zablokowane" (-not (Test-Tcp prod "postgres.test" 5432))

Write-Step "3. Hasła: dane logowania z TEST użyte na serwerze bazy PROD"
$b64 = Invoke-Admin -n test get secret app-secret -o 'jsonpath={.data.POSTGRES_PASSWORD}'
# hasło idzie przez stdin; "-h postgres" wymusza logowanie hasłem (połączenie lokalne byłoby zaufane)
$login = 'read -r p; PGPASSWORD=$(echo "$p" | base64 -d) psql -h postgres -U {0} -d notes_prod -c "SELECT 1" 2>&1'
foreach ($user in "notes_test_user", "notes_prod_user") {
    $out = $b64 | Invoke-Admin -n prod exec -i postgres-0 '--' sh -c ($login -f $user) 2>&1 | Out-String
    Check "użytkownik $user z hasłem TEST: odrzucony" ($out -match "password authentication failed")
}

Write-Step "4. Uprawnienia (RBAC) konta wdrożeniowego TEST"
$sa = "--as=system:serviceaccount:test:deployer"
foreach ($t in @(
        @("test", "update", "deployments", "yes"), @("prod", "update", "deployments", "no"),
        @("prod", "get", "secrets", "no"), @("prod", "get", "pods", "no"), @("test", "get", "secrets", "no"))) {
    $r = Invoke-Admin -n $t[0] auth can-i $t[1] $t[2] $sa 2>$null
    Check "$($t[1]) $($t[2]) w '$($t[0])': $($t[3])" ($r -eq $t[3])
}
if ($script:failed) { Write-Host "Nieudane sprawdzenia: $script:failed" -ForegroundColor Red; exit 1 }
Write-Host "Środowiska są odseparowane." -ForegroundColor Green
