"""Read-only Agenda Rio MCP adapter. Bounded preview; no transactions."""
import datetime as dt
import json
import re
import time
import pathlib
import urllib.request
import unicodedata
from zoneinfo import ZoneInfo
from urllib.parse import urlparse

TZ = ZoneInfo('America/Sao_Paulo')
QUERIES = [('category', c, label) for c,label in [('samba-e-pagode','Sambas'),('shows','Eventos'),('club','Eventos'),('shows-musica-e-festas','Eventos'),('festivais','Eventos'),('reveillon','Eventos'),('musica-eletronica','Eventos'),('gastronomia','Gastronomia')]] + [('q','Carnaval','Carnaval')]

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(s or '').casefold()) if not unicodedata.combining(c))

def safe_url(s):
    return s if isinstance(s,str) and urlparse(s).scheme=='https' and urlparse(s).hostname else ''

class Client:
    def __init__(self, url, cap):
        if url != 'https://agenda.rio.br/mcp': raise ValueError('Endpoint inesperado')
        self.url=url; self.cap=cap; self.calls=0
        self.headers={'Accept':'application/json, text/event-stream','Content-Type':'application/json','User-Agent':'FindMeRadar/3.1'}
        result=self.send('initialize',{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'Find Me Radar','version':'3.1'}})
        self.headers['MCP-Protocol-Version']=result['protocolVersion']
        self.send('notifications/initialized',None,True)
    def send(self, method, params, notification=False):
        if self.calls>=self.cap: raise ValueError('Limite de consultas atingido')
        if self.calls: time.sleep(.25)
        self.calls+=1
        body={'jsonrpc':'2.0','method':method}
        if not notification: body['id']=self.calls
        if params is not None: body['params']=params
        req=urllib.request.Request(self.url,data=json.dumps(body).encode('utf-8'),headers=self.headers,method='POST')
        with urllib.request.urlopen(req,timeout=15) as r:
            session=r.headers.get('Mcp-Session-Id')
            if session: self.headers['Mcp-Session-Id']=session
            if notification: return None
            raw=r.read(4_000_001)
            if len(raw)>4_000_000: raise ValueError('Resposta grande demais')
            txt=raw.decode('utf-8-sig')
        if txt.lstrip().startswith('{'): msg=json.loads(txt)
        else:
            messages=[]
            for block in txt.replace('\r\n','\n').split('\n\n'):
                data='\n'.join(line[5:].lstrip() for line in block.splitlines() if line.startswith('data:'))
                if data:
                    try: messages.append(json.loads(data))
                    except ValueError: pass
            msg=next((m for m in messages if m.get('id')==body['id']),{})
        if msg.get('id')!=body['id'] or 'error' in msg: raise ValueError('Resposta MCP invalida: '+str(msg.get('error','id')))
        return msg['result']
    def tool(self,name,args):
        r=self.send('tools/call',{'name':name,'arguments':args})
        if r.get('isError'): raise ValueError('Erro na ferramenta '+name)
        return json.loads(next(x['text'] for x in r['content'] if x['type']=='text'))

def classify(name, label, metadata=''):
    n=norm(name)
    m=norm(metadata)
    if re.search(r'\b(formatura escolar|evento privado|festa privada|somente convidados|treinamento|curso de|mototour)\b', n+' '+m): return None
    if re.search(r'\b(passatempo|violada rio|carioca)\b', n) and (n.strip() in ('passatempo','carioca') or 'violada rio' in n): return 'Eventos'
    if 'reveillon' in n: return 'Eventos'
    if re.search(r'carnaval|carnalagoa|carnavalesc', n): return 'Carnaval'
    if re.search(r'\b(funk|sertanejo|reggaeton|techno|trance)\b', n): return 'Eventos'
    if re.search(r'\b(sambas?|pagodes?)\b', n): return 'Sambas'
    if re.search(r'\b(funk|sertanejo|reggaeton|techno|trance)\b', m) and not re.search(r'\b(sambas?|pagodes?)\b', m): return 'Eventos'
    if re.search(r'\b(sambas?|pagodes?)\b', m): return 'Sambas'
    return label

def convert(x, label, url, now):
    name=x.get('title'); source=safe_url(x.get('url'))
    if not name or not source or not x.get('startDate'): return None
    start=dt.datetime.fromisoformat(x['startDate'].replace('Z','+00:00')).astimezone(TZ)
    end=dt.datetime.fromisoformat(x['endDate'].replace('Z','+00:00')).astimezone(TZ) if x.get('endDate') else None
    if end and end<now: return None
    if not end and start.date()<now.date(): return None
    label=classify(name,label,' '.join(str(x.get(k) or '') for k in ('category','categories','genre','keywords','description')))
    if label is None: return None
    purchase=x.get('purchase') or {}
    return dict(name=name,category=label,bairro=x.get('neighborhood') or x.get('city') or '',municipio=x.get('city') or '',address=', '.join(dict.fromkeys(v for v in [x.get('venue'),x.get('address')] if v)),date=start.date().isoformat(),end_date=(end or start).date().isoformat(),time=x.get('startTime') or '',source=source,feed=url,ticket_url=safe_url(purchase.get('url')),lat=x.get('lat'),lng=x.get('lng'),price=x.get('price'),slug=x.get('slug'))

def collect(s):
    cap=min(50,max(3,int(s.get('max_calls',20))))
    c=Client(s['url'],cap); now=dt.datetime.now(TZ); rows={}; pending=[]
    # First page of every category before following additional pages.
    queue=[(k,v,label,0) for k,v,label in QUERIES]
    reserve=min(10,max(0,int(s.get('max_detail_calls',5))))
    while queue and c.calls<cap-reserve:
        k,v,label,offset=queue.pop(0)
        data=c.tool('list_events',{k:v,'limit':50,'offset':offset,'upcoming_only':True,'sort':'date'})
        for x in data.get('events',[]):
            try: y=convert(x,label,s['url'],now)
            except (ValueError,TypeError,AttributeError): continue
            if y:
                key=(norm(y['name']).strip(),y['date'],y['time'],norm(y['address']).strip())
                old=rows.get(key)
                if not old or y['category']=='Carnaval': rows[key]=y
        nxt=data.get('nextOffset')
        if data.get('hasMore') and isinstance(nxt,int) and offset<nxt<=500: queue.append((k,v,label,nxt))
    if queue: print('Agenda Rio: coleta parcial por limite de consultas')
    # Cache local, fora de public; somente metadados, sem baixar imagens.
    cache_path=pathlib.Path(__file__).resolve().parents[1]/'.radar-cache.json'
    try:
        cache=json.loads(cache_path.read_text(encoding='utf-8'))
        if not isinstance(cache,dict): cache={}
    except (OSError,ValueError): cache={}
    stamp=now.timestamp()
    cache={k:v for k,v in cache.items() if isinstance(v,dict) and isinstance(v.get('stamp'),(int,float)) and 0<=stamp-v['stamp']<7*86400 and isinstance(v.get('data'),dict)}
    used=0
    excluded=[]
    for y in sorted(rows.values(),key=lambda x:(x['category'] not in ('Sambas','Carnaval'),x['date'],x['name'])):
        slug=y.get('slug')
        if not slug: continue
        entry=cache.get(slug)
        if entry: d=entry['data']
        elif used<reserve and c.calls<cap:
            try:
                used+=1
                d=c.tool('get_event',{'slug':slug})
                d={k:d.get(k) for k in ('description','imageUrl','organizers')}
                cache[slug]={'stamp':stamp,'data':d}
            except Exception as e:
                print('Detalhe indisponivel:',e); continue
        else: continue
        if isinstance(d.get('description'),str):
            y['description']=d['description']
            label=classify(y['name'],y['category'],d['description'])
            if label is None:
                excluded.append(y); continue
            y['category']=label
        if isinstance(d.get('organizers'),list):
            y['organizers']=[o['name'] for o in d['organizers'] if isinstance(o,dict) and isinstance(o.get('name'),str)]
        if s.get('images_authorized') and safe_url(d.get('imageUrl')): y['image']=d['imageUrl']
    try:
        tmp=cache_path.with_suffix('.tmp'); tmp.write_text(json.dumps(cache,ensure_ascii=False),encoding='utf-8'); tmp.replace(cache_path)
    except OSError as e: print('Cache indisponivel:',e)
    print('Agenda Rio: detalhes consultados:',used)
    print('Agenda Rio: chamadas MCP:',c.calls)
    return [y for y in rows.values() if y not in excluded]
