// mic.js 檢查：Edge headless 經 CDP。跑法：node tests/mic.test.mjs 或 node --test（需 Python、Edge、Node 22+）；結束碼：0 全過｜1 有不過
// 驗：(a) demo.html 與儀表板（假資料、第 9 區）無 console error；(b) 有 SpeechRecognition 時出 .mic 鈕、點擊 aria-pressed、結果插游標處、自行結束以同一物件自動續聽、無權限停、念時改字／刪字／移游標後續念以框現值為準、儀表板 #termIn e2e；(c) 刪掉後不出鈕
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
const UI = path.dirname(import.meta.dirname);
const DASH = path.join(UI, "..", "..", "dashboard");
const PROF = fs.mkdtempSync(path.join(process.env.MIC_TMP || os.tmpdir(), "mic-prof-"));
const EDGE = process.env.EDGE_PATH || path.join(process.env["ProgramFiles(x86)"] || "", "Microsoft", "Edge", "Application", "msedge.exe");
const PORT = 47890;
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(fn, ms, step = 100) { const t0 = Date.now(); while (Date.now() - t0 < ms) { try { const v = await fn(); if (v) return v; } catch {} await sleep(step); } return null; }

const env = { ...process.env, PYTHONDONTWRITEBYTECODE: "1" };
const srv = spawn("python", ["-X", "utf8", path.join(DASH, "app", "core", "server.py"), "--no-browser", "--port", String(PORT)], { env });
// msWindowTabManagerPublic：Edge 向 Windows 登記分頁進 Alt+Tab；強殺後登記不撤成殘影（卡 487），故停用並先 Browser.close
const edge = spawn(EDGE, ["--headless=new", "--disable-features=msWindowTabManagerPublic", "--remote-debugging-port=0", "--user-data-dir=" + PROF, "about:blank"]);
const edgeExit = new Promise(r => edge.on("exit", r));
let port, ws;
const stopAll = async () => {
  try { if (ws?.readyState === 1) ws.send(JSON.stringify({ id: 1e9, method: "Browser.close" })); } catch {}
  await Promise.race([edgeExit, sleep(3000)]);
  try { ws?.close(); } catch {} edge.kill(); srv.kill(); spawn("taskkill", ["/PID", String(edge.pid), "/T", "/F"]); spawn("taskkill", ["/PID", String(srv.pid), "/T", "/F"]); };
test("mic.js", async (t) => {
const check = (k, v) => t.test(k, () => assert.ok(v));
try {
  await until(() => (port = fs.readFileSync(path.join(PROF, "DevToolsActivePort"), "utf8").split("\n")[0]), 15000);
  const ver = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
  ws = new WebSocket(ver.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let id = 0; const pend = {}, errs = {};
  ws.onmessage = m => {
    const j = JSON.parse(m.data);
    if (j.id && pend[j.id]) { pend[j.id](j.result || j); delete pend[j.id]; }
    const s = j.sessionId; if (!s) return;
    const E = errs[s] ||= [];
    if (j.method === "Runtime.exceptionThrown") E.push("exception " + j.params.exceptionDetails.text);
    if (j.method === "Runtime.consoleAPICalled" && j.params.type === "error") E.push("console.error " + (j.params.args[0]?.value ?? ""));
    if (j.method === "Log.entryAdded" && j.params.entry.level === "error") E.push("log " + j.params.entry.text + " " + (j.params.entry.url || ""));
  };
  const cdp = (method, params = {}, sessionId) => new Promise(r => { pend[++id] = r; ws.send(JSON.stringify({ id, method, params, sessionId })); });
  // support=true：換成假 SpeechRecognition；false：刪掉兩個名稱
  async function open(url, support) {
    const { targetId } = await cdp("Target.createTarget", { url: "about:blank" });
    const { sessionId } = await cdp("Target.attachToTarget", { targetId, flatten: true });
    await cdp("Runtime.enable", {}, sessionId); await cdp("Log.enable", {}, sessionId); await cdp("Page.enable", {}, sessionId);
    const stub = support
      ? `window.SpeechRecognition = class { start(){ window.__rec = this; window.__starts = (window.__starts || 0) + 1; } stop(){ this.onend && this.onend(); } };
         window.__say = list => window.__rec.onresult({ results: list.map(([t, f]) => Object.assign([{ transcript: t }], { isFinal: !!f })) });`
      : `delete window.SpeechRecognition; delete window.webkitSpeechRecognition; window.SpeechRecognition = undefined; window.webkitSpeechRecognition = undefined;`;
    await cdp("Page.addScriptToEvaluateOnNewDocument", { source: stub + (support ? "delete window.webkitSpeechRecognition;" : "") }, sessionId);
    await cdp("Page.navigate", { url }, sessionId);
    const ev = async expr => (await cdp("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true }, sessionId)).result?.value;
    return { ev, errs: () => errs[sessionId] || [], close: () => cdp("Target.closeTarget", { targetId }) };
  }
  await until(async () => (await fetch(`http://127.0.0.1:${PORT}/`)).ok, 15000);

  // demo.html
  const demoUrl = "file:///" + path.join(UI, "demo.html").replace(/\\/g, "/");
  let p = await open(demoUrl, true);
  await until(() => p.ev("!!document.querySelector('.mic')"), 4000);
  await check("demo：支援時出 .mic 鈕", await p.ev("document.querySelectorAll('.mic').length") === 1);
  await check("demo：鈕屬性 aria-label、aria-pressed=false、type=button", await p.ev("(b=>b.getAttribute('aria-label')==='語音輸入'&&b.getAttribute('aria-pressed')==='false'&&b.type==='button')(document.querySelector('.mic'))"));
  // 點擊→錄音中；結果插游標處
  await p.ev("(()=>{const i=document.getElementById('f7');i.value='ABCD';i.focus();i.setSelectionRange(2,2);window.__n=0;i.addEventListener('input',()=>window.__n++);document.querySelector('.mic').click();})()");
  await check("demo：錄音中 aria-pressed=true", await p.ev("document.querySelector('.mic').getAttribute('aria-pressed')") === "true");
  await check("demo：continuous、interimResults 皆開", await p.ev("window.__rec.continuous === true && window.__rec.interimResults === true"));
  await p.ev("window.__rec.onresult({results:[[{transcript:'你好'}]]})");
  await check("demo：結果插游標處並觸發 input", await p.ev("document.getElementById('f7').value") === "AB你好CD" && await p.ev("window.__n") >= 1);
  // 瀏覽器自行結束（未按停）→ 自動續聽，新結果接在後面
  await p.ev("(()=>{window.__s0=window.__starts;window.__old=window.__rec;window.__rec.onend();})()");
  await check("demo：自行結束後以同一物件自動續聽、仍 aria-pressed=true", await p.ev("window.__starts === window.__s0 + 1 && window.__rec === window.__old") && await p.ev("document.querySelector('.mic').getAttribute('aria-pressed')") === "true");
  await p.ev("window.__rec.onresult({results:[[{transcript:'世界'}]]})");
  await check("demo：續聽結果接續前句", await p.ev("document.getElementById('f7').value") === "AB你好世界CD");
  await p.ev("document.querySelector('.mic').click()");
  await check("demo：再點停止，aria-pressed=false", await p.ev("document.querySelector('.mic').getAttribute('aria-pressed')") === "false");
  // 無權限：不續聽
  await p.ev("document.querySelector('.mic').click()");
  await p.ev("(()=>{window.__s0=window.__starts;window.__rec.onerror({error:'not-allowed'});window.__rec.onend();})()");
  await check("demo：無權限時停、不續聽", await p.ev("window.__starts === window.__s0") && await p.ev("document.querySelector('.mic').getAttribute('aria-pressed')") === "false");
  // 編輯情境：U＝模擬使用者動手（keydown＋改值＋input）
  await p.ev(`window.__U=(v,pos,key)=>{const i=document.getElementById('f7');i.dispatchEvent(new KeyboardEvent('keydown',{key:key||'a',bubbles:true}));i.value=v;const q=pos==null?v.length:pos;i.setSelectionRange(q,q);i.dispatchEvent(new Event('input',{bubbles:true}));};
    window.__go=()=>{const i=document.getElementById('f7');i.value='';i.focus();i.setSelectionRange(0,0);document.querySelector('.mic').click();};`);
  const F7 = "document.getElementById('f7').value";
  // 念→改字→續念
  await p.ev("__go();__say([['今天天氣',0]]);__say([['今天天氣很好',1]]);__U('今天天氣不好')");
  await p.ev("__say([['今天天氣很好',1],['我們出去',0]])");
  await check("編輯：改字後續念，前文以使用者為準", await p.ev(F7) === "今天天氣不好我們出去");
  await p.ev("__say([['今天天氣很好',1],['我們出去吧',1]])");
  await check("編輯：改字後續句定稿", await p.ev(F7) === "今天天氣不好我們出去吧");
  // 念到一半（未定稿）改字：已入框字以使用者為準，同句後續只插新增字
  await p.ev("__say([['今天天氣很好',1],['我們出去吧',1],['晚上',0]]);__U('今天天氣不好我們出去吧早上')");
  await p.ev("__say([['今天天氣很好',1],['我們出去吧',1],['晚上吃飯',1]])");
  await check("編輯：未定稿時改字，同句續字接在使用者文字後", await p.ev(F7) === "今天天氣不好我們出去吧早上吃飯");
  await p.ev("document.querySelector('.mic').click()");
  // 念→刪字→續念
  await p.ev("__go();__say([['你好嗎',0]]);__U('你好',null,'Backspace')");
  await p.ev("__say([['你好嗎朋友',0]])");
  await check("刪字：刪掉的字不回來，續念接上", await p.ev(F7) === "你好朋友");
  await p.ev("__say([['你好嗎朋友',1],['再見',0]])");
  await check("刪字：下句接續", await p.ev(F7) === "你好朋友再見");
  await p.ev("__U('',0,'Backspace');__say([['你好嗎朋友',1],['再見',1]])");
  await check("刪字：全刪後同句定稿不回復舊字", await p.ev(F7) === "");
  await p.ev("__say([['你好嗎朋友',1],['再見',1],['重來',0]])");
  await check("刪字：全刪後下句從空框起", await p.ev(F7) === "重來");
  await p.ev("document.querySelector('.mic').click()");
  // 游標移中間續念
  await p.ev("__go();__say([['甲乙丙丁',1]]);(()=>{const i=document.getElementById('f7');i.setSelectionRange(2,2);i.dispatchEvent(new MouseEvent('mouseup',{bubbles:true}));})()");
  await p.ev("__say([['甲乙丙丁',1],['中',0]])");
  await check("游標：移中間後插游標處", await p.ev(F7) === "甲乙中丙丁");
  await p.ev("__say([['甲乙丙丁',1],['中間',1]])");
  await check("游標：中間插入定稿、游標在插入字後", await p.ev(F7) === "甲乙中間丙丁" && await p.ev("document.getElementById('f7').selectionStart") === 4);
  // onend 自動重啟後不回復舊字
  await p.ev("__say([['甲乙丙丁',1],['中間',1],['尾',0]]);__U('甲乙')");
  await p.ev("window.__rec.onend();__say([['再來',0]])");
  await check("續聽：重啟後以框現值為準、不回復舊字", await p.ev(F7) === "甲乙再來");
  await p.ev("window.__rec.onend();__say([['一',0]]);window.__rec.onend();__say([['二',1]])");
  await check("續聽：多次自行結束仍連續、aria-pressed=true", await p.ev(F7) === "甲乙再來一二" && await p.ev("document.querySelector('.mic').getAttribute('aria-pressed')") === "true");
  // 外部清空（送出後頁面清框）：下句從空框起
  await p.ev("__say([['二',1],['三',0]]);document.getElementById('f7').value='';__say([['二',1],['三四',0]])");
  await check("外部清空：舊字不回寫，只插新增字", await p.ev(F7) === "四");
  await p.ev("__say([['二',1],['三四',1],['五',0]])");
  await check("外部清空：下句接續", await p.ev(F7) === "四五");
  // 再按才停；停後辨識結果不再寫入
  await p.ev("document.querySelector('.mic').click()");
  await check("停止：再按 aria-pressed=false", await p.ev("document.querySelector('.mic').getAttribute('aria-pressed')") === "false");
  // Shift 等修飾鍵不算動手
  await p.ev("__go();__say([['六',0]]);document.getElementById('f7').dispatchEvent(new KeyboardEvent('keydown',{key:'Shift',bubbles:true}));__say([['六七',0]])");
  await check("修飾鍵：按 Shift 不打斷本句", await p.ev(F7) === "六七");
  await p.ev("document.querySelector('.mic').click()");
  await check("demo：無 console error", p.errs().length === 0);
  if (p.errs().length) console.log("  ", p.errs());
  await p.close();

  p = await open(demoUrl, false); await sleep(1200);
  await check("demo：刪 SpeechRecognition 後不出鈕", await p.ev("document.querySelectorAll('.mic').length") === 0);
  await check("demo：不支援時無 console error", p.errs().length === 0);
  await p.close();

  // 儀表板（假資料，第 9 區）
  const dUrl = `http://127.0.0.1:${PORT}/?mock=1#/assistant`;
  p = await open(dUrl, true);
  const got = await until(() => p.ev("!!document.querySelector('#termIn')"), 10000);
  await check("儀表板：#termIn 出現", !!got);
  await sleep(500);
  await check("儀表板：支援時 #termIn 旁出 .mic 鈕", await p.ev("document.querySelector('#termIn')?.nextElementSibling?.classList.contains('mic') === true"));
  await check("儀表板：搜尋框不接", await p.ev("document.querySelectorAll('#q + .mic, #searchOpen + .mic').length") === 0);
  // e2e：#termIn 念→刪字→續念→再按停
  await p.ev("(()=>{const i=document.querySelector('#termIn');i.value='';i.focus();i.nextElementSibling.click();__say([['打開設定',1]]);i.dispatchEvent(new KeyboardEvent('keydown',{key:'Backspace',bubbles:true}));i.value='打開';i.setSelectionRange(2,2);i.dispatchEvent(new Event('input',{bubbles:true}));__say([['打開設定',1],['報表',0]]);})()");
  await check("儀表板：#termIn 刪字後續念以使用者為準", await p.ev("document.querySelector('#termIn').value") === "打開報表");
  await p.ev("document.querySelector('#termIn').nextElementSibling.click()");
  await check("儀表板：再按停", await p.ev("document.querySelector('#termIn').nextElementSibling.getAttribute('aria-pressed')") === "false");
  await check("儀表板：無 console error", p.errs().length === 0);
  if (p.errs().length) console.log("  ", p.errs());
  await p.close();
  p = await open(dUrl, false);
  await until(() => p.ev("!!document.querySelector('#termIn')"), 10000); await sleep(500);
  await check("儀表板：刪 SpeechRecognition 後不出鈕", await p.ev("document.querySelectorAll('.mic').length") === 0 && await p.ev("!!document.querySelector('#termIn')"));
  await check("儀表板：不支援時無 console error", p.errs().length === 0);
  if (p.errs().length) console.log("  ", p.errs());
  await p.close();
} finally {
  await stopAll(); await sleep(800);
  try { fs.rmSync(PROF, { recursive: true, force: true }); } catch {}
}
});
