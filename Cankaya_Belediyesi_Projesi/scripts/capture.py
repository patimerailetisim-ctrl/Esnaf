import asyncio, json, sys
from playwright.async_api import async_playwright
B="https://www.cankaya.bel.tr"
PAGES={
 "kurumsal":B+"/sayfalar/kategori/kurumsal",
 "tarihce":B+"/sayfalar/tarihce",
 "rakamlarla":B+"/sayfalar/rakamlarla-cankaya",
 "mudurlukler":B+"/kurumsal/mudurlukler",
 "baskan":B+"/baskan",
 "misyon":B+"/sayfalar/misyonumuz-ve-vizyonumuz",
 "meclis":B+"/kurumsal/meclis-uyeleri",
 "hizmetler":B+"/hizmetler",
 "hizmet-sosyal":B+"/hizmetler/kategoriler/sosyal-hizmetler",
 "hizmet-saglik":B+"/hizmetler/kategoriler/saglik",
 "hizmet-veteriner":B+"/hizmetler/kategoriler/sokak-hayvanlari-hayvan-ve-veterinerlik",
 "hizmet-egitim":B+"/hizmetler/kategoriler/egitim-ve-kurslar",
 "hizmet-spor":B+"/hizmetler/kategoriler/spor-ve-saglik",
 "hizmet-vergi":B+"/hizmetler/kategoriler/vergi-odemesi",
 "hizmet-imar":B+"/hizmetler/kategoriler/imar-insaat-ve-yapilasma",
 "hizmet-zabita":B+"/hizmetler/kategoriler/zabita-pazar-ve-isyeri-denetimi",
 "hizmet-temizlik":B+"/hizmetler/kategoriler/sokak-temizligi-kamu-alanlari-bakim-ve-guvenligi",
 "basvuru-gunduz":B+"/hizmetler/gunduz-bakimevleri",
 "basvuru-evlilik":B+"/hizmetler/evlilik-basvurusu",
 "basvuru-veteriner":B+"/hizmetler/veterinerlik-islemleri",
 "basvuru-yol":B+"/hizmetler/yol-asfalt-kaldirim-islemleri",
 "basvuru-dijital-imar":B+"/hizmetler/dijital-imar-islemleri",
 "basvuru-portal":"https://basvuru.cankaya.bel.tr/",
 "kariyer":"https://kariyer.cankaya.bel.tr/",
 "e-belediye":"https://ebelediye.cankaya.bel.tr/",
 "e-belediye-sicil":"https://ebelediye.cankaya.bel.tr/Sicil/SicilAra/",
 "e-belediye-beyan":"https://ebelediye.cankaya.bel.tr/Beyan/GetirBeyanListesi",
 "e-belediye-maliyet":"https://ebelediye.cankaya.bel.tr/BinaBirimDegerleri/Index/",
 "e-belediye-vergi":"https://ebelediye.cankaya.bel.tr/Giris/Index/?returnURL=/Borc/Index/",
 "imar-durumu":"https://imardurumu.cankaya.bel.tr/",
 "dijital-cankaya":"https://dijital.cankaya.bel.tr/login",
 "vergi-adresleri":B+"/sayfalar/vergi-islemleri-ve-hizmet-adresleri",
 "haberler":B+"/haberler",
 "haber-detay":B+"/haberler/cankayada-aralik-ayi-sanatla-dolu-gececek",
 "duyurular-ihale":B+"/ihaleler",
 "askidaki-planlar":B+"/arsivler/askidaki-planlar",
 "meclis-kararlari":B+"/arsivler/meclis-kararlari",
 "eczane":B+"/nobetci-eczaneler",
 "etkinlikler":B+"/kultur-sanat",
 "projeler":B+"/projeler",
 "projeler-devam":B+"/projeler?category=3",
 "proje-detay":B+"/projeler/e-imar-uygulamasi",
 "proje-saglik-kart":B+"/projeler/saglik-kart",
 "rehber":B+"/rehber",
 "rehber-gunduz":B+"/rehber/gunduz-bakimevleri",
 "kent-rehberi":"https://kentrehberi.cankaya.bel.tr/",
 "hedef-kitle":B+"/hedef-kitleler/aile",
 "iletisim":B+"/iletisim",
}
async def shot(ctx,name,url,full=False,out="screenshots"):
    p=await ctx.new_page()
    try:
        r=await p.goto(url,wait_until="load",timeout=45000)
        await p.wait_for_timeout(2500)
        await p.screenshot(path=f"{out}/{name}.png",full_page=full)
        t=await p.title()
        print("OK",name,r.status if r else None,t[:50],p.url[:70],flush=True)
        res=(name,r.status if r else None,t,p.url)
    except Exception as e:
        print("FAIL",name,str(e)[:100],flush=True); res=(name,None,str(e)[:80],url)
    await p.close(); return res
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--no-sandbox"])
        d=await b.new_context(viewport={"width":1440,"height":900},device_scale_factor=1.5,locale="tr-TR")
        log=[]
        log.append(await shot(d,"homepage","https://www.cankaya.bel.tr/"))
        log.append(await shot(d,"homepage_full","https://www.cankaya.bel.tr/",full=True))
        for n,u in PAGES.items(): log.append(await shot(d,n,u))
        m=await b.new_context(viewport={"width":390,"height":844},device_scale_factor=2,is_mobile=True,has_touch=True,locale="tr-TR")
        log.append(await shot(m,"mobile_390","https://www.cankaya.bel.tr/"))
        log.append(await shot(m,"mobile_390_full","https://www.cankaya.bel.tr/",full=True))
        t=await b.new_context(viewport={"width":768,"height":1024},device_scale_factor=2,locale="tr-TR")
        log.append(await shot(t,"tablet_768","https://www.cankaya.bel.tr/"))
        json.dump(log,open("assets/capture_log.json","w"),ensure_ascii=False,indent=1)
        await b.close()
asyncio.run(main())
