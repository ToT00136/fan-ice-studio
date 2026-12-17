"""Query the Poly Haven catalogue locally and fetch a named asset with its dependencies."""
from __future__ import annotations
import argparse,hashlib,json,re,shutil,sys,tempfile,time,subprocess,urllib.request as req
from urllib.parse import urlsplit
from pathlib import Path,PurePosixPath,PureWindowsPath

ORIGIN="https://api.polyhaven.com"
UA="fan-ice-mv/1.1"
PROVIDER="Poly Haven"
LICENSE="https://polyhaven.com/license"
KINDS={'textures':1,'models':2,'hdris':0}
FORMATS=['gltf','fbx','blend','usd']
CHANNELS={'diff':('Diffuse','diff','coll1','albedo'),'nor_gl':('nor_gl','normal'),
          'rough':('Rough','roughness'),'arm':('arm',),'ao':('AO',),'metal':('Metal','metallic'),
          'height':('Displacement','disp'),'coll2':('coll2',)}
def restrict(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.netloc not in ('api.polyhaven.com','dl.polyhaven.org'):
        raise ValueError('Expected the official Poly Haven API or asset host')
    return url
class FixedHosts(req.HTTPRedirectHandler):
    def redirect_request(self,request,fp,code,msg,headers,newurl):
        return super().redirect_request(request,fp,code,msg,headers,restrict(newurl))
def connection(url):
    q=req.Request(restrict(url),headers={'User-Agent':UA})
    for i in range(3):
        try:return req.build_opener(FixedHosts()).open(q,timeout=40)
        except req.HTTPError as e:
            if e.code not in (502,503,504):raise
            err=e
        except OSError as e:err=e
        if i==1 and shutil.which('curl'):
            # The Windows TLS backend can work when the Python TLS implementation fails.
            import io
            cap=(64<<20) if url.startswith(ORIGIN) else (128<<20)
            with tempfile.TemporaryFile() as tmp:
                z=subprocess.run([shutil.which('curl'),'-q','--proto','=https','-fsS','--max-time','85','--max-filesize',str(cap),'-A',UA,restrict(url)],stdout=tmp,stderr=subprocess.PIPE)
                if not z.returncode and tmp.tell()<=cap:
                    tmp.seek(0)
                    return io.BytesIO(tmp.read())
        if i<2:time.sleep(.57*(1+i))
    raise OSError(f"Poly Haven connection failed at {url}: {err}")
def metadata(url):
    with connection(url) as r:
        s=r.read((64<<20)+1)
    if len(s)>64<<20:raise ValueError('Oversized catalogue')
    j=json.loads(s)
    if not isinstance(j,dict):raise ValueError('Bad API response')
    return j
def identifier(s):
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,110}',s):raise ValueError('Invalid asset ID')
    return s
def source(aid):return 'https://polyhaven.com/a/'+identifier(aid)
def search(args):
    if not 1<=args.limit<=200:raise ValueError('Choose 1-200 results')
    if args.offline and not args.cache:raise ValueError('Supply --cache for offline search')
    path=(args.cache/(args.type+'.json')) if args.cache else None
    if path and path.is_file() and not args.refresh:
        db=json.loads(path.read_text('utf-8-sig'))
    else:
        if args.offline:raise FileNotFoundError(path)
        db=metadata(ORIGIN+'/assets?t='+args.type)
        if path:
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(json.dumps(db,ensure_ascii=False),encoding='utf8')
    words=args.query.casefold().replace('_',' ').split()
    rows=[]
    for slug,item in db.items():
        if not isinstance(item,dict) or item.get('type')!=KINDS[args.type] or item.get('staging'): continue
        name=slug.replace('_',' ').casefold()+' '+item.get('name','').casefold()
        other=json.dumps([item.get(i)for i in ('description','tags','categories','authors')],ensure_ascii=False).casefold()
        if not all(k in name or k in other for k in words):continue
        row={k:item.get(k) for k in ('name','dimensions','max_resolution','polycount','authors')}
        row.update(id=slug,provider=PROVIDER,license='CC0',source=source(slug))
        rows.append((-sum(k in name for k in words),slug,row))
    print(json.dumps({'provider':PROVIDER,'type':args.type,'total':len(rows),'results':[r[-1] for r in sorted(rows)[:args.limit]]},ensure_ascii=False,indent=2))
def checkedpath(path):
    if '\\' in path or not path or len(path)>245:raise ValueError('Invalid asset file name')
    for part in path.split('/'):
        if part in ('.','..') or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._ -]{0,159}',part) or part[-1] in '. ' or PureWindowsPath(part).is_reserved():
            raise ValueError('Unsupported asset relative path')
    return PurePosixPath(path).as_posix()
def choose(files,keys,res,formats):
    names={k.casefold():k for k in files}
    for k in keys:
        if k.casefold() not in names:continue
        path=files[names[k.casefold()]].get(res,{})
        if 'url' in path:return path
        for f in formats:
            if f in path and path[f].get('url'):return path[f]
    raise ValueError(f'Missing {keys[0]} at {res} ({", ".join(formats)}). Available sets: {", ".join(files)}')
def select(files,a):
    if a.type=='textures':
        picks=a.maps or ['diff','nor_gl','rough']
        for channel in dict.fromkeys(picks):
            data=choose(files,CHANNELS[channel],a.res,['jpg','png','exr'])
            yield channel,checkedpath(PurePosixPath(urlsplit(data['url']).path).name),data
    else:
        fmt=a.format or ('hdr' if a.type=='hdris' else 'gltf')
        kind='hdri' if a.type=='hdris' else fmt
        selected=choose(files,[kind],a.res,[fmt])
        main=checkedpath(PurePosixPath(urlsplit(selected['url']).path).name)
        yield kind,main,selected
        for rel,blob in selected.get('include',{}).items():yield 'dependency',checkedpath(rel),blob
def fetch(a):
    if a.maps and a.type!='textures':raise ValueError('--maps requires textures')
    if a.format and (a.type=='textures' or (a.type=='models')!=(a.format in FORMATS)):raise ValueError('Format does not match type')
    if not 1<=a.max_mb<=4096:raise ValueError('Choose a bounded download size (1-4096 MiB)')
    slug=identifier(a.id)
    if a.out.exists():raise FileExistsError('Use a new destination. Existing assets and edits are preserved.')
    meta=None
    if a.offline and not a.cache:raise ValueError('Supply --cache for offline use')
    catalog=a.cache/(a.type+'.json') if a.cache else None
    if catalog and catalog.is_file():meta=json.loads(catalog.read_text('utf-8-sig')).get(slug)
    if not meta:
        if a.offline:raise ValueError('No cached catalogue entry for '+slug)
        meta=metadata(ORIGIN+'/info/'+slug)
    if meta.get('type')!=KINDS[a.type] or meta.get('staging'):raise ValueError('Type mismatch or unpublished asset')
    index=a.cache/(slug+'.json') if a.cache else None
    if index and index.is_file() and slug not in KINDS:
        files=json.loads(index.read_text('utf-8-sig'))
    else:
        if a.offline:raise ValueError('No cached file metadata for '+slug)
        files=metadata(ORIGIN+'/files/'+slug)
        if index and slug not in KINDS:
            index.parent.mkdir(parents=True,exist_ok=True)
            with index.open('x',encoding='utf8')as fp:json.dump(files,fp,ensure_ascii=False)
    bundle=list(select(files,a))
    entries=[];names=set();total=0
    for role,rel,f in bundle:
        if rel.casefold() in names:raise ValueError('Duplicate name: '+rel)
        names.add(rel.casefold())
        if PurePosixPath(rel).suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.exr','.hdr','.blend','.bin','.fbx','.gltf','.usd','.usda','.usdc','.usdz','.mtlx'):
            raise ValueError('Unsupported file type: '+rel)
        size=int(f['size']);md5=f.get('md5','').lower()
        if size<1 or not re.fullmatch('[0-9a-f]{32}',md5):raise ValueError('Missing source file size or MD5')
        total+=size
        entries.append(dict(path=rel,role=role,url=restrict(f['url']),size=size,md5=md5))
    if total>a.max_mb*1024*1024:raise ValueError(f'Download would require {total/1048576:.1f} MiB; lower --res, select fewer maps or review --max-mb')
    manifest={'provider':PROVIDER,'source':source(slug),'id':slug,'type':a.type,'res':a.res,'name':meta['name'],
              'authors':meta.get('authors'),'license':'CC0','license_url':LICENSE,'dimensions':meta.get('dimensions'),
              'bytes':total,'files':entries}
    if not a.plan:
        a.out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=a.out.parent,prefix='ph-') as td:
            root=Path(td)/'asset';root.mkdir()
            for ent in entries:
                dst=root/ent['path'];dst.parent.mkdir(parents=True,exist_ok=True)
                h=hashlib.md5();remaining=ent['size']
                reuse=(a.reuse/ent['path']) if a.reuse else None
                if reuse is not None and not reuse.resolve().is_relative_to(a.reuse.resolve()):raise ValueError("Outside source folder")
                if reuse is not None and reuse.is_file():
                    resource=reuse.open('rb')
                else:
                    if a.offline:raise FileNotFoundError('No local source for '+ent['path'])
                    resource=connection(ent['url'])
                with resource as stream,dst.open('xb')as out:
                    while remaining:
                        data=stream.read(min(262144,remaining))
                        if not data:raise ValueError('Truncated response: '+dst.name)
                        out.write(data);h.update(data);remaining-=len(data)
                    if stream.read(1) or h.hexdigest()!=ent['md5']:raise ValueError('Source mismatch: '+dst.name)
            (root/'provenance.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),'utf8')
            if a.out.exists():raise FileExistsError(a.out)
            root.rename(a.out)
    print(json.dumps(manifest,indent=2,ensure_ascii=False))
def main():
    ap=argparse.ArgumentParser(description="Poly Haven CC0 · search metadata and retrieve one explicitly selected offline asset")
    sub=ap.add_subparsers(dest='action',required=True)
    ps=sub.add_parser('search',help='Filter a catalog. Your query is not sent over the network.')
    ps.add_argument('query');ps.add_argument('--type',choices=KINDS,default='textures')
    ps.add_argument('--cache',type=Path);ps.add_argument('--limit',type=int,default=8)
    mode=ps.add_mutually_exclusive_group()
    mode.add_argument('--offline',action='store_true');mode.add_argument('--refresh',action='store_true')
    pf=sub.add_parser('fetch',help='Download a named asset or inspect its exact file set')
    pf.add_argument('--id',required=True);pf.add_argument('--type',choices=KINDS,required=True)
    pf.add_argument('--res',choices=['1k','2k','4k','8k'],default='1k')
    pf.add_argument('--out',type=Path,required=True);pf.add_argument('--max-mb',type=int,default=128)
    pf.add_argument('--maps',nargs='+',choices=CHANNELS)
    pf.add_argument('--format',choices=FORMATS+['hdr','exr']);pf.add_argument('--plan',action='store_true')
    pf.add_argument('--cache',type=Path,help='Root with type catalogue and asset file-list JSON')
    pf.add_argument('--reuse',type=Path,help='Folder holding an existing asset and its original dependency paths')
    pf.add_argument('--offline',action='store_true',help='Forbid all network I/O, use with --cache and --reuse or --plan')
    a=ap.parse_args()
    try: (search if a.action=='search' else fetch)(a)
    except (OSError,ValueError,KeyError)as ex:ap.exit(2,f'Poly Haven: {ex}\n')
if __name__=='__main__':main()
