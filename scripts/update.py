"""Find Me Radar: coleta JSON, com teste local por padrão."""
import re, argparse, datetime as dt, json, pathlib, urllib.request, unicodedata
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from agenda_rio import collect as collect_agenda_rio
ROOT = pathlib.Path(__file__).resolve().parents[1]
CATS = ['Sambas','Eventos','Turismo','Gastronomia','Lazer','Carnaval']
def norm(v):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(v or '').casefold()) if not unicodedata.combining(c))
def date(v):
    return dt.date.fromisoformat(str(v)).isoformat()
def https(v):
    return v if isinstance(v,str) and urlparse(v).scheme == 'https' and urlparse(v).hostname else ''
def convert(x, kind, url):
    if kind == 'agenda_rio':
        return x
    if kind == 'exporio':
        name=x.get('title'); start=x.get('start_date'); end=x.get('end_date') or start
        bairro='Cidade Nova'; address=x.get('venue'); time=x.get('start_time') or ''; source=x.get('url'); cat='Eventos'
    elif kind == 'abih':
        if x.get('data_aproximada'): return None
        name=x.get('nome'); start=x.get('inicio'); end=x.get('fim') or start
        bairro=x.get('municipio'); address=', '.join(filter(None,[x.get('local'),bairro,'RJ'])); time=''; source=x.get('fonte')
        cat={'turistico':'Turismo','gastronomico':'Gastronomia','esportivo':'Lazer'}.get(norm(x.get('categoria')),'Eventos')
    else:
        name=x.get('name'); start=x.get('date'); end=x.get('end_date') or start; bairro=x.get('bairro'); address=x.get('address'); time=x.get('time'); source=x.get('source'); cat=x.get('category')
    if not name or cat not in CATS or not https(source): return None
    if start: start,end=date(start),date(end)
    elif kind != 'generic': return None
    if start and end < start: return None
    if re.search(r'\b(carnaval|carnavalesc[oa]s?|bloco de carnaval)\b', norm(name)): cat='Carnaval'
    elif re.search(r'\b(samba|pagode|sambas|pagodes)\b', norm(name)): cat='Sambas'
    return dict(name=name,category=cat,bairro=bairro or '',municipio=(bairro or '') if kind=='abih' else 'Rio de Janeiro' if kind=='exporio' else x.get('municipio',''),address=address or '',date=start or '',end_date=end or '',time=time or '',source=source,feed=url)
def fetch(url):
    if not https(url): raise ValueError('HTTPS obrigatorio')
    req=urllib.request.Request(url,headers={'User-Agent':'FindMeRadar/1.0'})
    with urllib.request.urlopen(req,timeout=20) as r: raw=r.read(8_000_001)
    if len(raw)>8_000_000: raise ValueError('Feed grande demais')
    return json.loads(raw)
def run(publish=False):
    path=ROOT/'public/agenda.json'; items=json.loads(path.read_text(encoding='utf-8'))['items']; sources=json.loads((ROOT/'sources.json').read_text(encoding='utf-8-sig'))
    today=dt.datetime.now(ZoneInfo('America/Sao_Paulo')).date().isoformat()
    for s in sources[:10]:
        url=s['url']; kind=s.get('kind','generic')
        if publish and not s.get('authorized',False):
            items=[x for x in items if x.get('feed')!=url]
            continue
        try:
            if kind == 'agenda_rio':
                rows=collect_agenda_rio(s)
            else:
                feed=fetch(url); rows=feed[{'abih':'eventos','exporio':'events','generic':'items'}[kind]] if isinstance(feed,dict) else feed
            if not isinstance(rows,list) or not rows: raise ValueError('Lista vazia ou invalida')
            valid=[]
            for x in rows[:5000]:
                try:
                    y=convert(x,kind,url)
                    if y: valid.append(y)
                except (ValueError,TypeError,AttributeError): continue
            if not valid: raise ValueError('Nenhum registro valido')
            items=[x for x in items if x.get('feed')!=url]+valid
            print(kind, 'registros validos:',len(valid))
        except Exception as e: print('Fonte indisponivel; preservando dados:',kind,e)
    if publish:
        blocked_images={s['url'] for s in sources if s.get('kind')=='agenda_rio' and not s.get('images_authorized')}
        for x in items:
            if x.get('feed') in blocked_images: x.pop('image',None)
    unique={}
    for x in items:
        if x.get('date') and (x.get('end_date') or x['date'])<today: continue
        key = tuple(norm(x.get(k)).strip() for k in ('name','bairro','address','date','time'))
        if key not in unique or not x.get('feed'):
            unique[key] = x
    result={'items':sorted(unique.values(),key=lambda x:(x.get('date',''),x.get('name','')))}
    target=path if publish else ROOT/'radar-preview.json'
    tmp=target.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    tmp.replace(target)
    print('Registros ativos:',len(result['items']),'Arquivo:',target.name)
if __name__=='__main__':
    parser=argparse.ArgumentParser(); mode=parser.add_mutually_exclusive_group(); mode.add_argument('--preview',action='store_true'); mode.add_argument('--publish',action='store_true'); args=parser.parse_args(); run(args.publish)
