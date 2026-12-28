"""Check case alignment and reconcile counters before publishing synthetic results."""
import json
import re
from collections import Counter
from pathlib import Path

from .batch4 import TEXT, VOICE, FINAL
from .independent.acceptance import CASES


def load(name):
    return [json.loads(line) for line in Path('runs', 'b4-' + name).read_text().splitlines()]


def checked(name, cases, legacy=False):
    *rows, summary = load(name)
    counts = Counter()
    for index, (row, case) in enumerate(zip(rows, cases, strict=True), 1):
        stats = row if legacy else row['stats']
        if row['case' if legacy else 'id'] != index or stats['fields'] != len(case['fields']):
            raise ValueError(f'{name} case {index} misaligned')
        if 'voice' not in name and not legacy and row['note'] != case['note']:
            raise ValueError('Wrong transcript')
        if stats.get('correct', 0) + len(row['misses']) != stats['fields']:
            raise ValueError('Inconsistent misses')
        counts.update({k: v for k, v in stats.items() if type(v) is int and k != 'case'})
    if any(summary.get(k, 0) != v for k, v in counts.items()) or counts['notes'] != len(cases):
        raise ValueError(f'{name} totals inconsistent')
    return dict(summary=summary, exceptions=[
        dict(case=i, misses=row['misses'], stats=row.get('stats', row))
        for i, row in enumerate(rows, 1) if not row.get('stats', row)['exact']])


def words(text):
    return re.findall(r'\w+', text.casefold())


def main():
    results = {name: checked(name, cases) for name, cases in [
        ('before', TEXT), ('voice', VOICE), ('after-text', TEXT),
        ('after-voice', VOICE), ('after-final', FINAL), ('wait', FINAL)]}
    results['legacy'] = checked('legacy', CASES, legacy=True)
    results['recheck'] = checked('recheck', CASES, legacy=True)
    results['speech'] = []
    for case, before, after in zip(VOICE, load('voice')[:-1], load('after-voice')[:-1], strict=True):
        if before['note'] != after['note']:
            raise ValueError('Different speech inputs')
        results['speech'].append(dict(reference=case['note'], heard=before['note'],
                                      same_words=words(case['note']) == words(before['note'])))
    for name in ('images', 'after-images'):
        rows = load(name)
        if [row['kind'] for row in rows] != ['card', 'chat']:
            raise ValueError('Missing image')
        results[name] = rows
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
