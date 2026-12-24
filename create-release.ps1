# Legt GitHub-Releases fuer bestehende Tags ueber die REST-API an.
# Token kommt aus der Umgebungsvariable GITHUB_TOKEN
# (Fine-grained Token, nur dieses Repo, Berechtigung "Contents: Read and write").
#
# Beispiele:
#   $env:GITHUB_TOKEN = "<token>"
#   .\create-release.ps1 -Tag v0.5.0
#   .\create-release.ps1 -Tag v0.1.0, v0.2.0, v0.3.0, v0.4.0, v0.5.0

param(
    [Parameter(Mandatory = $true)] [string[]] $Tag,
    [string] $Repo = "Wolf2000Pi/ha-gluko-sync",
    [string] $Body = ""
)

$ErrorActionPreference = "Stop"

if (-not $env:GITHUB_TOKEN) {
    throw "Umgebungsvariable GITHUB_TOKEN ist nicht gesetzt. Bitte zuerst: `$env:GITHUB_TOKEN = '<token>'"
}

$headers = @{
    Authorization = "Bearer $($env:GITHUB_TOKEN)"
    Accept        = "application/vnd.github+json"
    "X-GitHub-Api-Version" = "2022-11-28"
}

function Get-HttpStatus($err) {
    if ($err.Exception.Response) { return [int]$err.Exception.Response.StatusCode }
    return 0
}

function New-GlukoRelease($TagName) {
    # Tag muss auf GitHub existieren, sonst wuerde GitHub ihn am Default-Branch anlegen.
    try {
        $ref = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/git/refs/tags/$TagName" -Headers $headers
    } catch {
        $status = Get-HttpStatus $_
        if ($status -eq 401) { throw "Token ungueltig oder abgelaufen (HTTP 401)." }
        if ($status -eq 403) { throw "Keine Berechtigung (HTTP 403). Token braucht 'Contents: Read and write'." }
        if ($status -eq 404) { throw "Tag '$TagName' oder Repo '$Repo' nicht gefunden bzw. Token ohne Zugriff (HTTP 404)." }
        throw "Tag-Abfrage fehlgeschlagen (HTTP $status): $($_.Exception.Message)"
    }

    # Annotierte Tags zeigen auf ein Tag-Objekt; das Release braucht den Commit dahinter.
    $sha = $ref.object.sha
    if ($ref.object.type -eq "tag") {
        $tagObj = Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/git/tags/$sha" -Headers $headers
        $sha = $tagObj.object.sha
    }

    $releaseBody = $Body
    if (-not $releaseBody) {
        $releaseBody = "ha-gluko-sync $TagName"
    }

    $payload = @{
        tag_name         = $TagName
        target_commitish = $sha
        name             = $TagName
        body             = $releaseBody
        draft            = $false
        prerelease       = $false
    } | ConvertTo-Json

    $bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
    try {
        $rel = Invoke-RestMethod -Method Post -Uri "https://api.github.com/repos/$Repo/releases" `
            -Headers $headers -ContentType "application/json; charset=utf-8" -Body $bytes
    } catch {
        $status = Get-HttpStatus $_
        if ($status -eq 422) { throw "Release fuer '$TagName' existiert vermutlich schon (HTTP 422)." }
        throw "Release-Erstellung fehlgeschlagen (HTTP $status): $($_.Exception.Message)"
    }

    Write-Output "Release angelegt: $($rel.html_url)"
}

foreach ($t in $Tag) {
    try {
        New-GlukoRelease $t
    } catch {
        Write-Warning $_.Exception.Message
    }
}
