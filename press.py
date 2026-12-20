import argparse, re, json, time, hashlib, io, random, math, sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance

root=Path('studio')
root.mkdir(exist_ok=True)
log=root/'history.jsonl'
def get(url,**params):
    url+='?'+urlencode(params,doseq=True) if params else ''
    for delay in (1,3,0):
        time.sleep(.35)
        try:
            with urlopen(Request(url,headers={'User-Agent':'ZinePress/1.0 (personal deck renderer)','Accept':'application/json,image/jpeg,*/*'}),timeout=25) as r:
                data=r.read()
            return data if not params else json.loads(data)
        except HTTPError as e:
            if not delay or e.code not in (429,500,502,503,504):raise
            time.sleep(max(delay,int(e.headers.get('Retry-After','0'))))
def digest(b):return hashlib.sha256(b).hexdigest()
def lookup(name):
    p=root/(digest(name.lower().encode())+'.json')
    if not p.exists() or args.refresh:
        c=get('https://api.scryfall.com/cards/named', exact=name)
        p.write_text(json.dumps(c))
    return json.loads(p.read_text())
def terms(c):
    t=c['type_line'].split('—')[-1].split()
    n=c['name'].split(',')[0]
    mapping={'wizard':'magician','dinosaur':'prehistoric','goblin':'grotesque','zombie':'skeleton','island':'seascape','swamp':'marsh','plains':'landscape','elf':'fairy','vampire':'bat'}
    words=[w.lower() for w in n.split() if len(w)>3 and w.lower() not in ('with','from','into','that')]
    keys=t[::-1] if 'Creature' in c['type_line'] else []
    return list(dict.fromkeys(keys+[n]+words+[mapping[k.lower()] for k in keys+words if k.lower() in mapping]))
def fingerprint(im):
    a=list(im.convert('L').resize((9,8)).getdata())
    return sum((a[i]>a[i+1])<<i for i in range(72) if i%9!=8)
def choose(c,hints,history):
    if not args.fresh:
        for h in reversed(history):
            if h['name']==c['name'] and (root/h['file']).exists():
                return h
    seen={h['id'] for h in history}
    for q in hints+terms(c):
        if not q:continue
        print('  Searching',q)
        result=get('https://api.artic.edu/api/v1/artworks/search',limit=40,fields='id,title,artist_title,image_id,is_public_domain,thumbnail',**{'query[bool][filter][term][is_public_domain]':'true','query[bool][must][multi_match][query]':q,'query[bool][must][multi_match][fields][]':['title','thumbnail.alt_text']})
        for a in result['data']:
            key=a.get('image_id')
            if not key or a.get('is_public_domain') is not True or key in seen:continue
            seen.add(key)
            desc=a['title']+' '+((a.get('thumbnail') or {}).get('alt_text') or '')
            if not any(w in desc.lower() for w in q.lower().split() if len(w)>2 and w not in ('the','and')):continue
            url=result['config']['iiif_url']+'/'+key+'/full/843,/0/default.jpg'
            try:
                b=get(url)
                im=Image.open(io.BytesIO(b))
                im.load()
            except OSError as e:
                print('  Image skipped',e)
                continue
            f=fingerprint(im)
            if any(h['sha']==digest(b) or (h['hash']^f).bit_count()<=4 for h in history):continue
            file=key+'.jpg'
            (root/file).write_bytes(b)
            return dict(name=c['name'],id=key,sha=digest(b),hash=f,file=file,query=q,title=a['title'],artist=a.get('artist_title') or 'Unknown',source='https://www.artic.edu/artworks/'+str(a['id']),image=url,public_domain=True)
    raise ValueError('No unused public-domain match. Add a visual hint after |')
def font(size,bold=False):
    for file in (['DejaVuSans-Bold.ttf','arialbd.ttf','/System/Library/Fonts/Supplemental/Arial Bold.ttf'] if bold else ['DejaVuSans.ttf','arial.ttf','/System/Library/Fonts/Supplemental/Arial.ttf']):
        try:return ImageFont.truetype(file,size)
        except OSError:pass
    return ImageFont.load_default(size)
def render(c,h,style,path):
    rng=random.Random(h['sha'])
    im=Image.new('L',(750,1050),243)
    d=ImageDraw.Draw(im)
    art=ImageOps.autocontrast(ImageOps.fit(Image.open(root/h['file']).convert('L'),(750,950),centering=(.5,.34)),cutoff=2)
    art=ImageEnhance.Contrast(art).enhance(1.6)
    if style=='inverse':art=ImageOps.invert(art)
    if style=='dots':
        a=art.resize((125,159))
        art=Image.new('L',art.size,248)
        pen=ImageDraw.Draw(art)
        for y in range(a.height):
            for x in range(a.width):
                r=4.1*math.sqrt(1-a.getpixel((x,y))/255)
                pen.ellipse((6*x-r,6*y-r,6*x+r,6*y+r),fill=6)
    else:art=art.convert('1').convert('L')
    im.paste(art,(0,0))
    def strip(s,x,y,width,height,black=False,size=50,angle=0):
        bg,fg=(9,249) if black else (248,8)
        while size>9 and font(size,True).getlength(s)>width-18:size-=1
        box=Image.new('LA',(width,height),(bg,255))
        ImageDraw.Draw(box).text((9,height//2),s,font=font(size,True),anchor='lm',fill=(fg,255))
        box=box.rotate(angle,expand=True,resample=Image.Resampling.BICUBIC)
        im.paste(box.getchannel(0),(x,y),box.getchannel(1))
    cost=re.findall(r'{(.*?)}',c.get('mana_cost',''))
    step=min(52,340//max(len(cost),1))
    strip(c['name'].upper(),23,29,699-step*len(cost),74,True,55,-1)
    for i,v in enumerate(cost):
        x=726-step*(len(cost)-i)
        d.ellipse((x,44,x+step,44+step),fill=250,outline=0,width=3)
        d.text((x+step/2,44+step/2),v,font=font(int(step/max(2,len(v))),True),anchor='mm',fill=0)
    for size in range(31,13,-1):
        ft=font(size)
        lines=[]
        for para in c.get('oracle_text','').splitlines():
            line=''
            for word in para.split():
                if ft.getlength(line+' '+word)>648:
                    lines.append(line)
                    line=''
                line=(line+' '+word).strip()
            lines.append(line)
        if len(lines)*(size+9)<=520:break
    else:raise ValueError('Rules too long for layout')
    top=941-len(lines)*(size+9)
    d.polygon([(0,top-10)]+[(x,top+rng.randint(-15,-4)) for x in range(0,751,5)]+[(750,1050),(0,1050)],fill=243)
    strip(c['type_line'],32,top-74,684,55,True,32,1)
    for i,line in enumerate(lines):d.text((46,top+i*(size+9)),line,font=ft,fill=6)
    d.line((40,955,710,955),fill=0,width=3)
    strip('PLAYTEST  /  '+style.upper()+'   •   '+c.get('set','').upper()+' '+c.get('collector_number','')+'  '+c.get('rarity','').upper(),31,963,478,30,False,17)
    strip('ART  /  '+h['artist'],31,994,478,28,False,16)
    stat=c['power']+' / '+c['toughness'] if 'power' in c else c.get('loyalty',c.get('defense',''))
    if stat:strip(stat,535,964,178,61,True,40,-2)
    for _ in range(22000):
        x,y=rng.randrange(750),rng.randrange(1050)
        im.putpixel((x,y),rng.choice([35,218]))
    d.rectangle((0,0,749,1049),outline=7,width=13)
    im.save(path,dpi=(300,300))
def demo():
    im=Image.new('L',(750,950),18)
    d=ImageDraw.Draw(im)
    r=random.Random(18)
    for i in range(850):
        a=r.random()*6.283
        l=r.randrange(175,620)
        d.line((375,450,375+l*math.cos(a),450+l*math.sin(a)),fill=r.randrange(50,255),width=r.randrange(1,5))
    for i in range(210,0,-1):
        d.ellipse((375-i,450-i,375+i,450+i),fill=int(255*(1-i/210)**.18))
    d.ellipse((197,263,560,626),fill=0)
    im.save(root/'sample.png')
    return dict(name='Sol Ring',mana_cost='{1}',type_line='Artifact',oracle_text='{T}: Add {C}{C}.')
def run():
    history=[json.loads(s) for s in log.read_text(encoding='utf8').splitlines()] if log.exists() else []
    rows=['Sol Ring'] if args.demo else Path(args.deck).read_text(encoding='utf-8-sig').splitlines()
    failed=0
    for row in rows:
        if not row.strip() or row.strip().startswith(('#','//')):continue
        name,_,hint=row.partition('|')
        name=re.sub(r'\s+\([A-Za-z0-9]+\)\s+\S+.*','',re.sub(r'^\d+[xX]?\s+','',name.strip()))
        print(name)
        try:
            card=demo() if args.demo else lookup(name)
            if card['name'].lower()!=name.lower() and name.lower() not in [f['name'].lower() for f in card.get('card_faces',[])]:raise ValueError('Unexpected card')
            for i,face in enumerate(card.get('card_faces') or [{}]):
                c={**card,**face}
                hints=hint.split(';')
                h=dict(name=name,file='sample.png',sha='demo',artist='Procedural eclipse') if args.demo else choose(c,[hints[i].strip()] if i<len(hints) else [],history)
                for style in args.styles:
                    slug=re.sub('[^a-zA-Z0-9]+','-',c['name']).strip('-')
                    path=root/f"{slug}-{style}-{h['sha'][:9]}.png"
                    render(c,h,style,path)
                    print(path)
                    if not args.demo:
                        event=dict(h,style=style,output=str(path),time=time.time())
                        with log.open('a',encoding='utf8') as out:out.write(json.dumps(event)+'\n')
                        history.append(event)
        except Exception as e:
            failed+=1
            print(name,e,file=sys.stderr)
    return int(bool(failed))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('deck',nargs='?',default='deck.txt')
    for option in ['demo','fresh','refresh']:p.add_argument('--'+option,action='store_true')
    p.add_argument('--styles',nargs='+',choices=['xerox','dots','inverse'],default=['xerox'])
    args=p.parse_args()
    sys.exit(run())
