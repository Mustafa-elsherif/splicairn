# Install Splicairn for the current user, then check the installation.
#
#   powershell -ExecutionPolicy ByPass -c "irm https://github.com/Mustafa-elsherif/splicairn/releases/latest/download/install.ps1 | iex"
#
# Installs the release wheel with uv, pipx or pip --user, whichever is found
# first, and runs `splicairn doctor`. Set SPLICAIRN_WHEEL to a local wheel file
# or another wheel URL to install that wheel instead.

& {
    $ErrorActionPreference = "Stop"
    $version = "@VERSION@"

    function Invoke-Step {
        param([string]$Command, [string[]]$Arguments)
        $ErrorActionPreference = "Continue"
        & $Command @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw "$Command $($Arguments -join ' ') failed with exit code $LASTEXITCODE."
        }
    }

    function Read-Line {
        param([string]$Command, [string[]]$Arguments)
        $ErrorActionPreference = "Continue"
        $output = & $Command @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw "$Command $($Arguments -join ' ') failed with exit code $LASTEXITCODE."
        }
        ($output | Select-Object -Last 1).Trim()
    }

    function Find-Python {
        $ErrorActionPreference = "Continue"
        $candidates = @(@("py", "-3.12"), @("py", "-3"), @("python"), @("python3"))
        foreach ($candidate in $candidates) {
            if (-not (Get-Command $candidate[0] -ErrorAction SilentlyContinue)) { continue }
            $prefix = @($candidate | Select-Object -Skip 1)
            & $candidate[0] @prefix -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>$null
            if ($LASTEXITCODE -eq 0) { return , $candidate }
        }
        return $null
    }

    $wheel = $env:SPLICAIRN_WHEEL
    if (-not $wheel) {
        if ($version.StartsWith("@")) {
            throw "This copy has no release version. Set SPLICAIRN_WHEEL to a wheel file or URL."
        }
        $wheel = "https://github.com/Mustafa-elsherif/splicairn/releases/download/v$version/splicairn-$version-py3-none-any.whl"
    }
    elseif (Test-Path -LiteralPath $wheel -PathType Leaf) {
        $wheel = (Resolve-Path -LiteralPath $wheel).Path
    }

    if (Get-Command uv -ErrorAction SilentlyContinue) {
        Write-Host "Installing $wheel with uv"
        Invoke-Step uv @("tool", "install", "--force", "--python", "3.12", $wheel)
        $bin = Read-Line uv @("tool", "dir", "--bin")
        $hint = "Run 'uv tool update-shell' or add $bin to PATH to use splicairn in new terminals."
    }
    elseif (Get-Command pipx -ErrorAction SilentlyContinue) {
        Write-Host "Installing $wheel with pipx"
        Invoke-Step pipx @("install", "--force", $wheel)
        $bin = Read-Line pipx @("environment", "--value", "PIPX_BIN_DIR")
        $hint = "Run 'pipx ensurepath' or add $bin to PATH to use splicairn in new terminals."
    }
    else {
        $python = Find-Python
        if (-not $python) {
            throw "Splicairn needs uv, pipx or Python 3.11 or newer. Install uv from https://docs.astral.sh/uv/ and run this again."
        }
        $prefix = @($python | Select-Object -Skip 1)
        Write-Host "Installing $wheel with $($python -join ' ') -m pip --user"
        Invoke-Step $python[0] @($prefix + @("-m", "pip", "install", "--user", "--upgrade", $wheel))
        $bin = Read-Line $python[0] @($prefix + @("-c", "import sysconfig; print(sysconfig.get_path('scripts', sysconfig.get_preferred_scheme('user')))"))
        $hint = "Add $bin to PATH to use splicairn in new terminals."
    }

    $exe = Join-Path $bin "splicairn.exe"
    if (-not (Test-Path -LiteralPath $exe)) {
        throw "The installer finished, but $exe was not found."
    }
    $found = Get-Command splicairn -ErrorAction SilentlyContinue
    if (-not $found -or ([IO.Path]::GetFullPath($found.Source) -ne [IO.Path]::GetFullPath($exe))) {
        Write-Host $hint
    }
    Write-Host "Checking the installation"
    Invoke-Step $exe @("doctor")
    Write-Host ""
    Write-Host "Splicairn is installed. Start with: splicairn setup"
}
