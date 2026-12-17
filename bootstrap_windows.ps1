 
$ErrorActionPreference = "Stop"

$RepositoryUrl = "https://github.com/cp-transfer/cuadre-app.git"
$InstallFolderName = "cuadre-app"
$ShortcutName = "Cuadre.lnk"

function Stop-Bootstrap {
    param([string]$Message)

    Write-Host ""
    Write-Host $Message -ForegroundColor Red
    exit 1
}

try {
    $Desktop = [Environment]::GetFolderPath("Desktop")

    if ([string]::IsNullOrWhiteSpace($Desktop) -or
        -not (Test-Path -LiteralPath $Desktop -PathType Container)) {
        Stop-Bootstrap "Could not locate the Windows Desktop folder."
    }

    $InstallPath = Join-Path $Desktop $InstallFolderName
    $ShortcutPath = Join-Path $Desktop $ShortcutName

    Write-Host ""
    Write-Host "========================================"
    Write-Host "       CUADRE APP - WINDOWS SETUP"
    Write-Host "========================================"
    Write-Host ""

    if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) {
        Stop-Bootstrap "Git was not found. Install Git for Windows first: https://git-scm.com/download/win"
    }

    if (Test-Path -LiteralPath $InstallPath) {
        if (-not (Test-Path -LiteralPath $InstallPath -PathType Container)) {
            Stop-Bootstrap "The installation path exists but is not a folder: $InstallPath"
        }

        $GitDirectory = Join-Path $InstallPath ".git"

        if (-not (Test-Path -LiteralPath $GitDirectory -PathType Container)) {
            Stop-Bootstrap "The folder exists but is not a Git repository. It will not be modified: $InstallPath"
        }

        $ExistingOrigin = & git.exe -C $InstallPath remote get-url origin 2>$null

        if ($LASTEXITCODE -ne 0 -or
            $ExistingOrigin.TrimEnd("/") -ne $RepositoryUrl.TrimEnd("/")) {
            Stop-Bootstrap "The existing folder does not match the official Cuadre repository. It will not be modified."
        }

        Write-Host "An existing Cuadre installation was detected:"
        Write-Host $InstallPath
        Write-Host ""
        Write-Host "Choose an action:"
        Write-Host "  1. Reinstall Cuadre"
        Write-Host "  2. Remove Cuadre"
        Write-Host "  3. Cancel"
        Write-Host ""

        $Choice = Read-Host "Enter 1, 2, or 3"

        if ($Choice -eq "3") {
            Write-Host ""
            Write-Host "Operation cancelled. No changes were made."
            exit 0
        }

        if ($Choice -ne "1" -and $Choice -ne "2") {
            Stop-Bootstrap "Invalid selection. No changes were made."
        }

        $Action = if ($Choice -eq "1") { "reinstall" } else { "remove" }

        Write-Host ""
        Write-Host "WARNING: This will permanently remove the existing application folder:"
        Write-Host $InstallPath
        Write-Host ""
        Write-Host "Any files stored inside that folder will be deleted."
        Write-Host "Store configuration and reconciliation history outside it will be preserved."
        Write-Host ""

        $Confirmation = Read-Host "Type YES to continue"

        if ($Confirmation -cne "YES") {
            Write-Host ""
            Write-Host "Operation cancelled. No changes were made."
            exit 0
        }

        Set-Location -LiteralPath $Desktop

        if (Test-Path -LiteralPath $ShortcutPath) {
            Remove-Item -LiteralPath $ShortcutPath -Force
        }

        Remove-Item -LiteralPath $InstallPath -Recurse -Force

        if (Test-Path -LiteralPath $InstallPath) {
            Stop-Bootstrap "The existing application folder could not be removed."
        }

        if ($Action -eq "remove") {
            Write-Host ""
            Write-Host "Cuadre has been removed."
            exit 0
        }
    }

    Write-Host ""
    Write-Host "Cloning Cuadre App into:"
    Write-Host $InstallPath
    Write-Host ""

    & git.exe clone $RepositoryUrl $InstallPath

    if ($LASTEXITCODE -ne 0) {
        Stop-Bootstrap "Could not clone the Cuadre repository."
    }

    $Installer = Join-Path $InstallPath "install_windows.cmd"

    if (-not (Test-Path -LiteralPath $Installer -PathType Leaf)) {
        Stop-Bootstrap "The repository was cloned, but install_windows.cmd was not found."
    }

    Write-Host ""
    Write-Host "Starting Cuadre installation..."
    Write-Host ""

    $Process = Start-Process -FilePath $env:ComSpec `
        -ArgumentList @("/d", "/c", "`"$Installer`"") `
        -WorkingDirectory $InstallPath `
        -Wait -PassThru -NoNewWindow

    if ($Process.ExitCode -ne 0) {
        Stop-Bootstrap "Cuadre installation did not complete successfully. The repository has been left in place for inspection."
    }

    Write-Host ""
    Write-Host "========================================"
    Write-Host "       CUADRE APP IS READY"
    Write-Host "========================================"
    Write-Host ""
    Write-Host "Use the Cuadre shortcut on your Desktop."
    Write-Host ""
}
catch {
    Stop-Bootstrap "Unexpected error: $($_.Exception.Message)"
}
