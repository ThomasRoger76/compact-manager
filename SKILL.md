---
name: compact-manager
description: Use when user types /compact-manager, /compact-manager status, /compact-manager quick, /compact-manager newsession, /compact-manager auto, /compact-manager learn, /compact-manager lessons, or /compact-manager reset. Shorthand /cm also recognized when typed as plain text in conversation. Also triggers on ⚡ [compact-monitor] or 📋 [compact-manager] signals in context.
---

# compact-manager

## Commandes

Slash command Claude Code : `/compact-manager [sous-commande]`
Alias dans la conversation : `/cm [sous-commande]`

| Slash command | Alias | Effet |
|---------------|-------|-------|
| `/compact-manager` | `/cm` | Compact complet + mise à jour mémoire |
| `/compact-manager quick` | `/cm quick` | Aperçu du snapshot sans sauvegarde |
| `/compact-manager newsession` | `/cm newsession` | Ouvre une nouvelle session dans le même répertoire |
| `/compact-manager auto` | `/cm auto` | Toggle auto-compact enabled/disabled (projet courant) |
| `/compact-manager lessons` | `/cm lessons` | Affiche toutes les lessons actives |
| `/compact-manager learn` | `/cm learn` | Déclare une règle → lesson C immédiatement |
| `/compact-manager status` | `/cm status` | Affiche config, métriques et aperçu du snapshot |
| `/compact-manager reset` | `/cm reset` | Réinitialise prefs projet (garde global) |

> **Note technique** : `/compact` est une commande built-in de Claude Code (compacte la conversation). `/cm` n'est pas reconnu comme slash command. La seule invocation slash valide est `/compact-manager`.

---

## Signaux hook

### 📋 [compact-manager] — Restauration de contexte
Injecté au premier message d'une session si `.claude/compact-latest.md` existe.
→ Intégrer le snapshot silencieusement comme contexte.
→ À la **fin** de ta première réponse de la session, ajouter discrètement : `_(📋 contexte précédent restauré — /compact-manager status pour voir)_`
→ Ne l'afficher qu'une seule fois, jamais aux messages suivants.

### ⚡ [compact-monitor] — Seuil atteint
→ **RÉPONDRE D'ABORD** normalement à la question de l'utilisateur.
→ À la fin de ta réponse, exécuter le mode AUTO en postfix.
→ Ne jamais faire attendre l'utilisateur pour un compact.

---

## RÈGLES DROP — hardcodées, toujours

- Salutations, remerciements, validations ("ok", "parfait", "oui c'est ça")
- Questions dont la réponse figure plus tard dans la conversation
- Brouillons/tentatives de code remplacés par une version finale
- Explications de concepts qui existent dans la doc publique
- Reformulations du même point
- Métadiscours conversationnel ("je vais d'abord…", "on va structurer…")
- Snapshots /compact-manager précédents visibles dans la conversation
- Blocs de code identiques répétés (garder le dernier uniquement)

## RÈGLES KEEP — hardcodées, toujours

- Anti-préférences déclarées explicitement (✗ TensorFlow, ✗ JavaScript…)
- Constantes projet (ports, paths, formats, limites, timeouts)
- Décisions architecturales + leur raison en 1 ligne
- Tâches en cours (pas les tâches terminées)
- Bugs et gotchas découverts + leur solution
- Dernière version de tout code encore actif
- Contraintes non-évidentes (limites API, comportements inattendus)

---

## ARBRE DE DÉCISION (pour tout le reste)

```
Q1: Une lesson dit DROP pour ce type ?
  → OUI : DROP

Q2: Une lesson dit KEEP pour ce type ?
  → OUI : KEEP

Q2b: Une lesson dit COMPRESS pour ce type ?
     ET l'item n'est PAS dans les règles DROP hardcodées (Q3) ?
  → OUI : INCLURE en version ultra-résumée (≤1 ligne, facts essentiels uniquement)
  → Note : DROP hardcodé l'emporte toujours sur COMPRESS

Q3: Dans les règles DROP hardcodées ?
  → OUI : DROP

Q4: Dans les règles KEEP hardcodées ?
  → OUI : KEEP

Q5: Supersédée par une version plus récente dans la conversation ?
  → OUI : DROP (garder la version finale)

Q6: Si ce contexte disparaît, cette info serait-elle perdue ?
    (non reconstructible depuis un fichier, du code, ou la doc publique)
  → NON (reconstructible) : DROP → si le choix n'était pas évident (aurait pu aller dans les deux sens), ajouter à INCERTAINS_SUPPRIMÉS
  → OUI (perdue) : KEEP

DÉFAUT si encore incertain : KEEP
```

**Tracking INCERTAINS** : pendant le filtrage (étape 2), maintenir :
- `INCERTAINS_SUPPRIMÉS` : items droppés où la reconstructibilité n'était pas évidente (max 5)

Cette liste alimente la correction loop (étape 5).

---

## SYSTÈME DE LESSONS

### Format

```
[L:{scope}:{cat}:{conf}] {règle} — {date (YYYY-MM-DD)}
  ⤷ {evidence / raison}
```

- **scope** : `G` global | `P` projet
- **cat** :
  - `DROP` — toujours supprimer ce type de contenu
  - `KEEP` — toujours conserver ce type de contenu
  - `COMPRESS` — inclure en 1 ligne max, facts essentiels uniquement
  - `STYLE` — ajouter une section supplémentaire au snapshot (voir ci-dessous)
- **conf** : `CORE` (pré-seedé, immuable) | `C` (créé par `/compact-manager learn`)

### Catégorie STYLE — application concrète

Une lesson STYLE spécifie une section à ajouter au snapshot si le contenu correspondant existe.

Format de la règle : `Ajouter section "{NOM}" avec {description du contenu à capturer}`

Pendant l'étape 3, après le template de base, vérifier chaque lesson STYLE :
- Si la conversation contient le contenu décrit → ajouter la section `▶ {NOM}` au snapshot
- Si aucun contenu correspondant → ne pas ajouter (section optionnelle)

Exemple :
```
[L:P:STYLE:C] Ajouter section "TESTS" avec résultats des derniers tests exécutés — 2026-05-04
  ⤷ Critique pour savoir où on en est dans les tests sans relire la conversation
```

### Règle fondamentale

Le compact **applique** les lessons, il ne les modifie **jamais** automatiquement.
Seul `/compact-manager learn` crée ou modifie une lesson.

### Exemples

```
[L:G:DROP:CORE] Explications de concepts publics — 2026-05-04
  ⤷ Claude les connaît de son training, zéro valeur ajoutée

[L:P:KEEP:C] Inclure le schéma DB même partiel — 2026-05-04
  ⤷ Critique pour comprendre les relations entre entités

[L:P:COMPRESS:C] Historique des tentatives de déploiement — 2026-05-04
  ⤷ Utile mais 1 ligne suffit, pas besoin du détail complet

[L:P:STYLE:C] Ajouter section "VARIABLES ENV" avec les clés nécessaires — 2026-05-04
  ⤷ Toujours utile d'avoir les noms de variables sous la main
```

---

## MODE MANUEL — /compact-manager

### Étape 1 — Chargement
Lire `~/.claude/compact-global-prefs.md` (CORE + C globaux)
Lire `.claude/compact-prefs.md` si existe (C projet, STYLE lessons)
Extraire `COMPACT_COUNT` (défaut 0), `AUTO_COMPACT_GEN` (défaut 0).
Collecter les lessons STYLE pour application à l'étape 3.

### Étape 2 — Filtrage + tracking INCERTAINS

Appliquer RÈGLES hardcodées puis ARBRE DE DÉCISION sur chaque élément.
Items COMPRESS : résumer en 1 ligne.
Maintenir `INCERTAINS_SUPPRIMÉS` (items droppés où Q6 était non-évident, max 5).

### Étape 3 — Snapshot

**Détecter le nom du projet** via Bash tool dans cet ordre :
1. `git remote get-url origin 2>/dev/null` → nom du repo (partie finale sans `.git`)
2. `python3 -c "import json,sys; print(json.load(open('package.json'))['name'])" 2>/dev/null`
3. `python3 -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['name'])" 2>/dev/null`
4. Fallback : `basename "$PWD"`

**Générer le snapshot** (viser <1500 tokens — environ 6000 caractères) :

```
╔══════════════════════════════════════════════════════════╗
║ PROJECT MEMORY · {projet} · Compact #{N} · {date}       ║
╚══════════════════════════════════════════════════════════╝

▶ ÉTAT PROJET
{1 paragraphe : projet, phase, objectif immédiat}

▶ DÉCISIONS
• {décision} : {raison ≤10 mots}

▶ FACTS UNIQUES
• {variable / config / valeur}

▶ STACK & ANTI-PRÉFÉRENCES
• {tech} ✗{anti si applicable}

▶ EN COURS
• {tâche} : {état} → {prochaine action}

▶ BLOQUANTS / QUESTIONS OUVERTES
• {bloquant} : {ce qui est nécessaire}

▶ PROFIL UTILISATEUR
• {préférence pertinente pour ce projet}

▶ CODE CRITIQUE (optionnel — uniquement si non reconstructible depuis les fichiers)
• {nom / fonction} : {snippet ou description}
```

Si des lessons STYLE sont présentes, ajouter après le bloc ci-dessus les sections `▶ {NOM}` correspondantes.

### Étape 4 — Sauvegarde (ordre strict)

1. **Si `.claude/compact-prefs.md` absent** → Write tool : créer avec le template (remplacer `{projet}` par le nom détecté à l'étape 3)
2. **Read tool** sur `.claude/compact-prefs.md` → charger le contenu complet (extraire COMPACT_COUNT)
3. Dans le contenu lu, modifier uniquement ces trois lignes : `COMPACT_COUNT += 1`, `AUTO_COMPACT_GEN = 0`, `LAST_MANUAL_COMPACT = {date (YYYY-MM-DD)}`
   **Conserver INTÉGRALEMENT tout le reste** (autres prefs, section Lessons Projet et toutes les lessons)
4. **Write tool** sur `.claude/compact-prefs.md` avec le contenu complet mis à jour
5. **Si `.claude/compact-latest.md` existe** → `Bash: cp "$PWD/.claude/compact-latest.md" "$PWD/.claude/compact-prev.md"`
6. **Write tool** sur `.claude/compact-latest.md` : écrire le snapshot

Afficher les métriques :
```
Compact #{N} · {date}
Snapshot : ~{longueur_snapshot ÷ 4} tokens estimés | AUTO_COMPACT_GEN remis à 0
```

### Étape 5 — Correction loop (ciblée)

Si `INCERTAINS_SUPPRIMÉS` n'est pas vide, demander spécifiquement :
> "J'ai supprimé {liste de tous les items de INCERTAINS_SUPPRIMÉS} car leur valeur était ambiguë — c'était essentiel ?"

Si oui :
  1. **Read tool** sur `.claude/compact-latest.md` → récupérer le contenu actuel
  2. Identifier la section appropriée (DÉCISIONS / FACTS UNIQUES / EN COURS / etc.)
  3. Insérer l'item dans cette section
  4. **Write tool** sur `.claude/compact-latest.md` avec le contenu mis à jour
  Puis proposer `/compact-manager learn` pour éviter que cet item soit droppé à l'avenir.

Si `INCERTAINS_SUPPRIMÉS` est vide : pas de question, le compact était non-ambigu.

Ensuite informer :
> "Pour vider le contexte, tape `/compact-manager newsession`."

---

## MODE AUTO — ⚡ postfix

Exécuter **après** avoir répondu à l'utilisateur.

1. Lire `~/.claude/compact-global-prefs.md` (CORE + C globaux)
   Lire `.claude/compact-prefs.md` si existe (C projet)
   Extraire COMPACT_COUNT (défaut 0), AUTO_COMPACT_GEN (défaut 0)
2. Appliquer RÈGLES + arbre — pas de tracking INCERTAINS en auto
   Règle par défaut : favoriser DROP si ambigu
   Si AUTO_COMPACT_GEN >= 2 : inverser le défaut → si Q6 est ambigu, choisir KEEP au lieu de DROP
   Note : les lessons STYLE ne sont pas appliquées en mode auto (template fixe)
3. Détecter le nom du projet : même séquence que MODE MANUEL étape 3 (git → package.json → pyproject.toml → basename).
   Générer snapshot ultra-compressé (viser <800 tokens) :

```
PROJECT {nom} | Auto-compact #{N} | {date}
PROJET  : {description 1 ligne du projet}

DÉCISIONS : {d1} | {d2}
FACTS     : {f1} | {f2}
STACK     : {tech} ✗{anti}
EN COURS  : {tâche} → {action}
PREFS     : {pref}
```

4. **Si `.claude/compact-prefs.md` absent** → Write tool : créer avec le template (remplacer `{projet}` par le nom du projet)
5. **Read tool** sur `.claude/compact-prefs.md` → charger le contenu complet (extraire COMPACT_COUNT et AUTO_COMPACT_GEN)
6. Dans le contenu lu, modifier uniquement : `COMPACT_COUNT += 1`, `AUTO_COMPACT_GEN += 1`
   **Conserver INTÉGRALEMENT tout le reste** (autres prefs, section Lessons Projet et toutes les lessons)
7. **Write tool** sur `.claude/compact-prefs.md` avec le contenu complet mis à jour
8. **Si `.claude/compact-latest.md` existe** → `Bash: cp "$PWD/.claude/compact-latest.md" "$PWD/.claude/compact-prev.md"`
9. **Write tool** sur `.claude/compact-latest.md` : écrire le snapshot — OBLIGATOIRE
10. Afficher en postfix :

```
---
⚡ Auto-compact #{N} · {date} · .claude/compact-latest.md ✓
Snapshot : ~{longueur ÷ 4} tokens | Générations auto consécutives : {AUTO_COMPACT_GEN}
{si AUTO_COMPACT_GEN >= 2 : "⚠️ Qualité potentiellement dégradée — /compact-manager recommandé"}
→ Pour vider le contexte : /compact-manager newsession
```

**Si `.claude/` n'existe pas dans `cwd` : créer le dossier avec Bash tool, puis écrire.**

---

## /compact-manager quick

**But** : Voir ce que le compact produirait, sans rien écrire — pour valider les lessons avant de committer.

Étapes 1–3 du MODE MANUEL uniquement, sans tracking INCERTAINS. Pas de sauvegarde, pas de backup, pas de correction loop.
Afficher le snapshot généré, puis :
> "Valider avec `/compact-manager` ou ajuster une lesson avec `/compact-manager learn` avant de committer ?"

## /compact-manager newsession

Ouvrir une nouvelle session Claude Code dans le même répertoire.

**Préparation** : exécuter `pwd` via Bash tool pour obtenir le chemin exact, puis substituer `{cwd}` dans les commandes ci-dessous.

Tenter dans l'ordre via Bash tool :

```bash
# Option 1 — Windows Terminal (WSL)
wt.exe new-tab -d "{cwd}" -- bash -l -c "claude"

# Option 2 — macOS Terminal (guillemets simples autour du chemin pour les espaces)
osascript -e "tell app \"Terminal\" to do script \"cd '{cwd}' && claude\""

# Option 3 — tmux (Linux/macOS, si session active)
tmux new-window -c "{cwd}" "bash -l -c claude" || \
  tmux new-session -d -c "{cwd}" "bash -l -c claude"
```

- Première commande qui réussit → "Nouvelle session ouverte. Le snapshot sera chargé automatiquement. Tu peux fermer cet onglet."
- Aucune ne fonctionne → afficher : `cd {cwd} && claude` à lancer manuellement dans un nouveau terminal.

Le flag `-l` sur bash charge le profil login (NVM, PATH, etc.).

## /compact-manager learn

Demander en une seule question :
> "Décris la règle, son scope (G/P), sa catégorie (DROP/KEEP/COMPRESS/STYLE), et optionnellement la raison :"

Exemple : *"P KEEP : inclure le schéma DB même partiel — critique pour comprendre les relations"*

Créer `[L:{scope}:{cat}:C] {règle} — {date (YYYY-MM-DD)}` + evidence.
- G → **Read tool** sur `~/.claude/compact-global-prefs.md`, appender la lesson à la fin de la section C, **Write tool** pour réécrire
- P → Si `.claude/compact-prefs.md` absent : **Write tool** créer avec le template. **Read tool** sur `.claude/compact-prefs.md`, appender la lesson à la fin de la section Lessons Projet, **Write tool** pour réécrire

## /compact-manager lessons

Afficher :
- Lessons globales CORE (depuis `~/.claude/compact-global-prefs.md`)
- Lessons globales C
- Lessons projet C (depuis `.claude/compact-prefs.md`)
Format : liste lisible avec date et evidence.

## /compact-manager status

Afficher via Read + Bash tools :
- Si `.claude/compact-prefs.md` absent : afficher les valeurs par défaut (AUTO_COMPACT: enabled, tout à 0)
- Sinon : `AUTO_COMPACT`, `COMPACT_COUNT`, `AUTO_COMPACT_GEN`, `LAST_MANUAL_COMPACT`, `COMPACT_THRESHOLD`
- Si `.claude/compact-latest.md` absent : afficher "Aucun snapshot — tape `/compact-manager` pour en créer un"
- Sinon : taille en caractères + estimation tokens (chars ÷ 4) via `wc -m "$PWD/.claude/compact-latest.md"`, puis aperçu des 15 premières lignes
- Avertissement si `AUTO_COMPACT_GEN >= 2` : qualité potentiellement dégradée

## /compact-manager auto

1. Si `.claude/compact-prefs.md` absent : valeur actuelle = **enabled** (défaut). Proposer "Désactiver l'auto-compact pour ce projet ?"
2. Sinon : **Read tool** sur `.claude/compact-prefs.md` → lire `AUTO_COMPACT`, afficher "AUTO_COMPACT est actuellement : **{valeur}**. Basculer vers {inverse} ?"
3. Si confirmé :
   - Si fichier absent → **Write tool** : créer avec le template complet (section Templates en fin de skill), en remplaçant uniquement `AUTO_COMPACT: enabled` par `AUTO_COMPACT: disabled`
   - Si fichier présent → **Read tool**, modifier la ligne `AUTO_COMPACT`, **Write tool** en conservant tout le reste
   Confirmer le nouvel état.

## /compact-manager reset

1. Demander confirmation : "Supprimer compact-latest.md, compact-prev.md, compact-prefs.md et le verrou anti-doublon (.compact-session) ?"
2. Si oui : supprimer via Bash tool :
   ```bash
   rm -f "$PWD/.claude/compact-latest.md" "$PWD/.claude/compact-prev.md" "$PWD/.claude/compact-prefs.md" "$PWD/.claude/.compact-session"
   ```
3. Confirmer : "Réinitialisé. Les lessons globales sont conservées. L'auto-compact peut se redéclencher dans cette session si le seuil est atteint."

---

## Templates

### `.claude/compact-prefs.md`
```
# Compact Prefs — {projet}
AUTO_COMPACT: enabled
COMPACT_COUNT: 0
AUTO_COMPACT_GEN: 0
LAST_MANUAL_COMPACT: —
CONTEXT_LIMIT: 200000
COMPACT_THRESHOLD: 0.65
COMPACT_STALE_DAYS: 7

## Lessons Projet
# [L:P:{cat}:C] {règle} — {date (YYYY-MM-DD)}
#   ⤷ {evidence}
```

### `.claude/compact-latest.md`
```
<!-- COMPACT SNAPSHOT — chargé automatiquement au démarrage de session -->
{snapshot}
```
