[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$ComponentPath,
    [string]$ExpectedWin32Sha256,
    [string]$ExpectedX64Sha256
)
$ErrorActionPreference = 'Stop'
if ($ExpectedWin32Sha256 -cnotmatch '^[a-f0-9]{64}$' -or
    $ExpectedX64Sha256 -cnotmatch '^[a-f0-9]{64}$') {
    throw 'Both exact lower-case build DLL SHA256 identities are required.'
}
$component = (Resolve-Path -LiteralPath $ComponentPath).Path
# Keep the shared canonical architecture verifier unchanged.
# Validate the product-only payload before any extraction.
& (Join-Path $PSScriptRoot 'verify-private-data-package-boundary.ps1') -ComponentPath $component | Out-Null
$receipt = & (Join-Path $PSScriptRoot 'verify-fb2k-component.ps1') -ComponentPath $component -DllName 'foo_smart_tempo.dll'
if ($receipt.Status -cne 'PASS') { throw 'Canonical package verifier did not pass.' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::OpenRead($component)
try {
    function Get-EntryHash([string]$Name) {
        $matches = @($archive.Entries | Where-Object { $_.FullName.Replace('\', '/') -ceq $Name })
        if ($matches.Count -ne 1) { throw "Expected one exact package entry: $Name" }
        $stream = $matches[0].Open()
        try { (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash.ToLowerInvariant() }
        finally { $stream.Dispose() }
    }
    $rootHash = Get-EntryHash 'foo_smart_tempo.dll'
    $x64Hash = Get-EntryHash 'x64/foo_smart_tempo.dll'
    if ($rootHash -cne $ExpectedWin32Sha256 -or $x64Hash -cne $ExpectedX64Sha256) {
        throw 'Packaged DLL bytes differ from the host-tested build identities.'
    }
} finally { $archive.Dispose() }
if ((Get-FileHash -LiteralPath $component -Algorithm SHA256).Hash.ToLowerInvariant() -cne $receipt.Sha256) {
    throw 'Package bytes changed during verification.'
}
[pscustomobject]@{
    Sha256 = $receipt.Sha256
    Win32Sha256 = $rootHash
    X64Sha256 = $x64Hash
    BuildIdentity = 'PASS'
}
