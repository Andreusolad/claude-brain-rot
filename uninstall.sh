#!/bin/bash
# ──────────────────────────────────────────────
# 🧠🪱 Claude Brain Rot — Desinstalador macOS/Linux
# ──────────────────────────────────────────────

echo "🧠🪱 Claude Brain Rot — Desinstalador"
echo "══════════════════════════════════════"
echo ""

read -p "¿Seguro que quieres desinstalar? (s/N): " confirm

if [[ "$confirm" != "s" && "$confirm" != "S" ]]; then
    echo "❌ Desinstalación cancelada."
    exit 0
fi

# Borrar entorno virtual
if [ -d ".venv" ]; then
    echo "🗑️  Eliminando entorno virtual (.venv/)..."
    rm -rf .venv
    echo "✅ Entorno virtual eliminado"
else
    echo "ℹ️  No se encontró entorno virtual"
fi

# Borrar sesión del browser
BROWSER_SESSION="$HOME/.brain-rot-session"
if [ -d "$BROWSER_SESSION" ]; then
    echo "🗑️  Eliminando sesión del browser (~/.brain-rot-session/)..."
    rm -rf "$BROWSER_SESSION"
    echo "✅ Sesión del browser eliminada"
else
    echo "ℹ️  No se encontró sesión del browser"
fi

echo ""
echo "══════════════════════════════════════"
echo "✅ Desinstalado."
echo ""
echo "ℹ️  Tu archivo .env NO se ha borrado por si necesitas"
echo "   conservar tus credenciales. Bórralo manualmente si quieres."
echo "══════════════════════════════════════"
