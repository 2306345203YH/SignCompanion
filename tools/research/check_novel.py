"""Check new out-of-vocabulary signs only after freezing the model."""
from hashlib import sha256
import json
from train_recognizer import HERE, IDS, SOURCE_IDS, MODEL, clip, replay

def check(name, count, previous):
    codes = (HERE / (name+'.txt')).read_text().split()
    assert len(codes) == len(set(codes)) == count
    assert not set(codes).intersection(previous)
    keys = [(person, code) for person in (9, 10) for code in codes]
    prediction = replay([clip(p, k, 'upper_hands') for p, k in keys], MODEL)
    accepted = {}
    for (person, code), row in zip(keys, prediction, strict=True):
        if row['accepted']:
            accepted[f'{person}/{code}'] = row['top'][0].decode()
    report = dict(model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
                  total=len(keys), accepted=len(accepted), comparison=int(prediction['compare'].sum()), predictions=accepted)
    (HERE / (name+'.json')).write_text(json.dumps(report, indent=2)+'\n')
    print(report)
    previous.update(codes)


if __name__ == '__main__':
    previous = set((HERE / 'unseen.txt').read_text().split()) | SOURCE_IDS | set(IDS)
    previous.update((HERE / 'background_033.txt').read_text().split())
    check('novel_031',50,previous)
    check('blind_033',200,previous)
