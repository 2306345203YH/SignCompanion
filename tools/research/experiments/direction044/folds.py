"""Use the frozen trainer and the original camera replay's BLAS import order in a clean process."""
from hashlib import sha256
from pathlib import Path
import json,sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
W=ROOT/'.work/direction044'
sys.path.insert(0,str(HERE.parent/'capture'))
from compare import build

if __name__=='__main__':
    W.mkdir(exist_ok=True)
    expected=json.loads((HERE.parent/'sequence042/summary043.json').read_bytes())['folds']
    with TemporaryDirectory(dir=W) as temp:
        folder=Path(temp)/'folds'
        folder.mkdir()
        build(ROOT/'.work/before_044',folder)
        assert [sha256((folder/f'fold{p}.bytes').read_bytes()).hexdigest() for p in range(1,9)]==expected
        (W/'camera').mkdir(exist_ok=True)
        folder.rename(W/'camera/folds')

