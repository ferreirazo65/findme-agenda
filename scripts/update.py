"""Importa feeds JSON autorizados no formato documentado; sem APIs pagas."""
import json, pathlib, urllib.request, datetime
root=pathlib.Path(__file__).resolve().parents[1]
path=root/'public/agenda.json'
old=json.loads(path.read_text())['items']; sources=json.loads((root/'sources.json').read_text()); items=old[:]
for s in sources[:10]:
    try:
        if not s['url'].startswith('https://'): raise ValueError('HTTPS obrigatório')
        with urllib.request.urlopen(s['url'],timeout=20) as r: raw=r.read(2_000_001)
        if len(raw)>2_000_000: raise ValueError('Feed grande demais')
        feed=json.loads(raw); rows=feed['items'] if isinstance(feed,dict) else feed
        valid=[]
        for x in rows[:5000]:
            if not isinstance(x,dict) or not x.get('name') or x.get('category') not in ['Sambas','Eventos','Turismo','Gastronomia','Lazer','Carnaval']: continue
            if x.get('date'): datetime.date.fromisoformat(x['date'])
            valid.append({**{k:str(x.get(k,'')) for k in ['name','category','bairro','address','date','time','source']},'feed':s['url']})
        items=[x for x in items if x.get('feed')!=s['url']]+valid
    except Exception as e: print('Fonte indisponível; mantendo dados anteriores:',s.get('url'),e)
from zoneinfo import ZoneInfo
now=datetime.datetime.now(ZoneInfo('America/Sao_Paulo')).date().isoformat(); unique={}
for x in items:
    if x.get('date') and x['date']<now: continue
    key=tuple(' '.join(str(x.get(k,'')).lower().split()) for k in ['name','bairro','date','time']);unique[key]=x
path.write_text(json.dumps({'items':list(unique.values())},ensure_ascii=False,indent=2)+'\n')
