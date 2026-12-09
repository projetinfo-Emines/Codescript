# One-Click Backend & Ollama Launcher for EMINES / UM6P Attendance System
$ErrorActionPreference = "Continue"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  EMINES / UM6P Attendance System - Backend Launcher" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Ensure PostgreSQL DLL path is available for pure-Python psycopg
$PgBins = @(
    "C:\Program Files\PostgreSQL\17\bin",
    "C:\Program Files\PostgreSQL\18\bin",
    "C:\Program Files\PostgreSQL\16\bin"
)
foreach ($bin in $PgBins) {
    if (Test-Path $bin) {
        if ($env:PATH -notlike "*$bin*") {
            $env:PATH = "$bin;$env:PATH"
        }
        break
    }
}

# Check PostgreSQL service
$pgSvc = Get-Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "postgresql" } | Select-Object -First 1
if ($pgSvc) {
    if ($pgSvc.Status -ne "Running") {
        Write-Host "[!] Service PostgreSQL ($($pgSvc.Name)) arrete. Demarrage..." -ForegroundColor Yellow
        Start-Service $pgSvc.Name -ErrorAction SilentlyContinue
    } else {
        Write-Host "[OK] PostgreSQL ($($pgSvc.Name)) actif." -ForegroundColor Green
    }
}

# 2. Ensure Ollama is running on localhost:11434
$ollamaRunning = $false
try {
    $null = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 2
    $ollamaRunning = $true
    Write-Host "[OK] Ollama actif sur http://localhost:11434" -ForegroundColor Green
} catch {
    Write-Host "[*] Demarrage d'Ollama en arriere-plan..." -ForegroundColor Yellow
    $ollamaExe = Get-Command ollama -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
    if (-not $ollamaExe) {
        $ollamaExe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
    }
    if (Test-Path $ollamaExe) {
        Start-Process -FilePath $ollamaExe -ArgumentList "serve" -WindowStyle Hidden
        Start-Sleep -Seconds 3
        try {
            $null = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 4
            $ollamaRunning = $true
            Write-Host "[OK] Ollama demarre." -ForegroundColor Green
        } catch {
            Write-Host "[!] Ollama n'a pas repondu immediatement; il demarrera des que pret." -ForegroundColor Yellow
        }
    } else {
        Write-Host "[!] Executable Ollama introuvable dans le PATH." -ForegroundColor Red
    }
}

# 3. Print Local Wi-Fi / LAN IPv4 Address for Android App
Write-Host ""
Write-Host "--- ADRESSE RESEAU POUR L'APPLICATION ANDROID ---" -ForegroundColor White
$lanIps = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object {
        $_.IPAddress -notlike "127.*" -and
        $_.IPAddress -notlike "169.254.*" -and
        $_.InterfaceAlias -notmatch "Loopback|vEthernet|WSL|Bluetooth|VirtualBox|VMware"
    } |
    Sort-Object InterfaceMetric

$wifiIp = ($lanIps | Where-Object { $_.InterfaceAlias -match "Wi-?Fi|Wireless|WLAN" } | Select-Object -First 1).IPAddress
if (-not $wifiIp) {
    $wifiIp = ($lanIps | Select-Object -First 1).IPAddress
}

if ($wifiIp) {
    Write-Host "  Entrez cette URL dans l'ecran Connexion -> Serveur :" -ForegroundColor Green
    Write-Host "    http://${wifiIp}:8000" -ForegroundColor Yellow
} else {
    Write-Host "  Aucune adresse IP Wi-Fi/LAN active detectee." -ForegroundColor Yellow
}

# 4. Windows Firewall Check for Port 8000
Write-Host ""
$fwRule = Get-NetFirewallRule -DisplayName "*8000*" -ErrorAction SilentlyContinue | Where-Object { $_.Enabled -eq "True" -and $_.Direction -eq "Inbound" }
if (-not $fwRule) {
    Write-Host "[!] RAPPEL PARE-FEU WINDOWS : Si le telephone n'arrive pas a joindre le PC," -ForegroundColor Yellow
    Write-Host "    autorisez le port TCP 8000 dans Windows Defender Firewall (PowerShell Admin) :" -ForegroundColor Yellow
    Write-Host '    New-NetFirewallRule -DisplayName "UM6P FastAPI 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow' -ForegroundColor Gray
} else {
    Write-Host "[OK] Regle pare-feu detectee pour le port 8000." -ForegroundColor Green
}

Write-Host ""
Write-Host "[*] Lancement du serveur FastAPI sur http://0.0.0.0:8000 ..." -ForegroundColor Cyan
Write-Host "    Comptes de demo : securite / securite123 | formateur / formateur123 | restau / restau123" -ForegroundColor Gray
Write-Host ""

Set-Location $BackendDir
& $VenvPython -m uvicorn app.main:app --host 0.0.0.0 --port 8000
