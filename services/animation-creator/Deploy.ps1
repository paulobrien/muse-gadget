# Run from PowerShell 7 with Docker Desktop using Linux containers.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$AccountEmail,
    [switch]$FirstDeployment,
    [switch]$EnableInvites,
    [switch]$WorkerOnly
)
$ErrorActionPreference = 'Stop'
$private = Join-Path $HOME 'AppData\Local\MuseGadget\AnimationSync'
$secrets = Join-Path $private 'worker.json'
$hostFile = Join-Path $private 'host.txt'
if ($FirstDeployment -and $WorkerOnly) { throw 'First deployment needs the converter.' }
Push-Location $PSScriptRoot
try {
    $wrangler = '.\node_modules\.bin\wrangler.cmd'
    $who = & $wrangler whoami 2>&1 | Out-String
    $ids = [regex]::Matches($who, '\b[0-9a-f]{32}\b')
    # Wrangler may put a full stop after the login. Match the complete email
    # on the identity line, never a substring or an account display name.
    $login = '(?im)\bassociated with the email[ \t]+' + [regex]::Escape($AccountEmail) + '\.?[ \t]*\r?$'
    if ($LASTEXITCODE -or $ids.Count -ne 1 -or $who -notmatch $login) {
        throw 'Wrangler login mismatch or ambiguous account. Check wrangler whoami.'
    }
    $previous = $env:CLOUDFLARE_ACCOUNT_ID
    try {
        $env:CLOUDFLARE_ACCOUNT_ID = $ids[0].Value
        if ($FirstDeployment) {
            if (Test-Path -LiteralPath $secrets) { throw 'Existing device key. Use a normal redeploy.' }
            New-Item -ItemType Directory -Path $private -Force | Out-Null
            $me = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
            icacls.exe $private /inheritance:r /grant:r ("{0}:(OI)(CI)F" -f $me) | Out-Null
            if ($LASTEXITCODE) { throw 'Could not protect the local credential folder.' }
            & $wrangler r2 bucket create muse-avatar-packs
            if ($LASTEXITCODE) { throw 'Failed to create a new private bucket.' }
            & $wrangler r2 bucket lifecycle add muse-avatar-packs expire-idle-packs v1/idle/ --expire-days 30 --force
            if ($LASTEXITCODE) { throw 'Failed to set the pack retention period.' }
            $bytes = [Security.Cryptography.RandomNumberGenerator]::GetBytes(32)
            @{DEVICE_KEY=[Convert]::ToHexString($bytes).ToLowerInvariant()} |
                ConvertTo-Json | Set-Content -LiteralPath $secrets -Encoding utf8
        }
        $config = Get-Content -LiteralPath $secrets -Raw | ConvertFrom-Json
        if ($config.DEVICE_KEY -cnotmatch '^[a-f0-9]{64}$' -or
            ($config.PSObject.Properties.Name -join ',') -cne 'DEVICE_KEY') {
            throw 'Unexpected credential file.'
        }
        $deployArgs = @('deploy','--secrets-file',$secrets)
        if ($WorkerOnly) { $deployArgs += @('--containers-rollout','none') }
        if ($EnableInvites) {
            if (!(Get-Acl -LiteralPath $private).AreAccessRulesProtected) { throw 'Protect the service directory before enabling invitations.' }
            $adminFile = Join-Path $private 'invites.local.json'
            if (!(Test-Path -LiteralPath $adminFile)) {
                $admin = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLowerInvariant()
                @{ADMIN_KEY=$admin} | ConvertTo-Json | Set-Content -LiteralPath $adminFile -Encoding utf8
            }
            $adminConfig = Get-Content -LiteralPath $adminFile -Raw | ConvertFrom-Json
            if ($adminConfig.ADMIN_KEY -cnotmatch '^[a-f0-9]{64}$' -or $adminConfig.ADMIN_KEY -eq $config.DEVICE_KEY) {
                throw 'Invalid invitation admin key.'
            }
            $combined = Join-Path $private ((New-Guid).ToString() + '.local.json')
            $deployArgs[2] = $combined
        }
        try {
            if ($EnableInvites) {
                @{DEVICE_KEY=$config.DEVICE_KEY;ADMIN_KEY=$adminConfig.ADMIN_KEY} |
                    ConvertTo-Json | Set-Content -LiteralPath $combined -Encoding utf8
            }
            $output = & $wrangler @deployArgs 2>&1 | Out-String
            $code = $LASTEXITCODE
        } finally {
            if ($EnableInvites -and (Test-Path -LiteralPath $combined)) { Remove-Item -LiteralPath $combined }
        }
        if ($code -or $output -notmatch 'https://(muse-avatar-sync\.[a-z0-9-]+\.workers\.dev)\b') {
            throw 'Deployment or workers.dev URL detection failed. Check Wrangler diagnostics locally.'
        }
        $domain = $Matches[1]
        if ((Test-Path -LiteralPath $hostFile) -and (Get-Content $hostFile -Raw).Trim() -cne $domain) {
            throw 'Deployed hostname differs from saved host. Check the selected Cloudflare account.'
        }
        Set-Content -LiteralPath $hostFile -Value $domain -Encoding ascii
        $health = Invoke-WebRequest -Uri "https://$domain/health" -MaximumRedirection 0
        if ($health.StatusCode -ne 200) {throw 'Health check failed.'}
        Write-Output 'Deployed and checked the animation service.'
    } finally { $env:CLOUDFLARE_ACCOUNT_ID = $previous }
} finally { Pop-Location }
