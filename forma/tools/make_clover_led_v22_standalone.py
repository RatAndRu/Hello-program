#!/usr/bin/env python3
"""Make standalone V22 scenes by omitting externally imported electronics previews.

No substitute electronics or clearance assertions are introduced. Printed solids
are retained verbatim. Original reference scenes remain available separately.
"""
from pathlib import Path
import re

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


def standalone(text: str) -> str:
    start = text.index('электроника_STL = import ')
    end = text.index('крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]', start)
    removed = text[start:end]
    names = set(re.findall(r'^([^\s=]+)\s*=', removed, flags=re.MULTILINE))
    text = text[:start] + text[end:]
    # Plate scenes explicitly hide electronics previews after the assembly.
    lines = []
    for line in text.splitlines():
        if line.startswith('hide ') and line[5:].strip() in names:
            continue
        lines.append(line)
    text = '\n'.join(lines) + '\n'
    # A stale reference outside the removed preview block must not go unnoticed.
    for name in names:
        if re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', text):
            raise ValueError(f'Unexpected surviving reference to preview object: {name}')
    if re.search(r'\b(import|include)\b', '\n'.join(l for l in lines if not l.startswith('#'))):
        raise ValueError('Standalone scenario still has an external dependency')
    return ('# АВТОНОМНАЯ V22: внешние STL не нужны.\n'
            '# Демонстрационные макеты электроники исключены; печатные детали НЕ изменены.\n'
            '# Сборка сценария не подтверждает механическую работоспособность.\n' + text)


def main():
    for tag in ('center', 'side'):
        for suffix in ('', '_parts'):
            src = EXAMPLES / f'clover_keychain_led_v22_{tag}{suffix}.forma'
            out = src.with_name(src.stem + '_standalone.forma')
            out.write_text(standalone(src.read_text(encoding='utf-8')), encoding='utf-8')
            print(out)


if __name__ == '__main__':
    main()
