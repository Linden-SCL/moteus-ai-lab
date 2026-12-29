param(
    [string]$Moteus = (Join-Path $PSScriptRoot '..\..\..\moteus'),
    [string]$Compiler = 'D:\Software\Qt\Qt5.12.12\Tools\mingw730_64\bin\g++.exe'
)
$ErrorActionPreference = 'Stop'
$Moteus = (Resolve-Path -LiteralPath $Moteus).Path
$Compiler = (Resolve-Path -LiteralPath $Compiler).Path
$archive = Join-Path $PSScriptRoot 'mjlib.zip'
if ((Get-FileHash -LiteralPath $archive).Hash -ne '482f758ade1dbf93c19da23f87330a37b8379add7f2c300789ee76509cc93b87') {
    throw 'mjlib archive does not match the upstream pin'
}
$temp = Join-Path ([IO.Path]::GetTempPath()) ('moteus-build-' + [guid]::NewGuid())
$oldPath = $env:Path
try {
    Expand-Archive -LiteralPath $archive -DestinationPath $temp
    $mjlib = Join-Path $temp 'mjlib-9c3837b37cf4e17c42fddae0c026568fb6e5498a'
    $env:Path = (Split-Path $Compiler) + ';' + $env:Path
    $output = Join-Path $temp 'moteus_sim.exe'
    & $Compiler -std=c++17 -O2 -static "-I$PSScriptRoot\host" "-I$Moteus" "-I$mjlib" "$PSScriptRoot\runner.cc" -o $output
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
    Copy-Item -LiteralPath $output -Destination $PSScriptRoot -Force
    Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'moteus_sim.exe')
} finally {
    $env:Path = $oldPath
    if ((Test-Path -LiteralPath $temp) -and (Resolve-Path -LiteralPath $temp).Path -eq [IO.Path]::GetFullPath($temp) -and
        (Split-Path $temp -Leaf) -match '^moteus-build-[0-9a-f-]{36}$') {
        Remove-Item -LiteralPath $temp -Force -Recurse
    }
}
