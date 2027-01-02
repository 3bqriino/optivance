// Renders the README pictures (EN + AR). Needs Node 22+ and CHROME=<path to Chrome/Edge headless>.
import {open} from "./cdp.mjs"; import {fileURLToPath, pathToFileURL} from "node:url"; import path from "node:path";
const here = path.dirname(fileURLToPath(import.meta.url));
const b = await open(1200, 1000, 1.5);
await b.send("Emulation.setDefaultBackgroundColorOverride", {color: {r: 0, g: 0, b: 0, a: 0}});
for (const lang of ["en", "ar"]) {
  await b.goto(pathToFileURL(path.join(here, "readme-images.html")).href + "?lang=" + lang);
  await b.sleep(800);
  for (const id of ["hero", "steps", "features", "trust", "roadmap"]) {
    const r = await b.ev(`(()=>{const r=document.getElementById("${id}").getBoundingClientRect();return {x:r.x,y:r.y+scrollY,width:r.width,height:r.height}})()`);
    await b.shot(path.join(here, "..", `readme-${id}-${lang}.png`), r);
  }
}
await b.close();
