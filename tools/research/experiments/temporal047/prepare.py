"""Rebuild the pre-TCN folds and feature table for the temporal experiment."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
import json
import os
import sys

# Match the archived 0.4.5 linear solve before NumPy loads OpenBLAS.
os.environ['OPENBLAS_NUM_THREADS'] = '2'
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import train_recognizer as tr


def prepare(folder):
    run(['dotnet', 'build', tr.HERE/'Replay.csproj', '-c', 'Release', '--nologo'], check=True)
    expected = json.loads((HERE.parent/'robust/develop045.json').read_bytes())['045']['folds']
    base = '5a13c8fba369684e388bf40d84da80d93da15d2d36c322d7a164411a8b79e0f4'
    people = list(range(1, 9))
    scale = np.load(tr.HERE/'feature_scales.npy').ravel()
    x, y, who, dist = tr.table(people, scale)
    assert len(x) == 4106 and len(expected) == len(people)
    (folder/'combined').mkdir(parents=True, exist_ok=True)
    for fold, digest in enumerate([base, *expected]):
        keep = np.flatnonzero(who != fold)
        path = folder/'combined'/f'fold{fold}.bytes'
        tr.save_model(x[keep], y[keep], path, dist[np.ix_(keep, keep)], scale,
                      signers=[p for p in people if p != fold])
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected base model in fold {fold}')
    np.savez(folder/'table.npz', x=x, y=y, p=who)


if __name__ == '__main__':
    prepare(tr.WORK/'fit045')
