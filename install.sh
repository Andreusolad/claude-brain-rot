#!/bin/bash
# ──────────────────────────────────────────────
# 🧠🪱 Claude Brain Rot — Instalador macOS/Linux
# ──────────────────────────────────────────────

set -e

echo "🧠🪱 Claude Brain Rot — Instalador"
echo "══════════════════════════════════════"
echo ""

# 1. Comprobar Python 3.8+
echo "🔍 Verificando Python..."

PYTHON_CMD=""
if command -v python3 &> /dev/null; then
    PYTHON_CMD="python3"
elif command -v python &> /dev/null; then
    PYTHON_CMD="python"
fi

if [ -z "$PYTHON_CMD" ]; then
    echo "❌ Python no encontrado."
    echo "   Instala Python 3.8 o superior desde https://python.org"
    exit 1
fi

# Verificar versión mínima
PYTHON_VERSION=$($PYTHON_CMD -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PYTHON_MAJOR=$($PYTHON_CMD -c "import sys; print(sys.version_info.major)")
PYTHON_MINOR=$($PYTHON_CMD -c "import sys; print(sys.version_info.minor)")

if [ "$PYTHON_MAJOR" -lt 3 ] || ([ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 8 ]); then
    echo "❌ Python $PYTHON_VERSION encontrado, pero se necesita 3.8 o superior."
    echo "   Descarga la última versión desde https://python.org"
    exit 1
fi

echo "✅ Python $PYTHON_VERSION encontrado"

# 2. Crear entorno virtual si no existe
if [ ! -d ".venv" ]; then
    echo "📦 Creando entorno virtual..."
    $PYTHON_CMD -m venv .venv
    echo "✅ Entorno virtual creado"
else
    echo "✅ Entorno virtual ya existe"
fi

# 3. Activar entorno virtual
echo "🔌 Activando entorno virtual..."
source .venv/bin/activate

# 4. Instalar dependencias
echo "📥 Instalando dependencias..."
pip install -r requirements.txt --quiet

echo "✅ Dependencias instaladas"

# 5. Instalar Chromium de Playwright si no está
echo "🌐 Verificando Chromium..."
if ! python -c "from playwright.sync_api import sync_playwright; p = sync_playwright().start(); b = p.chromium.launch(headless=True); b.close(); p.stop()" 2>/dev/null; then
    echo "📥 Instalando Chromium para Playwright..."
    playwright install chromium
    echo "✅ Chromium instalado"
else
    echo "✅ Chromium ya está instalado"
fi

# 6. Crear .env si no existe
if [ ! -f ".env" ]; then
    echo "📋 Creando archivo .env desde template..."
    cp .env.example .env
    echo "⚠️  Edita el archivo .env con tu usuario y contraseña de Instagram"
else
    echo "✅ Archivo .env ya existe"
fi

echo ""
echo "══════════════════════════════════════"
echo "✅ Instalación completa."
echo ""
echo "Próximos pasos:"
echo "  1. Edita el archivo .env con tu usuario y contraseña de Instagram"
echo "  2. Ejecuta: make run"
echo "     (o: source .venv/bin/activate && python brain_rot.py)"
echo "══════════════════════════════════════"
