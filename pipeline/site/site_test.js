const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const ctx=await b.newContext({viewport:{width:390,height:844},deviceScaleFactor:2,hasTouch:true,isMobile:true});const p=await ctx.newPage();
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));p.on('console',m=>{if(m.type()==='error'||m.type()==='warning')errs.push(m.type()+': '+m.text().slice(0,200))});
p.on('requestfailed',r=>errs.push('REQFAIL '+r.url()));
await p.goto('http://localhost:8733/');
await p.waitForSelector('.demo.live',{timeout:90000});await p.waitForTimeout(1500);
await p.screenshot({path:'/tmp/ll_site1.png'});
// frame-rate probe: count rAF renders in 2 s (software GL here, so this is a floor)
const fps=await p.evaluate(()=>new Promise(r=>{let n=0;const t0=performance.now();const f=()=>{n++;if(performance.now()-t0<2000)requestAnimationFrame(f);else r(n/2)};requestAnimationFrame(f)}));
console.log('rAF fps (software GL)',fps);
// log a set
await p.fill('#w-0-0','400');await p.fill('#r-0-0','8');await p.click('[data-set="0-0"]');await p.waitForTimeout(400);
console.log('timer on:',await p.evaluate(()=>document.getElementById('timer').classList.contains('on')),'text',await p.textContent('#tt'),'label',await p.textContent('#tl2'));
console.log('warmup:',await p.textContent('#wu-00'));
await p.click('[data-set="0-1"]');await p.waitForTimeout(200);
console.log('set2 autofill w,r:',await p.inputValue('#w-0-1'),await p.inputValue('#r-0-1'));
await p.evaluate(()=>window.scrollTo(0,420));await p.waitForTimeout(500);await p.screenshot({path:'/tmp/ll_site2.png'});
// view buttons + slow
await p.evaluate(()=>window.scrollTo(0,0));await p.waitForTimeout(600);
await p.click('#ex-0 [data-view="side"]');await p.click('#ex-0 [data-slow]');await p.waitForTimeout(700);
console.log('side pressed:',await p.getAttribute('#ex-0 [data-view="side"]','aria-pressed'));
// scroll to second exercise: canvas should move
await p.evaluate(()=>document.getElementById('ex-1').scrollIntoView({block:'center'}));await p.waitForTimeout(2500);
console.log('active demo v:',await p.evaluate(()=>{const c=document.querySelector('canvas');return c&&c.parentElement.dataset.v}), 'live count', await p.evaluate(()=>document.querySelectorAll('.demo.live').length));
await p.screenshot({path:'/tmp/ll_site3.png'});
// finish
await p.evaluate(()=>document.getElementById('fin').scrollIntoView());await p.click('#fin');await p.click('#fin');await p.waitForTimeout(400);
console.log('modal:',(await p.textContent('#sheet')).slice(0,80));
await p.screenshot({path:'/tmp/ll_site4.png'});
await p.click('#mclose');await p.waitForSelector('.demo.live',{timeout:30000});await p.waitForTimeout(1200);
await p.screenshot({path:'/tmp/ll_site5.png',fullPage:false});
console.log('sessions stored:',await p.evaluate(()=>JSON.parse(localStorage.getItem('ll_sessions')).length),'draft:',await p.evaluate(()=>localStorage.getItem('ll_draft')));
await p.click('#v-his [data-view="back"]');await p.waitForTimeout(600);
await p.click('[data-tab="prg"]');await p.waitForTimeout(300);await p.screenshot({path:'/tmp/ll_site6.png'});
await p.click('[data-tab="log"]');await p.waitForSelector('.demo.live',{timeout:30000});
console.log('next day after Legs:',await p.textContent('.hero h2'),'| last line:',await p.evaluate(()=>{const l=document.querySelector('.last');return l?l.textContent:null}));
// horizontal overflow check
console.log('overflow px:',await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth));
console.log(errs.length?errs.join('\n'):'no errors');await b.close();})();
