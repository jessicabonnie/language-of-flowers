# Matches Europeana-search NEW rows in research/manual-link-check-results.tsv against research/catalogue.md.
# Run from the repo root: python3 tools/europeana_dedupe.py --write  (rewrites the notes prefix and research/europeana-dedupe.md)
import re,unicodedata,sys,json
def norm(s):
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
    return re.findall(r'[a-z]+',s)
STOP=set('the a an of and or le la les des de du et ou with in to by for its their from is now first added on at containing being une un au aux par avec der die das und oder in mit zur nach nebst ein eine des'.split())
GEN=set('language langage flowers fleurs flower fleur blumensprache sprache blumen'.split())
def toks(s): return [t for t in norm(s) if t not in STOP and len(t)>1]
cat=[]
for l in open('research/catalogue.md',encoding='utf-8'):
    m=re.match(r'^\| ([^|]*) \| \[(.+?)\]\(#([^)]+)\) \| ([^|]*) \| ([^|]*) \|',l)
    if m: cat.append(dict(year=m.group(1).strip(),title=m.group(2),id=m.group(3),author=m.group(4),lang=m.group(5).strip()))
# add italic alt titles
txt=open('research/catalogue.md',encoding='utf-8').read()
for c in cat:
    m=re.search(r'<a id="%s"></a>\n### [^\n]*\n\n\*([^*\n]+)\*'%re.escape(c['id']),txt)
    c['alt']=m.group(1) if m else ''
def score(row,c):
    rt=set(toks(row['title'])); ct=set(toks(c['title']))|set(toks(c['alt']))
    sig_r=rt-GEN; sig_c=ct-GEN
    if not rt: return 0
    ov=len(rt&ct)/len(rt|ct) if rt|ct else 0
    sig=len(sig_r&sig_c)/max(1,len(sig_r)) if sig_r else (1.0 if not sig_c-set() and rt<=ct else 0.3)
    au=set(toks(row['author']))-{'mrs','author','text','mme','mlle','m'}; ca=set(toks(c['author']))
    a=1 if au and au&ca else 0
    return round(0.5*sig+0.3*ov+0.4*a,2)
p='research/manual-link-check-results.tsv'
rows=[l.split('\t') for l in open(p,encoding='utf-8').read().split('\n')]
out=[]
for r in rows:
    if len(r)<13 or r[0]!='NEW' or 'Europeana search page' not in r[12]: continue
    row=dict(title=r[2],author=r[3])
    best=max(cat,key=lambda c:score(row,c)); s=score(row,best)
    out.append((s,r[2][:70],r[3][:25],best['id'],best['title'][:50]))
for o in sorted(out): print(o)
print(len(out))

# ---- annotate
OVR={ # title-prefix -> id or None
 'Le Langage des Fleurs, Op.261':None,'Le langage des fleurs, Op.26':None,
 'Language of flowers, illustr. by K. Greenaway':'greenaway-language-of-flowers',
 'roses from "Floral Poetry':'jhs-floral-poetry','flora from "Floral Poetry':'jhs-floral-poetry',
 'The Language of flowers, with illustrative poetry; to which are now':'shoberl-language-of-flowers',
 'The language of flowers, with illustrative poetry; to which are now':'shoberl-language-of-flowers',
 'flora from "The Illustrated Language of Flowers Birthday Book':None,
 'Latest flower language or interpretations':'neueste-blumensprache-1860',
 '"The flower language or flowers are more pronounced':'eith-blumensprache-hohere-deutung',
 'Káan, op. 30':'kvetomluva?','Game':None,'Wedding dresses':None,'Collection':None,
 "The querist's birthday book":None,'Blumensprache, oder :':None,
 'Langage des Fleurs : Thlaspi':None,'Le Langage des fleurs, bouquet symbolique':None,
 'Latest flower language. Paperback':None,
}
GREEN={'Language of flowers':'greenaway-language-of-flowers'}
def decide(r):
    t,a=r[2],r[3]
    for k,v in OVR.items():
        if t.startswith(k): return v
    if 'Greenaway' in a: return 'greenaway-language-of-flowers'
    if 'Aubry' in a or 'AUBRY' in a: return 'aubry-langage-des-fleurs-cards'
    if 'Cappiello' in a or 'CAPPIELLO' in a or 'Courbe' in a or 'COURBE' in a: return None
    if re.fullmatch(r'The [Ll]anguage of [Ff]lowers',t.strip()) and not a: return 'GENERIC'
    row=dict(title=t,author=a); best=max(cat,key=lambda c:score(row,c)); s=score(row,best)
    if s>=0.6 or (s>=0.3 and best['id'] in ('rumpf-brief-und-geschaftschule','flora-unterhaltungsspiel','routledge-artistic-language-of-flowers','deutsche-blumensprache-sommersaison','jazmin-lenguaje-de-las-flores','neue-vervollstandigte-blumensprache','vollstandigste-blumensprache-1878','vollstandige-blumensprache-selam-occidents','neueste-blumensprache-1860','eith-blumensprache-hohere-deutung','shoberl-language-of-flowers')):
        return best['id']
    return None
if '--write' in sys.argv:
    from collections import defaultdict
    grp=defaultdict(list); new=[]; gen=[]
    for r in rows:
        if len(r)<13 or r[0]!='NEW' or 'Europeana search page' not in r[12]: continue
        d=decide(r); r[12]=re.sub(r'^Catalogue: [^.]*\. ','',r[12])
        if d=='GENERIC': r[12]='Catalogue: generic title with no author in the listing; open the item to match it. '+r[12]; gen.append(r)
        elif d: r[12]=f'Catalogue: matches `{d.rstrip("?")}`'+(' (tentative)' if d.endswith('?') else '')+' (another copy/record of a catalogued work). '+r[12]; grp[d].append(r)
        else: r[12]='Catalogue: no match, candidate new work. '+r[12]; new.append(r)
    open(p,'w',encoding='utf-8').write('\n'.join('\t'.join(r) for r in rows))
    md=['# Europeana search: dedupe against the catalogue','',
     'Source: the 10 pages of the Europeana search "language of flowers" OR "langage des fleurs" OR Blumensprache (231 results), pasted by Captain on 2026-12-11 and recorded as NEW rows in `manual-link-check-results.tsv`. Generated by matching titles and authors against `catalogue.md`; each row\'s notes now start with "Catalogue: ...".','',
     f'- Rows checked: {sum(map(len,grp.values()))+len(new)+len(gen)}',f'- Copies of catalogued works: {sum(map(len,grp.values()))} rows covering {len(grp)} catalogue entries',f'- Candidate new works: {len(new)} rows',f'- Generic title, unresolved: {len(gen)} rows','',
     '## Candidate new works (not in the catalogue)','','| Title | Author | Holding library | Europeana link |','|---|---|---|---|']
    for r in new: md.append(f'| {r[2]} | {r[3]} | {r[7]} | {r[1]} |')
    md+=['','## Generic "The language of flowers" rows (need the item page to match)','','| Holding library | Europeana link |','|---|---|']
    for r in gen: md.append(f'| {r[7]} | {r[1]} |')
    md+=['','## Copies of catalogued works','','| Catalogue id | Rows | Europeana links |','|---|---|---|']
    for k in sorted(grp): md.append(f'| `{k.rstrip("?")}`{" (tentative)" if k.endswith("?") else ""} | {len(grp[k])} | '+'<br>'.join(r[1] for r in grp[k])+' |')
    open('research/europeana-dedupe.md','w',encoding='utf-8').write('\n'.join(md)+'\n')
    print(len(new),len(gen),len(grp))
    for r in new: print(' NEW:',r[2][:70],'|',r[3][:30])
