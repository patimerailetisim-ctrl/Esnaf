from PIL import Image, ImageDraw
import random
G="#0A8838"; D="#00352B"; M="#007B32"; L="#CFE8D8"; W="#FFFFFF"
S=2
def skyline(path,w=2400,h=640,seed=3):
    random.seed(seed)
    im=Image.new("RGBA",(w*S,h*S),(0,0,0,0)); d=ImageDraw.Draw(im)
    def rect(x0,y0,x1,y1,c): d.rectangle([x0*S,y0*S,x1*S,y1*S],fill=c)
    x=0
    cols=["#0F5C3C","#0C6B3A","#0A8838","#127A4C"]
    while x<w:
        bw=random.randint(70,150); bh=random.randint(160,420)
        c=random.choice(cols); rect(x,h-bh,x+bw,h,c)
        for yy in range(h-bh+20,h-30,36):
            for xx in range(x+14,x+bw-18,30):
                if random.random()<0.75: rect(xx,yy,xx+14,yy+18,"#CFE8D8" if random.random()<0.6 else "#9ACFAE")
        x+=bw+random.randint(4,18)
    # belediye binası (simge): orta bina
    cx=w//2; bw=520
    rect(cx-bw//2,h-300,cx+bw//2,h,W)
    rect(cx-bw//2-20,h-320,cx+bw//2+20,h-296,D)
    for i in range(7):
        rect(cx-bw//2+30+i*68,h-270,cx-bw//2+54+i*68,h-30,"#DCEFE3")
    rect(cx-bw//2,h-30,cx+bw//2,h,"#BFD9C8")
    d.polygon([((cx-bw//2-20)*S,(h-320)*S),((cx+bw//2+20)*S,(h-320)*S),(cx*S,(h-430)*S)],fill=G)
    rect(cx-3,h-520,cx+3,h-430,D); d.polygon([((cx+3)*S,(h-520)*S),((cx+70)*S,(h-500)*S),((cx+3)*S,(h-480)*S)],fill="#C8102E")
    d.ellipse([(cx-26)*S,(h-395)*S,(cx+26)*S,(h-343)*S],fill=W)
    d.ellipse([(cx-14)*S,(h-383)*S,(cx+14)*S,(h-355)*S],fill=G)
    # zemin
    rect(0,h-14,w,h,D)
    im=im.resize((w,h),Image.LANCZOS); im.save(path)
def digital(path,w=1400,h=900):
    im=Image.new("RGBA",(w*S,h*S),(0,0,0,0)); d=ImageDraw.Draw(im)
    def rr(b,r,c,o=None,wd=0): d.rounded_rectangle([v*S for v in b],r*S,fill=c,outline=o,width=wd*S)
    d.ellipse([60*S,60*S,1340*S,860*S],fill="#E6F3EB")
    rr((250,150,1000,600),26,D); rr((280,180,970,540),12,W)
    rr((280,180,970,240),12,G)
    for i,c in enumerate(["#FFFFFF"]*3): d.ellipse([(300+i*28)*S,200*S,(318+i*28)*S,218*S],fill=c)
    for r in range(2):
        for c in range(3):
            x=310+c*215;y=270+r*125
            rr((x,y,x+190,y+105),14,"#F1F7F3",o="#CFE0D5",wd=2)
            d.ellipse([(x+20)*S,(y+20)*S,(x+70)*S,(y+70)*S],fill=G)
            rr((x+20,y+80,x+150,y+90),5,"#B7CDBF")
    rr((560,600,690,660),6,"#B8C7BE"); rr((470,655,780,685),14,D)
    rr((900,330,1150,780),38,D); rr((916,355,1134,755),22,W)
    rr((916,355,1134,420),22,G)
    for i in range(4):
        y=445+i*75; rr((934,y,1116,y+58),12,"#F1F7F3"); d.ellipse([950*S,(y+12)*S,984*S,(y+46)*S],fill=G); rr((996,y+16,1100,y+26),5,"#B7CDBF"); rr((996,y+32,1070,y+40),4,"#D5E2DA")
    d.ellipse([1005*S,370*S,1045*S,410*S],fill=W)
    # bulut ve onay
    d.ellipse([90*S,120*S,200*S,190*S],fill=W); d.ellipse([130*S,95*S,230*S,170*S],fill=W); d.ellipse([170*S,120*S,260*S,190*S],fill=W)
    d.ellipse([1130*S,170*S,1290*S,330*S],fill=G); d.line([(1175*S,255*S),(1205*S,285*S),(1250*S,220*S)],fill=W,width=16*S)
    im.resize((w,h),Image.LANCZOS).save(path)
skyline("images/illustrations/skyline.png")
digital("images/illustrations/dijital_belediye.png")
