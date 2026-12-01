@echo off
:: Script to unblock Windows Defender Firewall for Python and FastAPI port 8000
:: Must be run as Administrator
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo =========================================================================
    echo [ATTENTION] Ce script necessite les privileges Administrateur.
    echo Faites un clic droit sur "unblock_firewall.bat" et choisissez :
    echo "Executer en tant qu'administrateur"
    echo =========================================================================
    pause
    exit /b 1
)

echo =========================================================================
echo  Deblocage du Pare-feu Windows pour le serveur UM6P Attendance (Port 8000)
echo =========================================================================

:: 1. Allow TCP 8000 inbound for all network profiles (Private, Domain, Public)
netsh advfirewall firewall add rule name="UM6P Backend API (Port 8000)" dir=in action=allow protocol=TCP localport=8000 profile=any

:: 2. Remove default block rule on python.exe if present
netsh advfirewall firewall delete rule name="python.exe" dir=in

:: 3. Explicitly allow python binaries inbound
netsh advfirewall firewall add rule name="Python System Inbound" dir=in action=allow program="C:\Users\abdelkhalek.azzouzi\AppData\Local\Programs\Python\Python312\python.exe" enable=yes profile=any
netsh advfirewall firewall add rule name="Python Venv Inbound" dir=in action=allow program="C:\Users\abdelkhalek.azzouzi\Documents\projet info\.venv\Scripts\python.exe" enable=yes profile=any

echo.
echo [SUCCES] Le Pare-feu Windows autorise maintenant les connexions sur le port 8000 !
echo Votre smartphone connecte au reseau peut acceder a : http://10.24.32.46:8000
echo =========================================================================
pause
