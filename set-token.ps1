$ErrorActionPreference = 'Stop'

$secretDirectory = Join-Path $env:USERPROFILE '.config\magpie\secrets'
$tokenPath = Join-Path $secretDirectory 'fluxer.token'
New-Item -ItemType Directory -Path $secretDirectory -Force | Out-Null

$secureToken = Read-Host 'Fluxer token (session token or Bot token)' -AsSecureString
if ($secureToken.Length -lt 12) {
    $secureToken.Dispose()
    throw 'Token is too short.'
}

$tokenPointer = [IntPtr]::Zero
$plainToken = $null
try {
    $tokenPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureToken)
    $plainToken = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($tokenPointer)
    if ([string]::IsNullOrWhiteSpace($plainToken) -or $plainToken -match '[\r\n]') {
        throw 'Token has an invalid format.'
    }

    [IO.File]::WriteAllText($tokenPath, $plainToken, [Text.UTF8Encoding]::new($false))
    $identity = "$env:USERDOMAIN\$env:USERNAME"
    & icacls.exe $tokenPath '/inheritance:r' '/grant:r' ($identity + ':(R,W)') | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Remove-Item -LiteralPath $tokenPath -Force -ErrorAction SilentlyContinue
        throw 'Could not restrict token file permissions with icacls; the token file was removed.'
    }

    Write-Host "Token saved. File permissions are restricted to $identity."
}
finally {
    if ($tokenPointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($tokenPointer)
    }
    if ($secureToken) {
        $secureToken.Dispose()
    }
    $plainToken = $null
}
