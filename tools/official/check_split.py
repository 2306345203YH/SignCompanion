"""Replay the app's C# lookup against prior playable pairs and complete question words."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import json

ROOT = Path(__file__).resolve().parents[2]
CATALOG = 'content/sign_catalog_300.json'
EXPECTED = {
    '水笔':'水笔', '电灯':'灯', '一百':'百', '一千':'千', '多少钱':'价格',
    '疼爱':'疼爱', '药水':'药水', '热水':'热水', '热爱':'热爱', '是不是':'是不是'
}
CONTEXT = {
    '想'+term:meaning+'/'+term
    for meaning,objects in (
        ('想念','你 我 他 她 你们 他们 爸爸 妈妈 家 家人 朋友'),
        ('想要','回家 喝水 吃饭 睡觉 休息 水 咖啡 茶 牛奶'))
    for term in objects.split()
}
EXAMPLES = {
    '什么':'什么','客户':'客户','快':'快','数量':'数量',
    '客户你好':'客户/你好','数量多少':'数量/多少','你是什么':'你/是/什么','快一点':'快一点',
    **dict.fromkeys('数数 好不好 快递'.split(), '-'),
    '为什么':'为什么',
    **EXPECTED, '电灯多少钱':'灯/价格', '是否':'是不是', '二手市场':'二手市场',
    '跳蚤市场':'二手市场', '我热爱你':'我/热爱/你', '热水多少钱':'热水/价格',
    '是不是热水':'是不是/热水', '二手市场多少钱':'二手市场/价格', '一月':'一月', '十二月':'十二月',
    **dict.fromkeys('二十 二百 二千 十一 一百一 一千二 一千一百 热水笔'.split(), '-')
}
QUESTIONS = {
    '哪些':'哪些', '哪几个':'哪几个', '谁':'谁', '怎样':'怎样',
    '哪里':'哪里', '这里':'这里', '那里':'那里', '几个':'几个',
    '你是谁？':'你/是/谁', '你要哪几个':'你/要/哪几个', '你要哪些':'你/要/哪些',
    '你为什么想回家':'你/为什么/想要/回家', '现在怎样':'现在/怎样',
    **dict.fromkeys('哪 哪个 哪儿 怎么 如何 什么样 哪几个未收录'.split(), '-')
}
SENSES = {
    '想':'想', '我想':'我/想', '想 你':'想/你', '我想，你':'我/想/你',
    '我想你':'我/想念/你', '我想念你':'我/想念/你', '我想你回家':'我/想/你/回家',
    '思念':'想念', '怀念':'想念', '我思考你':'我/想/你', '想知道':'想/知道',
    '我想回家':'我/想要/回家', '想要':'想要', '我想要水':'我/想要/水',
    '我想要你':'我/想要/你', '我想喝水':'我/想要/喝水', '我想 回家':'我/想/回家',
    '我回到家':'我/回到家', '没关系':'没关系', '没有关联':'没有关联',
    '想念 加油':'-', '我想你 未收录':'-'
}


def split(root, queries, extra):
    src = (root/'unity/Assets/Scripts/SignAppController.cs').read_text('utf8')
    method = src[src.index('static readonly char[] Separators'):src.index('// Keep both choices')]
    # Keep the app's exact-match precedence, separator handling and queue reset on failure.
    start = src.index('queue.Clear();',src.index('void StartQuery(string query)'))
    lookup = src[start:src.index('if(queue.Count==0)',start)]
    aliases = src.split('foreach (var e in catalog) words.Add(e.term,e);')[1].split('listed = catalog;')[0]
    test = '''using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.IO;
class Test {
    record SignEntry(string term, string kind, string note);
    record Catalog(SignEntry[] records);
    class Label { public string text; }
    Label title=new(), type=new(), empty=new(), hint=new();
    readonly Dictionary<string,SignEntry> words = new();
    readonly List<SignEntry> queue = new();
    ''' + method + '''
    void Lookup(string query) {
        ''' + lookup + '''
    }
    void Check(string[] paths) {
        foreach (var p in paths)
            foreach (var r in JsonSerializer.Deserialize<Catalog>(File.ReadAllText(p)).records)
                words.Add(r.term, r);
        ''' + aliases + '''
        string q;
        while ((q=Console.ReadLine())!=null) {
            Lookup(q);
            Console.WriteLine(queue.Count==0 ? "-" : String.Join("/",queue.Select(r=>r.term)));
        }
    }
    static void Main(string[] args) {
        Console.InputEncoding=Console.OutputEncoding=System.Text.Encoding.UTF8;
        new Test().Check(args);
    }
}'''
    with TemporaryDirectory(dir=ROOT/'.work') as tmp:
        path = Path(tmp)
        (path/'Test.cs').write_text(test, encoding='utf8')
        (path/'Test.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
        run(['dotnet','build','-c','Release','--nologo'], cwd=path, check=True)
        result = run(['dotnet',path/'bin/Release/net8.0/Test.dll',root/CATALOG,*extra],
                     input='\n'.join(queries)+'\n', capture_output=True, encoding='utf8', check=True)
    return dict(zip(queries,result.stdout.splitlines(),strict=True))


def playable(files):
    return [r['term'] for f in files for r in json.loads(f.read_bytes())['records'] if r['kind']!='missing']


def pairs(terms):
    return {a+b for a in terms for b in terms}


if __name__ == '__main__':
    base = ROOT/'.work/before_043'
    previous = ROOT/'.work/before_050'
    last = ROOT/'.work/before_054'
    extra = ['content/phrases.json','content/senses.json']
    original = pairs(playable([base/CATALOG]))
    recent = pairs(playable([previous/f for f in [CATALOG,*extra]]))
    prior = pairs(playable([last/f for f in [CATALOG,*extra]]))
    terms = playable([ROOT/f for f in [CATALOG,*extra]])
    current = pairs(terms)
    assert len(original)==88208 and len(recent)==94861 and original<=recent
    assert len(prior)==96718 and len(current)==99853 and recent<=prior<=current
    assert len(EXAMPLES)==40 and len(CONTEXT)==20
    checks = EXAMPLES | SENSES | QUESTIONS
    queries = sorted(current.union(checks))
    old = split(base,sorted(original),[])
    prev = split(previous,queries,[previous/f for f in extra])
    before = split(last,queries,[last/f for f in extra])
    new = split(ROOT,queries,[ROOT/f for f in extra])
    legacy = {q:prev[q] for q in original if old[q]!=prev[q]}
    assert legacy==EXPECTED, legacy
    assert {q for q in legacy if old[q]=='-'}=={'一百','一千'}
    changes = {q:new[q] for q in recent if prev[q]!=new[q]}
    assert changes==CONTEXT, changes
    assert all(prev[q]=='想/'+q[1:] for q in changes)
    assert {q:new[q] for q in original if old[q]!=new[q]}==EXPECTED | CONTEXT
    assert all(before[q]==new[q] for q in prior)
    for a in terms:
        for b in terms:
            if a+b not in prior:
                assert new[a+b]==a+'/'+b, (a,b,new[a+b])
    for q,expected in checks.items():
        assert new[q]==expected, (q,new[q],expected)
    print(f'PASS {len(checks)} checks, 88,208 original pairs (10 + 20 changes), '
          '94,861 recent pairs (20 changes), 96,718 unchanged pairs, 3,135 new playable pairs')

