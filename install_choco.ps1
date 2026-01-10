$logFile = "setup-run.log"
Add-Content $logFile "Checking Chocolatey installation..."

if (-not (Get-Command choco -ErrorAction SilentlyContinue)) {
    Add-Content $logFile "Chocolatey not found. Installing..."
    Set-ExecutionPolicy Bypass -Scope Process -Force
    [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor 3072
    Invoke-Expression ((New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))
    Add-Content $logFile "Chocolatey installed."
} else {
    Add-Content $logFile "Chocolatey already installed."
}
