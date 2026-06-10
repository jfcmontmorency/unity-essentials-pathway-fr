#!/usr/bin/env python3
"""
Two-pass Unity tutorial translator (French).

Pass 1 – REPAIR: Find multiline unquoted strings that were half-translated
         (French first line + English continuation). Re-translate them properly.

Pass 2 – TRANSLATE: Translate any remaining untranslated strings.

Usage:
    python3 repair_and_translate.py [--dry-run]
"""
import os
import re
import json
import subprocess
import sys
import time

TUTORIALS_DIR = "Assets/_Unity Essentials/Tutorials"
CLAUDE_BIN = "/Users/jf/.vscode/extensions/anthropic.claude-code-2.1.168-darwin-arm64/resources/native-binary/claude"
CACHE_FILE = "translation_cache.json"
BATCH_SIZE = 10

DRY_RUN = '--dry-run' in sys.argv

TRANSLATION_RULES = """You are a professional Unity tutorial translator. Translate from English (or mixed English/French) to clean French.
Rules:
1. Output clean, natural French — fix any mixed-language fragments in the input.
2. Keep Unity Editor UI names in English exactly: Scene view, Hierarchy window, Inspector, Project window, Game view, Play mode, Flythrough mode, GameObject, Transform, Rigidbody, Collider, Prefab, Material, Audio Source, Sprite Editor, Package Manager, Build Profiles, Player Settings, Physics Material, etc.
3. Translate buttons: Next → Suivant, Done → Terminé, Close → Fermer.
4. Preserve ALL HTML tags (<b>, </b>, <a href="...">, etc.) exactly.
5. Preserve \\n escape sequences exactly. Do NOT introduce \\uXXXX escape sequences — use the actual Unicode characters directly (e.g. write ' not \\u2019, write — not \\u2014).
6. Preserve YAML delimiters: if input starts with " return result starting with ".
7. Keep file/asset names and code identifiers in English (PlayerController, OnTriggerEnter, etc.).
8. Keep C# keywords in English (Update, Start, Destroy, Instantiate, etc.).
"""


# ─── Cache ───────────────────────────────────────────────────────────────────

def load_cache():
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_cache(cache):
    with open(CACHE_FILE, 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


# ─── Claude CLI ──────────────────────────────────────────────────────────────

def translate_strings(items, cache):
    """
    items: list of (key, raw_english_text)
    Translates all items not already in cache. Updates cache in-place.
    """
    to_do = [(k, v) for k, v in items if k not in cache]
    if not to_do:
        return

    numbered = '\n'.join(f'[{i}] {v}' for i, (k, v) in enumerate(to_do))
    prompt = f"""{TRANSLATION_RULES}

Translate the strings below to French. Format: [N] <French translation>. One per line, no explanations.

{numbered}"""

    try:
        result = subprocess.run(
            [CLAUDE_BIN, '--print'],
            input=prompt,
            capture_output=True,
            text=True,
            timeout=120
        )
        response = result.stdout.strip()
    except Exception as e:
        print(f"  [ERROR] {e}")
        return

    for i, (key, _) in enumerate(to_do):
        m = re.search(rf'^\[{i}\] (.*?)(?=^\[|\Z)', response, re.MULTILINE | re.DOTALL)
        if m:
            cache[key] = m.group(1).strip()
        else:
            print(f"  [WARN] No translation for [{i}]: {key[:50]!r}")
            cache[key] = key


# ─── Extraction (fixed) ───────────────────────────────────────────────────────

def extract_double_quoted(content, start):
    """Extract full double-quoted YAML scalar."""
    i = start + 1
    while i < len(content):
        if content[i] == '\\':
            i += 2
        elif content[i] == '"':
            return content[start:i+1], i + 1
        else:
            i += 1
    return content[start:], len(content)


def find_all_strings(content):
    """
    Find all m_Untranslated values, properly handling multiline unquoted scalars.
    Returns list of (value_start, value_end, raw_value).
    """
    results = []
    lines = content.split('\n')

    pos = 0  # current position in content
    for line_idx, line in enumerate(lines):
        # Find m_Untranslated: in this line
        key_in_line = line.find('m_Untranslated: ')
        if key_in_line == -1:
            pos += len(line) + 1  # +1 for \n
            continue

        key_indent = len(line) - len(line.lstrip())
        val_offset_in_line = key_in_line + len('m_Untranslated: ')
        val_in_line = line[val_offset_in_line:]
        val_stripped = val_in_line.rstrip()

        val_start = pos + val_offset_in_line

        if not val_stripped:
            # Empty value
            pos += len(line) + 1
            continue

        if val_stripped.startswith('"'):
            # Double-quoted — use proper extraction from full content
            raw, val_end = extract_double_quoted(content, val_start)
            results.append((val_start, val_end, raw))

        else:
            # Unquoted — may span multiple lines
            # Collect current line's value
            full_val = val_stripped
            val_end = pos + val_offset_in_line + len(val_stripped)

            # Check continuation lines
            j = line_idx + 1
            while j < len(lines):
                next_line = lines[j]
                next_stripped = next_line.lstrip()
                if not next_stripped:
                    break  # blank line = end
                next_indent = len(next_line) - len(next_stripped)
                # True continuation: more indented AND not a YAML key (no ': ')
                if next_indent > key_indent and ': ' not in next_stripped:
                    full_val += ' ' + next_stripped.rstrip()
                    # advance val_end past this continuation line
                    # val_end was at end of prev line; skip \n + indent + content
                    val_end += 1 + len(next_line.rstrip())  # conservative
                    j += 1
                else:
                    break

            if full_val:
                results.append((val_start, val_end, full_val))

        pos += len(line) + 1

    return results


def find_legacy_fields(content):
    results = []
    for field in ('m_NextButton', 'm_DoneButton'):
        for m in re.finditer(rf'{field}: (.*?)(?=\n)', content):
            val = m.group(1).rstrip()
            if val:
                results.append((m.start(1), m.end(1), val))
    return results


# ─── Damaged String Detection ─────────────────────────────────────────────────

def find_damaged_strings(content):
    """
    Find multiline unquoted strings where first line may be partially translated
    but continuation is still English. Returns same format as find_all_strings.
    """
    # We use find_all_strings which now handles multiline properly.
    # Damaged strings will appear as mixed-language content.
    return find_all_strings(content)


# ─── File Patching ────────────────────────────────────────────────────────────

def patch_file(filepath, cache):
    """Apply cached translations. Returns True if file changed."""
    with open(filepath, encoding='utf-8') as f:
        content = f.read()

    all_strings = find_all_strings(content)
    legacy = find_legacy_fields(content)

    replacements = {}
    for start, end, raw in all_strings:
        if raw in cache and cache[raw] != raw:
            replacements[(start, end)] = cache[raw]

    for start, end, raw in legacy:
        if raw in cache and cache[raw] != raw:
            replacements[(start, end)] = cache[raw]

    if not replacements:
        return False

    # Apply in reverse order
    new_content = content
    for (start, end) in sorted(replacements.keys(), reverse=True):
        new_content = new_content[:start] + replacements[(start, end)] + new_content[end:]

    if new_content != content:
        if not DRY_RUN:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(new_content)
        return True
    return False


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    print("=== Unity Tutorial French Translation (Repair + Complete) ===\n")

    cache = load_cache()
    print(f"Cache: {len(cache)} translations loaded.\n")

    # ── Step 1: Collect ALL strings (with multiline fix) ──
    print("Scanning files for all strings (including multiline)...")
    all_unique = {}  # raw → True

    for root, dirs, files in os.walk(TUTORIALS_DIR):
        dirs[:] = [d for d in dirs if d != 'Media']
        for fname in sorted(files):
            if not fname.endswith('.asset'):
                continue
            fp = os.path.join(root, fname)
            with open(fp, encoding='utf-8') as f:
                content = f.read()
            for _, _, raw in find_all_strings(content):
                all_unique[raw] = True
            for _, _, raw in find_legacy_fields(content):
                all_unique[raw] = True

    unique_raws = list(all_unique.keys())
    print(f"Found {len(unique_raws)} unique strings.\n")

    # ── Step 2: Translate missing strings ──
    to_translate = [
        raw for raw in unique_raws
        if raw not in cache
        and raw.strip()
        and not re.match(r'^https?://', raw)
        and not re.match(r'^{', raw)
    ]

    print(f"Strings needing translation: {len(to_translate)}")

    if to_translate and not DRY_RUN:
        total_batches = (len(to_translate) + BATCH_SIZE - 1) // BATCH_SIZE
        for bn in range(total_batches):
            batch_raws = to_translate[bn*BATCH_SIZE:(bn+1)*BATCH_SIZE]
            items = [(raw, raw) for raw in batch_raws]  # key == value (English text)
            print(f"  Batch {bn+1}/{total_batches} ({len(items)} strings)...")
            translate_strings(items, cache)
            save_cache(cache)
        print(f"  Done. Cache now has {len(cache)} translations.\n")
    elif DRY_RUN:
        print("  [DRY RUN — skipping API calls]\n")
    else:
        print("  Nothing to translate.\n")

    # ── Step 3: Apply translations to all files ──
    print("Applying translations to files...")
    changed = 0
    total = 0

    for root, dirs, files in os.walk(TUTORIALS_DIR):
        dirs[:] = [d for d in dirs if d != 'Media']
        for fname in sorted(files):
            if not fname.endswith('.asset'):
                continue
            fp = os.path.join(root, fname)
            total += 1
            if patch_file(fp, cache):
                rel = os.path.relpath(fp, TUTORIALS_DIR)
                print(f"  ✓  {rel}")
                changed += 1

    mode = "[DRY RUN] " if DRY_RUN else ""
    print(f"\n{mode}{total} files processed: {changed} updated.")


if __name__ == '__main__':
    main()
