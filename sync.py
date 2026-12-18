"""Build an approved-only gallery. No Google credentials or repository writes."""
import csv, hashlib, io, json, os, re, shutil, time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from zoneinfo import ZoneInfo
from PIL import Image, ImageOps

GIDS = {'Outfits':1, 'Outfit Versions':6801, 'Inventory':0, 'Wear History':2}
FIELDS = [
 'Outfit ID|Name|Occasion|Season / weather|Status|Styling notes|Category|Style tags|Approved version|Date approved',
 'Outfit ID|Version|Item IDs|Styling notes|Preview URL|Status',
 'Item ID|Name (Arabic)|Brand|Original photo URL',
 'Wear ID|Outfit ID|Version|Date|Occasion|Comfort / feedback|Actual photo URL|Place|People (aliases)']
CACHE, OUT = Path('state'), Path('_site')
FILES = ['index.html','app.js','style.css']
Image.MAX_IMAGE_PIXELS = 50000000

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encode(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'))

def check(ok, message):
    if not ok:
        raise ValueError(message)

def links(value):
    urls=value.split()
    check(len(urls) in (1,4),'Set WARDROBE_CSV to one published CSV URL or four URLs in README order')
    result=[]
    for n,gid in enumerate(GIDS.values()):
        parsed=urlsplit(urls[0 if len(urls)==1 else n])
        check(parsed.scheme=='https' and parsed.netloc=='docs.google.com' and
              re.fullmatch(r'/spreadsheets/d/e/[\w-]+/pub',parsed.path),
              'Use Google Sheets Publish to web CSV, not an edit link')
        if len(urls)==4:
            gid=parse_qs(parsed.query).get('gid',[''])[0]
            check(gid.isdigit(),'Each custom URL needs gid')
        result.append('https://docs.google.com'+parsed.path+'?'+urlencode(dict(gid=gid,single='true',output='csv')))
    return result

class GoogleOnly(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        p=urlsplit(newurl)
        check(p.scheme=='https' and (p.hostname or '').endswith(('.google.com','.googleusercontent.com','.usercontent.google.com')), 'Unexpected redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def get(url,limit):
    with build_opener(GoogleOnly()).open(Request(url,headers={'User-Agent':'WardrobeGallery/1.0'}),timeout=30) as r:
        data=r.read(limit+1)
        check(r.status==200 and 0<len(data)<=limit,'Empty or oversized response')
        return data

def table(raw,n):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
    required=FIELDS[n].split('|')
    title=list(GIDS)[n]
    check(reader.fieldnames and set(required)<=set(reader.fieldnames),title+': missing CSV columns or not published')
    result=[]
    for row in reader:
        check(None not in row and all(row[k] is not None for k in required),title+': incomplete CSV row')
        if any(v.strip() for v in row.values()):
            result.append({k:v.strip() for k,v in row.items()})
    return result

def tables():
    result=[]
    for n,url in enumerate(links(os.getenv('WARDROBE_CSV',''))):
        try:
            result.append(table(get(url,10_000_000),n))
        except Exception:
            raise ValueError('Cannot read '+list(GIDS)[n]+'. Check published CSV and headers.') from None
    return result

def fileinfo(url):
    p=urlsplit(url)
    check(p.scheme=='https' and p.hostname=='drive.google.com','Expected Google Drive image')
    match=re.search(r'/d/([\w-]+)',p.path)
    query=parse_qs(p.query)
    key=match[1] if match else query.get('id',[''])[0]
    check(re.fullmatch(r'[\w-]{10,}',key),'Invalid photo ID')
    return key,query.get('resourcekey',[''])[0]

def download(url,label):
    fid,resource=fileinfo(url)
    params={'id':fid}
    if resource:
        params['resourcekey']=resource
    attempts=['https://drive.usercontent.google.com/download?'+urlencode(dict(params,export='download')),
              'https://drive.google.com/thumbnail?'+urlencode(dict(params,sz='w1800'))]
    for attempt,address in enumerate(attempts*2):
        try:
            data=get(address,32_000_000)
            with Image.open(io.BytesIO(data),formats=['JPEG','PNG','WEBP']) as im:
                check(im.width*im.height<=Image.MAX_IMAGE_PIXELS,'Oversized image')
                im=ImageOps.exif_transpose(im).convert('RGB')
                im.thumbnail((1080,1620),Image.Resampling.LANCZOS)
                buf=io.BytesIO()
                im.save(buf,'WEBP',quality=84,exif=b'')
                return buf.getvalue()
        except Exception:
            if attempt==1:
                time.sleep(3)
    raise ValueError('Photo unavailable for '+label+'. Check Viewer link and Google limits. Previous site kept.')

def index(records,*keys):
    result={}
    for r in records:
        key=tuple(r[k] for k in keys)
        check(all(key) and key not in result,'Missing or duplicate '+str(keys))
        result[key]=r
    return result

def select(data):
    outfits,versions,items,history=data
    index(outfits,'Outfit ID')
    vs=index(versions,'Outfit ID','Version')
    inv=index(items,'Item ID')
    index(history,'Wear ID')
    photos={}
    def picture(row,column,label):
        url=row[column]
        fid,_=fileinfo(url)
        photos[url]=(digest(encode([fid,row.get('Photo Updated At','')]).encode()),label)
        return url
    rows=[]
    for a in outfits:
        if a['Status']!='Approved':
            continue
        oid,ver=a['Outfit ID'],a['Approved version']
        v=vs.get((oid,ver))
        check(re.fullmatch(r'OUT-\d+',oid) and v and v['Status']=='Approved',oid+' missing approved version')
        preview=picture(v,'Preview URL',oid)
        pieces=[]
        for code in v['Item IDs'].split(','):
            code=code.strip()
            check((code,) in inv,'Missing piece in '+oid)
            item=inv[code,]
            pieces.append([code,item['Name (Arabic)'],'','','',item['Brand']]+['']*6+[picture(item,'Original photo URL',code)])
        wears=[]
        for w in history:
            if w['Outfit ID']!=oid:
                continue
            image=picture(w,'Actual photo URL',w['Wear ID']) if w['Actual photo URL'] else ''
            wears.append([w['Date'],oid,'',w['Occasion'],w['Comfort / feedback'],image,w['Wear ID'],w['Version'],w['Place'],w['People (aliases)']])
        wears.sort(reverse=True)
        o=[oid,a['Name'],'',a['Occasion'],a['Season / weather']]+['']*6+[a['Styling notes'],a['Category'],a['Style tags']]
        rows.append(dict(o=o,version=[oid,ver,'',v['Styling notes'],preview],items=pieces,wears=wears,
                         name=a['Name'].split('•')[0].strip(),cat=a['Category'],date=a['Date approved']))
    rows.sort(key=lambda r:(r['date'],r['o'][0]),reverse=True)
    check(rows or os.getenv('ALLOW_EMPTY')=='true','Zero approved outfits. Confirm intentional empty gallery with manual run.')
    return rows,photos

def build(data,fetch=download,force=False):
    rows,photos=select(data)
    path=CACHE/'manifest.json'
    old=json.loads(path.read_text()) if path.exists() else {}
    assets={}
    fresh=0
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT/'photos').mkdir(parents=True)
    for url,(key,label) in photos.items():
        prior=old.get('images',{}).get(key,'')
        src=CACHE/'photos'/(prior+'.webp')
        if not force and re.fullmatch('[a-f0-9]{64}',prior) and src.is_file() and digest(src.read_bytes())==prior:
            image=src.read_bytes()
        else:
            image=fetch(url,label)
            fresh+=1
        assets[key]=digest(image)
        (OUT/'photos'/(assets[key]+'.webp')).write_bytes(image)
    local={url:assets[k] for url,(k,_) in photos.items()}
    manifest={'images':assets,'records':{r['o'][0]:digest(encode(r).encode()) for r in rows},
              'code':{f:digest(Path(f).read_bytes()) for f in FILES+['sync.py']}}
    changed=force or old!=manifest
    print(f'{len(rows)} approved, {len(photos)} photos, {fresh} fetched, deploy={changed}')
    if not changed:
        return False
    for f in FILES:
        shutil.copyfile(f,OUT/f)
    now=datetime.now(ZoneInfo('Asia/Riyadh')).strftime('%Y-%m-%d %H:%M')
    (OUT/'collection.js').write_text('window.collection='+encode(rows)+';\nwindow.localImages='+encode(local)+';\nwindow.buildTime='+encode(now)+';\n')
    if CACHE.exists():
        shutil.rmtree(CACHE)
    shutil.copytree(OUT/'photos',CACHE/'photos')
    path.write_text(encode(manifest))
    return True

if __name__=='__main__':
    changed=build(tables(),force=os.getenv('FORCE')=='true')
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as stream:
            print('changed='+str(changed).lower(),file=stream)
