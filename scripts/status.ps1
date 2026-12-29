<# Porównanie obu środowisk: wersja, stan, konfiguracja, liczba danych. #>
. "$PSScriptRoot\lib.ps1"
$(foreach ($e in "test", "prod") {
    $u = $ENVS[$e].Url
    $h = Invoke-RestMethod "$u/health"; $c = (Invoke-RestMethod "$u/config").configmap
    [pscustomobject]@{
        srodowisko = $e; adres = $u.Replace("127.0.0.1", "localhost"); wersja = $h.version; stan = $h.status
        repliki = Invoke-Env $e get deployment notes-app -o 'jsonpath={.status.readyReplicas}'
        baza = $c.POSTGRES_DB; notatki = @(Invoke-RestMethod "$u/api/notes" | ForEach-Object { $_ }).Count
        powiadomienia = ([uri]$c.NOTIFY_URL).Host.Split(".")[0]; logi = $c.LOG_LEVEL
    }
}) | Format-Table -AutoSize
