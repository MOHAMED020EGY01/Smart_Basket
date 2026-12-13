#pragma once
// AUTO-GENERATED from portal_page.html by scripts/embed_portal.py — DO NOT EDIT.
static const char PORTAL_HTML[] PROGMEM = R"rawhtml(
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SmartBasket - Wi-Fi Setup</title>
<style>
  body{font-family:sans-serif;background:#0f3f2c;color:#fff;display:flex;
       justify-content:center;align-items:center;min-height:100vh;margin:0}
  .card{background:#fff;color:#111;border-radius:16px;padding:32px;
        max-width:380px;width:90%;box-shadow:0 8px 32px rgba(0,0,0,.4)}
  h2{margin:0 0 12px;color:#0f3f2c;font-size:1.3rem}
  .idcard{background:#e8f4ec;border:2px solid #0f3f2c;border-radius:12px;
          padding:12px;margin:0 0 16px;text-align:center}
  .idcard .lbl{font-size:.78rem;color:#444;font-weight:600}
  .idcard .val{font-size:1.4rem;font-weight:800;color:#0f3f2c;letter-spacing:1px;
               font-family:monospace;margin:4px 0}
  .idcard .mac{font-size:.75rem;color:#666}
  .status{background:#f6f6f6;border-radius:10px;padding:10px;margin:0 0 14px;font-size:.85rem}
  .status b.ok{color:#0a7a3f}.status b.no{color:#b00020}
  label{display:block;margin-bottom:4px;font-size:.85rem;font-weight:600}
  input{width:100%;box-sizing:border-box;padding:10px;border-radius:8px;
        border:2px solid #0f3f2c;margin-bottom:14px;font-size:1rem}
  button{width:100%;padding:12px;background:#0f3f2c;color:#fff;border:none;
         border-radius:10px;font-size:1rem;cursor:pointer;font-weight:700;margin-top:6px}
  button.ghost{background:#fff;color:#0f3f2c;border:2px solid #0f3f2c}
  .note{font-size:.75rem;color:#888;margin-top:12px;text-align:center}
</style>
</head>
<body>
<div class="card">
  <h2>⚙️ SmartBasket Wi-Fi Setup</h2>

  <div class="idcard">
    <div class="lbl">معرف السلة (Basket ID)</div>
    <div class="val" id="basketId">—</div>
    <div class="mac">الماك أدرس: <span id="macAddr">—</span></div>
  </div>

  <div class="status">
    <div>حالة الاتصال: <b id="wifiState" class="no">—</b></div>
    <div>IP: <span id="ipAddr">—</span></div>
    <div id="lastErrRow" style="display:none;color:#b00020">آخر خطأ: <span id="lastErr"></span></div>
  </div>

  <form method="POST" action="/save">
    <label>اسم الشبكة (SSID)</label>
    <input name="ssid" id="fSsid" type="text" placeholder="Network name" required>
    <label>كلمة المرور (Password)</label>
    <input name="pass" id="fPass" type="password" placeholder="Password">
    <label>عنوان الخادم (Server URL)</label>
    <input name="server" id="fServer" type="text" placeholder="http://192.168.x.x:8000" required>
    <button type="submit">💾 حفظ وإعادة التشغيل</button>
  </form>

  <button type="button" id="testBtn" class="ghost">🔌 تجربة الاتصال بالسيرفر</button>
  <div id="testResult" class="note"></div>

  <div class="note">SmartBasket-Setup • 192.168.4.1:8080</div>
</div>

<script>
const DEMO = { basket_id:"SC-5368F0", mac:"A0:B7:65:53:68:F0",
  current_ssid:"0205", current_server:"http://192.168.137.1:8000",
  wifi_connected:false, ip:"192.168.4.1", last_error:"STA connect failed (demo preview)" };

async function loadInfo(){
  let d = DEMO, offline = true;
  try{ const r = await fetch('info',{cache:'no-store'});
       if(r.ok){ d = await r.json(); offline = false; } }catch(e){}
  document.getElementById('basketId').textContent = d.basket_id || '—';
  document.getElementById('macAddr').textContent  = d.mac || '—';
  const ws = document.getElementById('wifiState');
  ws.textContent = d.wifi_connected ? 'متصل' : 'غير متصل';
  ws.className   = d.wifi_connected ? 'ok' : 'no';
  document.getElementById('ipAddr').textContent = d.ip || '—';
  if(d.last_error){ document.getElementById('lastErr').textContent = d.last_error;
                    document.getElementById('lastErrRow').style.display='block'; }
  document.getElementById('fSsid').value   = d.current_ssid || '';
  document.getElementById('fServer').value = d.current_server || '';
  if(offline) document.getElementById('testResult').textContent = '(وضع معاينة — بدون جهاز)';
}

document.getElementById('testBtn').addEventListener('click', async ()=>{
  const out = document.getElementById('testResult');
  const fd = new FormData();
  fd.append('ssid',   document.getElementById('fSsid').value);
  fd.append('pass',   document.getElementById('fPass').value);
  fd.append('server', document.getElementById('fServer').value);
  out.textContent = '... جاري التجربة';
  try{
    const r = await fetch('test-conn',{method:'POST',body:fd});
    const j = await r.json();
    out.textContent = j.ok ? '✅ الشبكة والسيرفر تمام'
                           : '❌ ' + (j.error||'فشل') + ' (شبكة:'+j.wifi+' / سيرفر:'+j.server+')';
  }catch(e){ out.textContent = '❌ تعذّر إجراء التجربة'; }
});

loadInfo();
</script>
</body>
</html>

)rawhtml";
