// Optional real-browser QA. Node 22+; Chrome CDP must bind only to loopback.
// This script visits only the synthetic demo, never the client dashboard.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
const root=path.resolve('data/premium_dashboard/screenshots');
const preview='http://127.0.0.1:8504';
const titles={'Executive overview':'Executive Overview','Subdivision performance':'Subdivision Performance',
    'Feeder-event analysis':'Feeder Events','Regulatory compliance':'Regulatory Compliance',
    'Data quality':'Data Quality','Official reports':'Official Reports'};
await fs.mkdir(root,{recursive:true});
const response=await fetch('http://127.0.0.1:9224/json/new?about:blank',{method:'PUT'});
const target=await response.json();
await fs.writeFile(path.join(root,'browser_target.json'),JSON.stringify({id:target.id}));
const ws=new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
let seq=0;
const waiting=new Map();
ws.onmessage=e=>{const r=JSON.parse(e.data);if(waiting.has(r.id)){
    const [resolve,reject]=waiting.get(r.id);waiting.delete(r.id);
    r.error?reject(new Error(r.error.message)):resolve(r.result);
}};
function send(method,params={}) {return new Promise((resolve,reject)=>{
    const id=++seq;waiting.set(id,[resolve,reject]);ws.send(JSON.stringify({id,method,params}));
});}
async function evaluate(expression) {
    const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
    if(r.exceptionDetails)throw new Error('Browser QA expression failed');
    return r.result.value;
}
async function ready(page,timeout=60000,received=null,expectedStart=null) {
    const deadline=Date.now()+timeout;
    const expected={'Executive overview':2,'Subdivision performance':3,'Feeder-event analysis':2,
        'Regulatory compliance':2,'Data quality':3,'Official reports':0}[page];
    while(Date.now()<deadline) {
        const ok=await evaluate(`(() => {
            if(document.querySelector('[data-testid="stException"]')) return 'error';
            const banner=document.body.innerText.includes('SYNTHETIC DEMONSTRATION');
            const heading=[...document.querySelectorAll('h3')].some(e=>e.textContent.trim()===${JSON.stringify(titles[page])});
            const footer=document.body.innerText.includes('Aggregate query response:');
            const busy=document.querySelector('[data-testid="stApp"]')?.getAttribute('data-test-script-state');
            const plots=[...document.querySelectorAll('.js-plotly-plot')].filter(e=>e.querySelector('.main-svg')).length;
            const placeholders=document.querySelectorAll('[data-testid="stSkeleton"]').length;
            const metric=[...document.querySelectorAll('[data-testid="stMetric"]')]
                .find(e=>e.querySelector('[data-testid="stMetricLabel"]')?.textContent.trim()==='Received');
            const value=metric?.querySelector('[data-testid="stMetricValue"]')?.textContent.trim();
            const correct=${received===null?'true':`value===${JSON.stringify(received.toLocaleString('en-US'))}`};
            const first=document.querySelector('.js-plotly-plot')?.data?.[0]?.x?.[0];
            const correctDate=${expectedStart===null?'true':`String(first).startsWith(${JSON.stringify(expectedStart)})`};
            return banner && heading && footer && busy !== 'running' && !placeholders && plots >= ${expected} && correct && correctDate;
        })()`);
        if(ok==='error')throw new Error('Synthetic app reported an exception');
        if(ok)return;
        await new Promise(r=>setTimeout(r,150));
    }
    throw new Error('Synthetic page readiness timeout: '+page);
}
async function capture(name) {
    const r=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
    await fs.writeFile(path.join(root,name),Buffer.from(r.data,'base64'));
}
async function select(label,value) {
    await evaluate(`document.querySelector('button[aria-label="Expand sidebar"]')?.click()`);
    await new Promise(r=>setTimeout(r,200));
    const opened=await evaluate(`(() => {
        const box=[...document.querySelectorAll('[data-testid="stSidebar"] [data-testid="stSelectbox"]')]
            .find(e=>e.textContent.trim().startsWith(${JSON.stringify(label)}));
        const input=box?.querySelector('[role="combobox"]');if(!input)return false;
        box.querySelector('button')?.click();input.focus();return true;
    })()`);
    if(!opened)throw new Error('Filter control not found: '+label);
    await send('Input.dispatchKeyEvent',{type:'keyDown',key:'a',code:'KeyA',modifiers:2,windowsVirtualKeyCode:65});
    await send('Input.dispatchKeyEvent',{type:'keyUp',key:'a',code:'KeyA',modifiers:2,windowsVirtualKeyCode:65});
    await send('Input.insertText',{text:value});
    await send('Input.dispatchKeyEvent',{type:'keyDown',key:'ArrowDown',code:'ArrowDown',windowsVirtualKeyCode:40});
    await send('Input.dispatchKeyEvent',{type:'keyUp',key:'ArrowDown',code:'ArrowDown',windowsVirtualKeyCode:40});
    const deadline=Date.now()+10000;
    while(Date.now()<deadline) {
        const committedAt=performance.now();
        const clicked=await evaluate(`(() => {
            const option=[...document.querySelectorAll('[role="option"]')].find(e=>e.textContent.trim()===${JSON.stringify(value)});
            if(!option)return false;option.click();return true;
        })()`);
        if(clicked)return committedAt;
        await new Promise(r=>setTimeout(r,100));
    }
    throw new Error('Filter option not found: '+value);
}
try {
    await send('Page.enable');await send('Runtime.enable');
    await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1080,deviceScaleFactor:1,mobile:false});
    const start=performance.now();
    await send('Page.navigate',{url:preview});
    await ready('Executive overview',120000);
    const record={checked_at:new Date().toISOString(),
        app_sha256:crypto.createHash('sha256').update(await fs.readFile('dashboard/app.py')).digest('hex'),
        scope:'Actual local Chrome rendering; fictional synthetic data only; not hosted/client/projector acceptance',
        url:preview,initial_load_seconds:(performance.now()-start)/1000,pages:[]};
    record.theme=await evaluate(`({background:getComputedStyle(document.querySelector('[data-testid="stApp"]')).backgroundColor,
        sidebar:getComputedStyle(document.querySelector('[data-testid="stSidebar"]')).backgroundColor})`);
    const pages=['Executive overview','Subdivision performance','Feeder-event analysis',
        'Regulatory compliance','Data quality','Official reports'];
    for(const [index,page] of pages.entries()) {
        const began=performance.now();
        if(index) {
            const clicked=await evaluate(`(() => {
                const label=[...document.querySelectorAll('[data-testid="stSidebar"] label')]
                    .find(e=>e.textContent.trim().endsWith(${JSON.stringify(titles[page])}));
                if(!label)return false;label.click();return true;
            })()`);
            if(!clicked)throw new Error('Navigation control not found');
        }
        await ready(page);
        await new Promise(r=>setTimeout(r,250));
        const seconds=(performance.now()-began)/1000;
        const filename=String(index+1).padStart(2,'0')+'_'+page.toLowerCase().replaceAll(/[^a-z]+/g,'_')+'.png';
        await capture(filename);
        record.pages.push({page,seconds,screenshot:filename});
    }
    await evaluate(`[...document.querySelectorAll('[data-testid="stSidebar"] label')]
        .find(e=>e.textContent.trim().endsWith('Executive Overview')).click()`);
    await ready('Executive overview');
    const expectations=JSON.parse(await fs.readFile(path.resolve('data/premium_dashboard/filter_expectations.json'),'utf8'));
    record.filter_checks=[];
    record.filter_timing_definition='Selection commit to matching SQL count and rendered chart date range; typing/menu interaction is recorded separately.';
    for(const item of [{label:'Month',value:'2026-07',expected:expectations.july,start:'2026-07-01'},
                       {label:'Complaint category',value:'NO SUPPLY',expected:expectations.july_no_supply,start:'2026-07-01'}]) {
        const began=performance.now();const committed=await select(item.label,item.value);
        await ready('Executive overview',60000,item.expected,item.start);
        const seconds=(performance.now()-committed)/1000;
        record.filter_checks.push({...item,seconds,interaction_and_render_seconds:(performance.now()-began)/1000,
            within_two_seconds:seconds<=2,passed:true});
    }
    const resetStarted=performance.now();
    await evaluate(`[...document.querySelectorAll('[data-testid="stSidebar"] button')].find(e=>e.textContent.trim()==='Reset filters').click()`);
    await ready('Executive overview',60000,expectations.all,'2025-11-01');
    const resetSeconds=(performance.now()-resetStarted)/1000;
    record.filter_checks.push({label:'Reset filters',expected:expectations.all,seconds:resetSeconds,within_two_seconds:resetSeconds<=2,passed:true});
    await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
    await new Promise(r=>setTimeout(r,700));
    record.mobile={width:390,scroll_width:await evaluate('document.documentElement.scrollWidth')};
    await capture('07_mobile_overview.png');
    record.passed=record.mobile.scroll_width<=395 && record.theme.background==='rgb(11, 17, 32)' && record.theme.sidebar==='rgb(16, 27, 45)';
    await fs.writeFile(path.join(root,'browser_verification.json'),JSON.stringify(record,null,2)+'\n');
    console.log(JSON.stringify(record,null,2));
    if(!record.passed)process.exitCode=1;
} finally {ws.close();}
