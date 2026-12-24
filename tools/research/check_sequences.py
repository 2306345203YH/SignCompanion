"""Check the upstream gesture example against the workspace lexicon. No Unity asset export."""
from pathlib import Path
from urllib.request import urlopen
import json
import hashlib
import numpy as np
import sys

HERE = Path(__file__).resolve().parent
UPSTREAM = 'https://raw.githubusercontent.com/wuli-git/gesture_languish_recognize/b3c5a4d8b1a02b55ed6890d9e2512ca8e2c9d13d/'
MODEL_DIR = 'model/dynamic_gesture_classifier/'

def fetch(name):
    source = name if name == 'LICENSE' else MODEL_DIR + 'dynamic_gesture_' + name
    path = HERE / 'wuli' / Path(source).name
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        with urlopen(UPSTREAM + source, timeout=45) as src:
            data = src.read()
        path.write_bytes(data)
    print(path.name, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest())
    return path

if __name__ == '__main__':
    fetch('LICENSE')
    labels = fetch('label.csv').read_text(encoding='utf-8-sig').splitlines()
    values = np.loadtxt(fetch('dataset.csv'), delimiter=',', encoding='utf-8-sig')
    terms = {e['term'] for e in json.loads((HERE.parents[1]/'content/sign_catalog_300.json').read_text(encoding='utf-8'))['records']}
    print(values.shape, np.unique(values[:, 0], return_counts=True))
    sequences = values[:, 1:].reshape(-1, 30, 2, 21, 3)
    print('Wrist x,y,z range', sequences[:, :, :, 0].min(), sequences[:, :, :, 0].max())
    print('Fraction repeated:', 1 - len(np.unique(values[:, 1:], axis=0)) / len(values))
    print('Catalog intersection', [label for label in labels if label in terms])
    for i in np.unique(values[:, 0]).astype(int):
        label = labels[i]
        samples = sequences[values[:, 0] == i]
        print(label, len(samples), 'hand visibility', (np.abs(samples).max(axis=(-1, -2)) > 0).mean(axis=(0, 1)))
    sys.path.insert(0, str(HERE / '.dependencies'))
    from ai_edge_litert.interpreter import Interpreter
    model = Interpreter(model_path=str(fetch('classifier.tflite')))
    model.allocate_tensors()
    input_tensor = model.get_input_details()[0]
    output_tensor = model.get_output_details()[0]
    print('Tensors:', input_tensor['shape'], output_tensor['shape'])
    def predict(t):
        model.set_tensor(input_tensor['index'], t.astype(np.float32))
        model.invoke()
        return model.get_tensor(output_tensor['index'])[0]
    x = sequences.reshape(-1, 1, 30, 126)
    scores = np.stack([predict(t) for t in x])
    print('Replay of upstream training data, not independent evaluation:', (scores.argmax(axis=1) == values[:, 0]).sum(), 'of', len(scores))
    empty = predict(np.zeros_like(x[0]))
    print('Empty input', labels[empty.argmax()], empty.max())
    frozen = np.stack([predict(np.repeat(t[:, 15:16, :], 30, axis=1)) for t in x])
    print('Frozen sequences with max score above 90%:', (frozen.max(axis=1) > .9).sum())
