"""Append one temporal verifier trained on the main model's own training rows."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import struct

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / '.work/fit047'
FOLDS = ROOT / '.work/fit045/combined'


def train(x, labels, fold):
    torch.manual_seed(10 + fold)
    conv = nn.Sequential(
        nn.Conv1d(178,128,1,bias=False), nn.BatchNorm1d(128), nn.GELU(), nn.Dropout1d(.16),
        nn.Conv1d(128,160,3,padding=1,bias=False), nn.BatchNorm1d(160), nn.GELU(), nn.Dropout1d(.16),
        nn.Conv1d(160,192,3,padding=1,bias=False), nn.BatchNorm1d(192), nn.GELU())
    net = nn.Sequential(conv, nn.AvgPool1d(4), nn.Flatten(), nn.Linear(384,238,bias=False)).cuda()
    optimizer = torch.optim.AdamW(net.parameters(), lr=.003, weight_decay=.01, fused=True)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, max_lr=.004, total_steps=600, pct_start=.1, cycle_momentum=False)
    scale = x.std((0,1)).clamp_min(.006)
    mean = x.mean((0,1))
    z = ((x - mean) / scale).clamp(-6,6)
    weight = torch.ones(238, device='cuda')
    weight[-1] = .18
    for _ in range(600):
        idx = torch.randint(len(z), [384], device='cuda')
        batch = z[idx]
        noisy = F.dropout(batch,.10) + torch.randn_like(batch[:,:1]) * .075
        optimizer.zero_grad(set_to_none=True)
        logits = net(noisy.transpose(1,2))
        loss = F.cross_entropy(logits,labels[idx],weight=weight,label_smoothing=.01)
        loss.backward()
        optimizer.step()
        schedule.step()
    net.eval()
    return net, mean, scale


def encode(net, mean, scale):
    # Fold batch normalization into each filter to simplify phone inference.
    values = [mean, scale]
    for i in (0,4,8):
        layer, norm = net[0][i:i+2]
        alpha = norm.weight / torch.sqrt(norm.running_var + norm.eps)
        values.extend((layer.weight * alpha[:,None,None], norm.bias - alpha * norm.running_mean))
    values.append(net[-1].weight)
    flat = torch.cat([a.detach().flatten() for a in values]).cpu().numpy()
    assert len(flat) == 268612 and np.isfinite(flat).all()
    return struct.pack('<4siii',b'TCN1',8,238,len(flat)) + flat.astype('<f4').tobytes()


def build(fold, table):
    original = (FOLDS / f'fold{fold}.bytes').read_bytes()
    ref = json.loads((HERE.parent/'robust/develop045.json').read_bytes())['045']
    if fold:
        assert sha256(original).hexdigest() == ref['folds'][fold-1]
    else:
        assert sha256(original).hexdigest() == '5a13c8fba369684e388bf40d84da80d93da15d2d36c322d7a164411a8b79e0f4'
    selected = table['p'] != fold
    x = table['x'][selected]
    y = np.minimum(table['y'][selected] % 1000,237)
    assert x.shape == (len(y),1424) and np.isfinite(x).all()
    assert original[980:980+1424*4] == np.load(HERE.parents[1]/'feature_scales.npy').astype('<f4').tobytes()
    source = np.frombuffer(original,'<f4',count=x.size,offset=980+1424*4)
    assert np.array_equal(source.reshape(x.shape),x)
    net, mean, scale = train(torch.as_tensor(x.reshape(-1,8,178),device='cuda'),
                             torch.as_tensor(y,device='cuda'),fold)
    block = encode(net, mean, scale)
    result = original + block
    (OUT/f'fold{fold}.bytes').write_bytes(result)
    print(fold, len(y), sha256(result).hexdigest(), sha256(block[16:]).hexdigest(),flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folds',action='store_true')
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    torch.set_num_threads(2)
    table = np.load(ROOT/'.work/fit045/table.npz')
    for fold in (range(1,9) if args.folds else [0]):
        build(fold,table)
