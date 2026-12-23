// Real browser test of the private, local noVNC bridge on an Actions runner.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');

(async () => {
  const browser = await chromium.launch({executablePath: '/usr/bin/google-chrome', headless:true});
  const page = await browser.newPage({viewport:{width:1280, height:800}});
  page.on('pageerror', e => console.error('Page:',e));
  page.on('console', e => console.log('Console:', e.text().slice(0,200)));
  page.on('requestfailed', r => console.error('Missing:',r.url()));
  const wait = ms => page.waitForTimeout(ms);
  async function pixels(name) {
    await page.screenshot({path:'evidence/'+name+'.png'});
    return page.locator('#screen canvas').first().evaluate(c=>{
      const ctx=c.getContext('2d');
      const p=ctx.getImageData(0,0,c.width,c.height).data;
      const out=[];
      for(let i=0;i<p.length;i+=4*43) out.push(p[i],p[i+1],p[i+2]);
      return out;
    });
  }
  function delta(a,b) {
    if (a.length !== b.length) return 1;
    return a.reduce((n,x,i)=>n+(Math.abs(x-b[i])>6),0)/a.length;
  }
  // As shown_again in scripts/smoke: where `covered` hid the window seen `alone`, the share of it
  // that shows again in `after`. Light windows over light windows change little of the screen.
  function shownAgain(desktop, alone, covered, after) {
    if (![alone, covered, after].every(x => x.length === desktop.length)) return 0;
    const over = [];
    for (let i = 0; i < alone.length; i++)
      if (Math.abs(alone[i]-desktop[i]) > 6 && Math.abs(alone[i]-covered[i]) > 6) over.push(i);
    if (over.length < Math.max(1, Math.floor(alone.length / 2000))) return 0;
    return over.filter(i => Math.abs(after[i]-alone[i]) <= 6).length / over.length;
  }
  try {
    await page.goto('http://127.0.0.1:6080/');
    await page.waitForSelector('body[data-connected=true]',{timeout:20000});
    await wait(8500);
    await page.screenshot({path:'evidence/menu.png'});
    await page.click('#enter');
    await wait(55000);
    await page.click('#escape'); await wait(2000);  // KLART's first start sheet (welcome.py).
    for(let i=0;i<8;i++){
      const before=await pixels('desktop');
      await page.click('#terminal'); await wait(5000);
      const opened=await pixels('terminal');
      await page.click('#close'); await wait(3500);
      const restored=await pixels('restore');
      console.log('terminal',delta(before,opened),delta(before,restored));
      if(delta(before,opened)<0.035 || delta(before,restored)>0.015)continue;
      await page.click('#find'); await wait(4000);
      const menu=await pixels('search');
      await page.click('#escape'); await wait(2700);
      console.log('search',delta(restored,menu));
      assert(delta(restored,menu)>0.012);
      assert(delta(restored,await pixels('final'))<0.015);
      await page.setViewportSize({width:412,height:850});
      await page.click('#files'); await wait(5500);
      assert(delta(restored,await pixels('phone'))>0.025);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
      const explorer = await pixels('explorer-phone');
      await page.click('#terminal'); await wait(4000);
      const front = await pixels('terminal-in-front-phone');
      assert(delta(explorer, front)>0.025, 'terminal opens over the explorer');
      await page.setViewportSize({width:1280,height:800});
      await wait(900);
      const terminal = await pixels('terminal-in-front');
      await page.click('#switch'); await wait(3500);
      const back = await pixels('explorer-back');
      await page.click('#close'); await wait(3500);
      const alone = await pixels('terminal-again');
      assert(delta(back, alone)>0.025, 'closing leaves the terminal');
      // The explorer on top hid part of the terminal, which shows there again once it is alone;
      // had Alt + Tab done nothing, Alt + F4 would have closed the terminal instead.
      const shown = shownAgain(restored, alone, back, terminal);
      console.log('Alt+Tab back, terminal shown again', delta(terminal, back), shown);
      assert(shown >= 0.6, 'Alt+Tab brings the explorer back on top');
      await page.click('#close'); await wait(3500);
      assert(delta(restored, await pixels('desktop-again'))<0.015, 'empty desktop again');
      // Only exercise new controls when the guest contains the packaged workspace.
      const fs = require('node:fs');
      const manifest = 'build/cloud/image/packages.status';
      if (fs.existsSync(manifest) && fs.readFileSync(manifest,'utf8').includes('Package: klart-desktop\n')) {
        await page.click('#settings'); await wait(3800);
        const settings = await pixels('settings');
        assert(delta(restored, settings) > .015, 'integrated settings');
        await page.click('#close'); await wait(2500);
        console.log('PASS integrated settings');
      }
      console.log('PASS terminal, search, narrow screen, explorer, terminal and Alt+Tab');
      return;
    }
    throw Error('Could not verify interactive session');
  } finally {
    await page.screenshot({path:'evidence/last.png'}).catch(()=>{});
    await browser.close();
  }
})().catch(err=>{console.error(err);process.exit(1);});
