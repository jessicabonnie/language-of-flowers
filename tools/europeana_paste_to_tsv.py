# Turns one pasted Europeana search results page (markdown) into NEW rows in research/manual-link-check-results.tsv.
# Usage from repo root: python3 tools/europeana_paste_to_tsv.py <page-number> <paste.md> [itemid=skip-reason ...]
import re,sys
page=sys.argv[1]; txt=open(sys.argv[2],encoding='utf-8').read()
skip=dict(a.split('=',1) for a in sys.argv[3:]) # id=reason
p='research/manual-link-check-results.tsv'
L=open(p,encoding='utf-8').read().split('\n')
have=open(p,encoding='utf-8').read()
lines=[l.strip() for l in txt.split('\n')]
items=[];i=0
while i<len(lines):
    m=re.match(r'^\[(.+)\]\(https://www\.europeana\.eu/en/item/([^)]+)\)$',lines[i])
    if m:
        title=m.group(1).replace('&#39;',"'").replace('&amp;','&'); eid=m.group(2); meta=[]
        j=i+1
        while j<len(lines) and lines[j] and not lines[j].startswith('[') and not lines[j].startswith('*'): meta.append(lines[j]); j+=1
        items.append((title,eid,meta)); i=j
    else: i+=1
src=f"Found in Captain's paste of Europeana search page {page} of 10, 2026-12-11; item page not opened by Claude"
new=[];skipped=[];dup=[]
for title,eid,meta in items:
    url='https://www.europeana.eu/item/'+eid
    key=eid.split('/')[-1].replace('https___www_biodiversitylibrary_org_item_','bhl:')
    if key in skip: skipped.append(f"{title} ({key}, {skip[key]})"); continue
    if url in have or (key.startswith('bhl:') and f"biodiversitylibrary.org/item/{key[4:]}" in have) or (key.startswith('ark__12148_') and key[11:] in have):
        dup.append(key); continue
    lib=meta[-1] if meta else ''; author=meta[0] if len(meta)>1 else ''
    note='Search listing only'
    if key.startswith('bhl:'): lib+=' (via BHL)'; note=f"BHL item {key[4:]}; title may already be catalogued under another copy, check"
    if eid.startswith('9200143/'): note='Bodleian record'
    if eid.startswith('1542/'): note='Trade card (IMAGO)'
    lang='French' if re.search(r'[Ll]angage|fleurs',title) else 'German' if 'Blumen' in title else 'English' if re.search(r'[Ll]anguage|flowers',title) else ''
    new.append('\t'.join(['NEW',url,title,author,'','',lang,lib,'unsure','','','unsure' if not eid.startswith(('1542/','957/')) else 'no',note+'. '+src]))
for i,l in enumerate(L):
    if l.startswith('OK\thttps://www.europeana.eu/search?'):
        f=l.split('\t'); f[-1]=re.sub(r'pages 1-\d+ read',f'pages 1-{page} read',f[-1]); f[-1]=re.sub(r'pages \d+-10 not seen',f'pages {int(page)+1}-10 not seen' if int(page)<10 else 'all pages seen',f[-1])
        if skipped: f[-1]+=f" Skipped from page {page}: "+'; '.join(skipped)+'.'
        L[i]='\t'.join(f)
idx=max(i for i,l in enumerate(L) if 'europeana.eu' in l)
L[idx+1:idx+1]=new
open(p,'w',encoding='utf-8').write('\n'.join(L))
print('items',len(items),'new',len(new),'already',dup,'skipped',len(skipped))
