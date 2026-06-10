#!/usr/bin/env python3
"""
Fix two remaining corruption patterns:

A) Orphaned Claude commentary (**Note:**, etc.)
B) Partial translations: French first line + blank lines + English continuation
   (stopped at blank line by old extractor)

For each partial translation, merges the French + English and re-translates to
clean French, then rewrites the file.
"""
import os
import re
import json
import subprocess
import sys

TUTORIALS_DIR = "Assets/_Unity Essentials/Tutorials"
CLAUDE_BIN = "/Users/jf/.vscode/extensions/anthropic.claude-code-2.1.168-darwin-arm64/resources/native-binary/claude"
CACHE_FILE = "translation_cache.json"
DRY_RUN = '--dry-run' in sys.argv

TRANSLATION_RULES = """You are a professional Unity tutorial translator. Translate to clean French.
Rules:
1. Output clean, natural French — fix any mixed-language fragments in the input.
2. Keep Unity Editor UI names in English: Scene view, Hierarchy window, Inspector, Project window,
   Game view, Play mode, Flythrough mode, GameObject, Transform, Rigidbody, Collider, Prefab,
   Material, Audio Source, Sprite Editor, Package Manager, Build Profiles, Player Settings, etc.
3. Translate buttons: Next → Suivant, Done → Terminé, Close → Fermer.
4. Preserve ALL HTML tags (<b>, </b>, <a href="...">, etc.) exactly.
5. Preserve \\n escape sequences exactly. Do NOT introduce \\uXXXX sequences.
6. If input starts with " return result starting with ".
   If input starts with ' return result starting with '.
7. Keep file/asset names and code identifiers in English.
8. Keep C# keywords in English (Update, Start, Destroy, Instantiate, etc.).
"""

def load_cache():
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_cache(cache):
    with open(CACHE_FILE, 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)

def translate_one(text, cache):
    if text in cache:
        return cache[text]
    prompt = f"""{TRANSLATION_RULES}

Translate this to French. Output ONLY the translation, no explanation:

{text}"""
    try:
        result = subprocess.run(
            [CLAUDE_BIN, '--print'],
            input=prompt, capture_output=True, text=True, timeout=120
        )
        translated = result.stdout.strip()
        cache[text] = translated
        save_cache(cache)
        return translated
    except Exception as e:
        print(f"  [ERROR] {e}")
        return text


def is_commentary_line(line):
    s = line.strip()
    if re.match(r'^\*\*Note:\*\*', s):
        return True
    if re.match(r'^(One|Two|Three|Four|Five) correction', s, re.I):
        return True
    if re.match(r'^- \*\*\[', s):
        return True
    if s == '---':
        return True
    return False


def is_yaml_key_line(line, indent):
    """True if this line is a YAML key at the given indent level (or less)."""
    stripped = line.rstrip()
    if not stripped.strip():
        return False
    line_indent = len(stripped) - len(stripped.lstrip())
    if line_indent > indent:
        return False
    s = stripped.strip()
    # Match YAML key patterns
    if re.match(r'^\w[\w ]*:', s):
        return True
    if re.match(r'^- m_', s):
        return True
    return False


def find_orphaned_continuations(lines):
    """
    Find blocks of lines that are orphaned continuations after an m_Untranslated value.

    Returns list of dicts:
      { 'value_line': N, 'orphan_start': M, 'orphan_end': K }
    where lines[N] is the m_Untranslated: value line,
    lines[M:K] are the orphaned continuation lines (including blank lines).
    """
    results = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # Look for m_Untranslated: with a value
        m = re.match(r'^(\s*)m_Untranslated: (.+)', line.rstrip())
        if not m:
            i += 1
            continue

        key_indent = len(m.group(1))
        value = m.group(2)

        # The value line is i. Check if next non-blank line is at deeper indent
        # and is NOT a YAML key
        j = i + 1
        # Skip blank lines
        while j < len(lines) and not lines[j].strip():
            j += 1

        if j >= len(lines):
            i += 1
            continue

        next_line = lines[j]
        next_stripped = next_line.rstrip()
        next_indent = len(next_stripped) - len(next_stripped.lstrip()) if next_stripped.strip() else 0

        # Is the next non-blank line at deeper indentation and NOT a YAML key?
        if (next_indent > key_indent and
                next_stripped.strip() and
                not re.match(r'^\s*\w[\w ]*:', next_stripped) and
                not re.match(r'^\s*- m_', next_stripped)):

            # Found potential orphaned continuation
            # Find where it ends (next YAML key at key_indent or less)
            orphan_start = i + 1  # include blank lines
            k = j
            while k < len(lines):
                kline = lines[k]
                kstripped = kline.rstrip()
                if kstripped.strip():
                    kindent = len(kstripped) - len(kstripped.lstrip())
                    if kindent <= key_indent and re.match(r'\s*\w[\w ]*:', kstripped):
                        break
                k += 1
            orphan_end = k  # exclusive

            results.append({
                'value_line': i,
                'orphan_start': orphan_start,
                'orphan_end': orphan_end,
            })
            i = orphan_end
        else:
            i += 1

    return results


def fix_file(filepath, cache):
    with open(filepath, encoding='utf-8') as f:
        lines = f.readlines()

    original_lines = lines[:]
    changed = False

    # ── Step 1: Remove commentary lines ──────────────────────────────────
    new_lines = []
    commentary_removed = 0
    for line in lines:
        if is_commentary_line(line):
            commentary_removed += 1
        else:
            new_lines.append(line)
    if commentary_removed:
        lines = new_lines
        changed = True

    # Collapse multiple consecutive blank lines into one
    collapsed = []
    prev_blank = False
    for line in lines:
        if not line.strip():
            if prev_blank:
                continue
            prev_blank = True
        else:
            prev_blank = False
        collapsed.append(line)
    if collapsed != lines:
        lines = collapsed
        changed = True

    # ── Step 2: Fix orphaned continuations ────────────────────────────────
    while True:
        orphans = find_orphaned_continuations(lines)
        if not orphans:
            break

        # Process first orphan (re-scan after each fix)
        o = orphans[0]
        vi = o['value_line']
        ostart = o['orphan_start']
        oend = o['orphan_end']

        value_line = lines[vi].rstrip()
        orphan_text = ''.join(lines[ostart:oend]).strip()

        # Build the combined text
        m = re.match(r'^(\s*m_Untranslated: )(.*)', value_line)
        if not m:
            break
        prefix = m.group(1)
        val = m.group(2).rstrip()

        # Combine: current (possibly partial French) value + orphan English
        # Strip outer YAML quotes from val for combining
        if val.startswith('"') and val.endswith('"'):
            inner = val[1:-1]
            quote = '"'
        elif val.startswith("'") and val.endswith("'"):
            inner = val[1:-1]
            quote = "'"
        else:
            inner = val
            quote = ''

        # Combine inner with orphan text
        orphan_clean = ' '.join(
            ln.strip() for ln in orphan_text.splitlines() if ln.strip()
        )
        if quote:
            combined = quote + inner + ' ' + orphan_clean + quote
        else:
            combined = inner + ' ' + orphan_clean

        rel = os.path.relpath(filepath, TUTORIALS_DIR)
        print(f"  [PARTIAL] {rel}:{vi+1}")
        print(f"    combined: {repr(combined[:80])}")

        if not DRY_RUN:
            translated = translate_one(combined, cache)
            print(f"    → {repr(translated[:80])}")

            # Replace value line and remove orphan lines
            lines[vi] = prefix + translated + '\n'
            del lines[ostart:oend]
        else:
            # In dry-run, just remove to avoid infinite loop
            del lines[ostart:oend]

        changed = True

    if changed and not DRY_RUN:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.writelines(lines)

    return changed


def main():
    print("=== Fix Partial Translations + Commentary ===\n")
    if DRY_RUN:
        print("[DRY RUN]\n")

    cache = load_cache()
    print(f"Cache: {len(cache)} entries\n")

    fixed = 0
    total = 0

    for root, dirs, files in os.walk(TUTORIALS_DIR):
        dirs[:] = [d for d in dirs if d != 'Media']
        for fname in sorted(files):
            if not fname.endswith('.asset'):
                continue
            fp = os.path.join(root, fname)
            total += 1
            if fix_file(fp, cache):
                rel = os.path.relpath(fp, TUTORIALS_DIR)
                print(f"  ✓  {rel}")
                fixed += 1

    mode = "[DRY RUN] " if DRY_RUN else ""
    print(f"\n{mode}{total} files scanned, {fixed} fixed.")


if __name__ == '__main__':
    main()
