"""Build from the CCIS demo snapshot only. Without --write, stop on any stale output."""
import argparse, hashlib, json, os, re, sqlite3, sys, tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ccis=Path(__file__).resolve().parents[1]
base=ccis.parent
sys.path.insert(0,str(ccis))
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--write',action='store_true')
p.add_argument('--standalone',type=Path,default=base/'designer.html')
p.add_argument('--archive',type=Path,default=base/'CCIS-172.zip')
args=p.parse_args()
def require(valid,msg):
    if not valid: raise SystemExit(msg)
def atomic(path,content):
    if path.is_file() and path.read_bytes()==content:return
    require(args.write,'STALE '+path.name+' — run sync_design.py --write')
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(content)
    os.replace(f.name,path)
def clean(name):return re.sub(r'\s*\(가상\)','',name)
def get_snapshot():
    # Importing CCIS initializes a DB. Isolate all writes, including automatic migrations.
    with tempfile.TemporaryDirectory() as temp:
        os.environ['CCIS_DB']=str(Path(temp)/'demo.db')
        import app
        d,cfg=app.inputs()
        require(d['dataset_id']=='demo-v019-seed42','Unexpected CCIS dataset')
        if (ccis/'ccis.db').exists():
            with sqlite3.connect((ccis/'ccis.db').as_uri()+'?mode=ro',uri=True) as db:
                db.row_factory=sqlite3.Row
                require((d,cfg)==app.inputs(db),'CCIS database differs from approved demo data/config. Review changes before export.')
        firms={f['id']:f for f in d['companies']}
        cat={};samples={}
        for cid,f in sorted(firms.items()):
            if f['role']!='계약자' or f['deleted']:continue
            c=app.insurance_design(cid)
            samples[cid]=app.insurance(cid)
            c['name']=clean(c['name'])
            if f.get('representative'):c['representative']=f['representative']
            if f.get('corporate_no'):c['corporateNo']=f['corporate_no']
            for r in c['buyers']:
                for key in ('name','siteName'):r[key]=clean(r[key])
                require(len(r['quarters'])==4 and sum(r['quarters'])==r['sales'],'Invalid quarters '+cid)
            require(sum(r['sales'] for r in c['buyers'])==c['invoiceTotals']['linked'],'Invalid total '+cid)
            cat[cid]=c
        pairs=[(cid,b['siteCode']) for cid,c in cat.items() for b in c['buyers']]
        required={(x['contractor'],x['buyer']) for x in d['links']}
        require(set(pairs)==required and len(pairs)==len(required)==172 and len(cat)==10,'Check approved links or update release baseline')
        return cat,samples

cat,samples=get_snapshot()
template=ccis/'static/designer.html'
html=template.read_text()
needle='id="ccis-catalog">'
require(html.count(needle)==1,'Missing or duplicate catalog')
head,rest=html.split(needle)
old,tail=rest.split('</script>',1)
payload=json.dumps(cat,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
if json.loads(old)!=json.loads(payload):
    print('Changed contracts:',[cid for cid in cat if json.loads(old).get(cid)!=json.loads(payload)[cid]])
html=(head+needle+payload+'</script>'+tail).encode()
atomic(template,html)
atomic(args.standalone,html)
for cid,sample in samples.items():
    f=ccis/'insurance_samples'/(cid+'.json')
    if not f.exists() or json.loads(f.read_text())!=json.loads(json.dumps(sample)):
        atomic(f,json.dumps(sample,ensure_ascii=False,indent=2).encode())
files=json.loads((ccis/'tools/release-files.json').read_text())
require(all(not Path(x).is_absolute() and '..' not in Path(x).parts and not (ccis/x).is_symlink() and (ccis/x).is_file() and Path(x).suffix in {'.py','.ts','.tsx','.cjs','.css','.js','.json','.html','.command','.bat','.md','.txt'} for x in files),'Unexpected archive input')
if args.write:
    with tempfile.TemporaryDirectory(dir=args.archive.parent) as wd:
        tmp=Path(wd)/'ccis.zip'
        with ZipFile(tmp,'w',ZIP_DEFLATED) as z:
            for x in files:z.write(ccis/x,x)
        tmp.replace(args.archive)
with ZipFile(args.archive) as z:
    require(sorted(z.namelist())==sorted(files),'CCIS archive inventory mismatch')
    for x in files:require(z.read(x)==(ccis/x).read_bytes(),'STALE archive entry '+x)
require(args.standalone.read_bytes()==template.read_bytes()==html,'HTML mismatch')
print('PASS CCIS, standalone, ZIP | 10 contractors, 172 links | SHA256',hashlib.sha256(html).hexdigest())
