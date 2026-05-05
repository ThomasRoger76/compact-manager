# compact-manager — Claude Code Skill

> 🌐 **This README is available in two languages:**
> - [🇬🇧 English](#english-version) — scroll down or click
> - [🇫🇷 Français](#version-française) — faites défiler ou cliquez

---

<a name="english-version"></a>
# 🇬🇧 English Version

Semantic context management skill for Claude Code. Intelligently compresses long conversations, maintains continuity across sessions, and learns your filtering preferences over time.

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Installation](#installation)
4. [Configuration](#configuration)
5. [Commands](#commands)
6. [Signal System](#signal-system)
7. [Filtering Rules](#filtering-rules)
8. [Decision Tree](#decision-tree)
9. [Lesson System](#lesson-system)
10. [Snapshot Formats](#snapshot-formats)
11. [Configurable Parameters](#configurable-parameters)
12. [Cross-session Continuity](#cross-session-continuity)
13. [Troubleshooting](#troubleshooting)
14. [File Structure](#file-structure)

---

## Overview

Claude Code has a limited context window. When a session grows long, important information accumulates alongside conversational noise (greetings, reformulations, drafts, meta-discussion). The result: Claude loses track, repeats already-solved errors, or forgets critical architectural decisions.

**compact-manager** solves this in three parts:

1. **A Python hook** (`compact-monitor.py`) that monitors context usage in real time and automatically triggers compaction at 65% of the available context.

2. **A Claude Code skill** (`SKILL.md`) that orchestrates semantic compression: it keeps non-reconstructible information, drops noise, and generates a structured snapshot.

3. **A lesson system** that learns your filtering preferences and improves over time.

### Philosophy

- **Semantic, not mechanical**: the compact doesn't cut randomly — it understands what matters
- **Real continuity**: the snapshot is automatically reloaded in the next session
- **Progressive learning**: each `/compact-manager learn` refines the filtering rules
- **Non-intrusive**: answers the user first, compacts in postfix — zero interruption

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Claude Code Session                      │
│                                                              │
│  UserPromptSubmit ──► compact-monitor.py (Python hook)       │
│                              │                               │
│                    ┌─────────┴──────────┐                    │
│                    │                    │                    │
│              First message         Context ≥ 65%             │
│                    │                    │                    │
│              Inject 📋            Inject ⚡                  │
│            (snapshot)          (compact signal)              │
│                    │                    │                    │
│                    └─────────┬──────────┘                    │
│                              │                               │
│                    Claude receives the signal                │
│                              │                               │
│                    compact-manager skill                     │
│                    ┌─────────────────────┐                   │
│                    │ Filters conversation │                   │
│                    │ Generates snapshot   │                   │
│                    │ Saves files          │                   │
│                    └─────────────────────┘                   │
│                              │                               │
│                    .claude/compact-latest.md                 │
│                    .claude/compact-prev.md (backup)          │
│                    .claude/compact-prefs.md (config)         │
└─────────────────────────────────────────────────────────────┘
```

### Typical session flow

```
Session A (long, 65%+ reached)
  → ⚡ signal triggered
  → Claude answers the user normally
  → Compact in postfix: snapshot generated + saved
  → "To clear context: /compact-manager newsession"

Session B (new session)
  → First message: hook detects compact-latest.md
  → 📋 snapshot injected silently
  → Claude has Session A's context from the start
  → At the end of its first reply: "_(📋 context restored)_"
```

---

## Installation

### Prerequisites

- Claude Code installed (`claude --version`)
- Python 3.10+ available (`python3 --version`)
- Claude Code configured with a `~/.claude/` directory

### Manual installation (recommended)

**1. Create the required directories**

```bash
mkdir -p ~/.claude/skills/compact-manager
mkdir -p ~/.claude/scripts
```

**2. Copy the files**

```bash
# Skill (instructions for Claude)
cp SKILL.md ~/.claude/skills/compact-manager/SKILL.md

# Python hook (context monitoring)
cp compact-monitor.py ~/.claude/scripts/compact-monitor.py
chmod +x ~/.claude/scripts/compact-monitor.py

# Default global lessons
cp compact-global-prefs.md ~/.claude/compact-global-prefs.md
```

**3. Configure the hook in `~/.claude/settings.json`**

Add the `hooks` section:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 /home/your-user/.claude/scripts/compact-monitor.py"
          }
        ]
      }
    ]
  }
}
```

> **Note**: Adapt the path to your user (e.g., `/home/your-user/.claude/scripts/`).

**4. Verify the installation**

Start Claude Code and type `/compact-manager status` to see the current state.

### Automatic installation (script)

```bash
bash install.sh
```

The script checks prerequisites, copies files, and updates `settings.json` automatically.

---

## Configuration

### Per-project settings (`.claude/compact-prefs.md`)

Created automatically on first compact. Each project can have its own values.

```
# Compact Prefs — my-project
AUTO_COMPACT: enabled          # enabled | disabled
COMPACT_COUNT: 0               # Total number of compacts performed
AUTO_COMPACT_GEN: 0            # Consecutive auto generations without manual compact
LAST_MANUAL_COMPACT: —         # Date of last manual compact (YYYY-MM-DD)
CONTEXT_LIMIT: 200000          # Model token limit (default 200k)
COMPACT_THRESHOLD: 0.65        # Trigger threshold (0.0–1.0, default 0.65)
COMPACT_STALE_DAYS: 7          # Days before warning that snapshot is stale

## Project Lessons
# [L:P:{cat}:C] {rule} — {date (YYYY-MM-DD)}
#   ⤷ {evidence}
```

### Global settings (`~/.claude/compact-global-prefs.md`)

Lessons that apply to **all** projects. Do not delete the CORE lessons.

### Configuration variables explained

| Variable | Default | Description |
|----------|---------|-------------|
| `AUTO_COMPACT` | `enabled` | Enables/disables automatic compaction for this project |
| `COMPACT_THRESHOLD` | `0.65` | % of available context before triggering (e.g., `0.50` for 50%) |
| `CONTEXT_LIMIT` | `200000` | Model's total context window in tokens |
| `COMPACT_STALE_DAYS` | `7` | Number of days after which a snapshot is considered stale |
| `AUTO_COMPACT_GEN` | `0` | Counter of consecutive auto generations — triggers quality warning at ≥ 2 |

> **Why is `CONTEXT_LIMIT` configurable?** Some models (Haiku, future versions) have different context windows. The measurement adapts automatically.

---

## Commands

### `/compact-manager` — Full compact

The most thorough compact. Filters the conversation, generates a structured snapshot, saves everything, and proposes a correction loop on ambiguous items.

**Steps:**
1. Loads global and project lessons
2. Filters each element of the conversation (RULES + DECISION TREE)
3. Automatically detects the project name
4. Generates the snapshot (target < 1500 tokens)
5. Backs up the old snapshot → `compact-prev.md`
6. Saves the new snapshot
7. Updates counters in `compact-prefs.md`
8. Correction loop: asks for confirmation on the 1-5 most ambiguous items
9. Proposes `/compact-manager newsession` to clear the context

**When to use:** Manually when you want maximum quality compaction with review.

---

### `/compact-manager quick` — Preview without saving

Simulates what `/compact-manager` would produce without writing anything. Useful for validating lessons before committing a real compact.

```
> "Validate with `/compact-manager` or adjust a lesson with `/compact-manager learn` before committing?"
```

**When to use:** Before a `/compact-manager` to verify the filtering is correct.

---

### `/compact-manager newsession` — New session

Opens a new tab/window with Claude Code in the same directory. The snapshot will be automatically loaded on the first message of the new session.

**Supported platforms:**
- **WSL / Windows Terminal**: `wt.exe new-tab -d "{cwd}" -- bash -l -c "claude"`
- **macOS**: `osascript` with AppleScript
- **Linux tmux**: `tmux new-window` or `tmux new-session`

**When to use:** After an auto compact (⚡) to actually clear the context window.

---

### `/compact-manager auto` — Toggle auto-compact

Enables or disables automatic compaction for the current project. Displays the current state before toggling.

```
AUTO_COMPACT is currently: enabled. Disable?
```

**Note:** If `compact-prefs.md` doesn't exist yet, the default value is `enabled`.

---

### `/compact-manager learn` — Create a lesson

Adds a permanent filtering rule. Asks in a single question:

```
"Describe the rule, its scope (G/P), its category (DROP/KEEP/COMPRESS/STYLE), and optionally the reason:"
```

**Example response:**
```
P KEEP : include DB schema even partial — critical for understanding entity relationships
```

Result created in `compact-prefs.md`:
```
[L:P:KEEP:C] include DB schema even partial — 2026-05-05
  ⤷ critical for understanding entity relationships
```

**Scopes:**
- `G` = global, applies to all projects
- `P` = project, applies only to this project

---

### `/compact-manager lessons` — Display active lessons

Lists all lessons that apply to the current context:
- Global CORE lessons (pre-seeded, immutable)
- Global C lessons (created by `/compact-manager learn`)
- Project C lessons

---

### `/compact-manager status` — System state

Displays the full state:
- Configuration (AUTO_COMPACT, COMPACT_COUNT, AUTO_COMPACT_GEN, LAST_MANUAL_COMPACT, thresholds)
- Current snapshot size in characters and estimated tokens
- Preview of the first 15 lines of the snapshot
- Warning if `AUTO_COMPACT_GEN >= 2` (potentially degraded quality)

---

### `/compact-manager reset` — Project reset

Deletes all project configuration files:
- `compact-latest.md` (current snapshot)
- `compact-prev.md` (backup)
- `compact-prefs.md` (configuration + project lessons)
- `.compact-session` (anti-duplication lock)

**Global lessons (`compact-global-prefs.md`) are preserved.**

---

## Signal System

The Python hook injects signals into Claude's context via `systemMessage`. These signals automatically trigger the appropriate behavior.

### 📋 [compact-manager] — Context restoration

**When:** First message of a session if `compact-latest.md` exists.

**Behavior:** Claude silently integrates the snapshot as working context. At the end of its first reply, it discreetly adds:
```
_(📋 previous context restored — /compact-manager status to see)_
```

**This signal only appears once per session.**

### ⚡ [compact-monitor] — Threshold reached

**When:** Context ≥ configured threshold (default 65%), and only once per session.

**Behavior:**
1. Claude answers the user's question normally first
2. At the end of its reply, executes AUTO MODE in postfix

**Important:** The ⚡ signal can only trigger once per session (`.compact-session` lock). If you do `/compact-manager reset`, the lock is deleted and the signal can trigger again.

---

## Filtering Rules

### DROP RULES — always removed

| Rule | Example |
|------|---------|
| Greetings, thanks, validations | "ok", "perfect", "thanks" |
| Questions already answered later | A question whose answer appears further down |
| Drafts replaced by final version | First code attempts, failed tries |
| Publicly documented concepts | Explaining what a hook or REST API is… |
| Reformulations of the same point | Paraphrase without new information |
| Conversational meta-discussion | "first I'll…", "let's structure…" |
| Previous compact snapshots in conversation | Already-compacted content |
| Identical repeated code blocks | Keep only the last one |

### KEEP RULES — always preserved

| Rule | Why |
|------|-----|
| Explicit anti-preferences | ✗ TensorFlow, ✗ JavaScript — non-reconstructible |
| Project constants | Ports, paths, formats, timeouts — non-reconstructible |
| Architectural decisions + reason | Avoid re-deciding each session |
| In-progress tasks (not done) | Work continuity |
| Bugs and gotchas + solution | Avoid falling into the same trap |
| Last version of active code | Code that will still be used |
| Non-obvious constraints | API limits, unexpected behaviors |

---

## Decision Tree

For everything else (neither clearly DROP nor clearly KEEP), the decision tree is applied in order:

```
Q1: Does a lesson say DROP for this type?        → YES: DROP
Q2: Does a lesson say KEEP for this type?        → YES: KEEP
Q2b: Does a lesson say COMPRESS (AND not in hardcoded DROP)?
                                                 → YES: include in 1 line max
Q3: In hardcoded DROP rules?                     → YES: DROP
Q4: In hardcoded KEEP rules?                     → YES: KEEP
Q5: Superseded by a more recent version?         → YES: DROP (keep the final)
Q6: Would this info be lost if removed?
     (non-reconstructible from file/code/doc)
     → NO (reconstructible): DROP
     → YES (lost)          : KEEP
DEFAULT if still uncertain                       : KEEP
```

**Lesson priority:** Lessons (Q1-Q2b) are checked BEFORE hardcoded rules (Q3-Q4), allowing user lessons to override defaults when needed.

---

## Lesson System

### Format

```
[L:{scope}:{cat}:{conf}] {rule} — {date (YYYY-MM-DD)}
  ⤷ {evidence / reason}
```

### Fields

| Field | Values | Description |
|-------|--------|-------------|
| `scope` | `G` / `P` | Global (all projects) or Project (this project only) |
| `cat` | `DROP` | Always remove this type |
| | `KEEP` | Always preserve this type |
| | `COMPRESS` | Include in 1 line max, essential facts only |
| | `STYLE` | Add an extra section to the snapshot |
| `conf` | `CORE` | Pre-seeded, immutable (do not delete) |
| | `C` | Created by the user via `/compact-manager learn` |

### Lesson types

**DROP** — Systematically remove a content type
```
[L:G:DROP:C] Debug logs and stack traces — 2026-05-05
  ⤷ Never useful in the snapshot, always reconstructible
```

**KEEP** — Systematically preserve a content type
```
[L:P:KEEP:C] Database schema even if partial — 2026-05-05
  ⤷ Entity relationships are critical for understanding the code
```

**COMPRESS** — Include but ultra-summarized (1 line)
```
[L:P:COMPRESS:C] History of deployment attempts — 2026-05-05
  ⤷ Useful to keep track but 1 line is enough, no need for full detail
```

**STYLE** — Add a dedicated section to the snapshot
```
[L:P:STYLE:C] Add "TESTS" section with last test results — 2026-05-05
  ⤷ Critical to know where we stand without re-reading the whole conversation
```

### Fundamental rule

> The compact **applies** lessons — it **never** modifies them automatically.
> Only `/compact-manager learn` creates or modifies a lesson.

---

## Snapshot Formats

### Manual mode (rich)

```
╔══════════════════════════════════════════════════════════╗
║ PROJECT MEMORY · my-project · Compact #3 · 2026-05-05    ║
╚══════════════════════════════════════════════════════════╝

▶ PROJECT STATE
Phase 2 of auth refactoring. Goal: migrate from stateless JWT
to Redis sessions. Current blocker: key rotation.

▶ DECISIONS
• Redis for sessions: latency < 5ms acceptable, simplicity > raw performance
• No JWT: team experience insufficient for secure rotation

▶ UNIQUE FACTS
• Redis port: 6380 (non-standard, avoids conflict with dev instance)
• Session TTL: 3600s (PO decision on 2026-05-03)
• Staging env: staging.myapp.internal

▶ STACK & ANTI-PREFERENCES
• Backend: Node.js 20 + Express ✗Fastify (CI integration too complex)
• Auth: Passport.js + Redis ✗JWT ✗in-memory sessions

▶ IN PROGRESS
• Auth middleware migration: 60% → implement Redis key rotation

▶ BLOCKERS / OPEN QUESTIONS
• Redis key rotation: Roger needs to validate the blue/green approach

▶ USER PROFILE
• Prefers simple solutions over over-engineered patterns
• Code review required before merge

▶ CRITICAL CODE
• auth/middleware.js:47: workaround for Passport v0.7.0 bug (do not refactor)
```

### Auto mode (ultra-compressed)

```
PROJECT my-project | Auto-compact #2 | 2026-05-05
PROJECT : Auth refactoring JWT → Redis sessions, phase 2

DECISIONS : Redis sessions (latency OK) | No JWT (insufficient expertise)
FACTS     : Port 6380 | TTL 3600s | staging.myapp.internal
STACK     : Node.js+Express ✗Fastify | Passport.js+Redis ✗JWT
IN PROG   : Auth middleware migration 60% → Redis key rotation
PREFS     : Simple solutions, review before merge
```

### Manual vs Auto comparison

| Aspect | Manual | Auto |
|--------|--------|------|
| Target size | < 1500 tokens | < 800 tokens |
| Filtering | Precise (full TREE) | Aggressive (DROP if ambiguous) |
| Uncertainty tracking | Yes (correction loop) | No |
| STYLE lessons | Applied | Not applied |
| Automatic backup | Yes | Yes |

---

## Configurable Parameters

### In `.claude/compact-prefs.md`

```
COMPACT_THRESHOLD: 0.65   # Change to 0.50 to trigger earlier
CONTEXT_LIMIT: 200000     # Adapt for different model (e.g., 100000 for Haiku)
COMPACT_STALE_DAYS: 7     # Reduce to 2 for very active projects
```

### Context measurement

The hook measures **conversational context**, not total context. It subtracts the stable system prompt (skills, plugins, reminders) to measure only actual exchanges:

```
system_baseline = first_turn.cache_creation_input_tokens
conversation    = last_turn.total_tokens - system_baseline
pct             = conversation / (CONTEXT_LIMIT - system_baseline)
```

This prevents triggering the compact prematurely due to the weight of plugins and system instructions.

---

## Cross-session Continuity

```
Session A                    Session B
─────────────────────────    ─────────────────────────
[message 1]                  [message 1 — FIRST]
[message 2]                     │
...                           hook detects:
[context at 65%]              compact-latest.md exists
   │                             │
   ⚡ signal                   inject 📋 in systemMessage
   │                             │
auto compact                  Claude integrates context A
   │                          normal reply
compact-latest.md ◄──────    + "_(📋 restored)_" at end
compact-prev.md (backup)         │
                              [message 2]
```

**Key points:**
- The snapshot is loaded **silently** — the user doesn't need to do anything
- The `_(📋 restored)_` note only appears once
- `/compact-manager status` shows exactly what was loaded
- If the snapshot is stale (> `COMPACT_STALE_DAYS`), a warning is displayed

---

## Troubleshooting

### The ⚡ signal doesn't trigger

**Check 1 — Hook configured?**
```bash
cat ~/.claude/settings.json | grep -A5 "hooks"
```

**Check 2 — Script works?**
```bash
python3 ~/.claude/scripts/compact-monitor.py <<< '{}'
# Should output: {}
```

**Check 3 — AUTO_COMPACT enabled?**
```
/compact-manager status
```
Verify `AUTO_COMPACT: enabled`.

**Check 4 — Sentinel present?**
```bash
ls -la .claude/.compact-session
```
If this file exists, the signal has already been sent this session. `/compact-manager reset` removes it.

---

### Snapshot not reloaded in new session

**Check 1 — File exists?**
```bash
ls -la .claude/compact-latest.md
```

**Check 2 — File valid (> 1 line)?**
```bash
wc -l .claude/compact-latest.md
```

**Check 3 — Is it actually the first message?**
The hook only injects the snapshot on the **first** message (before any assistant reply). If you've already exchanged messages, the snapshot won't be re-injected for this session.

---

### Lessons not applied

**Check 1 — Global file exists?**
```bash
ls ~/.claude/compact-global-prefs.md
```

**Check 2 — Correct format?**
Lessons must follow the exact format:
```
[L:G:DROP:C] my rule — 2026-05-05
  ⤷ reason
```
(spaces, em dashes `—`, `⤷` indentation)

---

### AUTO_COMPACT_GEN >= 2 — Quality warning

Means 2 consecutive auto compacts were performed without a manual compact in between. Snapshot quality may degrade through cumulative compression.

**Solution:**
```
/compact-manager        # Manual compact to start fresh
```
This resets `AUTO_COMPACT_GEN` to 0.

---

## File Structure

### Installed files

```
~/.claude/
├── skills/
│   └── compact-manager/
│       └── SKILL.md                  ← Instructions for Claude
├── scripts/
│   └── compact-monitor.py            ← Python hook (monitoring)
├── compact-global-prefs.md           ← Global lessons (CORE + C)
└── settings.json                     ← Claude Code config (hook added)
```

### Files created per project (in each project directory)

```
.claude/
├── compact-latest.md                 ← Current snapshot (loaded in next session)
├── compact-prev.md                   ← Backup of previous snapshot
├── compact-prefs.md                  ← Config + project lessons
└── .compact-session                  ← Anti-duplication lock (removed by reset)
```

### Files in this repository

```
compact-manager/
├── README.md                         ← This file
├── SKILL.md                          ← Copy to ~/.claude/skills/compact-manager/
├── compact-monitor.py                ← Copy to ~/.claude/scripts/
├── compact-global-prefs.md           ← Copy to ~/.claude/
├── install.sh                        ← Automatic installation script
└── examples/
    └── compact-prefs-example.md      ← Example project configuration
```

---

## Contributing

Issues and PRs are welcome. Priority improvement areas:

- Automated tests for the Python hook
- Support for additional terminals (Alacritty, Kitty, iTerm2)
- Compression metrics in auto postfix
- Lesson export/import between projects

---

## License

MIT — free to use, modify, and distribute.

---

---

<a name="version-française"></a>
# 🇫🇷 Version Française

Skill de gestion sémantique du contexte pour Claude Code. Compresse intelligemment les conversations longues, maintient la continuité entre sessions, et apprend de tes préférences au fil du temps.

---

## Table des matières

1. [Présentation](#présentation)
2. [Architecture](#architecture-fr)
3. [Installation](#installation-fr)
4. [Configuration](#configuration-fr)
5. [Commandes](#commandes)
6. [Système de signaux](#système-de-signaux)
7. [Règles de filtrage](#règles-de-filtrage)
8. [Arbre de décision](#arbre-de-décision)
9. [Système de lessons](#système-de-lessons)
10. [Formats de snapshot](#formats-de-snapshot)
11. [Paramètres configurables](#paramètres-configurables)
12. [Continuité cross-session](#continuité-cross-session)
13. [Troubleshooting](#troubleshooting-fr)
14. [Structure des fichiers](#structure-des-fichiers)

---

## Présentation

Claude Code dispose d'une fenêtre de contexte limitée. Quand une session devient longue, les informations importantes s'accumulent avec le bruit conversationnel (salutations, reformulations, brouillons, métadiscours). Le résultat : Claude perd le fil, répète des erreurs déjà résolues, ou oublie des décisions architecturales critiques.

**compact-manager** résout ce problème en trois parties :

1. **Un hook Python** (`compact-monitor.py`) qui surveille l'utilisation du contexte en temps réel et déclenche automatiquement la compaction à 65% du contexte disponible.

2. **Un skill Claude Code** (`SKILL.md`) qui orchestre la compression sémantique : il garde les informations non-reconstructibles, drope le bruit, et génère un snapshot structuré.

3. **Un système de lessons** qui apprend tes préférences de filtrage et s'améliore avec le temps.

### Philosophie

- **Semantique, pas mécanique** : le compact ne coupe pas au hasard — il comprend ce qui compte
- **Continuité réelle** : le snapshot est rechargé automatiquement à la session suivante
- **Apprentissage progressif** : chaque `/compact-manager learn` affine les règles de filtrage
- **Non-intrusif** : répond d'abord à l'utilisateur, compact en postfix — zéro interruption

---

<a name="architecture-fr"></a>
## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Claude Code Session                      │
│                                                              │
│  UserPromptSubmit ──► compact-monitor.py (hook Python)       │
│                              │                               │
│                    ┌─────────┴──────────┐                    │
│                    │                    │                    │
│              Premier message      Contexte ≥ 65%             │
│                    │                    │                    │
│              Inject 📋            Inject ⚡                  │
│            (snapshot)          (signal compact)              │
│                    │                    │                    │
│                    └─────────┬──────────┘                    │
│                              │                               │
│                    Claude reçoit le signal                   │
│                              │                               │
│                    compact-manager skill                     │
│                    ┌─────────────────────┐                   │
│                    │ Filtre conversation  │                   │
│                    │ Génère snapshot      │                   │
│                    │ Sauvegarde fichiers  │                   │
│                    └─────────────────────┘                   │
│                              │                               │
│                    .claude/compact-latest.md                 │
│                    .claude/compact-prev.md (backup)          │
│                    .claude/compact-prefs.md (config)         │
└─────────────────────────────────────────────────────────────┘
```

### Flux d'une session type

```
Session A (longue, 65%+ atteint)
  → ⚡ signal déclenché
  → Claude répond à l'utilisateur normalement
  → Compact en postfix : snapshot généré + sauvegardé
  → "Pour vider le contexte : /compact-manager newsession"

Session B (nouvelle)
  → Premier message : hook détecte compact-latest.md
  → 📋 snapshot injecté silencieusement
  → Claude a le contexte de la session A dès le départ
  → À la fin de sa première réponse : "_(📋 contexte restauré)_"
```

---

<a name="installation-fr"></a>
## Installation

### Prérequis

- Claude Code installé (`claude --version`)
- Python 3.10+ disponible (`python3 --version`)
- Claude Code configuré avec un répertoire `~/.claude/`

### Installation manuelle (recommandée)

**1. Créer les répertoires nécessaires**

```bash
mkdir -p ~/.claude/skills/compact-manager
mkdir -p ~/.claude/scripts
```

**2. Copier les fichiers**

```bash
# Skill (instructions pour Claude)
cp SKILL.md ~/.claude/skills/compact-manager/SKILL.md

# Hook Python (surveillance du contexte)
cp compact-monitor.py ~/.claude/scripts/compact-monitor.py
chmod +x ~/.claude/scripts/compact-monitor.py

# Lessons globales par défaut
cp compact-global-prefs.md ~/.claude/compact-global-prefs.md
```

**3. Configurer le hook dans `~/.claude/settings.json`**

Ajouter la section `hooks` :

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 /home/ton-user/.claude/scripts/compact-monitor.py"
          }
        ]
      }
    ]
  }
}
```

> **Note** : Adapter le chemin à ton utilisateur.

**4. Vérifier l'installation**

Taper `/compact-manager status` dans Claude Code pour voir l'état.

### Installation automatique (script)

```bash
bash install.sh
```

---

<a name="configuration-fr"></a>
## Configuration

### Paramètres par projet (`.claude/compact-prefs.md`)

Créé automatiquement au premier compact. Chaque projet peut avoir ses propres valeurs.

```
# Compact Prefs — mon-projet
AUTO_COMPACT: enabled          # enabled | disabled
COMPACT_COUNT: 0               # Nombre total de compacts effectués
AUTO_COMPACT_GEN: 0            # Générations auto consécutives sans compact manuel
LAST_MANUAL_COMPACT: —         # Date du dernier compact manuel (YYYY-MM-DD)
CONTEXT_LIMIT: 200000          # Limite de tokens du modèle (défaut 200k)
COMPACT_THRESHOLD: 0.65        # Seuil de déclenchement (0.0–1.0, défaut 0.65)
COMPACT_STALE_DAYS: 7          # Jours avant d'avertir que le snapshot est périmé

## Lessons Projet
# [L:P:{cat}:C] {règle} — {date (YYYY-MM-DD)}
#   ⤷ {evidence}
```

### Paramètres globaux (`~/.claude/compact-global-prefs.md`)

Lessons qui s'appliquent à **tous** les projets. Ne pas supprimer les lessons CORE.

### Variables de configuration détaillées

| Variable | Défaut | Description |
|----------|--------|-------------|
| `AUTO_COMPACT` | `enabled` | Active/désactive le compact automatique pour ce projet |
| `COMPACT_THRESHOLD` | `0.65` | % du contexte disponible avant déclenchement |
| `CONTEXT_LIMIT` | `200000` | Fenêtre de contexte totale du modèle en tokens |
| `COMPACT_STALE_DAYS` | `7` | Nombre de jours après lesquels un snapshot est périmé |
| `AUTO_COMPACT_GEN` | `0` | Compteur de générations auto consécutives |

---

## Commandes

### `/compact-manager` — Compact complet

**Étapes :**
1. Charge les lessons globales et projet
2. Filtre chaque élément de la conversation (RÈGLES + ARBRE DE DÉCISION)
3. Détecte le nom du projet automatiquement
4. Génère le snapshot (viser < 1500 tokens)
5. Backup de l'ancien snapshot → `compact-prev.md`
6. Sauvegarde le nouveau snapshot
7. Met à jour les compteurs dans `compact-prefs.md`
8. Correction loop : demande confirmation sur les 1-5 items les plus ambigus
9. Propose `/compact-manager newsession` pour vider le contexte

---

### `/compact-manager quick` — Aperçu sans sauvegarde

Simule ce que `/compact-manager` produirait sans rien écrire. Utile pour valider les lessons avant de committer un vrai compact.

---

### `/compact-manager newsession` — Nouvelle session

Ouvre un nouvel onglet/fenêtre avec Claude Code dans le même répertoire.

**Plateformes supportées :**
- **WSL / Windows Terminal** : `wt.exe new-tab -d "{cwd}" -- bash -l -c "claude"`
- **macOS** : `osascript` avec AppleScript
- **Linux tmux** : `tmux new-window` ou `tmux new-session`

---

### `/compact-manager auto` — Toggle auto-compact

Active ou désactive le compact automatique pour le projet courant. Affiche l'état actuel avant de toggler.

---

### `/compact-manager learn` — Créer une lesson

Demande en une seule question :

```
"Décris la règle, son scope (G/P), sa catégorie (DROP/KEEP/COMPRESS/STYLE), et optionnellement la raison :"
```

**Exemple :** `P KEEP : inclure le schéma DB même partiel — critique pour les relations`

---

### `/compact-manager lessons` — Afficher les lessons actives

Liste toutes les lessons globales CORE, globales C, et projet C.

---

### `/compact-manager status` — État du système

Configuration, taille du snapshot, aperçu des 15 premières lignes, avertissement qualité.

---

### `/compact-manager reset` — Réinitialisation projet

Supprime snapshot, backup, prefs projet et verrou. **Les lessons globales sont conservées.**

---

## Système de signaux

### 📋 [compact-manager] — Restauration de contexte

**Quand :** Premier message d'une session si `compact-latest.md` existe.

Claude intègre silencieusement le snapshot et ajoute à la fin de sa première réponse :
```
_(📋 contexte précédent restauré — /compact-manager status pour voir)_
```

### ⚡ [compact-monitor] — Seuil atteint

**Quand :** Contexte ≥ seuil configuré (défaut 65%), une seule fois par session.

Claude répond d'abord à l'utilisateur, puis exécute le compact en postfix.

---

## Règles de filtrage

### RÈGLES DROP — toujours supprimées

| Règle | Exemple |
|-------|---------|
| Salutations, remerciements, validations | "ok", "parfait", "merci" |
| Questions déjà répondues plus tard | Question dont la réponse est visible plus bas |
| Brouillons remplacés par version finale | Premiers jets de code, tentatives ratées |
| Concepts documentés publiquement | Explication de ce qu'est un hook REST… |
| Reformulations du même point | Paraphrase sans information nouvelle |
| Métadiscours conversationnel | "je vais d'abord…", "on va structurer…" |
| Snapshots précédents dans la conversation | Compacts déjà effectués |
| Blocs de code identiques répétés | Garder uniquement le dernier |

### RÈGLES KEEP — toujours conservées

| Règle | Pourquoi |
|-------|----------|
| Anti-préférences explicites | ✗ TensorFlow — non reconstructibles |
| Constantes projet | Ports, paths, timeouts — non reconstructibles |
| Décisions architecturales + raison | Éviter de re-décider chaque session |
| Tâches en cours (pas terminées) | Continuité du travail |
| Bugs et gotchas + solution | Éviter de retomber dans le même piège |
| Dernière version du code actif | Code encore utilisé |
| Contraintes non-évidentes | Limites API, comportements inattendus |

---

## Arbre de décision

```
Q1 : Une lesson dit DROP pour ce type ?          → OUI : DROP
Q2 : Une lesson dit KEEP pour ce type ?          → OUI : KEEP
Q2b: Une lesson dit COMPRESS (ET pas DROP hardcodé) ?
                                                 → OUI : inclure en 1 ligne max
Q3 : Dans les règles DROP hardcodées ?           → OUI : DROP
Q4 : Dans les règles KEEP hardcodées ?           → OUI : KEEP
Q5 : Supersédée par une version plus récente ?  → OUI : DROP (garder la finale)
Q6 : Info perdue si supprimée ?
     → NON (reconstructible) : DROP
     → OUI (perdue)          : KEEP
DÉFAUT si encore incertain                       : KEEP
```

---

## Système de lessons

### Format

```
[L:{scope}:{cat}:{conf}] {règle} — {date (YYYY-MM-DD)}
  ⤷ {evidence / raison}
```

### Champs

| Champ | Valeurs | Description |
|-------|---------|-------------|
| `scope` | `G` / `P` | Global (tous projets) ou Projet (ce projet uniquement) |
| `cat` | `DROP` | Toujours supprimer ce type |
| | `KEEP` | Toujours conserver ce type |
| | `COMPRESS` | Inclure en 1 ligne max, facts essentiels uniquement |
| | `STYLE` | Ajouter une section supplémentaire au snapshot |
| `conf` | `CORE` | Pré-seedé, immuable (ne pas supprimer) |
| | `C` | Créé par l'utilisateur via `/compact-manager learn` |

### Exemples

```
[L:G:DROP:C] Logs de débogage et traces de stack — 2026-05-05
  ⤷ Jamais utiles dans le snapshot, toujours reconstructibles

[L:P:KEEP:C] Schéma DB même partiel — 2026-05-05
  ⤷ Relations entre entités critiques pour comprendre le code

[L:P:COMPRESS:C] Historique des tentatives de déploiement — 2026-05-05
  ⤷ Utile mais 1 ligne suffit

[L:P:STYLE:C] Ajouter section "TESTS" avec résultats des derniers tests — 2026-05-05
  ⤷ Critique pour savoir où on en est
```

### Règle fondamentale

> Le compact **applique** les lessons — il ne les modifie **jamais** automatiquement.
> Seul `/compact-manager learn` crée ou modifie une lesson.

---

## Formats de snapshot

### Mode Manuel (riche)

```
╔══════════════════════════════════════════════════════════╗
║ PROJECT MEMORY · mon-projet · Compact #3 · 2026-05-05    ║
╚══════════════════════════════════════════════════════════╝

▶ ÉTAT PROJET
Phase 2 du refactoring auth. Objectif : migrer de JWT stateless
vers sessions Redis. Blocage actuel sur la rotation des clés.

▶ DÉCISIONS
• Redis pour sessions : latence < 5ms acceptable
• Pas de JWT : expérience équipe insuffisante

▶ FACTS UNIQUES
• Port Redis : 6380 | TTL session : 3600s
• Env staging : staging.monapp.internal

▶ STACK & ANTI-PRÉFÉRENCES
• Node.js 20 + Express ✗Fastify | Passport.js + Redis ✗JWT

▶ EN COURS
• Migration middleware auth : 60% → implémenter rotation clés Redis

▶ BLOQUANTS / QUESTIONS OUVERTES
• Rotation clés Redis : Roger doit valider l'approche blue/green

▶ PROFIL UTILISATEUR
• Préfère solutions simples | Revue de code avant merge obligatoire

▶ CODE CRITIQUE
• auth/middleware.js:47 : workaround Passport v0.7.0 (ne pas refactor)
```

### Mode Auto (ultra-compressé)

```
PROJECT mon-projet | Auto-compact #2 | 2026-05-05
PROJET  : Refactoring auth JWT → Redis sessions, phase 2

DÉCISIONS : Redis sessions (latence OK) | Pas JWT (expertise insuffisante)
FACTS     : Port 6380 | TTL 3600s | staging.monapp.internal
STACK     : Node.js+Express ✗Fastify | Passport.js+Redis ✗JWT
EN COURS  : Migration middleware 60% → rotation clés Redis
PREFS     : Solutions simples, revue avant merge
```

---

## Paramètres configurables

### Mesure du contexte

```
system_baseline = first_turn.cache_creation_input_tokens
conversation    = last_turn.total_tokens - system_baseline
pct             = conversation / (CONTEXT_LIMIT - system_baseline)
```

Seul le contexte **conversationnel** est mesuré — le système prompt (skills, plugins) est soustrait.

---

## Continuité cross-session

```
Session A                    Session B
─────────────────────────    ─────────────────────────
[message 1]                  [message 1 — PREMIER]
[message 2]                     │
...                           hook détecte:
[contexte à 65%]              compact-latest.md existe
   │                             │
   ⚡ signal                   inject 📋 en systemMessage
   │                             │
compact auto                  Claude intègre contexte A
   │                          réponse normale
compact-latest.md ◄──────    + "_(📋 restauré)_" à la fin
compact-prev.md (backup)
```

---

<a name="troubleshooting-fr"></a>
## Troubleshooting

### Le signal ⚡ ne se déclenche pas

```bash
cat ~/.claude/settings.json | grep -A5 "hooks"
python3 ~/.claude/scripts/compact-monitor.py <<< '{}'
```
Vérifier `AUTO_COMPACT: enabled` avec `/compact-manager status`. Vérifier si `.compact-session` existe.

### Le snapshot n'est pas rechargé

```bash
ls -la .claude/compact-latest.md
wc -l .claude/compact-latest.md
```
Le hook n'injecte qu'au **premier** message de la session.

### Les lessons ne sont pas appliquées

Vérifier le format exact : tirets longs `—`, indentation `⤷`, `~/.claude/compact-global-prefs.md` existe.

### AUTO_COMPACT_GEN >= 2

Faire `/compact-manager` (manuel) pour remettre `AUTO_COMPACT_GEN` à 0.

---

## Structure des fichiers

### Fichiers installés

```
~/.claude/
├── skills/compact-manager/SKILL.md        ← Instructions pour Claude
├── scripts/compact-monitor.py             ← Hook Python
├── compact-global-prefs.md               ← Lessons globales
└── settings.json                         ← Config Claude Code
```

### Fichiers créés par projet

```
.claude/
├── compact-latest.md                     ← Snapshot actuel
├── compact-prev.md                       ← Backup snapshot
├── compact-prefs.md                      ← Config + lessons projet
└── .compact-session                      ← Verrou anti-doublon
```

---

## Contribuer

Issues et PRs bienvenus. Points d'amélioration prioritaires :
- Tests automatisés du hook Python
- Support d'autres terminaux
- Métriques de compression dans le postfix auto
- Export/import de lessons entre projets

---

## Licence

MIT — libre d'utilisation, modification et distribution.
