[CmdletBinding()]
param(
    [string]$OutputDirectory = "build"
)

$ErrorActionPreference = "Stop"
$ProjectDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
$BuildDirectory = Join-Path $ProjectDirectory $OutputDirectory

$Compiler = $env:PSXSL_GCC
if (-not $Compiler) {
    $Compiler = (Get-Command mipsel-none-elf-gcc -ErrorAction Stop).Source
}

$Python = $env:PSXSL_PYTHON
if (-not $Python) {
    $Python = (Get-Command python -ErrorAction Stop).Source
}

New-Item -ItemType Directory -Force -Path $BuildDirectory | Out-Null

$CommonFlags = @(
    "-march=r3000",
    "-mabi=32",
    "-mfp32",
    "-mno-mt",
    "-mno-llsc",
    "-mno-abicalls",
    "-G0",
    "-Os",
    "-g",
    "-Wall",
    "-Wextra",
    "-ffreestanding",
    "-fno-builtin",
    "-fno-pic",
    "-fdata-sections",
    "-ffunction-sections",
    "-fno-strict-overflow",
    "-mno-check-zero-division",
    "-nostdlib",
    "-Isrc"
)

$Sources = @(
    "src/crt0.s",
    "src/bios_calls.s",
    "src/launch.s",
    "src/serial.c",
    "src/tty.c",
    "src/loader.c",
    "src/main.c"
)

$Objects = @()
Push-Location $ProjectDirectory
try {
    foreach ($Source in $Sources) {
        $ObjectName = ([IO.Path]::GetFileNameWithoutExtension($Source)) + ".o"
        $Object = Join-Path $BuildDirectory $ObjectName
        & $Compiler @CommonFlags -c $Source -o $Object
        if ($LASTEXITCODE -ne 0) {
            throw "Compilation failed: $Source"
        }
        $Objects += $Object
    }

    $Elf = Join-Path $BuildDirectory "psx-serial-loader.elf"
    $Map = Join-Path $BuildDirectory "psx-serial-loader.map"
    & $Compiler @CommonFlags @Objects "-Tlinker.ld" "-Wl,--gc-sections,-Map,$Map" `
        "-static" "-lgcc" "-o" $Elf
    if ($LASTEXITCODE -ne 0) {
        throw "Link failed"
    }

    $PsExe = Join-Path $BuildDirectory "psx-serial-loader.exe"
    & $Python "tools/elf2psexe.py" $Elf $PsExe
    if ($LASTEXITCODE -ne 0) {
        throw "PS-EXE conversion failed"
    }

    Write-Host "Built $PsExe"
}
finally {
    Pop-Location
}
