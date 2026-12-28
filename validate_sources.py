"""Validate article references against MediaWiki; no game-time network dependency."""
import urllib.request,urllib.parse,json,pathlib,concurrent.futures
p=pathlib.Path(__file__).parent
titles=sorted({l.split('~')[2] for l in (p/'rare_content.tsv').read_text().splitlines() if l and l[0] not in '#@'})
def check(chunk):
 params=dict(action='query',titles='|'.join(chunk),redirects=1,prop='info',format='json',formatversion=2)
 req=urllib.request.Request('https://en.wikipedia.org/w/api.php?'+urllib.parse.urlencode(params),headers={'User-Agent':'BinsagerGames-content/7.2 (https://github.com/ozaabi/binsager-games)'})
 with urllib.request.urlopen(req,timeout=45) as r:data=json.load(r)['query']
 links={x['from']:x['to'] for k in ('normalized','redirects') for x in data.get(k,[])}
 pages={x['title']:x for x in data['pages']}
 out={}
 for title in chunk:
  t=title
  for _ in range(6):
   if t not in links:break
   t=links[t]
  page=pages.get(t,{})
  out[title]={'resolved':t,'pageid':page.get('pageid'),'valid':bool(page.get('pageid'))}
 return out
all={}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
 for r in ex.map(check,[titles[i:i+25] for i in range(0,len(titles),25)]):all.update(r)
(p/'rare_source_validation.json').write_text(json.dumps(all,ensure_ascii=False,indent=2))
print('Verified',sum(x['valid'] for x in all.values()),'/',len(all))
print('Missing', [k for k,v in all.items() if not v['valid']])
