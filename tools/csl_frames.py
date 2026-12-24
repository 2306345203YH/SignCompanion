"""Fetch selected front or left camera sequences from the public NationalCSL-DP v3 ZIPs."""
import concurrent.futures as futures
import io, json, re, struct, sys, threading, time, zipfile, zlib
from pathlib import Path
import requests

VIEW = 'left' if '--left' in sys.argv[1:] else 'front'
BASE = Path('.work/csl_left' if VIEW=='left' else '.work/csl')
BASE.mkdir(parents=True, exist_ok=True)
IDS = [53410652,53410649,53410574,53410655,53410622,53410565,53410580,53410568,53410619,53410571]
local = threading.local()
urls = {}
throttle=threading.Lock()
next_request=0
def fetch(p, span):
    global next_request
    if not hasattr(local, 'session'):
        local.session = requests.Session()
    for attempt in range(5):
        try:
            with throttle:
                time.sleep(max(0,next_request-time.monotonic()))
                next_request=time.monotonic()+0.49
            r = local.session.get(urls[p], headers={'Range': 'bytes='+span}, timeout=45)
            if r.status_code==429:
                next_request=time.monotonic()+max(90,int(r.headers.get("Retry-After",90)))
                print('server rate limit, pausing',p,flush=True)
            r.raise_for_status()
            limits,total = r.headers['Content-Range'].split()[1].split('/')
            first,last = map(int,limits.split('-'))
            if len(r.content) != last+1-first or (not span.startswith('-') and limits!=span):
                raise ValueError('wrong range '+limits+' for '+span)
            return r.content
        except (requests.RequestException, KeyError,ValueError) as e:
            if attempt==4: raise
            time.sleep(1+attempt)
def index(p):
    folder=BASE/str(p)
    folder.mkdir(exist_ok=True)
    meta=folder/'index.json'
    url='https://ndownloader.figshare.com/files/'+str(IDS[p-1])
    urls[p]=url
    if meta.exists(): return json.loads(meta.read_text())
    tail=fetch(p,'-256')
    e=tail.rindex(b'PK\x05\x06')
    size,off=struct.unpack_from('<II',tail,e+12)
    central=fetch(p,f'{off}-{off+size-1}')
    i=0
    entries={}
    while i<len(central):
        assert central[i:i+4]==b'PK\x01\x02'
        nl,extra,com=struct.unpack_from('<HHH',central,i+28)
        name=central[i+46:i+46+nl].decode('ascii')
        m=re.search('/'+VIEW+'/([0-9]{4})/([0-9]+).jpg$',name)
        if m:
            k=m[1]
            pos=struct.unpack_from('<I',central,i+42)[0]
            length=struct.unpack_from('<I',central,i+20)[0]
            row=entries.setdefault(k,[pos,0,0])
            row[1]=pos+30+nl+length
            row[2]+=1
        i+=46+nl+extra+com
    meta.write_text(json.dumps(entries))
    print('indexed',p,len(entries),entries.get('1925'),entries.get('2092'),flush=True)
    return entries
def getword(p,key,row,raw):
    path=BASE/str(p)/(key+'.zip')
    if path.exists(): return
    start,end,count=row
    i=0
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as target:
        for _ in range(count):
            assert raw[i:i+4]==b'PK\x03\x04'
            method=struct.unpack_from('<H',raw,i+8)[0]
            crc,n,_,l,x=struct.unpack_from('<IIIHH',raw,i+14)
            name=raw[i+30:i+30+l].decode('ascii')
            assert ('/'+VIEW+'/'+key+'/') in name
            i+=30+l+x
            data=raw[i:i+n]
            jpg=zlib.decompress(data,-15) if method==8 else data
            assert zlib.crc32(jpg)==crc
            target.writestr(name.split('/')[-1],jpg)
            i+=n
    tmp=path.with_suffix('.part')
    tmp.write_bytes(out.getvalue())
    tmp.replace(path)

def getgroup(p,group,entries):
    start=entries[group[0]][0]
    end=entries[group[-1]][1]
    raw=fetch(p,f'{start}-{end-1}')
    for k in group:
        a,b,_=entries[k]
        getword(p,k,entries[k],raw[a-start:b-start])
def main():
    start=time.time()
    persons=list(map(int,sys.argv[1].split(',')))
    keys=sys.argv[2].split(',') if ',' in sys.argv[2] or sys.argv[2].isdigit() else Path(sys.argv[2]).read_text().split()
    with futures.ThreadPoolExecutor(5) as pool:
        jobs={}
        for p in persons:
            entries=index(p)
            groups=[]
            for k in sorted(set(keys)):
                if (BASE/str(p)/(k+'.zip')).exists(): continue
                if not groups or entries[k][0]-entries[groups[-1][-1]][1]>500000:
                    groups.append([])
                groups[-1].append(k)
            for group in groups:
                jobs[pool.submit(getgroup,p,group,entries)]=(p,group)
        errors=[]
        for i,f in enumerate(futures.as_completed(jobs)):
            if f.exception(): errors.append((*jobs[f],type(f.exception()).__name__))
            if i%100==0: print(i,len(jobs),len(errors),round(time.time()-start),flush=True)
        print('errors',len(errors),errors[:15])
        if errors: raise RuntimeError('Incomplete frame download')
if __name__=='__main__':main()
