#!/usr/bin/env bash
# install.sh — Installation de compact-manager pour Claude Code

set -e

CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== compact-manager installation ==="
echo "Répertoire Claude : $CLAUDE_DIR"
echo ""

# Vérification des prérequis
if ! command -v python3 &>/dev/null; then
  echo "❌ Python 3 requis (python3 introuvable)"
  exit 1
fi

if ! command -v claude &>/dev/null; then
  echo "⚠️  Claude Code introuvable dans PATH (vérifier l'installation)"
fi

# Création des répertoires
mkdir -p "$CLAUDE_DIR/skills/compact-manager"
mkdir -p "$CLAUDE_DIR/scripts"

# Copie des fichiers
echo "📁 Copie de SKILL.md..."
cp "$SCRIPT_DIR/SKILL.md" "$CLAUDE_DIR/skills/compact-manager/SKILL.md"

echo "📁 Copie de compact-monitor.py..."
cp "$SCRIPT_DIR/compact-monitor.py" "$CLAUDE_DIR/scripts/compact-monitor.py"
chmod +x "$CLAUDE_DIR/scripts/compact-monitor.py"

echo "📁 Copie de compact-global-prefs.md..."
if [ -f "$CLAUDE_DIR/compact-global-prefs.md" ]; then
  echo "   → Fichier existant conservé (pas de remplacement)"
else
  cp "$SCRIPT_DIR/compact-global-prefs.md" "$CLAUDE_DIR/compact-global-prefs.md"
fi

# Configuration du hook dans settings.json
SETTINGS="$CLAUDE_DIR/settings.json"
HOOK_CMD="python3 $CLAUDE_DIR/scripts/compact-monitor.py"

if [ ! -f "$SETTINGS" ]; then
  echo "📝 Création de settings.json..."
  cat > "$SETTINGS" << EOF
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "$HOOK_CMD"
          }
        ]
      }
    ]
  }
}
EOF
else
  # Vérifier si le hook est déjà présent
  if grep -q "compact-monitor.py" "$SETTINGS" 2>/dev/null; then
    echo "✅ Hook déjà configuré dans settings.json"
  else
    echo "⚠️  settings.json existant détecté."
    echo "   Ajouter manuellement ce bloc dans la section \"hooks\" > \"UserPromptSubmit\" :"
    echo ""
    echo '   {'
    echo '     "type": "command",'
    echo "     \"command\": \"$HOOK_CMD\""
    echo '   }'
    echo ""
  fi
fi

echo ""
echo "✅ Installation terminée !"
echo ""
echo "Test de l'installation :"
echo "  python3 $CLAUDE_DIR/scripts/compact-monitor.py <<< '{}'"
echo ""
echo "Vérifier dans Claude Code :"
echo "  /compact status"
