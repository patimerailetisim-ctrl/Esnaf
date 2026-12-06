import asyncio
from playwright.async_api import async_playwright
async def scroll_all(p):
    h=await p.evaluate("document.body.scrollHeight")
    y=0
    while y<h:
        await p.evaluate(f"window.scrollTo(0,{y})"); await p.wait_for_timeout(500); y+=600
        h=await p.evaluate("document.body.scrollHeight")
    await p.evaluate("window.scrollTo(0,0)"); await p.wait_for_timeout(800)
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--no-sandbox"])
        c=await b.new_context(viewport={"width":1440,"height":900},device_scale_factor=1.5,locale="tr-TR")
        p=await c.new_page()
        await p.goto("https://www.cankaya.bel.tr/",wait_until="load",timeout=60000)
        await p.wait_for_timeout(2000); await scroll_all(p)
        await p.screenshot(path="screenshots/homepage_full.png",full_page=True)
        H=await p.evaluate("document.body.scrollHeight"); print("H",H)
        for name,y in [("home-s2-haber",900),("home-s3-hizmet",1500),("home-s4-etkinlik-proje",2200),("home-s5-cankapp",3000),("home-s6-footer",H-900)]:
            await p.evaluate(f"window.scrollTo(0,{y})"); await p.wait_for_timeout(1200)
            await p.screenshot(path=f"screenshots/{name}.png")
        # mobile
        m=await b.new_context(viewport={"width":390,"height":844},device_scale_factor=2,is_mobile=True,has_touch=True,locale="tr-TR")
        q=await m.new_page(); await q.goto("https://www.cankaya.bel.tr/",wait_until="load",timeout=60000); await q.wait_for_timeout(2000)
        await scroll_all(q); await q.screenshot(path="screenshots/mobile_390_full.png",full_page=True)
        try:
            await q.locator("button[aria-label*=enu], .menu-toggle, #menu-toggle, header button").first.click(timeout=3000); await q.wait_for_timeout(800)
            await q.screenshot(path="screenshots/mobile_390_menu.png"); print("mobile menu ok")
        except Exception as e: print("mobile menu fail",str(e)[:80])
        await b.close()
asyncio.run(main())
