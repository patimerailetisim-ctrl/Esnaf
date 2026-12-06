import requests,re,json,os
from bs4 import BeautifulSoup
from PIL import Image
P=json.load(open('assets/proje_list.json')); ev=json.load(open('assets/evler.json'))
os.makedirs('images/projeler',exist_ok=True); os.makedirs('images/evler',exist_ok=True)
def dl(url,path):
    if os.path.exists(path): return True
    try: r=requests.get(url,timeout=40)
    except Exception: return False
    if r.status_code!=200: return False
    open(path+'.tmp','wb').write(r.content)
    try:
        Image.open(path+'.tmp').convert('RGB').save(path,quality=90)
        os.remove(path+'.tmp'); return True
    except Exception: os.remove(path+'.tmp'); return False
meta={}
for u,cat in P.items():
    sl=u.rstrip('/').split('/')[-1]
    s=BeautifulSoup(requests.get(u,timeout=30).text,'html.parser')
    ims=[i['src'] for i in s.find_all('img') if i.get('class') and ('project-image' in i['class'] or 'gallery-image' in i['class'])]
    seen=[];[seen.append(x) for x in ims if x not in seen]
    got=[]
    for k,im in enumerate(seen[:5]):
        p=f'images/projeler/{sl}_{k}.jpg'
        if dl(im,p): got.append(p)
    meta[sl]=got; print(sl,len(got),flush=True)
json.dump(meta,open('assets/proje_photos.json','w'),ensure_ascii=False,indent=1)
for sl,ph in ev['photos'].items():
    for k,im in enumerate(ph[:6]): dl(im,f'images/evler/{sl}_{k}.jpg')
print('EVLER OK',flush=True)
