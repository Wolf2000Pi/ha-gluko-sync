# Legt ein GitHub-Release fuer einen bestehenden Tag an.
# Token kommt aus der Umgebungsvariable GITHUB_TOKEN (Fine-grained, nur dieses Repo,
# Berechtigung "Contents: Read and write").
#
# Beispiel:
#   $env:GITHUB_TOKEN = "<token>"
#   .\scripts\create-release.ps1 -Tag v0.2.0

param(
    [Parameter(Mandatory = $true)] [string] $Tag,
    [string] $Repo = "Wolf2000Pi/ha-gluko-sync",
    [string] $Body = ""
)

$ErrorActionPreference = "Stop"

if (-not $env:GITHUB_TOKEN) {
    # Fallback: verdeckte Eingabe, Wert nur fuer diese Sitzung
    $sec = Read-Host "GitHub-Token (Eingabe bleibt verborgen)" -AsSecureString
    $env:GITHUB_TOKEN = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto(
        [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    if (-not $env:GITHUB_TOKEN) {
        throw "Kein Token eingegeben."
    }
}

$headers = @{
    Authorization = "Bearer $($env:GITHUB_TOKEN)"
    Accept        = "application/vnd.github+json"
}

function Get-HttpStatus($err) {
    if ($err.Exception.Response) { return [int]$err.Exception.Response.StatusCode }
    return 0
}

# Tag muss auf dem Remote existieren, sonst legt GitHub ihn am Default-Branch an.
try {
    $ref = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/git/refs/tags/$Tag" -Headers $headers
} catch {
    $status = Get-HttpStatus $_
    if ($status -eq 401) { throw "Token ungueltig oder abgelaufen (HTTP 401)." }
    if ($status -eq 404) { throw "Tag '$Tag' oder Repo '$Repo' nicht gefunden bzw. Token ohne Zugriff (HTTP 404)." }
    throw "Tag-Abfrage fehlgeschlagen (HTTP $status): $($_.Exception.Message)"
}

# Annotierte Tags zeigen auf ein Tag-Objekt; das Release braucht den Commit dahinter.
$sha = $ref.object.sha
if ($ref.object.type -eq "tag") {
    $tagObj = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/git/tags/$sha" -Headers $headers
    $sha = $tagObj.object.sha
}

if (-not $Body) {
    $Body = "ha-gluko-sync $Tag"
}

$payload = @{
    tag_name         = $Tag
    target_commitish = $sha
    name             = $Tag
    body             = $Body
    draft            = $false
    prerelease       = $false
} | ConvertTo-Json

$bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
$rel = Invoke-RestMethod -Method Post -Uri "https://api.github.com/repos/$Repo/releases" `
    -Headers $headers -ContentType "application/json; charset=utf-8" -Body $bytes

Write-Output "Release angelegt: $($rel.html_url)"
