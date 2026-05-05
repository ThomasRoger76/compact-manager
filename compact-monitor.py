#!/usr/bin/env python3
"""compact-monitor.py — Claude Code UserPromptSubmit hook

Behaviors per user message:
1. FIRST MESSAGE: inject compact-latest.md (context restore, stale/size warnings)
2. ALL MESSAGES: check conversation % against configurable threshold
   — respects AUTO_COMPACT, COMPACT_THRESHOLD, COMPACT_STALE_DAYS in compact-prefs.md
   — fires at most once per session (sentinel .claude/.compact-session)
   — reads transcript once (single pass) for both behaviors
"""

import json
import os
import re
import sys
import time

DEFAULT_CONTEXT_LIMIT = 200_000
DEFAULT_THRESHOLD = 0.65
DEFAULT_STALE_DAYS = 7
MAX_SNAPSHOT_CHARS = 6_000  # ~1500 tokens; truncated and warned above this

_PREFS_RE = re.compile(r'^([A-Z][A-Z_0-9]*)\s*:\s*(.+)$')


# ── Per-project config ────────────────────────────────────────────────────────

def read_prefs(cwd: str) -> dict:
    """Parse only uppercase KEY: value lines from .claude/compact-prefs.md.
    Ignores markdown headers, lesson lines, and comments."""
    path = os.path.join(cwd, ".claude", "compact-prefs.md")
    prefs = {}
    try:
        with open(path) as f:
            for line in f:
                m = _PREFS_RE.match(line.rstrip())
                if m:
                    prefs[m.group(1)] = m.group(2).strip()
    except Exception:
        pass
    return prefs


def get_int_pref(prefs: dict, key: str, default: int) -> int:
    """Safe int read from prefs — falls back to default on any parse error."""
    try:
        return int(prefs[key])
    except (KeyError, ValueError, TypeError):
        return default


def get_float_pref(prefs: dict, key: str, default: float) -> float:
    """Safe float read from prefs — falls back to default on any parse error."""
    try:
        return float(prefs[key])
    except (KeyError, ValueError, TypeError):
        return default


# ── Single-pass transcript analysis ──────────────────────────────────────────

def analyze_transcript(transcript_path: str) -> tuple[bool, list[dict]]:
    """
    Single file read returning (is_first_message, usage_entries).

    is_first_message = True if no assistant turn exists yet in this session.
    usage_entries    = all API usage dicts found in the transcript (in order).
    """
    is_first = True
    usage_entries: list[dict] = []
    try:
        with open(transcript_path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    msg = entry.get("message", {})
                    if msg.get("role") == "assistant":
                        is_first = False
                    usage = msg.get("usage", {})
                    if "input_tokens" in usage:
                        usage_entries.append(usage)
                except Exception:
                    pass
    except Exception:
        pass
    return is_first, usage_entries


# ── Context measurement ──────────────────────────────────────────────────────

def get_context_usage(usage_entries: list[dict], context_limit: int) -> tuple[int, int, float]:
    """
    Returns (conversation_tokens, available_tokens, pct).

    System baseline = first entry's cache_creation_input_tokens.
    Fallback when 0 (cold cache miss): min of cache_read_input_tokens across turns.
    """
    if not usage_entries:
        return 0, context_limit, 0.0

    system_baseline = usage_entries[0].get("cache_creation_input_tokens", 0)
    if system_baseline == 0 and len(usage_entries) > 1:
        reads = [e.get("cache_read_input_tokens", 0) for e in usage_entries]
        nonzero = [r for r in reads if r > 0]
        if nonzero:
            system_baseline = min(nonzero)

    available = max(context_limit - system_baseline, 1)
    last = usage_entries[-1]
    total = (
        last.get("input_tokens", 0)
        + last.get("cache_creation_input_tokens", 0)
        + last.get("cache_read_input_tokens", 0)
    )
    conversation = max(0, total - system_baseline)
    return conversation, available, conversation / available


# ── Snapshot loader ───────────────────────────────────────────────────────────

def load_snapshot(cwd: str) -> tuple[str | None, float | None]:
    """
    Read and validate .claude/compact-latest.md.
    Returns (content, age_in_days) or (None, None) if absent / empty / invalid.
    Truncates to MAX_SNAPSHOT_CHARS with a warning if oversized.
    """
    path = os.path.join(cwd, ".claude", "compact-latest.md")
    try:
        mtime = os.path.getmtime(path)
        age_days = (time.time() - mtime) / 86400
        with open(path) as f:
            raw = f.read().strip()
        if not raw:
            return None, None
        lines = [line for line in raw.splitlines() if not line.startswith("<!--")]
        content = "\n".join(lines).strip()
        if not content or len(content.splitlines()) < 2:
            return None, None  # empty or single-line — not a valid snapshot
        if len(content) > MAX_SNAPSHOT_CHARS:
            content = content[:MAX_SNAPSHOT_CHARS].rstrip()
            content += (
                "\n\n⚠️ Snapshot tronqué (>1500 tokens) — "
                "tape `/compact` pour régénérer un snapshot complet."
            )
        return content, age_days
    except Exception:
        return None, None


# ── Session compact sentinel ──────────────────────────────────────────────────

def compact_already_signaled(cwd: str, transcript_path: str) -> bool:
    """True if ⚡ was already sent for this session (same transcript_path)."""
    sentinel = os.path.join(cwd, ".claude", ".compact-session")
    try:
        with open(sentinel) as f:
            return f.read().strip() == transcript_path
    except Exception:
        return False


def mark_compact_signaled(cwd: str, transcript_path: str) -> None:
    """Write sentinel so ⚡ doesn't fire again this session."""
    sentinel = os.path.join(cwd, ".claude", ".compact-session")
    try:
        os.makedirs(os.path.dirname(sentinel), exist_ok=True)
        with open(sentinel, "w") as f:
            f.write(transcript_path)
    except Exception:
        pass


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return

    transcript_path = payload.get("transcript_path", "")
    if not transcript_path:
        print("{}")
        return

    cwd = payload.get("cwd") or os.getcwd()
    prefs = read_prefs(cwd)
    messages: list[str] = []

    # Single pass: detect first message and collect usage
    is_first, usage_entries = analyze_transcript(transcript_path)

    # Behavior 1: first message → restore previous context
    if is_first:
        snapshot, age_days = load_snapshot(cwd)
        if snapshot:
            stale_days = get_int_pref(prefs, "COMPACT_STALE_DAYS", DEFAULT_STALE_DAYS)
            staleness = ""
            if age_days is not None and age_days > stale_days:
                staleness = (
                    f"\n\n⚠️ Ce snapshot date de {int(age_days)} jours "
                    f"(seuil : {stale_days}j) — peut être obsolète. "
                    "Tape `/compact` pour le rafraîchir."
                )
            messages.append(
                "📋 [compact-manager] Contexte session précédente restauré "
                f"depuis .claude/compact-latest.md :\n\n{snapshot}{staleness}"
            )

    # Behavior 2: threshold check → compact signal (at most once per session)
    auto_enabled = prefs.get("AUTO_COMPACT", "enabled").lower() == "enabled"
    if auto_enabled and not compact_already_signaled(cwd, transcript_path):
        context_limit = get_int_pref(prefs, "CONTEXT_LIMIT", DEFAULT_CONTEXT_LIMIT)
        threshold = get_float_pref(prefs, "COMPACT_THRESHOLD", DEFAULT_THRESHOLD)
        conversation, available, pct = get_context_usage(usage_entries, context_limit)
        if pct >= threshold:
            pct_display = int(pct * 100)
            messages.append(
                f"⚡ [compact-monitor] Conversation à {pct_display}% "
                f"({conversation:,} / {available:,} tokens disponibles) — "
                f"seuil {int(threshold * 100)}% atteint. "
                "RÉPONDS D'ABORD à l'utilisateur, puis exécute /compact en postfix à la fin de ta réponse."
            )
            mark_compact_signaled(cwd, transcript_path)

    if messages:
        print(json.dumps({"systemMessage": "\n\n---\n\n".join(messages)}))
    else:
        print("{}")


if __name__ == "__main__":
    main()
