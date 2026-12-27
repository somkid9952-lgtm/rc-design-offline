// StabiX Gen offline: the parts of the Claude artifact runtime the model page uses, answered by the local program (app/main.py)
//   db        → /p/<id>/db/<path>  (runs/status, runs/latest, presets/list …) — JSON files in the project folder
//   comments  → "send to Claude" = start the Run on this computer (POST /p/<id>/run)
//   downloads → browser download ; assets → upload to the project folder
(function () {
  window.RC_APP = true; window.OFFLINE = false;
  const base = location.pathname.replace(/\/[^/]*$/, '');                 // /p/<id>
  const J = async (u, o) => { const r = await fetch(u, o); if (!r.ok) throw {code:'http_' + r.status, message:await r.text()}; return r.json(); };
  const snap = d => ({exists:d != null, data:() => d});
  const db = {doc:path => ({
    get:async () => snap((await J(base + '/db/' + path)).data),
    set:async d => J(base + '/db/' + path, {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(d)}),
    update:async d => J(base + '/db/' + path + '?merge=1', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(d)}),
    onSnapshot:(cb, err) => { let last = null, on = true;
      const tick = async () => { if (!on) return; try { const d = (await J(base + '/db/' + path)).data, s = JSON.stringify(d); if (s !== last) { last = s; cb(snap(d)); } } catch (e) { if (err) err(e); } setTimeout(tick, 1500); };
      tick(); return () => { on = false; }; }})};
  const comments = {anchorFor:async () => ({local:true}), canSendToClaude:async () => 'available',
    sendToClaude:async ({text}) => { const mode = /โหมดเร็ว/.test(text || '') ? 'fast' : 'full'; return J(base + '/run', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({mode})}); }};
  const downloads = {save:async ({filename, data}) => { const b = data instanceof Blob ? data : new Blob([data]); const u = URL.createObjectURL(b), a = document.createElement('a');
    a.href = u; a.download = filename; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 4000); }};
  const assets = {upload:async (blob, o) => { const r = await fetch(base + '/assets', {method:'POST', headers:{'Content-Type':(o && o.type) || blob.type || 'application/octet-stream'}, body:blob}); return r.json(); }};
  window.claude = {use:async k => ({db, comments, downloads, assets})[k] || null};
  // after the page has started: project buttons go to the program's home page ; texts that name Claude name the program
  window.addEventListener('load', () => {
    for (const [id, q] of [['projNewBtn', '?new=1'], ['projListBtn', '']]) { const b = document.getElementById(id); if (b) b.onclick = e => { e.preventDefault(); location.href = '/' + q; }; }
    const rep = t => t.replace(/ส่งคำสั่งถึง Claude แล้ว — รอ[^—]*/g, 'กำลังคำนวณในเครื่องนี้ ').replace(/Run สกิล rc-1story-bim-cad-boq-design อีกครั้ง/g, 'Run คำนวณ').replace(/Claude/g, 'โปรแกรม').replace(/ดูความคืบหน้าในเธรดคอมเมนต์( \(ไอคอนคอมเมนต์ของหน้า\))?/g, 'ดูความคืบหน้าในหน้าต่างนี้และแถบสถานะด้านล่าง').replace(/Run สกิล/g, 'Run');
    const fix = n => { if (n.nodeType === 3) { if (/Claude|Run สกิล|เธรดคอมเมนต์/.test(n.nodeValue)) n.nodeValue = rep(n.nodeValue); return; }
      if (!n.ownerDocument || /^(SCRIPT|STYLE|TEXTAREA|INPUT)$/.test(n.nodeName)) return;
      const w = document.createTreeWalker(n, NodeFilter.SHOW_TEXT); let t; while ((t = w.nextNode())) if (/Claude|Run สกิล|เธรดคอมเมนต์/.test(t.nodeValue)) t.nodeValue = rep(t.nodeValue); };
    fix(document.body);
    new MutationObserver(ms => { for (const m of ms) for (const n of m.addedNodes) fix(n); }).observe(document.body, {subtree:true, childList:true});
    const hb = document.createElement('a'); hb.href = '/'; hb.textContent = '⌂ หน้าแรก'; hb.title = 'รายการโครงการ (StabiX Gen)';
    hb.style.cssText = 'position:fixed;right:10px;bottom:34px;z-index:90;background:#0b3c5d;color:#fff;padding:5px 10px;border-radius:6px;font:12px sans-serif;text-decoration:none;opacity:.85';
    document.body.append(hb);
    const lg = document.querySelector('header.top .logo');           // program logo in the page's title bar (click = home)
    if (lg) { lg.textContent = ''; lg.title = 'StabiX Gen — รายการโครงการ'; lg.style.cssText = 'width:auto;height:26px;background:none;flex:none;cursor:pointer;display:flex;align-items:center;gap:4px';
      lg.innerHTML = '<img src="/web/logo_mark.png" alt="" style="height:24px;display:block"><span style="font:700 14px/1 Segoe UI,sans-serif;color:#fff;letter-spacing:.2px">Stabi<span style="color:#22d3ee">X</span> <span style="color:#b8c2cc;font-weight:600">Gen</span></span>';
      lg.onclick = () => { location.href = '/'; }; }
  });
})();
