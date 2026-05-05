# compact-manager — Skill Claude Code

Skill de gestion sémantique du contexte pour Claude Code. Compresse intelligemment les conversations longues, maintient la continuité entre sessions, et apprend de tes préférences au fil du temps.

---

## Table des matières

1. [Présentation](#présentation)
2. [Architecture](#architecture)
3. [Installation](#installation)
4. [Configuration](#configuration)
5. [Commandes](#commandes)
6. [Système de signaux](#système-de-signaux)
7. [Règles de filtrage](#règles-de-filtrage)
8. [Arbre de décision](#arbre-de-décision)
9. [Système de lessons](#système-de-lessons)
10. [Formats de snapshot](#formats-de-snapshot)
11. [Paramètres configurables](#paramètres-configurables)
12. [Continuité cross-session](#continuité-cross-session)
13. [Troubleshooting](#troubleshooting)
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
- **Apprentissage progressif** : chaque `/compact learn` affine les règles de filtrage
- **Non-intrusif** : répond d'abord à l'utilisateur, compact en postfix — zéro interruption

---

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
  → "Pour vider le contexte : /compact newsession"

Session B (nouvelle)
  → Premier message : hook détecte compact-latest.md
  → 📋 snapshot injecté silencieusement
  → Claude a le contexte de la session A dès le départ
  → À la fin de sa première réponse : "_(📋 contexte restauré)_"
```

---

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
            "command": "python3 /root/.claude/scripts/compact-monitor.py"
          }
        ]
      }
    ]
  }
}
```

> **Note** : Adapter le chemin `/root/.claude/scripts/` à ton utilisateur (ex: `/home/ton-user/.claude/scripts/`).

**4. Vérifier l'installation**

Démarrer Claude Code et observer dans la sortie hook au premier message si le signal `📋` ou l'absence de signal s'affiche correctement. Taper `/compact status` pour voir l'état.

### Installation automatique (script)

```bash
bash install.sh
```

Le script vérifie les prérequis, copie les fichiers, et met à jour `settings.json` automatiquement.

---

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
| `COMPACT_THRESHOLD` | `0.65` | % du contexte disponible avant déclenchement (ex: `0.50` pour 50%) |
| `CONTEXT_LIMIT` | `200000` | Fenêtre de contexte totale du modèle en tokens |
| `COMPACT_STALE_DAYS` | `7` | Nombre de jours après lesquels un snapshot est considéré périmé |
| `AUTO_COMPACT_GEN` | `0` | Compteur de générations auto consécutives — déclenche un avertissement qualité à ≥ 2 |

> **Pourquoi `CONTEXT_LIMIT` est configurable ?** Certains modèles (Haiku, versions futures) ont des fenêtres différentes. La mesure de contexte s'adapte automatiquement.

---

## Commandes

### `/compact` — Compact complet

Le compact le plus complet. Filtre la conversation, génère un snapshot structuré, sauvegarde, et propose une correction loop sur les items ambigus.

**Étapes :**
1. Charge les lessons globales et projet
2. Filtre chaque élément de la conversation (RÈGLES + ARBRE DE DÉCISION)
3. Détecte le nom du projet automatiquement
4. Génère le snapshot (viser < 1500 tokens)
5. Backup de l'ancien snapshot → `compact-prev.md`
6. Sauvegarde le nouveau snapshot
7. Met à jour les compteurs dans `compact-prefs.md`
8. Correction loop : demande confirmation sur les 1-5 items les plus ambigus
9. Propose `/compact newsession` pour vider le contexte

**Quand l'utiliser :** Manuellement quand tu veux un compact de qualité maximale avec relecture.

---

### `/compact quick` — Aperçu sans sauvegarde

Simule ce que `/compact` produirait sans rien écrire. Utile pour valider les lessons avant de committer un vrai compact.

```
> "Valider avec `/compact` ou ajuster une lesson avec `/compact learn` avant de committer ?"
```

**Quand l'utiliser :** Avant un `/compact` pour vérifier que le filtrage est correct.

---

### `/compact newsession` — Nouvelle session

Ouvre un nouvel onglet/fenêtre avec Claude Code dans le même répertoire. Le snapshot sera automatiquement chargé au premier message de la nouvelle session.

**Plateformes supportées :**
- **WSL / Windows Terminal** : `wt.exe new-tab -d "{cwd}" -- bash -l -c "claude"`
- **macOS** : `osascript` avec AppleScript
- **Linux tmux** : `tmux new-window` ou `tmux new-session`

**Quand l'utiliser :** Après un compact auto (⚡) pour vraiment vider la fenêtre de contexte.

---

### `/compact auto` — Toggle auto-compact

Active ou désactive le compact automatique pour le projet courant. Affiche l'état actuel avant de toggler.

```
AUTO_COMPACT est actuellement : enabled. Désactiver ?
```

**Note :** Si `compact-prefs.md` n'existe pas encore, la valeur par défaut est `enabled`.

---

### `/compact learn` — Créer une lesson

Ajoute une règle de filtrage permanente. Demande en une seule question :

```
"Décris la règle, son scope (G/P), sa catégorie (DROP/KEEP/COMPRESS/STYLE), et optionnellement la raison :"
```

**Exemple de réponse :**
```
P KEEP : inclure le schéma DB même partiel — critique pour comprendre les relations
```

Résultat créé dans `compact-prefs.md` :
```
[L:P:KEEP:C] inclure le schéma DB même partiel — 2026-05-05
  ⤷ critique pour comprendre les relations
```

**Scopes :**
- `G` = global, s'applique à tous les projets
- `P` = projet, s'applique uniquement à ce projet

---

### `/compact lessons` — Afficher les lessons actives

Liste toutes les lessons qui s'appliquent au contexte actuel :
- Lessons globales CORE (pré-seedées, immuables)
- Lessons globales C (créées par `/compact learn`)
- Lessons projet C

---

### `/compact status` — État du système

Affiche l'état complet :
- Configuration (AUTO_COMPACT, COMPACT_COUNT, AUTO_COMPACT_GEN, LAST_MANUAL_COMPACT, seuils)
- Taille du snapshot actuel en caractères et tokens estimés
- Aperçu des 15 premières lignes du snapshot
- Avertissement si `AUTO_COMPACT_GEN >= 2` (qualité potentiellement dégradée)

---

### `/compact reset` — Réinitialisation projet

Supprime tous les fichiers de configuration projet :
- `compact-latest.md` (snapshot actuel)
- `compact-prev.md` (backup)
- `compact-prefs.md` (configuration + lessons projet)
- `.compact-session` (verrou anti-doublon)

**Les lessons globales (`compact-global-prefs.md`) sont conservées.**

---

## Système de signaux

Le hook Python injecte des signaux dans le contexte Claude via `systemMessage`. Ces signaux déclenchent automatiquement le comportement approprié.

### 📋 [compact-manager] — Restauration de contexte

**Quand :** Premier message d'une session si `compact-latest.md` existe.

**Comportement :** Claude intègre silencieusement le snapshot comme contexte de travail. À la fin de sa première réponse, il ajoute discrètement :
```
_(📋 contexte précédent restauré — /compact status pour voir)_
```

**Ce signal ne s'affiche qu'une seule fois par session.**

### ⚡ [compact-monitor] — Seuil atteint

**Quand :** Contexte ≥ seuil configuré (défaut 65%), et uniquement une fois par session.

**Comportement :**
1. Claude répond d'abord normalement à la question de l'utilisateur
2. À la fin de sa réponse, exécute le MODE AUTO en postfix

**Important :** Le signal ⚡ ne peut déclencher qu'une seule fois par session (verrou `.compact-session`). Si tu fais `/compact reset`, le verrou est supprimé et le signal peut se redéclencher.

---

## Règles de filtrage

### RÈGLES DROP — toujours supprimées

Ces éléments sont systématiquement exclus du snapshot :

| Règle | Exemple |
|-------|---------|
| Salutations, remerciements, validations | "ok", "parfait", "merci" |
| Questions déjà répondues plus tard | Une question dont la réponse est visible dans la suite |
| Brouillons remplacés par version finale | Premier jet de code, tentatives ratées |
| Concepts documentés publiquement | Explication de ce qu'est un hook, une API REST… |
| Reformulations du même point | Paraphrase sans information nouvelle |
| Métadiscours conversationnel | "je vais d'abord…", "on va structurer…" |
| Snapshots précédents visibles | Les compacts précédents déjà dans la conversation |
| Blocs de code identiques répétés | Garder uniquement le dernier |

### RÈGLES KEEP — toujours conservées

Ces éléments sont systématiquement inclus :

| Règle | Pourquoi |
|-------|----------|
| Anti-préférences explicites | ✗ TensorFlow, ✗ JavaScript — non reconstructibles |
| Constantes projet | Ports, paths, formats, timeouts — non reconstructibles |
| Décisions architecturales + raison | Ne pas devoir re-décider à chaque session |
| Tâches en cours (pas terminées) | Continuité du travail |
| Bugs et gotchas + solution | Éviter de retomber dans le même piège |
| Dernière version du code actif | Code qui sera encore utilisé |
| Contraintes non-évidentes | Limites API, comportements inattendus |

---

## Arbre de décision

Pour tout le reste (ni clairement DROP ni clairement KEEP), l'arbre de décision est appliqué dans l'ordre :

```
Q1 : Une lesson dit DROP pour ce type ?          → OUI : DROP
Q2 : Une lesson dit KEEP pour ce type ?          → OUI : KEEP
Q2b: Une lesson dit COMPRESS (ET pas dans DROP hardcodé) ?
                                                 → OUI : inclure en 1 ligne max
Q3 : Dans les règles DROP hardcodées ?           → OUI : DROP
Q4 : Dans les règles KEEP hardcodées ?           → OUI : KEEP
Q5 : Supersédée par une version plus récente ?  → OUI : DROP (garder la finale)
Q6 : Info perdue si supprimée ?
     (non reconstructible depuis fichier/code/doc)
     → NON (reconstructible) : DROP
     → OUI (perdue)         : KEEP
DÉFAUT si encore incertain                       : KEEP
```

**Priorité des lessons :** Les lessons (Q1-Q2b) sont vérifiées AVANT les règles hardcodées (Q3-Q4), permettant aux lessons utilisateur d'overrider les défauts si nécessaire.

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
| | `C` | Créé par l'utilisateur via `/compact learn` |

### Types de lessons

**DROP** — Supprimer systématiquement un type de contenu
```
[L:G:DROP:C] Logs de débogage et traces de stack — 2026-05-05
  ⤷ Jamais utiles dans le snapshot, toujours reconstructibles
```

**KEEP** — Conserver systématiquement un type de contenu
```
[L:P:KEEP:C] Schéma de base de données même partiel — 2026-05-05
  ⤷ Relations entre entités critiques pour comprendre le code
```

**COMPRESS** — Inclure mais ultra-résumé (1 ligne)
```
[L:P:COMPRESS:C] Historique des tentatives de déploiement — 2026-05-05
  ⤷ Utile mais 1 ligne suffit, pas besoin du détail complet
```

**STYLE** — Ajouter une section dédiée au snapshot
```
[L:P:STYLE:C] Ajouter section "TESTS" avec résultats des derniers tests — 2026-05-05
  ⤷ Critique pour savoir où on en est sans relire toute la conversation
```

### Règle fondamentale

> Le compact **applique** les lessons — il ne les modifie **jamais** automatiquement.
> Seul `/compact learn` crée ou modifie une lesson.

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
• Redis pour sessions : latence < 5ms acceptable, simplicité > performance brute
• Pas de JWT : expérience équipe insuffisante pour rotation sécurisée

▶ FACTS UNIQUES
• Port Redis : 6380 (non-standard, évite conflit avec instance dev)
• TTL session : 3600s (décision du PO le 2026-05-03)
• Env staging : staging.monapp.internal

▶ STACK & ANTI-PRÉFÉRENCES
• Backend : Node.js 20 + Express ✗Fastify (intégration CI trop complexe)
• Auth : Passport.js + Redis ✗JWT ✗Sessions mémoire

▶ EN COURS
• Migration middleware auth : 60% → implémenter rotation clés Redis

▶ BLOQUANTS / QUESTIONS OUVERTES
• Rotation clés Redis : Roger doit valider l'approche blue/green

▶ PROFIL UTILISATEUR
• Préfère les solutions simples aux patterns over-engineered
• Revue de code avant merge obligatoire

▶ CODE CRITIQUE
• auth/middleware.js:47 : workaround pour bug Passport v0.7.0 (ne pas refactor)
```

### Mode Auto (ultra-compressé)

```
PROJECT mon-projet | Auto-compact #2 | 2026-05-05
PROJET  : Refactoring auth JWT → Redis sessions, phase 2

DÉCISIONS : Redis sessions (latence OK) | Pas JWT (expertise insuffisante)
FACTS     : Port 6380 | TTL 3600s | staging.monapp.internal
STACK     : Node.js+Express ✗Fastify | Passport.js+Redis ✗JWT
EN COURS  : Migration middleware auth 60% → rotation clés Redis
PREFS     : Solutions simples, revue avant merge
```

### Différences Manuel vs Auto

| Aspect | Manuel | Auto |
|--------|--------|------|
| Taille cible | < 1500 tokens | < 800 tokens |
| Filtrage | Précis (ARBRE complet) | Agressif (DROP si ambigu) |
| Tracking incertains | Oui (correction loop) | Non |
| Lessons STYLE | Appliquées | Non appliquées |
| Backup automatique | Oui | Oui |

---

## Paramètres configurables

### Dans `.claude/compact-prefs.md`

```
COMPACT_THRESHOLD: 0.65   # Changer à 0.50 pour déclencher plus tôt
CONTEXT_LIMIT: 200000     # Adapter si modèle différent (ex: 100000 pour Haiku)
COMPACT_STALE_DAYS: 7     # Réduire à 2 pour projets très actifs
```

### Mesure du contexte

Le hook mesure le **contexte conversationnel**, pas le contexte total. Il soustrait le système prompt stable (skills, plugins, reminders) pour ne mesurer que les échanges réels :

```
system_baseline = first_turn.cache_creation_input_tokens
conversation    = last_turn.total_tokens - system_baseline
pct             = conversation / (CONTEXT_LIMIT - system_baseline)
```

Cela évite de déclencher le compact prématurément à cause du poids des plugins et instructions système.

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
compact-prev.md (backup)         │
                              [message 2]
```

**Points clés :**
- Le snapshot est chargé **silencieusement** — l'utilisateur n'a rien à faire
- La note `_(📋 restauré)_` n'apparaît qu'une seule fois
- `/compact status` permet de voir exactement ce qui a été chargé
- Si le snapshot est périmé (> `COMPACT_STALE_DAYS` jours), un avertissement s'affiche

---

## Troubleshooting

### Le signal ⚡ ne se déclenche pas

**Vérification 1 — Hook configuré ?**
```bash
cat ~/.claude/settings.json | grep -A5 "hooks"
```

**Vérification 2 — Script exécutable et correct ?**
```bash
python3 ~/.claude/scripts/compact-monitor.py <<< '{}'
# Doit afficher : {}
```

**Vérification 3 — AUTO_COMPACT activé ?**
```
/compact status
```
Vérifier que `AUTO_COMPACT: enabled`.

**Vérification 4 — Sentinel présent ?**
```bash
ls -la .claude/.compact-session
```
Si ce fichier existe, le signal a déjà été envoyé cette session. `/compact reset` le supprime.

---

### Le snapshot n'est pas rechargé en nouvelle session

**Vérification 1 — Fichier existe ?**
```bash
ls -la .claude/compact-latest.md
```

**Vérification 2 — Fichier valide (> 1 ligne) ?**
```bash
wc -l .claude/compact-latest.md
```

**Vérification 3 — C'est bien le premier message ?**
Le hook n'injecte le snapshot qu'au **premier** message (avant toute réponse assistant). Si tu as déjà échangé des messages, le snapshot ne sera pas réinjecté pour cette session.

---

### Les lessons ne sont pas appliquées

**Vérification 1 — Fichier global existe ?**
```bash
ls ~/.claude/compact-global-prefs.md
```

**Vérification 2 — Format correct ?**
Les lessons doivent suivre exactement le format :
```
[L:G:DROP:C] ma règle — 2026-05-05
  ⤷ raison
```
(espaces, tirets longs `—`, indentation `⤷`)

---

### AUTO_COMPACT_GEN >= 2 — Avertissement qualité

Signifie que 2 compacts auto successifs ont été effectués sans compact manuel intermédiaire. La qualité du snapshot peut se dégrader par compression cumulative.

**Solution :**
```
/compact        # Compact manuel pour repartir de zéro
```
Cela remet `AUTO_COMPACT_GEN` à 0.

---

### Lessons projet perdues après compact

Si tu observes que tes lessons projet ont disparu de `compact-prefs.md`, cela indique que le Write tool a écrasé le fichier au lieu de le modifier. Vérifier la version du SKILL.md (`grep "CONSERVER" ~/.claude/skills/compact-manager/SKILL.md` doit retourner un résultat).

---

## Structure des fichiers

### Fichiers installés

```
~/.claude/
├── skills/
│   └── compact-manager/
│       └── SKILL.md                  ← Instructions pour Claude
├── scripts/
│   └── compact-monitor.py            ← Hook Python (surveillance)
├── compact-global-prefs.md           ← Lessons globales (CORE + C)
└── settings.json                     ← Config Claude Code (hook ajouté)
```

### Fichiers créés par projet (dans chaque répertoire de projet)

```
.claude/
├── compact-latest.md                 ← Snapshot actuel (chargé en session suivante)
├── compact-prev.md                   ← Backup du snapshot précédent
├── compact-prefs.md                  ← Config + lessons du projet
└── .compact-session                  ← Verrou anti-doublon (supprimé par reset)
```

### Fichiers dans ce dépôt

```
compact-manager/
├── README.md                         ← Ce fichier
├── SKILL.md                          ← Copier vers ~/.claude/skills/compact-manager/
├── compact-monitor.py                ← Copier vers ~/.claude/scripts/
├── compact-global-prefs.md           ← Copier vers ~/.claude/
├── install.sh                        ← Script d'installation automatique
└── examples/
    └── compact-prefs-example.md      ← Exemple de configuration projet
```

---

## Contribuer

Les issues et PRs sont les bienvenus. Les points d'amélioration prioritaires :

- Tests automatisés du hook Python
- Support d'autres terminaux (Alacritty, Kitty, iTerm2)
- Métriques de compression dans le postfix auto
- Export/import de lessons entre projets

---

## Licence

MIT — libre d'utilisation, modification et distribution.
