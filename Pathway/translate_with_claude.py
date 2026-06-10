#!/usr/bin/env python3
"""
Translate Unity tutorial .asset files to French using Claude CLI.

Usage:
    python3 translate_with_claude.py [--dry-run] [--limit N]

Steps:
    1. Extract all unique English strings from .asset files
    2. Translate them in batches using the Claude CLI
    3. Apply translations back to the files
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
BATCH_SIZE = 15  # strings per Claude call

DRY_RUN = '--dry-run' in sys.argv
LIMIT = None
for i, a in enumerate(sys.argv):
    if a == '--limit' and i + 1 < len(sys.argv):
        LIMIT = int(sys.argv[i + 1])


# ─── String Extraction ────────────────────────────────────────────────────────

def extract_double_quoted(content, start):
    """Extract a YAML double-quoted string. Returns (raw_with_quotes, end_pos)."""
    i = start + 1
    while i < len(content):
        if content[i] == '\\':
            i += 2
        elif content[i] == '"':
            return content[start:i+1], i + 1
        else:
            i += 1
    return content[start:], len(content)


def find_all_untranslated(content):
    """Return list of (value_start, value_end, raw_value) for all m_Untranslated fields."""
    results = []
    for m in re.finditer(r'm_Untranslated: ', content):
        vs = m.end()
        if vs >= len(content):
            continue
        ch = content[vs]
        if ch == '"':
            raw, ve = extract_double_quoted(content, vs)
            results.append((vs, ve, raw))
        elif ch in ('\n', '\r'):
            pass  # empty
        else:
            ve = content.find('\n', vs)
            if ve == -1:
                ve = len(content)
            raw = content[vs:ve].rstrip()
            if raw:
                results.append((vs, vs + len(raw), raw))
    return results


def find_legacy_fields(content):
    """Return (start, end, raw) for m_NextButton / m_DoneButton fields."""
    results = []
    for field in ('m_NextButton', 'm_DoneButton'):
        for m in re.finditer(rf'{field}: (.*?)(?=\n)', content):
            val = m.group(1).rstrip()
            if val:
                results.append((m.start(1), m.end(1), val))
    return results


def collect_all_strings():
    """Walk TUTORIALS_DIR and collect all unique raw strings."""
    unique = {}  # raw → list of (filepath, start, end)

    for root, dirs, files in os.walk(TUTORIALS_DIR):
        dirs[:] = [d for d in dirs if d != 'Media']
        for fname in sorted(files):
            if not fname.endswith('.asset'):
                continue
            fp = os.path.join(root, fname)
            with open(fp, encoding='utf-8') as f:
                content = f.read()
            for start, end, raw in find_all_untranslated(content):
                unique.setdefault(raw, []).append((fp, start, end))
            for start, end, raw in find_legacy_fields(content):
                unique.setdefault(raw, []).append((fp, start, end, 'legacy'))

    return unique  # raw_string → list of occurrences


# ─── Translation via Claude CLI ──────────────────────────────────────────────

TRANSLATION_RULES = """You are a professional Unity tutorial translator (English → French).
Rules:
1. Translate the text naturally into French.
2. Keep Unity Editor UI names EXACTLY in English (Scene view, Hierarchy window, Inspector, Project window, Game view, Play mode, Flythrough mode, GameObject, Transform, Rigidbody, Collider, Prefab, Material, Sprite Editor, Package Manager, Build Profiles, Player Settings, Physics Material, Audio Source, etc.).
3. Translate navigation buttons: Next → Suivant, Done → Terminé, Close → Fermer.
4. Preserve ALL HTML tags (<b>, </b>, <a href="...">, etc.) exactly.
5. Preserve ALL escape sequences (\\n, \\u2019, \\u2014, etc.) exactly.
6. Preserve YAML string delimiters: if input starts with " return result starting with ".
7. Keep file/asset names and code identifiers in English (PlayerController, OnTriggerEnter, 1_Playground_Navigation_Scene, etc.).
8. Keep programming keywords in English (C#, Update, Start, Destroy, Instantiate, etc.).
"""


def translate_batch(batch_items, cache):
    """Translate a list of (local_index, raw_string) pairs. Returns updated cache."""
    to_translate = [(i, raw) for i, raw in batch_items if raw not in cache]
    if not to_translate:
        return

    numbered = '\n'.join(f'[{i}] {raw}' for i, raw in to_translate)
    prompt = f"""{TRANSLATION_RULES}

Translate the following Unity tutorial strings from English to French.
Each string is prefixed with a number [N]. Respond with EXACTLY the same format: [N] <French translation>.
One line per string. Do not add explanations or extra lines.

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
    except subprocess.TimeoutExpired:
        print("  [TIMEOUT]")
        return
    except Exception as e:
        print(f"  [ERROR] {e}")
        return

    # Parse numbered response
    for i, raw in to_translate:
        pattern = re.compile(rf'^\[{i}\] (.*?)(?=^\[|\Z)', re.MULTILINE | re.DOTALL)
        m = pattern.search(response)
        if m:
            translated = m.group(1).strip()
            cache[raw] = translated
        else:
            print(f"  [WARN] No match for [{i}]: {raw[:50]!r}")
            cache[raw] = raw  # keep original


# ─── File Patching ────────────────────────────────────────────────────────────

def patch_file(filepath, cache):
    """Apply cached translations to a single .asset file. Returns True if changed."""
    with open(filepath, encoding='utf-8') as f:
        content = f.read()

    occurrences = find_all_untranslated(content)
    legacy = find_legacy_fields(content)

    # Build replacement map: {(start, end): new_value}
    replacements = {}
    for start, end, raw in occurrences:
        if raw in cache and cache[raw] != raw:
            replacements[(start, end)] = cache[raw]

    for start, end, raw in legacy:
        if raw in cache and cache[raw] != raw:
            replacements[(start, end)] = cache[raw]

    if not replacements:
        return False

    # Apply replacements in reverse order to preserve positions
    segments = []
    prev_end = 0
    for (start, end) in sorted(replacements.keys()):
        segments.append(content[prev_end:start])
        segments.append(replacements[(start, end)])
        prev_end = end
    segments.append(content[prev_end:])

    new_content = ''.join(segments)
    if new_content != content:
        if not DRY_RUN:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(new_content)
        return True
    return False


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    print("=== Unity Tutorial French Translation ===\n")

    # Load cache
    cache = {}
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, encoding='utf-8') as f:
            cache = json.load(f)
        print(f"Loaded {len(cache)} cached translations.\n")

    # Collect strings
    print("Collecting strings...")
    all_strings = collect_all_strings()
    unique_raws = list(all_strings.keys())
    print(f"Found {len(unique_raws)} unique strings.\n")

    # Filter strings that need translation
    to_translate_raws = [
        raw for raw in unique_raws
        if raw not in cache
        and raw.strip()  # not empty
        and not re.match(r'^https?://', raw)  # not URLs
        and not re.match(r'^{', raw)  # not YAML objects
    ]

    if LIMIT:
        to_translate_raws = to_translate_raws[:LIMIT]

    print(f"Strings to translate: {len(to_translate_raws)}")
    print(f"Already cached: {len(unique_raws) - len(to_translate_raws)}\n")

    if to_translate_raws and not DRY_RUN:
        # Translate in batches
        total_batches = (len(to_translate_raws) + BATCH_SIZE - 1) // BATCH_SIZE
        for batch_num in range(total_batches):
            batch_raws = to_translate_raws[batch_num*BATCH_SIZE:(batch_num+1)*BATCH_SIZE]
            batch = [(j, raw) for j, raw in enumerate(batch_raws)]
            print(f"Batch {batch_num+1}/{total_batches}: translating {len(batch)} strings...")
            translate_batch(batch, cache)

            # Save cache after each batch
            with open(CACHE_FILE, 'w', encoding='utf-8') as f:
                json.dump(cache, f, ensure_ascii=False, indent=2)
            print(f"  → Cache saved ({len(cache)} total translations)")
            time.sleep(0.5)  # brief pause between batches

        print(f"\nTranslation complete. {len(cache)} strings in cache.\n")

    # Apply translations to files
    print("Applying translations to files...")
    changed_count = 0
    total_count = 0

    for root, dirs, files in os.walk(TUTORIALS_DIR):
        dirs[:] = [d for d in dirs if d != 'Media']
        for fname in sorted(files):
            if not fname.endswith('.asset'):
                continue
            fp = os.path.join(root, fname)
            total_count += 1
            if patch_file(fp, cache):
                rel = os.path.relpath(fp, TUTORIALS_DIR)
                print(f"  ✓  {rel}")
                changed_count += 1

    mode = "[DRY RUN] " if DRY_RUN else ""
    print(f"\n{mode}{total_count} files processed: {changed_count} translated.")


if __name__ == '__main__':
    main()
