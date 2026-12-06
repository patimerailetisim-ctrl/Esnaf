import requests,re,sys
from bs4 import BeautifulSoup
B="https://www.cankaya.bel.tr"
for p in sys.argv[1:]:
    r=requests.get(B+p if p.startswith('/') else p,timeout=30)
    s=BeautifulSoup(r.text,'html.parser')
    for t in s(['script','style','nav','header','footer']): t.decompose()
    txt=re.sub(r'\s+',' ',s.get_text(' '))
    print('=====',p,r.status_code,len(txt)); print(txt[:int(1800)])
