#!/usr/bin/env python3
"""Extract ALL translatable strings from Unity .asset files, handling multiline YAML properly."""
import os
import re
import json

TUTORIALS_DIR = "Assets/_Unity Essentials/Tutorials"


def extract_double_quoted(content, start):
    """Extract a double-quoted YAML string starting at content[start] (which must be '"').
    Returns (raw_string_with_quotes, end_index_exclusive)."""
    assert content[start] == '"', f"Expected '\"' at {start}, got {content[start]!r}"
    i = start + 1
    while i < len(content):
        c = content[i]
        if c == '\\':
            i += 2  # skip escaped character
        elif c == '"':
            return content[start:i+1], i + 1
        else:
            i += 1
    return content[start:], len(content)  # unterminated


def parse_yaml_double_quoted_value(raw):
    """Parse a YAML double-quoted scalar (with line-folding) to get the actual string value."""
    # Remove surrounding quotes
    inner = raw[1:-1]
    # In YAML flow scalars, a newline preceded by non-space content is replaced by a space
    # We collapse the line continuation: \n + optional spaces → space
    result = re.sub(r'\n[ \t]+', ' ', inner)
    return result


def find_all_untranslated(content):
    """Find all m_Untranslated values in a Unity YAML asset file.
    Returns list of (start_of_value, end_of_value, raw_value)."""
    results = []
    pattern = re.compile(r'm_Untranslated: ')

    for m in pattern.finditer(content):
        val_start = m.end()
        if val_start >= len(content):
            continue

        ch = content[val_start]

        if ch == '"':
            # Double-quoted string (possibly multiline)
            raw, val_end = extract_double_quoted(content, val_start)
            results.append((val_start, val_end, raw))

        elif ch == "'":
            # Single-quoted string (Unity sometimes uses these)
            end = content.find("'", val_start + 1)
            if end == -1:
                end = content.find('\n', val_start)
            else:
                end += 1
            raw = content[val_start:end]
            results.append((val_start, end, raw))

        elif ch == '\n' or ch == '\r':
            # Empty value
            pass

        else:
            # Unquoted single-line value
            end = content.find('\n', val_start)
            if end == -1:
                end = len(content)
            raw = content[val_start:end].rstrip()
            if raw:
                results.append((val_start, val_start + len(raw), raw))

    return results


def extract_legacy_fields(content):
    """Extract m_NextButton and m_DoneButton values (not m_Untranslated)."""
    results = []
    for field in ['m_NextButton', 'm_DoneButton']:
        pattern = re.compile(rf'{field}: (.*?)(?=\n)')
        for m in pattern.finditer(content):
            val = m.group(1).rstrip()
            if val:
                results.append((m.start(1), m.end(1), val))
    return results


def main():
    unique_strings = {}
    all_file_data = {}

    for root, dirs, files in os.walk(TUTORIALS_DIR):
        dirs[:] = [d for d in dirs if d != 'Media']
        for filename in sorted(files):
            if not filename.endswith('.asset'):
                continue
            filepath = os.path.join(root, filename)
            rel = os.path.relpath(filepath, TUTORIALS_DIR)

            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            file_strings = []
            for start, end, raw in find_all_untranslated(content):
                if raw not in unique_strings:
                    unique_strings[raw] = {
                        'raw': raw,
                        'human_readable': parse_yaml_double_quoted_value(raw) if raw.startswith('"') else raw,
                        'files': []
                    }
                if rel not in unique_strings[raw]['files']:
                    unique_strings[raw]['files'].append(rel)
                file_strings.append({'raw': raw, 'start': start, 'end': end})

            # Also legacy fields
            for start, end, raw in extract_legacy_fields(content):
                if raw not in unique_strings:
                    unique_strings[raw] = {'raw': raw, 'human_readable': raw, 'files': []}
                if rel not in unique_strings[raw]['files']:
                    unique_strings[raw]['files'].append(rel)
                file_strings.append({'raw': raw, 'start': start, 'end': end, 'legacy': True})

            if file_strings:
                all_file_data[rel] = file_strings

    all_strings = list(unique_strings.values())
    print(f"Found {len(all_strings)} unique strings across {len(all_file_data)} files")

    # Save to JSON for review
    with open('all_strings_full.json', 'w', encoding='utf-8') as f:
        json.dump(all_strings, f, ensure_ascii=False, indent=2)

    # Print human-readable version
    print("\n=== ALL STRINGS ===\n")
    for i, s in enumerate(all_strings):
        print(f"--- {i} ---")
        print("RAW:", repr(s['raw']))
        print("TEXT:", s['human_readable'][:200])
        print()


if __name__ == '__main__':
    main()
