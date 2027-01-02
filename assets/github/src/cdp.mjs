import {spawn} from "node:child_process"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
const EXE=process.env.CHROME||"chrome";
export async function open(w,h,scale=2){
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),"opt-"));
  const p=spawn(EXE,["--headless","--remote-debugging-port=0","--user-data-dir="+dir,"--hide-scrollbars","about:blank"],{stdio:["ignore","ignore","pipe"]});
  const ws=await new Promise(r=>{let b="";p.stderr.on("data",d=>{b+=d;const m=b.match(/ws:\/\/\S+/);if(m)r(m[0])})});
  const port=new URL(ws).port; const t=(await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x=>x.type==="page");
  const s=new WebSocket(t.webSocketDebuggerUrl); await new Promise(r=>s.onopen=r); let id=0; const q=new Map();
  s.onmessage=e=>{const m=JSON.parse(e.data); if(m.id){q.get(m.id)(m);q.delete(m.id)}};
  const send=(method,params={})=>new Promise((r,j)=>{const i=++id;q.set(i,m=>m.error?j(new Error(m.error.message)):r(m.result));s.send(JSON.stringify({id:i,method,params}))});
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const size=(w,h,sc=scale)=>send("Emulation.setDeviceMetricsOverride",{width:w,height:h,deviceScaleFactor:sc,mobile:false});
  await send("Page.enable"); await size(w,h);
  const ev=async x=>{const r=await send("Runtime.evaluate",{expression:x,awaitPromise:true,returnByValue:true}); if(r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description||"eval"); return r.result.value};
  return {send,ev,sleep,size,
    goto:async u=>{await send("Page.navigate",{url:u});await sleep(900);await ev("document.fonts.ready.then(()=>1)")},
    shot:async(f,clip)=>{const r=await send("Page.captureScreenshot",{format:"png",captureBeyondViewport:!!clip,...(clip?{clip:{...clip,scale:1}}:{})});fs.writeFileSync(f,Buffer.from(r.data,"base64"))},
    close:async()=>{await send("Browser.close").catch(()=>{}); p.kill(); await sleep(300); try{fs.rmSync(dir,{recursive:true,force:true})}catch{}}};
}
