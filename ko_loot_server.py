#!/usr/bin/env python3
"""KO Loot Tracker - parti icin canli drop listesi sunucusu.

Sadece Python 3 standart kutuphanesi kullanir, ek kurulum gerekmez.
  GET  /drop-list/            -> canli sayfa
  GET  /drop-list/api/data    -> son veri (JSON)
  POST /drop-list/api/push    -> uygulama veriyi gonderir (X-Key basligi sart)
"""
import argparse
import hmac
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PREFIX = "/drop-list"
MAX_BODY = 4 * 1024 * 1024

state_lock = threading.Lock()
state = {"body": b'{"tours":[],"state":"idle"}', "received": 0.0}
ARGS = None


def load_data():
    try:
        with open(ARGS.data, "rb") as f:
            body = f.read()
        json.loads(body.decode("utf-8"))
        state["body"] = body
        state["received"] = os.path.getmtime(ARGS.data)
    except (OSError, ValueError):
        pass


def save_data(body):
    tmp = ARGS.data + ".tmp"
    with open(tmp, "wb") as f:
        f.write(body)
    os.replace(tmp, ARGS.data)


class Handler(BaseHTTPRequestHandler):
    server_version = "KOLoot/1.0"

    def log_message(self, fmt, *a):
        if ARGS.verbose:
            super().log_message(fmt, *a)

    def send(self, code, body, ctype, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", PREFIX):
            self.send(302, b"", "text/plain", {"Location": PREFIX + "/"})
        elif path == PREFIX + "/":
            self.send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif path == PREFIX + "/api/data":
            with state_lock:
                body, rec = state["body"], state["received"]
            age = int(time.time() - rec) if rec else -1
            self.send(200, body, "application/json; charset=utf-8", {"X-Data-Age": str(age)})
        else:
            self.send(404, b"Not found", "text/plain")

    def do_POST(self):
        if self.path.split("?", 1)[0] != PREFIX + "/api/push":
            return self.send(404, b"Not found", "text/plain")
        key = self.headers.get("X-Key", "")
        if not hmac.compare_digest(key.encode("utf-8"), ARGS.key.encode("utf-8")):
            return self.send(403, b"Bad key", "text/plain")
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = -1
        if n <= 0 or n > MAX_BODY:
            return self.send(413, b"Bad size", "text/plain")
        body = self.rfile.read(n)
        try:
            data = json.loads(body.decode("utf-8-sig"))
            if not isinstance(data, dict):
                raise ValueError("object expected")
        except ValueError:
            return self.send(400, b"Bad JSON", "text/plain")
        data["serverTime"] = time.strftime("%Y-%m-%d %H:%M:%S")
        out = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        with state_lock:
            state["body"] = out
            state["received"] = time.time()
            save_data(out)
        self.send(200, b"ok", "text/plain")


PAGE = r"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Drop Listesi</title>
<style>
:root{--bg:#121417;--panel:#1b1f24;--line:#2a3038;--text:#e6e8eb;--dim:#8b949e;--gold:#e0b84f;--green:#4cc38a;--amber:#e3a33b;--red:#e5534b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 "Segoe UI",system-ui,sans-serif}
header{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px;padding:14px 16px;border-bottom:1px solid var(--line);background:var(--panel);position:sticky;top:0;z-index:2}
h1{margin:0;font-size:19px;letter-spacing:.3px}
h1 span{color:var(--gold)}
.live{display:flex;align-items:center;gap:6px;color:var(--dim);font-size:13px}
.dot{width:9px;height:9px;border-radius:50%;background:var(--dim)}
.dot.on{background:var(--green);box-shadow:0 0 6px var(--green)}
.dot.pause{background:var(--amber)}
.dot.off{background:var(--red)}
.grow{flex:1}
select,input{background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:7px 9px;font:inherit}
main{max-width:1100px;margin:0 auto;padding:16px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:16px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
.stat b{display:block;font-size:22px;font-variant-numeric:tabular-nums}
.stat small{color:var(--dim)}
.stat.coin b{color:var(--gold)}
.tools{display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap}
.tools input{flex:1;min-width:180px}
.cols{display:grid;grid-template-columns:2fr 1fr;gap:16px}
@media (max-width:820px){.cols{grid-template-columns:1fr}}
.players{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px;align-content:start}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;overflow:hidden}
.card h3{margin:0;padding:8px 12px;font-size:15px;display:flex;justify-content:space-between;border-bottom:1px solid var(--line)}
.card h3 small{color:var(--dim);font-weight:400}
.row{display:flex;justify-content:space-between;gap:8px;padding:4px 12px}
.row:nth-child(even){background:rgba(255,255,255,.025)}
.row b{font-variant-numeric:tabular-nums;color:var(--gold)}
.feed{background:var(--panel);border:1px solid var(--line);border-radius:8px;align-self:start}
.feed h2{margin:0;padding:8px 12px;font-size:15px;border-bottom:1px solid var(--line)}
.feed .it{padding:5px 12px;border-bottom:1px solid var(--line);font-size:13px}
.feed .it:last-child{border-bottom:0}
.feed .t{color:var(--dim);font-variant-numeric:tabular-nums;margin-right:6px}
.feed .p{color:var(--gold)}
.feed .it.new{animation:flash 2s}
@keyframes flash{from{background:rgba(224,184,79,.25)}to{background:transparent}}
.empty{color:var(--dim);padding:24px;text-align:center}
</style>
</head>
<body>
<header>
  <h1><span>&#9876;</span> Drop Listesi</h1>
  <div class="live"><span class="dot" id="dot"></span><span id="liveTxt">bağlanıyor...</span></div>
  <div class="grow"></div>
  <select id="tour" aria-label="Tur"></select>
</header>
<main>
  <div class="stats">
    <div class="stat coin"><small>Coin</small><b id="sCoin">0</b></div>
    <div class="stat"><small>Toplam item</small><b id="sItems">0</b></div>
    <div class="stat"><small>Oyuncu</small><b id="sPlayers">0</b></div>
    <div class="stat"><small id="sTimeL">Başlangıç</small><b id="sTime" style="font-size:16px">-</b></div>
  </div>
  <div class="tools"><input id="q" type="search" placeholder="Oyuncu veya item ara..."></div>
  <div class="cols">
    <div class="players" id="players"></div>
    <div class="feed"><h2>Son düşenler</h2><div id="feed"></div></div>
  </div>
</main>
<script>
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = n => Number(n || 0).toLocaleString('tr-TR');
let data = null, chosen = null, lastFeedKey = null, lastOk = 0, dataAge = -1;

function stateInfo() {
  if (!data) return ['off', 'bağlanıyor...'];
  if (Date.now() - lastOk > 15000) return ['off', 'sunucuya ulaşılamıyor'];
  const age = dataAge + Math.round((Date.now() - lastOk) / 1000);
  const ago = age < 0 ? '' : age < 60 ? age + ' sn önce' : Math.round(age / 60) + ' dk önce';
  if (data.state === 'running' && age < 60) return ['on', 'canlı · ' + ago];
  if (data.state === 'paused') return ['pause', 'duraklatıldı · ' + ago];
  return ['', 'son güncelleme ' + ago];
}

function renderLive() {
  const [cls, txt] = stateInfo();
  $('dot').className = 'dot ' + cls; $('liveTxt').textContent = txt;
}

function render() {
  const tours = (data && data.tours) || [];
  const sel = $('tour');
  const ids = tours.map(t => t.id).join('|');
  if (sel.dataset.ids !== ids || tours.some((t, i) => sel.options[i] && sel.options[i].text !== label(t))) {
    sel.innerHTML = tours.map(t => '<option value="' + esc(t.id) + '">' + esc(label(t)) + '</option>').join('');
    sel.dataset.ids = ids;
  }
  if (!chosen || !tours.some(t => t.id === chosen)) chosen = data && data.activeId ? data.activeId : (tours[0] && tours[0].id);
  sel.value = chosen || '';
  const t = tours.find(x => x.id === chosen);
  if (!t) { $('players').innerHTML = '<div class="empty">Henüz tur yok.</div>'; $('feed').innerHTML = ''; return; }

  const q = $('q').value.trim().toLocaleLowerCase('tr');
  const match = s => !q || String(s).toLocaleLowerCase('tr').includes(q);
  let total = 0, cards = [];
  for (const p of t.players) {
    const items = match(p.name) ? p.items : p.items.filter(i => match(i.item));
    if (!items.length) continue;
    const sum = items.reduce((a, i) => a + i.n, 0); total += sum;
    cards.push('<div class="card"><h3>' + esc(p.name) + ' <small>' + fmt(sum) + ' adet</small></h3>' +
      items.map(i => '<div class="row"><span>' + esc(i.item) + '</span><b>' + fmt(i.n) + '</b></div>').join('') + '</div>');
  }
  $('players').innerHTML = cards.join('') || '<div class="empty">' + (q ? 'Eşleşen kayıt yok.' : 'Bu turda henüz drop yok.') + '</div>';
  $('sCoin').textContent = fmt(t.coins);
  $('sItems').textContent = fmt(total);
  $('sPlayers').textContent = cards.length;
  $('sTimeL').textContent = t.end ? 'Tur süresi' : 'Başlangıç';
  $('sTime').textContent = t.end ? (short(t.start) + ' – ' + short(t.end)) : short(t.start);

  const feed = (t.recent || []).filter(r => match(r.p) || match(r.i)).slice().reverse();
  const key = feed.length ? feed[0].t + feed[0].p + feed[0].i : '';
  const fresh = lastFeedKey !== null && key !== lastFeedKey;
  lastFeedKey = key;
  $('feed').innerHTML = feed.map((r, k) => '<div class="it' + (fresh && k === 0 ? ' new' : '') + '"><span class="t">' + esc(r.t) +
    '</span><span class="p">' + esc(r.p) + '</span> · ' + esc(r.i) + (r.n > 1 ? ' x' + r.n : '') + '</div>').join('') ||
    '<div class="empty">Kayıt yok.</div>';
}
function label(t) { return t.name + (t.active ? ' (aktif)' : ''); }
function short(s) { if (!s) return '-'; const m = /(\d{4})-(\d\d)-(\d\d)[ T](\d\d:\d\d)/.exec(s); return m ? m[3] + '.' + m[2] + ' ' + m[4] : s; }

async function poll() {
  try {
    const r = await fetch('api/data', { cache: 'no-store' });
    if (r.ok) { data = await r.json(); dataAge = parseInt(r.headers.get('X-Data-Age') || '-1', 10); lastOk = Date.now(); render(); }
  } catch (e) {}
  renderLive();
}
$('tour').addEventListener('change', e => { chosen = e.target.value; lastFeedKey = null; render(); });
$('q').addEventListener('input', render);
poll(); setInterval(poll, 3000); setInterval(renderLive, 1000);
</script>
</body>
</html>
"""


def main():
    global ARGS
    ap = argparse.ArgumentParser(description="KO Loot drop listesi sunucusu")
    ap.add_argument("--port", type=int, default=int(os.environ.get("KO_PORT", "80")))
    ap.add_argument("--host", default=os.environ.get("KO_HOST", "0.0.0.0"))
    ap.add_argument("--key", default=os.environ.get("KO_KEY", ""))
    ap.add_argument("--data", default=os.environ.get("KO_DATA", "drop_data.json"))
    ap.add_argument("--verbose", action="store_true")
    ARGS = ap.parse_args()
    if len(ARGS.key) < 8:
        raise SystemExit("KO_KEY (veya --key) en az 8 karakter olmali")
    load_data()
    srv = ThreadingHTTPServer((ARGS.host, ARGS.port), Handler)
    print("Drop listesi: http://%s:%d%s/" % (ARGS.host, ARGS.port, PREFIX), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
