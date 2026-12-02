"""Score frozen challenge labels independently of DocuMind's parser and registry."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
rows = json.loads((root / 'observations.json').read_text(encoding='utf8'))
labels = (root / 'labels.txt').read_text(encoding='utf-8-sig').splitlines()[1:]
tp = fp = fn = correct = provenance = answered = 0
for row, label in zip(rows, labels):
    normalize = lambda items: {tuple(field.casefold() for field in triple) for triple in items}
    actual, gold = normalize(row['actual']), normalize(row['expected'])
    tp += len(actual & gold)
    fp += len(actual - gold)
    fn += len(gold - actual)
    ans = row['response']
    correct += ans['answer_status'] == row['status'] and all(
        value.casefold() in ans['answer_text'].casefold() for value in row['values'].split('+'))
    if ans['answer_status'] == 'answered':
        answered += 1
        text = label.split(';')[1]
        sentences = [s.rstrip('.') for s in text.split('. ')]
        if ' [TABLE] ' in text:
            sentences = [text.partition(' [TABLE] ')[2].replace('~', ' | ')]
        expected = {sentences[int(i) - 1] for i in row['evidence'].split('+') if i}
        sources = ans['sources']
        provenance += (bool(ans['supporting_fact_ids']) and bool(sources)
                       and all(s['filename'] == row['document'] for s in sources)
                       and {s['source_sentence'].rstrip('.') for s in sources} == expected)
print(f'{len(rows)} documents, TP={tp}, FP={fp}, FN={fn}, correct={correct}, grounded={provenance}/{answered}')
