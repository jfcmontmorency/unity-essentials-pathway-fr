#!/usr/bin/env python3
"""Extract all translatable strings from Unity tutorial .asset files."""
import os
import re
import json

TUTORIALS_DIR = "Assets/_Unity Essentials/Tutorials"

# Regex patterns to find translatable fields
PATTERNS = [
    # m_Untranslated fields (Title, Text, NextButton, DoneButton, etc.)
    (r'(  Title:\n    m_Untranslated: )(.*?)(\n)', 'title'),
    (r'(      Title:\n        m_Untranslated: )(.*?)(\n)', 'paragraph_title'),
    (r'(      Text:\n        m_Untranslated: )(.*?)(\n)', 'text_inline'),
    (r'(  NextButton:\n    m_Untranslated: )(.*?)(\n)', 'next_button'),
    (r'(  DoneButton:\n    m_Untranslated: )(.*?)(\n)', 'done_button'),
    (r'(  m_WindowTitle:\n    m_Untranslated: )(.*?)(\n)', 'window_title'),
    (r'(  m_Title:\n    m_Untranslated: )(.*?)(\n)', 'page_title'),
    (r'(  m_NextButton: )(.*?)(\n)', 'next_button_legacy'),
    (r'(  m_DoneButton: )(.*?)(\n)', 'done_button_legacy'),
]

# Multiline text pattern (indented with spaces, quoted)
MULTILINE_PATTERN = re.compile(
    r'(        m_Untranslated: )(\"(?:[^\"\\]|\\.)*\")',
    re.DOTALL
)

# Description/title in welcome page
WELCOME_PATTERNS = [
    r'(  m_Description:\n    m_Untranslated: )(\"(?:[^\"\\]|\\.)*\")',
]

def extract_strings(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    strings = {}

    # Find all m_Untranslated occurrences with their context
    # Use a comprehensive pattern that handles both single-line and multiline values
    pattern = re.compile(r'm_Untranslated: (.*?)(?=\n\s+\S|\n\s*\n|\Z)', re.DOTALL)

    for match in pattern.finditer(content):
        value = match.group(1).strip()
        if value and value != '""':
            strings[match.start()] = {
                'original': value,
                'position': match.start(),
                'full_match': match.group(0)
            }

    return strings, content

def main():
    all_strings = {}
    file_map = {}

    for root, dirs, files in os.walk(TUTORIALS_DIR):
        for filename in sorted(files):
            if filename.endswith('.asset') and not any(x in root for x in ['Media']):
                filepath = os.path.join(root, filename)
                strings, _ = extract_strings(filepath)
                if strings:
                    rel_path = os.path.relpath(filepath, TUTORIALS_DIR)
                    file_map[rel_path] = []
                    for pos, data in strings.items():
                        key = data['original']
                        if key not in all_strings:
                            all_strings[key] = {
                                'original': key,
                                'translation': '',
                                'files': []
                            }
                        if rel_path not in all_strings[key]['files']:
                            all_strings[key]['files'].append(rel_path)
                        file_map[rel_path].append(key)

    # Save unique strings for translation
    unique_strings = list(all_strings.values())
    print(f"Found {len(unique_strings)} unique strings across {len(file_map)} files")

    with open('strings_to_translate.json', 'w', encoding='utf-8') as f:
        json.dump(unique_strings, f, ensure_ascii=False, indent=2)

    with open('file_map.json', 'w', encoding='utf-8') as f:
        json.dump(file_map, f, ensure_ascii=False, indent=2)

    print("Saved strings_to_translate.json and file_map.json")

if __name__ == '__main__':
    main()
