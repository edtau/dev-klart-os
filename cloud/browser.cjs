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
  try {
    await page.goto('http://127.0.0.1:6080/');
    await page.waitForSelector('body[data-connected=true]',{timeout:20000});
    await wait(8500);
    await page.screenshot({path:'evidence/menu.png'});
    await page.click('#enter');
    await wait(55000);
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
      await page.click('#left'); await wait(2000);
      const left = await pixels('one-left');
      await page.click('#files'); await wait(4500);
      await page.click('#right'); await wait(2000);
      const pair = await pixels('pair');
      assert(delta(left,pair)>0.025, 'second file manager on the right');
      await page.click('#terminal'); await wait(4000);
      const trio = await pixels('three-windows-phone');
      assert(delta(pair,trio)>0.025, 'terminal over file managers');
      await page.setViewportSize({width:1280,height:800});
      await wait(900);
      await pixels('three-windows');
      await page.click('#close'); await wait(2500);
      assert(delta(pair,await pixels('pair-again'))<0.015, 'restore both file managers');
      await page.click('#close'); await wait(2500);
      assert(delta(left,await pixels('left-again'))<0.015, 'restore first file manager');
      // Only exercise new controls when the guest contains the packaged workspace.
      const fs = require('node:fs');
      const manifest = 'build/cloud/image/packages.status';
      if (fs.existsSync(manifest) && fs.readFileSync(manifest,'utf8').includes('Package: klart-desktop\n')) {
        await page.click('#settings'); await wait(3800);
        const settings = await pixels('settings');
        assert(delta(left, settings) > .015, 'integrated settings');
        await page.click('#close'); await wait(2500);
        await page.click('#layout'); await wait(6500);
        const workspace = await pixels('workspace');
        assert(delta(restored, workspace) > .56, 'work layout');
        await page.click('#focus'); await wait(3200);
        assert(delta(workspace, await pixels('focus')) > .22, 'focus');
        await page.click('#focus'); await wait(3500);
        assert(delta(workspace, await pixels('returned')) < .10, 'restore focus');
        console.log('PASS integrated settings, layout and focus controls');
      }
      console.log('PASS terminal, search, narrow screen, two file managers and terminal');
      return;
    }
    throw Error('Could not verify interactive session');
  } finally {
    await page.screenshot({path:'evidence/last.png'}).catch(()=>{});
    await browser.close();
  }
})().catch(err=>{console.error(err);process.exit(1);});
