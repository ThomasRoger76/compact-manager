# Compact Prefs — mon-projet
AUTO_COMPACT: enabled
COMPACT_COUNT: 5
AUTO_COMPACT_GEN: 0
LAST_MANUAL_COMPACT: 2026-05-05
CONTEXT_LIMIT: 200000
COMPACT_THRESHOLD: 0.65
COMPACT_STALE_DAYS: 7

## Lessons Projet
[L:P:KEEP:C] Schéma DB complet même partiel — 2026-05-05
  ⤷ Relations entre entités critiques, non reconstructibles depuis le code seul

[L:P:DROP:C] Logs de débogage et traces de stack — 2026-05-05
  ⤷ Jamais utiles dans le snapshot, toujours reconstructibles

[L:P:COMPRESS:C] Historique des tentatives de déploiement — 2026-05-05
  ⤷ Utile de garder une trace mais 1 ligne suffit

[L:P:STYLE:C] Ajouter section "ENV VARS" avec les clés d'environnement requises — 2026-05-05
  ⤷ Toujours pratique d'avoir les noms de variables sans devoir rouvrir .env.example
