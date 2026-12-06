import requests,re,json,os
from bs4 import BeautifulSoup
from PIL import Image
B="https://www.cankaya.bel.tr"
os.makedirs('images/haber',exist_ok=True)
def dl(url,path):
    if os.path.exists(path): return True
    try: r=requests.get(url,timeout=40)
    except Exception: return False
    if r.status_code!=200: return False
    open(path+'.tmp','wb').write(r.content)
    try: Image.open(path+'.tmp').convert('RGB').save(path,quality=90); os.remove(path+'.tmp'); return True
    except Exception: os.remove(path+'.tmp'); return False
meta={}
for name,p in [('asfalt','/hizmetler/yol-asfalt-kaldirim-islemleri'),('veteriner','/hizmetler/veterinerlik-islemleri'),('evler','/hizmetler/cankaya-evleri'),('kadin','/hizmetler/kadin-siginmaevi'),('bebek','/hizmetler/hos-geldin-bebek'),('kadinemegi','/hizmetler/kadin-emegi-stantlari'),('ataparkbostan','/hizmetler/ata-kent-bostani'),('mutlukent','/hizmetler/mutlukent-kent-bostani'),('temizlik','/hizmetler/sokak-temizligi-gorus-ve-talebi'),('geridonusum','/hizmetler/mobil-atik-getirme-merkezi')]:
    r=requests.get(B+p)
    if r.status_code!=200: print('yok',p); continue
    s=BeautifulSoup(r.text,'html.parser')
    L=[]
    for a in s.find_all('a',href=True):
        if '/haberler/' in a['href'] and a['href'] not in L: L.append(a['href'])
    for j,l in enumerate(L[:3]):
        d=BeautifulSoup(requests.get(l).text,'html.parser')
        title=d.title.string.replace(' - Çankaya Belediyesi','').strip()
        ims=[i['src'] for i in d.find_all('img') if i.get('class') and ('news-image' in i['class'] or 'gallery-image' in i['class'])]
        got=[]
        for k,im in enumerate(ims[:2]):
            f=f'images/haber/{name}_{j}_{k}.jpg'
            if dl(im,f): got.append(f)
        meta[f'{name}_{j}']={'title':title,'url':l,'imgs':got}; print(name,j,title[:60],len(got),flush=True)
json.dump(meta,open('assets/haber_photos.json','w'),ensure_ascii=False,indent=1)
print('NEWS OK')
