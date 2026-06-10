#!/usr/bin/env python3
"""Fix literal Unicode escape sequences in translation cache values."""
import json

ESCAPES = [
    ('\\u2019', '’'),  # right single quotation mark '
    ('\\u2018', '‘'),  # left single quotation mark '
    ('\\u2014', '—'),  # em dash —
    ('\\u2013', '–'),  # en dash –
    ('\\u00ab', '«'),  # «
    ('\\u00bb', '»'),  # »
    ('\\u00e9', 'é'),  # é
    ('\\u201c', '“'),  # "
    ('\\u201d', '”'),  # "
    ('\\u00a0', ' '),  # non-breaking space
    ('\\u2026', '…'),  # ellipsis …
]

cache = json.load(open('translation_cache.json', encoding='utf-8'))

fixed = 0
for k in list(cache.keys()):
    v = cache[k]
    stripped = v.strip()
    # Double-quoted YAML strings: \uXXXX is valid YAML escape — leave them alone
    if stripped.startswith('"'):
        continue
    new_v = v
    for esc, char in ESCAPES:
        new_v = new_v.replace(esc, char)
    if new_v != v:
        cache[k] = new_v
        fixed += 1

print(f'{fixed} entrees corrigees')

with open('translation_cache.json', 'w', encoding='utf-8') as f:
    json.dump(cache, f, ensure_ascii=False, indent=2)

print('Cache sauvegarde.')
