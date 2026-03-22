@echo off
REM ──────────────────────────────────────────────
REM 🧠🪱 Claude Brain Rot — Desinstalador Windows
REM ──────────────────────────────────────────────

echo.
echo  Claude Brain Rot — Desinstalador
echo ══════════════════════════════════════
echo.

set /p confirm="Seguro que quieres desinstalar? (s/N): "
if /i not "%confirm%"=="s" (
    echo [X] Desinstalacion cancelada.
    pause
    exit /b 0
)

REM Borrar entorno virtual
if exist ".venv" (
    echo [*] Eliminando entorno virtual (.venv\)...
    rmdir /s /q .venv
    echo [OK] Entorno virtual eliminado
) else (
    echo [i] No se encontro entorno virtual
)

REM Borrar sesion del browser
if exist "%USERPROFILE%\.brain-rot-session" (
    echo [*] Eliminando sesion del browser...
    rmdir /s /q "%USERPROFILE%\.brain-rot-session"
    echo [OK] Sesion del browser eliminada
) else (
    echo [i] No se encontro sesion del browser
)

echo.
echo ══════════════════════════════════════
echo [OK] Desinstalado.
echo.
echo [i] Tu archivo .env NO se ha borrado por si necesitas
echo     conservar tus credenciales. Borralo manualmente si quieres.
echo ══════════════════════════════════════
echo.
pause
