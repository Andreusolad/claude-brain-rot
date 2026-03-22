@echo off
REM ──────────────────────────────────────────────
REM 🧠🪱 Claude Brain Rot — Instalador Windows
REM ──────────────────────────────────────────────

echo.
echo  Claude Brain Rot — Instalador
echo ══════════════════════════════════════
echo.

REM 1. Comprobar Python
echo [*] Verificando Python...

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [X] Python no encontrado.
    echo     Instala Python 3.8 o superior desde https://python.org
    echo     Asegurate de marcar "Add Python to PATH" durante la instalacion.
    pause
    exit /b 1
)

REM Verificar version minima
for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYTHON_VERSION=%%v
echo [OK] Python %PYTHON_VERSION% encontrado

REM 2. Crear entorno virtual si no existe
if not exist ".venv" (
    echo [*] Creando entorno virtual...
    python -m venv .venv
    echo [OK] Entorno virtual creado
) else (
    echo [OK] Entorno virtual ya existe
)

REM 3. Activar entorno virtual
echo [*] Activando entorno virtual...
call .venv\Scripts\activate.bat

REM 4. Instalar dependencias
echo [*] Instalando dependencias...
pip install -r requirements.txt --quiet
if %errorlevel% neq 0 (
    echo [X] Error instalando dependencias
    pause
    exit /b 1
)
echo [OK] Dependencias instaladas

REM 5. Instalar Chromium de Playwright
echo [*] Instalando Chromium para Playwright...
playwright install chromium
if %errorlevel% neq 0 (
    echo [!] Advertencia: No se pudo instalar Chromium automaticamente.
    echo     Intenta ejecutar: playwright install chromium
)
echo [OK] Chromium instalado

REM 6. Crear .env si no existe
if not exist ".env" (
    echo [*] Creando archivo .env desde template...
    copy .env.example .env >nul
    echo [!] Edita el archivo .env con tu usuario y contrasena de Instagram
) else (
    echo [OK] Archivo .env ya existe
)

echo.
echo ══════════════════════════════════════
echo [OK] Instalacion completa.
echo.
echo Proximos pasos:
echo   1. Edita el archivo .env con tu usuario y contrasena de Instagram
echo   2. Ejecuta: .venv\Scripts\activate.bat ^&^& python brain_rot.py
echo ══════════════════════════════════════
echo.
pause
