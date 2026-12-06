import asyncio, json, time
from playwright.async_api import async_playwright
async def main():
    out={}
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--no-sandbox"])
        for w,h,label,mob in [(1440,900,"desktop",False),(768,1024,"tablet",False),(390,844,"mobile",True)]:
            c=await b.new_context(viewport={"width":w,"height":h},is_mobile=mob,locale="tr-TR")
            p=await c.new_page()
            reqs=[];errs=[]
            sizes=[0]
            p.on("request",lambda r:reqs.append(r.url))
            p.on("console",lambda m:errs.append(m.text[:100]) if m.type=="error" else None)
            async def onresp(r):
                try:
                    b_=await r.body(); sizes[0]+=len(b_)
                except: pass
            p.on("response",lambda r:asyncio.ensure_future(onresp(r)))
            t=time.time()
            await p.goto("https://www.cankaya.bel.tr/",wait_until="load",timeout=60000)
            load=time.time()-t
            await p.wait_for_timeout(3000)
            m=await p.evaluate("""()=>{
              const imgs=[...document.images];
              const noalt=imgs.filter(i=>!i.hasAttribute('alt')||i.alt.trim()==='').length;
              const nav=performance.getEntriesByType('navigation')[0];
              const fcp=(performance.getEntriesByName('first-contentful-paint')[0]||{}).startTime;
              return {lang:document.documentElement.lang, viewport:!!document.querySelector('meta[name=viewport]'),
               h1:document.querySelectorAll('h1').length,h2:document.querySelectorAll('h2').length,h3:document.querySelectorAll('h3').length,
               imgs:imgs.length,noalt, links:document.querySelectorAll('a').length,
               landmarks:{header:document.querySelectorAll('header').length,nav:document.querySelectorAll('nav').length,main:document.querySelectorAll('main').length,footer:document.querySelectorAll('footer').length},
               ariaLabels:document.querySelectorAll('[aria-label]').length,
               overflowX:document.documentElement.scrollWidth>window.innerWidth+1, scrollW:document.documentElement.scrollWidth,
               dcl:nav.domContentLoadedEventEnd, loadEnd:nav.loadEventEnd, fcp:fcp,
               skip:!!document.querySelector('a[href^="#"][class*=skip],a.skip-link'),
               lazy:imgs.filter(i=>i.loading==='lazy').length, webp:imgs.filter(i=>/\\.webp/.test(i.src)).length,
               canonical:!!document.querySelector('link[rel=canonical]'), desc:!!document.querySelector('meta[name=description]'),
               og:!!document.querySelector('meta[property="og:title"]')}}""")
            m.update(requests=len(reqs),bytesKB=round(sizes[0]/1024),loadS=round(load,2),consoleErrors=len(errs),errSample=errs[:3])
            out[label]=m; print(label,json.dumps(m,ensure_ascii=False))
            if label=="mobile":
                try:
                    await p.mouse.click(262,48); await p.wait_for_timeout(900)
                    await p.screenshot(path="screenshots/mobile_390_menu.png")
                except Exception as e: print("menu fail",e)
            await c.close()
        await b.close()
    json.dump(out,open("assets/metrics.json","w"),ensure_ascii=False,indent=1)
asyncio.run(main())
