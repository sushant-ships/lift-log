// usage: node vt_sheet.js <outdir> <view,view> <ex ids...>   -> one jpg per exercise: rows=views, cols = s 0, .5, 1
const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const out=process.argv[2],views=process.argv[3].split(','),ids=process.argv.slice(4);
const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const W=+(process.env.W||480),H=+(process.env.H||320);
const p=await b.newPage({viewport:{width:W,height:H}});p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto('http://localhost:8732/index.html?ex='+ids[0]);await p.addStyleTag({content:`#c{width:${W}px!important;height:${H}px!important}`});await p.waitForFunction('window.done',null,{timeout:90000});
const S=(process.env.S||'0,0.5,1').split(',').map(Number);
for(const id of ids){for(const vw of views){for(const s of S){await p.evaluate(([id,s,vw])=>window.shot(id,s,vw),[id,s,vw]);await p.screenshot({path:`${out}/${id}_${vw}_${s}.png`});}}}
await b.close();})();
