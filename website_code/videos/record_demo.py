import asyncio, base64, io, subprocess
from playwright.async_api import async_playwright
from PIL import Image
W,H=1440,810
frames=[]
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); ctx=await b.new_context(viewport={'width':W,'height':H})
    pg=await ctx.new_page()
    await ctx.route('**/*', lambda r: r.abort() if any(k in r.request.url for k in ('huggingface','/models/','/ort/')) else r.continue_())
    await pg.goto('http://localhost:8099/codepath-recruiting-intelligence/'); await pg.wait_for_timeout(3000)
    await pg.add_style_tag(content="html{scroll-behavior:auto!important}")
    cdp=await ctx.new_cdp_session(pg)
    def on(ev):
      frames.append((ev['metadata']['timestamp'], ev['data']))
      asyncio.ensure_future(cdp.send('Page.screencastFrameAck',{'sessionId':ev['sessionId']}))
    cdp.on('Page.screencastFrame', on)
    await cdp.send('Page.startScreencast',{'format':'jpeg','quality':92,'maxWidth':W,'maxHeight':H,'everyNthFrame':1})
    # keep repainting so idle periods still produce frames
    await pg.evaluate("""(()=>{const d=document.createElement('div');d.style.cssText='position:fixed;left:0;bottom:0;width:1px;height:1px;opacity:0.01;z-index:9999';document.body.appendChild(d);let i=0;setInterval(()=>{d.style.background=(i++%2)?'#fff':'#fef'},33)})()""")
    async def wait(s): await pg.wait_for_timeout(int(s*1000))
    async def scroll_to(y, s=1.6):
      await pg.evaluate(f"""new Promise(r=>{{const a=scrollY,b={y},t0=performance.now(),d={s*1000};function f(t){{let k=Math.min(1,(t-t0)/d);k=k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2;scrollTo(0,a+(b-a)*k);k<1?requestAnimationFrame(f):r()}}requestAnimationFrame(f)}})""")
    async def sec(id, off=0): return await pg.evaluate(f"document.getElementById('{id}').getBoundingClientRect().top+scrollY-56+{off}")
    async def click(sel):
      await pg.locator(sel).first.scroll_into_view_if_needed(); await pg.locator(sel).first.click()
    # 1 hero
    await wait(3.5)
    # 2 where
    await scroll_to(await sec('where'),1.6); await wait(2.5)
    await scroll_to(await sec('where',230),1.0); await wait(2.5)
    await pg.get_by_role('button',name='+ local jobs').first.click(); await wait(2.2)
    await pg.get_by_role('button',name='Opportunity').first.click(); await wait(0.6)
    # 3 plan
    await scroll_to(await sec('plan'),2.0); await wait(3.5)
    await scroll_to(await sec('plan',320),1.2); await wait(5)
    # 4 skills
    await scroll_to(await sec('what'),2.0); await wait(5)
    # 5 doubts
    await scroll_to(await sec('doubts'),1.4); await wait(1.5)
    await scroll_to(await sec('doubts',260),1.0); await wait(3)
    # 6 kit
    await scroll_to(await sec('kit',280),1.6); await wait(1)
    await pg.get_by_role('button',name='#4 The University of Texas at Dallas').click(); await wait(3.2)
    await pg.get_by_role('button',name='Email to the department').click(); await wait(3.5)
    await pg.get_by_role('button',name='Email to the career center').click(); await wait(2.5)
    # 7 ask
    await scroll_to(await sec('ask'),1.8); await wait(1)
    await pg.click('#ask-input'); await pg.keyboard.type('Which schools in Texas should we target?', delay=45)
    await wait(0.5); await pg.keyboard.press('Enter'); await wait(2)
    await scroll_to(await sec('ask',250),1.2); await wait(5)
    # 8 downloads
    await scroll_to(await sec('ready',330),1.8); await wait(4)
    await cdp.send('Page.stopScreencast')
    await b.close()
asyncio.run(main())
frames.sort(key=lambda f:f[0]); print(len(frames))
t0=frames[0][0]; T=frames[-1][0]-t0; FPS=30
p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart','demo.mp4'],stdin=subprocess.PIPE)
j=0; cache=None; cj=-1
for n in range(int(T*FPS)):
  t=t0+n/FPS
  while j+1<len(frames) and frames[j+1][0]<=t: j+=1
  if j!=cj:
    im=Image.open(io.BytesIO(base64.b64decode(frames[j][1]))).convert('RGB')
    if im.size!=(W,H): im=im.resize((W,H))
    cache=im.tobytes(); cj=j
  p.stdin.write(cache)
p.stdin.close(); p.wait(); print('dur',T)
