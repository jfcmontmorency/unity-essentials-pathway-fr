#!/usr/bin/env python3
"""
Scan all .asset files for YAML corruption introduced by translation, and fix them.

Two corruption patterns:
  A) Claude meta-commentary injected (bare --- lines, "corrections applied:" text)
  B) Apostrophe in single-quoted YAML string breaks parser
     e.g.  m_Untranslated: 'D'autres choses'  →  invalid YAML
"""
import os
import re
import sys

TUTORIALS_DIR = "Assets/_Unity Essentials/Tutorials"
DRY_RUN = '--dry-run' in sys.argv

def fix_single_quoted_apostrophes(content):
    """
    Find m_Untranslated values wrapped in single-quotes that contain unescaped '.
    Convert them to double-quoted strings.
    """
    # Match:  m_Untranslated: '...'   (may span multiple lines technically,
    # but the broken ones are all single-line)
    # We look for lines where the value starts with ' and ends with '
    # but the interior ' count is odd (meaning an unescaped one exists).

    lines = content.split('\n')
    changed = False
    for i, line in enumerate(lines):
        m = re.match(r"^(\s*m_Untranslated: )'(.*)'(\s*)$", line)
        if not m:
            continue
        indent, val, trail = m.group(1), m.group(2), m.group(3)
        # In YAML single-quoted strings, '' is an escaped '.
        # If we see an odd number of bare ' chars, the string is malformed.
        # Simple heuristic: if val contains a ' that isn't doubled, it's broken.
        # Try re-parsing: strip doubled quotes and count remaining single quotes.
        stripped = val.replace("''", "")
        if "'" not in stripped:
            continue  # fine

        # Broken: convert to double-quoted string.
        # Escape any " inside, preserve everything else.
        double_quoted = val.replace('"', '\\"')
        new_line = f'{indent}"{double_quoted}"{trail}'
        lines[i] = new_line
        print(f"  [FIX-QUOTE] line {i+1}: {line.strip()[:80]!r}")
        print(f"           → {new_line.strip()[:80]!r}")
        changed = True

    return '\n'.join(lines), changed


def fix_commentary_blocks(content):
    """
    Remove Claude meta-commentary that was injected into the YAML.
    Patterns:
      - Bare '---' lines (not the YAML header '--- !u!...')
      - Lines starting with 'Two corrections', 'Three corrections', 'One correction'
      - Lines starting with '- **[' (markdown list items from Claude)
      - Orphan correction prose between valid YAML blocks
    Strategy: remove any contiguous block of non-YAML lines that appear between
    a valid YAML value line and the next valid YAML key line.
    """
    lines = content.split('\n')

    def is_yaml_line(line):
        """True if line looks like valid YAML content (key, list item, blank, header)."""
        s = line.strip()
        if not s:
            return True  # blank lines are fine in YAML
        if s.startswith('%'):
            return True  # YAML directive
        if re.match(r'^--- !u!', line):
            return True  # Unity YAML document header
        if re.match(r'^\s*\w.*:', line):
            return True  # YAML key: value
        if re.match(r'^\s*- ', line):
            # Could be a YAML list item OR markdown list
            # YAML list items after known YAML keys are fine;
            # markdown '- **[' is not YAML
            if re.match(r'^\s*- \*\*\[', line):
                return False
            return True
        if re.match(r'^\s*"', line):
            return True  # continuation of double-quoted string
        if re.match(r"^\s*'", line):
            return True  # continuation of single-quoted string
        return False

    def is_commentary(line):
        s = line.strip()
        if s == '---':
            return True
        if re.match(r'^(One|Two|Three|Four|Five) correction', s, re.I):
            return True
        if re.match(r'^- \*\*\[', s):
            return True
        return False

    # Find and remove commentary lines (and surrounding blank lines)
    new_lines = []
    i = 0
    removed_any = False
    while i < len(lines):
        line = lines[i]
        if is_commentary(line):
            print(f"  [FIX-COMMENT] removing line {i+1}: {line.strip()[:80]!r}")
            removed_any = True
            i += 1
            continue
        new_lines.append(line)
        i += 1

    if not removed_any:
        return content, False

    # Clean up extra blank lines that may have been left behind
    # (max 1 consecutive blank line inside content)
    cleaned = []
    prev_blank = False
    for line in new_lines:
        if line.strip() == '':
            if prev_blank:
                continue  # skip extra blank
            prev_blank = True
        else:
            prev_blank = False
        cleaned.append(line)

    # Remove trailing blank lines before the next YAML key
    # (blank lines between a value and the next field key)
    return '\n'.join(cleaned), True


def process_file(filepath):
    with open(filepath, encoding='utf-8') as f:
        content = f.read()

    original = content

    content, c1 = fix_commentary_blocks(content)
    content, c2 = fix_single_quoted_apostrophes(content)

    if content != original:
        rel = os.path.relpath(filepath, TUTORIALS_DIR)
        print(f"  ✓  {rel}")
        if not DRY_RUN:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
        return True
    return False


def main():
    print("=== YAML Corruption Fixer ===\n")
    if DRY_RUN:
        print("[DRY RUN]\n")

    fixed = 0
    total = 0
    for root, dirs, files in os.walk(TUTORIALS_DIR):
        dirs[:] = [d for d in dirs if d != 'Media']
        for fname in sorted(files):
            if not fname.endswith('.asset'):
                continue
            fp = os.path.join(root, fname)
            total += 1
            if process_file(fp):
                fixed += 1

    print(f"\n{total} files scanned, {fixed} fixed.")


if __name__ == '__main__':
    main()
