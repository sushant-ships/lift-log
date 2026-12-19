// renders poster stills for every exercise + the heat map figure: node poster.js <outdir>
const {chromium}=require('playwright');
(async()=>{const out=process.argv[2];
const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const p=await b.newPage({viewport:{width:800,height:550},deviceScaleFactor:1.5});p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto('http://localhost:8732/index.html?ex=00');await p.addStyleTag({content:'body{background:radial-gradient(120% 90% at 50% 20%,#1c2230 0%,#10131a 55%,#0b0d12 100%)!important}#c{width:800px!important;height:550px!important}'});
await p.waitForFunction('window.done',null,{timeout:90000});
for(let i=0;i<23;i++){const id=String(i).padStart(2,'0');await p.evaluate(([id])=>window.shot(id,0.3,'default'),[id]);await p.screenshot({path:`${out}/${id}.jpg`,type:'jpeg',quality:78});}
await p.setViewportSize({width:450,height:600});await p.addStyleTag({content:'body{background:radial-gradient(90% 70% at 50% 30%,#172036 0%,#0e1119 60%,#0b0d12 100%)!important}#c{width:450px!important;height:600px!important}'});
await p.evaluate(()=>{window.v.showHeat({});window.v.renderOnce();window.v.renderOnce()});await p.screenshot({path:`${out}/heat.jpg`,type:'jpeg',quality:78});
await b.close();})();
