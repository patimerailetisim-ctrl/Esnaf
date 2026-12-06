import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--no-sandbox"])
        c=await b.new_context(viewport={"width":1440,"height":900},device_scale_factor=1.5,locale="tr-TR")
        p=await c.new_page()
        await p.goto("https://www.cankaya.bel.tr/",wait_until="load",timeout=60000)
        await p.wait_for_timeout(2500)
        for name,txt in [("menu-kurumsal","Kurumsal"),("menu-hizmetler","Hizmetler"),("menu-duyurular","Duyurular"),("menu-nerede","Ne Nerede")]:
            try:
                el=p.locator("header, nav").get_by_text(txt,exact=False).first
                await el.hover(); await p.wait_for_timeout(900)
                await p.screenshot(path=f"screenshots/{name}.png",clip={"x":0,"y":0,"width":1440,"height":650})
                print("ok",name)
            except Exception as e: print("fail",name,str(e)[:80])
        # quick-access bars
        for name,txt in [("menu-basvurular","BAŞVURULAR"),("menu-ebelediye","E-BELEDİYE")]:
            try:
                await p.mouse.move(700,10)
                el=p.get_by_text(txt,exact=True).first
                await el.scroll_into_view_if_needed(); await el.click(); await p.wait_for_timeout(900)
                await p.screenshot(path=f"screenshots/{name}.png")
                print("ok",name)
            except Exception as e: print("fail",name,str(e)[:80])
        await b.close()
asyncio.run(main())
