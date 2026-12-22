"""ZEDHELLKING dashboard frontend: login page and single-page dashboard.

Served by the Python backend. Authentication is enforced server-side; this
HTML never contains the dashboard data or any secret.
"""
from __future__ import annotations

import html

_LOGIN_TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ZEDHELLKING - Sign in</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Sora:wght@300;500;700&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{min-height:100vh;display:flex;align-items:center;justify-content:center;background:#08080a;color:#eceef2;font-family:'Inter',system-ui,sans-serif;overflow:hidden}
body::before{content:"";position:fixed;inset:0;background:radial-gradient(600px 400px at 20% 10%,rgba(94,53,230,.16),transparent 60%),radial-gradient(500px 380px at 85% 85%,rgba(41,121,255,.13),transparent 60%);pointer-events:none}
.card{position:relative;width:min(420px,92vw);background:linear-gradient(160deg,#141418,#0c0c0f);border:1px solid #24242c;border-radius:22px;padding:44px 38px;box-shadow:0 30px 80px rgba(0,0,0,.6);animation:rise .7s cubic-bezier(.2,.8,.2,1)}
@keyframes rise{from{opacity:0;transform:translateY(26px) scale(.98)}to{opacity:1;transform:none}}
.logo{font-family:'Sora',sans-serif;font-weight:700;font-size:30px;letter-spacing:.14em;text-align:center;background:linear-gradient(90deg,#b39dff,#5ea8ff);-webkit-background-clip:text;background-clip:text;color:transparent}
.tag{text-align:center;color:#8a8f9c;font-size:12.5px;letter-spacing:.24em;text-transform:uppercase;margin:10px 0 32px}
.field{position:relative;margin-bottom:18px}
input{width:100%;padding:15px 46px 15px 16px;background:#0a0a0d;border:1px solid #2b2b34;border-radius:12px;color:#f2f3f7;font-size:15px;outline:none;transition:border-color .25s,box-shadow .25s}
input:focus{border-color:#6f5bd6;box-shadow:0 0 0 3px rgba(111,91,214,.18)}
label{display:block;font-size:12px;color:#9aa0ad;letter-spacing:.08em;text-transform:uppercase;margin-bottom:8px}
.eye{position:absolute;right:12px;top:50%;transform:translateY(-38%);background:none;border:0;color:#8a8f9c;cursor:pointer;font-size:13px;padding:6px;letter-spacing:.06em}
.eye:hover{color:#c9cdd6}
button.unlock{width:100%;margin-top:10px;padding:15px;border:0;border-radius:12px;cursor:pointer;font-family:'Sora',sans-serif;font-weight:700;letter-spacing:.12em;font-size:14px;color:#fff;background:linear-gradient(90deg,#5e35e6,#2979ff);transition:filter .2s,transform .15s,box-shadow .2s;box-shadow:0 10px 28px rgba(74,73,229,.35)}
button.unlock:hover{filter:brightness(1.12);transform:translateY(-1px)}
button.unlock:active{transform:translateY(0)}
button.unlock:disabled{opacity:.6;cursor:wait;transform:none}
.error{display:none;margin-top:16px;padding:11px 14px;border-radius:10px;background:rgba(229,72,98,.1);border:1px solid rgba(229,72,98,.4);color:#ff8ba0;font-size:13.5px;animation:shake .4s}
.error.show{display:block}
@keyframes shake{0%,100%{transform:none}25%{transform:translateX(-5px)}75%{transform:translateX(5px)}}
.lock{width:52px;height:52px;margin:0 auto 20px;border-radius:50%;background:rgba(111,91,214,.12);border:1px solid rgba(111,91,214,.35);display:flex;align-items:center;justify-content:center}
.lock svg{width:22px;height:22px;stroke:#a695ff;fill:none;stroke-width:1.8}
@media(max-width:480px){.card{padding:34px 24px}}
</style></head><body>
<main class="card" role="main">
  <div class="lock"><svg viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg></div>
  <h1 class="logo">ZEDHELLKING</h1>
  <p class="tag">Control Access</p>
  <form id="form" autocomplete="off">
    <div class="field">
      <label for="password">Password</label>
      <input id="password" name="password" type="password" autocomplete="current-password" required>
      <button type="button" class="eye" id="toggle" aria-label="Show password">SHOW</button>
    </div>
    <button class="unlock" id="btn" type="submit">UNLOCK DASHBOARD</button>
    <div class="error" id="error" role="alert"></div>
  </form>
</main>
<script>
const form=document.getElementById('form'),err=document.getElementById('error'),btn=document.getElementById('btn'),toggle=document.getElementById('toggle'),pw=document.getElementById('password');
toggle.addEventListener('click',()=>{const show=pw.type==='password';pw.type=show?'text':'password';toggle.textContent=show?'HIDE':'SHOW';});
form.addEventListener('submit',async e=>{e.preventDefault();err.classList.remove('show');btn.disabled=true;btn.textContent='VERIFYING...';
try{const res=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:pw.value})});
const data=await res.json().catch(()=>({}));
if(res.ok){window.location.replace('/');return;}
err.textContent=data.error||'Sign in failed. Try again.';err.classList.add('show');}
catch(e){err.textContent='Network error. Try again.';err.classList.add('show');}
btn.disabled=false;btn.textContent='UNLOCK DASHBOARD';});
</script>
</body></html>"""

_DASHBOARD_TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ZEDHELLKING Dashboard</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Sora:wght@300;500;700&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{--bg:#08080a;--panel:#121218;--panel2:#17171f;--line:#232330;--text:#eceef2;--muted:#8a8f9c;--accent:#5e35e6;--accent2:#2979ff;--ok:#34d399;--warn:#fbbf24;--bad:#f4506a}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--text);font-family:'Inter',system-ui,sans-serif;min-height:100vh}
body::before{content:"";position:fixed;inset:0;background:radial-gradient(700px 460px at 12% -5%,rgba(94,53,230,.10),transparent 60%),radial-gradient(600px 420px at 95% 100%,rgba(41,121,255,.09),transparent 60%);pointer-events:none}
.layout{display:flex;min-height:100vh}
.sidebar{width:238px;background:rgba(14,14,19,.92);border-right:1px solid var(--line);padding:26px 16px;display:flex;flex-direction:column;gap:4px;position:sticky;top:0;height:100vh}
.brand{font-family:'Sora',sans-serif;font-weight:700;letter-spacing:.14em;font-size:17px;background:linear-gradient(90deg,#b39dff,#5ea8ff);-webkit-background-clip:text;background-clip:text;color:transparent;margin:0 8px 26px}
.nav-btn{display:flex;align-items:center;gap:12px;padding:11px 14px;border:0;border-radius:10px;background:none;color:var(--muted);font:inherit;font-size:14px;cursor:pointer;text-align:left;transition:background .2s,color .2s}
.nav-btn:hover{background:rgba(255,255,255,.05);color:var(--text)}
.nav-btn.active{background:linear-gradient(90deg,rgba(94,53,230,.22),rgba(41,121,255,.14));color:#fff}
.nav-btn.active::before{content:"";width:3px;height:18px;border-radius:2px;background:linear-gradient(180deg,var(--accent),var(--accent2));position:absolute;margin-left:-11px}
.logout-btn{margin-top:auto;color:var(--muted)}
.logout-btn:hover{color:var(--bad);background:rgba(244,80,106,.08)}
.main{flex:1;padding:30px 34px;max-width:1160px}
.page{display:none;animation:fade .35s ease}
.page.active{display:block}
@keyframes fade{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
h1{font-family:'Sora',sans-serif;font-size:22px;font-weight:500;margin-bottom:4px}
.sub{color:var(--muted);font-size:13.5px;margin-bottom:26px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:24px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:20px;transition:border-color .25s,transform .2s}
.card:hover{border-color:#33334a;transform:translateY(-2px)}
.card .k{color:var(--muted);font-size:12px;letter-spacing:.08em;text-transform:uppercase}
.card .v{font-family:'Sora',sans-serif;font-size:26px;font-weight:700;margin-top:8px}
.badge{display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:99px;font-size:11.5px;font-weight:600;letter-spacing:.04em}
.badge::before{content:"";width:7px;height:7px;border-radius:50%;background:currentColor}
.badge.ok{background:rgba(52,211,153,.12);color:var(--ok)}
.badge.err{background:rgba(244,80,106,.12);color:var(--bad)}
.badge.warn{background:rgba(251,191,36,.12);color:var(--warn)}
.badge.off{background:rgba(138,143,156,.12);color:var(--muted)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:22px;margin-bottom:20px}
.panel h2{font-family:'Sora',sans-serif;font-size:15px;font-weight:500;margin-bottom:16px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
label{display:block;font-size:12px;color:var(--muted);letter-spacing:.05em;text-transform:uppercase;margin:14px 0 6px}
input,textarea,select{width:100%;padding:11px 13px;background:#0b0b0f;border:1px solid #2b2b36;border-radius:10px;color:var(--text);font:inherit;font-size:14px;outline:none;transition:border-color .2s,box-shadow .2s}
input:focus,textarea:focus,select:focus{border-color:#6f5bd6;box-shadow:0 0 0 3px rgba(111,91,214,.15)}
textarea{min-height:74px;resize:vertical;line-height:1.5}
.row{display:flex;gap:14px;flex-wrap:wrap}.row>*{flex:1;min-width:160px}
.btn{display:inline-flex;align-items:center;gap:8px;padding:10px 20px;border:0;border-radius:10px;cursor:pointer;font:inherit;font-size:13.5px;font-weight:600;color:#fff;background:linear-gradient(90deg,var(--accent),var(--accent2));transition:filter .2s,transform .15s}
.btn:hover{filter:brightness(1.12);transform:translateY(-1px)}
.btn:disabled{opacity:.55;cursor:wait;transform:none}
.btn.ghost{background:rgba(255,255,255,.06);border:1px solid var(--line);color:var(--text)}
.btn.danger{background:rgba(244,80,106,.14);border:1px solid rgba(244,80,106,.4);color:var(--bad)}
.btn.sm{padding:7px 14px;font-size:12.5px}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th{text-align:left;color:var(--muted);font-size:11px;letter-spacing:.08em;text-transform:uppercase;padding:10px 12px;border-bottom:1px solid var(--line)}
td{padding:12px;border-bottom:1px solid rgba(35,35,48,.6)}
tbody tr{transition:background .15s}
tbody tr:hover{background:rgba(255,255,255,.025)}
.clickable{cursor:pointer}
.switch{position:relative;width:40px;height:22px;flex:none}
.switch input{opacity:0;width:0;height:0}
.slider{position:absolute;inset:0;background:#2b2b36;border-radius:99px;cursor:pointer;transition:background .25s}
.slider::before{content:"";position:absolute;width:16px;height:16px;left:3px;top:3px;border-radius:50%;background:#8a8f9c;transition:transform .25s,background .25s}
.switch input:checked+.slider{background:linear-gradient(90deg,var(--accent),var(--accent2))}
.switch input:checked+.slider::before{transform:translateX(18px);background:#fff}
.log{font-size:13px;line-height:1.9;color:var(--muted);max-height:300px;overflow-y:auto}
.log b{color:var(--text);font-weight:600}
.hint{font-size:12px;color:var(--muted);margin-top:6px;line-height:1.6}
.error-msg{display:none;padding:10px 14px;border-radius:10px;background:rgba(224,49,82,.1);border:1px solid rgba(244,80,106,.35);color:#ff8ba0;font-size:13px;margin:12px 0}
.error-msg.show{display:block}
.ok-msg{display:none;padding:10px 14px;border-radius:10px;background:rgba(52,211,153,.08);border:1px solid rgba(52,211,153,.35);color:#6ee7b7;font-size:13px;margin:12px 0}
.ok-msg.show{display:block}
.empty{color:var(--muted);text-align:center;padding:28px;font-size:13.5px}
.filters{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px}
.filters select,.filters input{width:auto;min-width:140px;flex:1}
.mob-toggle{display:none}
@media(max-width:860px){
 .sidebar{position:fixed;left:-250px;z-index:40;transition:left .3s;box-shadow:0 0 60px rgba(0,0,0,.6)}
 .sidebar.open{left:0}
 .mob-toggle{display:block;position:fixed;top:14px;left:14px;z-index:50;background:var(--panel);border:1px solid var(--line);color:var(--text);border-radius:10px;padding:9px 13px;cursor:pointer;font-size:16px}
 .main{padding:70px 16px 30px}
}
</style></head><body>
<button class="mob-toggle" id="mobToggle">&#9776;</button>
<div class="layout">
<nav class="sidebar" id="sidebar">
  <div class="brand">ZEDHELLKING</div>
  <button class="nav-btn active" data-page="overview">Dashboard</button>
  <button class="nav-btn" data-page="accounts">Accounts</button>
  <button class="nav-btn" data-page="recipients">Recipients</button>
  <button class="nav-btn" data-page="logs">Activity Logs</button>
  <button class="nav-btn logout-btn" id="logout">Logout</button>
</nav>
<main class="main">

<section class="page active" id="page-overview">
  <h1>Dashboard</h1><p class="sub">Live automation overview</p>
  <div class="grid" id="statCards"></div>
  <div class="panel"><h2>Backend Status <span id="backendBadge" class="badge off">Checking</span></h2>
    <div class="log" id="backendDetail">Loading...</div></div>
  <div class="panel"><h2>Recent Activity</h2><div class="log" id="recentActivity"><span class="empty">Loading...</span></div></div>
</section>

<section class="page" id="page-accounts">
  <h1>Accounts</h1><p class="sub">Messenger sending accounts. Cookies are encrypted at rest and never shown again.</p>
  <div class="panel"><h2>Add Account</h2>
    <div class="error-msg" id="accAddError"></div>
    <div class="row">
      <div><label>Custom name</label><input id="accName" placeholder="Main account" maxlength="80"></div>
      <div><label>Session cookie</label><input id="accCookie" type="password" placeholder="c_user=...; xs=...; datr=..." autocomplete="off"></div>
    </div>
    <p class="hint">Paste the full cookie string or a browser-export cookie array. It is encrypted server-side and cannot be viewed after saving.</p>
    <button class="btn" id="accAdd" style="margin-top:14px">Add Account</button>
  </div>
  <div class="panel"><h2>Saved Accounts</h2>
    <div style="overflow-x:auto"><table><thead><tr><th>Name</th><th>Status</th><th>Cookie</th><th>Enabled</th><th>Actions</th></tr></thead>
    <tbody id="accRows"><tr><td colspan="5" class="empty">Loading...</td></tr></tbody></table></div>
  </div>
</section>

<section class="page" id="page-recipients">
  <h1>Recipients</h1><p class="sub">Each recipient has fully independent settings and its own sending account.</p>
  <div class="panel"><h2>Add Recipient</h2>
    <div class="error-msg" id="rcpAddError"></div>
    <div class="row">
      <div><label>Display name</label><input id="rcpName" placeholder="Friend" maxlength="80"></div>
      <div><label>Conversation ID / JID</label><input id="rcpId" placeholder="123456789 or 123456789@msgr"></div>
      <div><label>Sending account</label><select id="rcpAccount"></select></div>
    </div>
    <button class="btn" id="rcpAdd" style="margin-top:14px">Add Recipient</button>
  </div>
  <div class="panel"><h2>Saved Recipients</h2>
    <div style="overflow-x:auto"><table><thead><tr><th>Name</th><th>ID</th><th>Account</th><th>Auto-reply</th><th>Periodic</th><th>Actions</th></tr></thead>
    <tbody id="rcpRows"><tr><td colspan="6" class="empty">Loading...</td></tr></tbody></table></div>
  </div>
</section>

<section class="page" id="page-detail">
  <h1 id="detTitle">Recipient</h1><p class="sub" id="detSub"></p>
  <button class="btn ghost sm" id="detBack" style="margin-bottom:18px">&larr; Back to recipients</button>
  <div class="panel"><h2>Automatic Reply
    <label class="switch" style="transform:scale(.9)"><input type="checkbox" id="detAutoOn"><span class="slider"></span></label></h2>
    <div class="row">
      <div><label>Reply message</label><textarea id="detAutoMsg"></textarea></div>
      <div style="max-width:170px"><label>Delay (seconds)</label><input id="detAutoDelay" type="number" min="1" max="3600"></div>
    </div>
    <button class="btn sm" id="detAutoSave" style="margin-top:14px">Save Auto-Reply</button>
  </div>
  <div class="panel"><h2>Periodic Messages
    <label class="switch" style="transform:scale(.9)"><input type="checkbox" id="detPeriodOn"><span class="slider"></span></label></h2>
    <div class="row">
      <div><label>Periodic message</label><textarea id="detPeriodMsg"></textarea></div>
      <div style="max-width:170px"><label>Interval (minutes)</label><input id="detPeriodInt" type="number" min="1" max="10080"></div>
    </div>
    <button class="btn sm" id="detPeriodSave" style="margin-top:14px">Save Periodic</button>
  </div>
  <div class="panel"><h2>Account Selection</h2>
    <div class="row"><div><label>Sending account</label><select id="detAccount"></select></div></div>
    <button class="btn sm" id="detAccountSave" style="margin-top:14px">Save Account</button>
  </div>
  <div class="panel"><h2>Activity</h2>
    <div class="grid" style="margin-bottom:14px">
      <div class="card"><div class="k">Successful sends</div><div class="v" id="detOk">0</div></div>
      <div class="card"><div class="k">Errors</div><div class="v" id="detErr">0</div></div>
    </div>
    <div class="log" id="detActivity">No activity yet.</div>
    <button class="btn danger sm" id="detDelete" style="margin-top:16px">Delete Recipient</button>
  </div>
</section>

<section class="page" id="page-logs">
  <h1>Activity Logs</h1><p class="sub">Safe metadata only - never message content or secrets.</p>
  <div class="panel">
    <div class="filters">
      <select id="fAccount"><option value="">All accounts</option></select>
      <select id="fRecipient"><option value="">All recipients</option></select>
      <select id="fType"><option value="">All events</option><option>reply</option><option>periodic</option><option>account_test</option><option>error</option></select>
      <select id="fStatus"><option value="">All results</option><option value="success">Success</option><option value="failure">Failure</option></select>
      <input id="fDate" type="date">
      <button class="btn sm" id="fApply">Filter</button>
    </div>
    <div style="overflow-x:auto"><table><thead><tr><th>Time</th><th>Event</th><th>Result</th><th>Detail</th></tr></thead>
    <tbody id="logRows"><tr><td colspan="4" class="empty">Loading...</td></tr></tbody></table></div>
  </div>
</section>

</main>
</div>
<script>
const $=id=>document.getElementById(id);
let ACCOUNTS=[],RECIPIENTS=[],CURRENT=null,detailId=null;

async function api(path,opts={}){
  const res=await fetch(path,{headers:{'Content-Type':'application/json'},...opts});
  if(res.status===401){window.location.replace('/login');throw new Error('unauthenticated');}
  const data=await res.json().catch(()=>({}));
  if(!res.ok)throw new Error(data.error||('Request failed ('+res.status+')'));
  return data;
}
const esc=s=>{const d=document.createElement('div');d.textContent=s==null?'':String(s);return d.innerHTML;};
const when=t=>t?new Date(t).toLocaleString():'-';
const badge=(state)=>{const map={online:'ok',connected:'ok',success:'ok',ok:'ok',error:'err',offline:'err',failure:'err',connecting:'warn',reconnecting:'warn',idle:'off',stopped:'off',unknown:'off'};return '<span class="badge '+(map[state]||'off')+'">'+esc(state||'unknown')+'</span>';};

function show(page){
  document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));
  document.querySelectorAll('.nav-btn[data-page]').forEach(b=>b.classList.toggle('active',b.dataset.page===page));
  $('page-'+page).classList.add('active');
  $('sidebar').classList.remove('open');
}
document.querySelectorAll('.nav-btn[data-page]').forEach(b=>b.onclick=()=>show(b.dataset.page));
$('mobToggle').onclick=()=>$('sidebar').classList.toggle('open');
$('detBack').onclick=()=>{show('recipients');loadRecipients();};

$('logout').onclick=async()=>{try{await api('/api/logout',{method:'POST'});}finally{window.location.replace('/login');}};

/* ---------- overview ---------- */
async function loadOverview(){
  try{
    const [ov,st]=await Promise.all([api('/api/overview'),api('/api/status')]);
    ACCOUNTS=ov.accounts;RECIPIENTS=ov.recipients;
    const s=ov.stats;
    const last=st.lastMessageAt||s.lastOutgoingAt;
    $('statCards').innerHTML=[
      ['Accounts',s.totalAccounts+' <span style="font-size:13px;color:var(--muted)">('+s.enabledAccounts+' enabled)</span>'],
      ['Recipients',s.totalRecipients+' <span style="font-size:13px;color:var(--muted)">('+s.activeRecipients+' active)</span>'],
      ['Messages sent',s.messagesSent],
      ['Last outgoing',last?when(last):'Never']
    ].map(([k,v])=>'<div class="card"><div class="k">'+k+'</div><div class="v">'+v+'</div></div>').join('');
    const b=$('backendBadge');
    b.outerHTML='<span id="backendBadge" class="badge '+({connected:'ok',online:'ok',starting:'warn',reconnecting:'warn',stopped:'off',offline:'err'}[st.listenerState]||'off')+'">'+esc(st.listenerState)+'</span>';
    $('backendDetail').innerHTML=esc(st.detail||'');
    const acts=await api('/api/logs?limit=12');
    $('recentActivity').innerHTML=acts.logs.length?acts.logs.map(l=>'<div><b>'+esc(l.event_type)+'</b> &middot; '+badge(l.status)+' &middot; '+when(l.created_at)+(l.detail?' &mdash; '+esc(l.detail):'')+'</div>').join(''):'<span class="empty">No activity yet.</span>';
  }catch(e){$('backendDetail').textContent='Failed to load: '+e.message;}
}

/* ---------- accounts ---------- */
async function loadAccounts(){
  try{
    const data=await api('/api/accounts');ACCOUNTS=data.accounts;
    $('accRows').innerHTML=ACCOUNTS.length?ACCOUNTS.map(a=>'<tr>'+
      '<td><b>'+esc(a.name)+'</b>'+(a.facebookId?'<br><span style="color:var(--muted);font-size:12px">ID '+esc(a.facebookId)+'</span>':'')+'</td>'+
      '<td>'+badge(a.enabled?(a.status==='online'?'online':(a.status==='error'?'error':'idle')):'disabled')+'</td>'+
      '<td style="color:var(--muted)">'+(a.hasCookie?esc(a.cookieHint||'Saved'):'Not set')+'</td>'+
      '<td><label class="switch"><input type="checkbox" data-toggle-account="'+a.id+'" '+(a.enabled?'checked':'')+'><span class="slider"></span></label></td>'+
      '<td><button class="btn ghost sm" data-test-account="'+a.id+'">Test</button> <button class="btn ghost sm" data-replace-account="'+a.id+'">Replace cookie</button> <button class="btn danger sm" data-delete-account="'+a.id+'" data-account-name="'+esc(a.name)+'">Delete</button></td></tr>').join('')
      :'<tr><td colspan="5" class="empty">No accounts yet. Add one above.</td></tr>';
    const sel=$('rcpAccount');sel.innerHTML='<option value="">- none -</option>'+ACCOUNTS.filter(a=>a.enabled).map(a=>'<option value="'+a.id+'">'+esc(a.name)+'</option>').join('');
    const fa=$('fAccount');fa.innerHTML='<option value="">All accounts</option>'+ACCOUNTS.map(a=>'<option value="'+a.id+'">'+esc(a.name)+'</option>').join('');
  }catch(e){$('accRows').innerHTML='<tr><td colspan="5" class="empty">Failed to load: '+esc(e.message)+'</td></tr>';}
}
function flash(id,msg,ok){const el=$(id);el.textContent=msg;el.className=ok?'ok-msg show':'error-msg show';setTimeout(()=>el.classList.remove('show'),6000);}
$('accAdd').onclick=async()=>{
  try{$('accAddError').classList.remove('show');
    await api('/api/accounts',{method:'POST',body:JSON.stringify({name:$('accName').value,cookie:$('accCookie').value})});
    $('accName').value='';$('accCookie').value='';loadAccounts();loadOverview();
  }catch(e){flash('accAddError',e.message,false);}
};
$('accRows').addEventListener('change',e=>{const t=e.target.closest('[data-toggle-account]');if(!t)return;toggleAccount(t.dataset.toggleAccount,t.checked);});
$('accRows').addEventListener('click',async e=>{
  const test=e.target.closest('[data-test-account]'),repl=e.target.closest('[data-replace-account]'),del=e.target.closest('[data-delete-account]');
  if(test)testAccount(test.dataset.testAccount);
  else if(repl)replaceCookie(repl.dataset.replaceAccount);
  else if(del)deleteAccount(del.dataset.deleteAccount,del.dataset.accountName||'');
});
window.toggleAccount=async(id,on)=>{try{await api('/api/accounts/'+id,{method:'PATCH',body:JSON.stringify({enabled:on})});loadAccounts();}catch(e){loadAccounts();}};
window.testAccount=async id=>{try{const r=await api('/api/accounts/'+id+'/test',{method:'POST'});alert(r.ok?'Account connectivity OK':'Test failed: '+r.detail);loadAccounts();}catch(e){alert('Test error: '+e.message);}};
window.replaceCookie=async id=>{const c=prompt('Paste the NEW session cookie (it will be encrypted and never shown again):');if(!c)return;try{await api('/api/accounts/'+id,{method:'PATCH',body:JSON.stringify({cookie:c})});alert('Cookie replaced.');loadAccounts();}catch(e){alert('Failed: '+e.message);}};
window.deleteAccount=async(id,name)=>{if(!confirm('Delete account "'+name+'"? Its recipients will lose their sending account. This cannot be undone.'))return;try{await api('/api/accounts/'+id,{method:'DELETE'});loadAccounts();loadOverview();}catch(e){alert('Failed: '+e.message);}};

/* ---------- recipients ---------- */
async function loadRecipients(){
  try{
    const data=await api('/api/recipients');RECIPIENTS=data.recipients;
    const nameOf=id=>{const a=ACCOUNTS.find(a=>a.id===id);return a?a.name:'-';};
    $('rcpRows').innerHTML=RECIPIENTS.length?RECIPIENTS.map(r=>'<tr class="clickable" data-open-recipient="'+r.id+'">'+
      '<td><b>'+esc(r.displayName)+'</b></td><td style="color:var(--muted)">'+esc(r.conversationId)+'</td>'+
      '<td>'+esc(nameOf(r.accountId))+'</td>'+
      '<td>'+badge(r.autoReplyEnabled?'online':'off')+'</td>'+
      '<td>'+badge(r.periodicEnabled?'online':'off')+'</td>'+
      '<td><button class="btn ghost sm" data-open-recipient="'+r.id+'">Open</button></td></tr>').join('')
      :'<tr><td colspan="6" class="empty">No recipients yet.</td></tr>';
    const fr=$('fRecipient');fr.innerHTML='<option value="">All recipients</option>'+RECIPIENTS.map(r=>'<option value="'+r.id+'">'+esc(r.displayName)+'</option>').join('');
  }catch(e){$('rcpRows').innerHTML='<tr><td colspan="6" class="empty">Failed to load: '+esc(e.message)+'</td></tr>';}
}
$('rcpAdd').onclick=async()=>{
  try{$('rcpAddError').classList.remove('show');
    await api('/api/recipients',{method:'POST',body:JSON.stringify({displayName:$('rcpName').value,conversationId:$('rcpId').value,accountId:$('rcpAccount').value||null})});
    $('rcpName').value='';$('rcpId').value='';loadRecipients();loadOverview();
  }catch(e){flash('rcpAddError',e.message,false);}
};
$('rcpRows').addEventListener('click',e=>{const t=e.target.closest('[data-open-recipient]');if(t)openDetail(t.dataset.openRecipient);});

/* ---------- recipient detail ---------- */
window.openDetail=async id=>{
  detailId=id;
  try{
    const [d]=await Promise.all([api('/api/recipients/'+id),loadAccounts()]);
    const r=d.recipient;CURRENT=r;
    $('detTitle').textContent=r.displayName;
    $('detSub').textContent=r.conversationId+' - opened '+when(r.createdAt);
    $('detAutoOn').checked=!!r.autoReplyEnabled;$('detAutoMsg').value=r.autoReplyMessage||'';$('detAutoDelay').value=r.replyDelaySeconds||4;
    $('detPeriodOn').checked=!!r.periodicEnabled;$('detPeriodMsg').value=r.periodicMessage||'';$('detPeriodInt').value=r.periodicIntervalMinutes||60;
    $('detAccount').innerHTML=ACCOUNTS.filter(a=>a.enabled).map(a=>'<option value="'+a.id+'" '+(a.id===r.accountId?'selected':'')+'>'+esc(a.name)+'</option>').join('')||'<option value="">No enabled accounts</option>';
    $('detOk').textContent=r.sendSuccessCount||0;$('detErr').textContent=r.sendErrorCount||0;
    const acts=await api('/api/logs?recipientId='+id+'&limit=25');
    $('detActivity').innerHTML=acts.logs.length?acts.logs.map(l=>'<div>'+when(l.created_at)+' &middot; <b>'+esc(l.event_type)+'</b> &middot; '+badge(l.status)+(l.detail?' &mdash; '+esc(l.detail):'')+'</div>').join(''):'No activity yet.';
    show('detail');
  }catch(e){alert('Failed to open: '+e.message);}
};
async function patchDetail(payload){try{await api('/api/recipients/'+detailId,{method:'PATCH',body:JSON.stringify(payload)});alert('Saved.');openDetail(detailId);}catch(e){alert('Save failed: '+e.message);}}
$('detAutoSave').onclick=()=>patchDetail({autoReplyEnabled:$('detAutoOn').checked,autoReplyMessage:$('detAutoMsg').value,replyDelaySeconds:+$('detAutoDelay').value||4});
$('detPeriodSave').onclick=()=>patchDetail({periodicEnabled:$('detPeriodOn').checked,periodicMessage:$('detPeriodMsg').value,periodicIntervalMinutes:+$('detPeriodInt').value||60});
$('detAccountSave').onclick=()=>patchDetail({accountId:$('detAccount').value||null});
$('detDelete').onclick=async()=>{if(!confirm('Delete this recipient and its settings?'))return;try{await api('/api/recipients/'+detailId,{method:'DELETE'});show('recipients');loadRecipients();loadOverview();}catch(e){alert('Delete failed: '+e.message);}};

/* ---------- logs ---------- */
$('fApply').onclick=loadLogs;
async function loadLogs(){
  try{
    const p=new URLSearchParams();if($('fAccount').value)p.set('accountId',$('fAccount').value);if($('fRecipient').value)p.set('recipientId',$('fRecipient').value);
    if($('fType').value)p.set('eventType',$('fType').value);if($('fStatus').value)p.set('status',$('fStatus').value);
    if($('fDate').value)p.set('since',$('fDate').value+'T00:00:00Z');p.set('limit','300');
    const data=await api('/api/logs?'+p.toString());
    $('logRows').innerHTML=data.logs.length?data.logs.map(l=>'<tr><td>'+when(l.created_at)+'</td><td><b>'+esc(l.event_type)+'</b></td><td>'+badge(l.status)+'</td><td style="color:var(--muted)">'+esc(l.detail||'')+'</td></tr>').join('')
      :'<tr><td colspan="4" class="empty">No matching log entries.</td></tr>';
  }catch(e){$('logRows').innerHTML='<tr><td colspan="4" class="empty">Failed to load: '+esc(e.message)+'</td></tr>';}
}

loadOverview();loadAccounts();loadRecipients();loadLogs();
setInterval(loadOverview,15000);
</script>
</body></html>"""


def render_login_page() -> str:
    return _LOGIN_TEMPLATE


def render_dashboard_page() -> str:
    return _DASHBOARD_TEMPLATE
