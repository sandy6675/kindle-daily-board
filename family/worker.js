// Family message board Worker: edit page + KV storage + board.png serving.
// TOKEN is injected as a binding (plain_text) at deploy time; not in source.
const SECTIONS = ["ba", "ma", "jie", "di", "family"];
const LIMITS = { ba: 5, ma: 5, jie: 5, di: 5, family: 8 };

function bjNow() {
  return new Date(new Date().toLocaleString("en-US", { timeZone: "Asia/Shanghai" }));
}
function bjDateStr(d) {
  return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
}

async function load(env) {
  const raw = await env.FAMILY_KV.get("state");
  if (raw) { try { const st = JSON.parse(raw); if (st.menu == null) st.menu = ""; if (st.reminder == null) st.reminder = ""; return st; } catch (e) {} }
  return { sections: { ba: [], ma: [], jie: [], di: [], family: [] }, updated: {}, menu: "", reminder: "" };
}
async function save(env, state) {
  await env.FAMILY_KV.put("state", JSON.stringify(state));
}

// Rule (Huang, 2026-12-16): anything checked before the 07:10 morning
// update disappears at that update, whether checked before midnight or
// between 00:00-07:10. The 18:30 update never deletes checked items.
// mode="morning" (07:10 generation): delete every checked item.
// Otherwise (evening generation / edit-page reads): lazily delete only
// items checked before the most recent 07:10 Beijing boundary, so items
// checked after 07:10 stay visible until next morning. Unchecked stay.
function lastMorningCutoffMs() {
  const now = bjNow();
  const mins = now.getHours() * 60 + now.getMinutes();
  const d = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (mins < 7 * 60 + 10) d.setDate(d.getDate() - 1);
  // Beijing 07:10 on that date, as UTC epoch ms (UTC+8, no DST).
  return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), 7, 10) - 8 * 3600 * 1000;
}
async function loadPurged(env, mode) {
  const state = await load(env);
  const cutoff = lastMorningCutoffMs();
  let changed = false;
  for (const s of SECTIONS) {
    const before = state.sections[s].length;
    state.sections[s] = state.sections[s].filter((it) => {
      if (!it.done) return true;
      if (mode === "morning") return false;
      const checkedMs = it.checkedAt ? Date.parse(it.checkedAt) : NaN;
      return !(checkedMs < cutoff);
    });
    if (state.sections[s].length !== before) changed = true;
  }
  if (changed) await save(env, state);
  return state;
}

const CORS = {
  "access-control-allow-origin": "https://sandy6675.github.io",
  "access-control-allow-methods": "GET, POST, OPTIONS",
  "access-control-allow-headers": "content-type",
};
function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...CORS },
  });
}

const PAGE = `<!doctype html><html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>家庭留言</title>
<style>
body{font-family:system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;background:#f4f4f4;color:#111}
.wrap{max-width:640px;margin:0 auto;padding:16px 14px 110px}
h1{font-size:24px;margin:8px 0 4px}.tip{color:#666;font-size:14px;margin-bottom:14px;line-height:1.5}
.card{background:#fff;border-radius:14px;padding:14px;margin-bottom:14px;box-shadow:0 1px 4px rgba(0,0,0,.08)}
.card h2{margin:0 0 10px;font-size:20px}
.row{display:flex;align-items:center;gap:10px;margin-bottom:10px}
.row input[type=checkbox]{width:26px;height:26px;flex:none}
.row input[type=text]{flex:1;font-size:17px;padding:10px;border:1px solid #ccc;border-radius:10px;min-width:0}
.row input[type=text].done{color:#999;text-decoration:line-through}
.card textarea{width:100%;box-sizing:border-box;font-size:17px;padding:10px;border:1px solid #ccc;border-radius:10px;min-height:64px;font-family:inherit}
.time{font-size:12px;color:#999;flex:none;width:74px;text-align:right}
#save{position:fixed;left:50%;transform:translateX(-50%);bottom:18px;width:min(92vw,560px);
font-size:20px;padding:16px;border:0;border-radius:14px;background:#111;color:#fff}
#msg{text-align:center;color:#0a7d2c;font-size:15px;margin-top:8px;min-height:20px}
</style></head><body><div class="wrap">
<h1>家庭留言</h1>
<div class="tip">点自己的名字下面打字，每条写短一点（约10个字），一行一条。<br>
做完了点左边方格打勾，早上7:10看板更新时自动删除；没勾的会一直留着。</div>
<div id="app">加载中…</div><div id="msg"></div></div>
<button id="save">保存提交</button>
<script>
const NAMES={ba:"爸",ma:"妈",jie:"姐",di:"弟",family:"家庭事项"};
const LIMITS={ba:5,ma:5,jie:5,di:5,family:8};
let state=null;
function fmtTime(iso){if(!iso)return"";const d=new Date(iso);const now=new Date();
 const p=n=>String(n).padStart(2,"0");
 const same=d.getFullYear()===now.getFullYear()&&d.getMonth()===now.getMonth()&&d.getDate()===now.getDate();
 return same?p(d.getHours())+":"+p(d.getMinutes()):(d.getMonth()+1)+"."+d.getDate()+" "+p(d.getHours())+":"+p(d.getMinutes());}
async function fetchT(url,opt){const c=new AbortController();const id=setTimeout(()=>c.abort(),10000);
 try{return await fetch(url,{...opt,signal:c.signal});}finally{clearTimeout(id);}}
async function load(){
 for(let i=0;i<2;i++){try{const r=await fetchT(location.pathname+"/data");if(!r.ok)throw new Error("HTTP "+r.status);state=await r.json();render();return;}
 catch(e){if(i===1)document.getElementById("app").textContent="加载失败：连不上后台，请检查网络/VPN 后刷新。";}}}
function render(){
 const app=document.getElementById("app");app.innerHTML="";
 for(const s of Object.keys(NAMES)){
  if(s==="family"){
   for(const [key,title,ph] of [["menu","今日菜单","如：排骨汤+青菜，姐晚归留饭（1-2行）"],["reminder","明天提醒","如：姐带饭卡卷子，弟带伞（可多条，一行一条）"]]){
    const c=document.createElement("div");c.className="card";
    c.innerHTML="<h2>"+title+"</h2>";
    const ta=document.createElement("textarea");ta.id="ta-"+key;ta.placeholder=ph;ta.maxLength=120;
    ta.value=state[key]||"";c.appendChild(ta);app.appendChild(c);
   }
  }
  const card=document.createElement("div");card.className="card";
  card.innerHTML="<h2>"+NAMES[s]+"</h2>";
  const items=state.sections[s]||[];
  for(let i=0;i<LIMITS[s];i++){
   const it=items[i]||{text:"",done:false};
   const row=document.createElement("div");row.className="row";
   row.innerHTML='<input type="checkbox" '+(it.done?"checked":"")+'>'+
     '<input type="text" maxlength="30" placeholder="写一条短留言" value="">'+
     '<span class="time">'+fmtTime(it.createdAt)+'</span>';
   const txt=row.querySelector('input[type=text]');txt.value=it.text||"";
   if(it.done)txt.classList.add("done");
   const cb=row.querySelector('input[type=checkbox]');
   cb.onchange=()=>txt.classList.toggle("done",cb.checked);
   row.dataset.section=s;card.appendChild(row);
  }
  app.appendChild(card);
 }
}
document.getElementById("save").onclick=async()=>{
 if(!state){document.getElementById("msg").textContent="还没加载成功，不能保存，请先刷新页面";return;}
 const out={sections:{},menu:document.getElementById("ta-menu").value.trim(),reminder:document.getElementById("ta-reminder").value.trim()};
 for(const s of Object.keys(NAMES))out.sections[s]=[];
 document.querySelectorAll(".row").forEach(row=>{
  const text=row.querySelector('input[type=text]').value.trim();
  const done=row.querySelector('input[type=checkbox]').checked;
  if(text)out.sections[row.dataset.section].push({text,done});
 });
 let r,d;for(let i=0;i<2;i++){try{r=await fetchT(location.pathname+"/save",{method:"POST",
  headers:{"content-type":"text/plain"},body:JSON.stringify(out)});d=await r.json();break;}
  catch(e){if(i===1){document.getElementById("msg").textContent="保存失败：连不上后台，开 VPN 后再点保存，你写的内容还在页面上";window.scrollTo(0,0);return;}}}
 document.getElementById("msg").textContent=r.ok?"已保存，明早/今晚看板更新后上屏":"保存失败（HTTP "+r.status+"），请重试";
 if(r.ok){state=d.state;render();}
 window.scrollTo(0,0);
};
load();
</script></body></html>`;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;
    const token = env.TOKEN;
    const editBase = "/f-" + token;

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS });
    }

    if (path === "/board.png") {
      const buf = await env.FAMILY_KV.get("board_png", "arrayBuffer");
      if (!buf) return new Response("not generated yet", { status: 404 });
      return new Response(buf, {
        headers: { "content-type": "image/png", "cache-control": "no-store" },
      });
    }
    if (path === "/data.json") {
      return json(await loadPurged(env, url.searchParams.get("mode")));
    }
    if (path === editBase || path === editBase + "/") {
      return new Response(PAGE, {
        headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" },
      });
    }
    if (path === editBase + "/data") {
      return json(await loadPurged(env));
    }
    if (path === editBase + "/save" && request.method === "POST") {
      const body = await request.json().catch(() => null);
      if (!body || !body.sections) return json({ error: "bad body" }, 400);
      const old = await loadPurged(env);
      const nowIso = new Date().toISOString();
      const state = { sections: {}, updated: old.updated || {}, menu: typeof body.menu === "string" ? body.menu.trim().slice(0, 120) : (old.menu || ""), reminder: typeof body.reminder === "string" ? body.reminder.trim().slice(0, 120) : (old.reminder || "") };
      for (const s of SECTIONS) {
        const incoming = Array.isArray(body.sections[s]) ? body.sections[s].slice(0, LIMITS[s]) : [];
        const oldItems = old.sections[s] || [];
        state.sections[s] = incoming
          .filter((it) => it && typeof it.text === "string" && it.text.trim())
          .map((it) => {
            const text = it.text.trim().slice(0, 30);
            const prev = oldItems.find((o) => o.text === text);
            const done = !!it.done;
            return {
              text,
              done,
              createdAt: prev ? prev.createdAt : nowIso,
              checkedAt: done ? (prev && prev.done && prev.checkedAt ? prev.checkedAt : nowIso) : null,
            };
          });
        const changed = JSON.stringify(state.sections[s].map((x) => [x.text, x.done])) !==
          JSON.stringify(oldItems.map((x) => [x.text, x.done]));
        if (changed) state.updated[s] = nowIso;
      }
      await save(env, state);
      return json({ ok: true, state });
    }
    if (path === editBase + "/upload-board" && request.method === "POST") {
      const buf = await request.arrayBuffer();
      if (!buf || buf.byteLength < 1000) return json({ error: "too small" }, 400);
      await env.FAMILY_KV.put("board_png", buf);
      await env.FAMILY_KV.put("board_png_at", new Date().toISOString());
      return json({ ok: true, bytes: buf.byteLength });
    }
    return new Response("not found", { status: 404 });
  },
};
