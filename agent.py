#!/usr/bin/env python3
"""Inna Kecil — personal agent berbahasa Indonesia untuk kreator horor +
pemburu peluang gratis. Dibangun untuk Fly.io Hack-mas 2026.

Jalan di Fly Sprite, memakai Sprites connector (Tavily) lewat gateway
internal Sprite: kunci API tidak pernah masuk ke Sprite.
Tanpa dependensi eksternal: hanya Python stdlib.
"""
import json
import os
import re
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WITA = timezone(timedelta(hours=8))
PORT = int(os.environ.get("PORT", "8080"))
DATA_FILE = os.environ.get("DATA_FILE", os.path.join(os.path.dirname(__file__), "data.json"))

# Gateway connector di dalam Sprite (Sprites 2). Di luar Sprite, env ini
# kosong dan agent tetap jalan dengan data lokal (mode demo offline).
# Bentuk: http://sprite.internal/v1/gateway/tavily/<connection_id>
TAVILY_GATEWAY = os.environ.get("TAVILY_GATEWAY_URL", "").rstrip("/")

DEFAULT_DATA = {
    "owner": "Big (Inno)",
    "channels": [
        {"platform": "Facebook Page", "name": "Reels Horor"},
        {"platform": "TikTok", "name": "@reels.horor"},
        {"platform": "YouTube", "name": "@reels.horor3d"},
    ],
    "horor_malam": {"time_wita": "22:00", "format": "animasi horor 2D, 9:16, subtitle kecil"},
    "watchlist": [
        {"name": "Mathglyphs", "kind": "free mint", "when": "2027-01-02T01:00+08:00",
         "note": "mint pertama gratis di Ink, cek eligibilitas sebelum buka"},
        {"name": "BLOCKBOND", "kind": "whitelist mint", "when": "2026-12-31T00:00+08:00",
         "note": "WL gratis 1 jam, public berbayar jangan mint tanpa tanya"},
        {"name": "BIRC20", "kind": "pantau penjualan", "when": None,
         "note": "pegang 2 inscription, jual 1 bila penjualan ramai"},
    ],
    "rules": [
        "Hanya peluang gratis: tanpa deposit, stake berbayar, atau beli kredit.",
        "Mint public wajib tanya dulu dengan bukti harga dan gas dalam rupiah.",
        "Mint WL eligible harga 0 dan gas kecil boleh langsung.",
        "Receh berarti Rp500 ke bawah.",
    ],
    "log": [],
}


def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            return json.load(f)
    return json.loads(json.dumps(DEFAULT_DATA))


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def now_wita():
    return datetime.now(WITA)


def next_horor_malam(now=None):
    now = now or now_wita()
    target = now.replace(hour=22, minute=0, second=0, microsecond=0)
    if now >= target:
        target += timedelta(days=1)
    return target


def countdown_text(target, now=None):
    now = now or now_wita()
    delta = target - now
    if delta.total_seconds() <= 0:
        return "sudah lewat"
    hours, rem = divmod(int(delta.total_seconds()), 3600)
    minutes = rem // 60
    if hours >= 24:
        return f"{hours // 24} hari {hours % 24} jam lagi"
    if hours:
        return f"{hours} jam {minutes} menit lagi"
    return f"{minutes} menit lagi"


def _mcp_call(method, params, session_id=None, req_id=1):
    payload = json.dumps({"jsonrpc": "2.0", "id": req_id,
                          "method": method, "params": params}).encode()
    headers = {"Content-Type": "application/json",
               "Accept": "application/json, text/event-stream"}
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    req = urllib.request.Request(TAVILY_GATEWAY + "/mcp", data=payload,
                                 headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        sid = resp.headers.get("mcp-session-id") or session_id
        body = resp.read().decode()
    for line in body.splitlines():
        if line.startswith("data:"):
            return json.loads(line[5:].strip()), sid
    return json.loads(body), sid


def tavily_search(query, max_results=5):
    """Cari lewat Sprites connector Tavily (MCP). Kunci Tavily dipegang
    Fly, tidak pernah ada di Sprite ini. Return None bila gagal."""
    if not TAVILY_GATEWAY:
        return None
    try:
        _, sid = _mcp_call("initialize", {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "inna-kecil", "version": "1.0"}}, req_id=1)
        # notifikasi initialized (tanpa id)
        note = json.dumps({"jsonrpc": "2.0",
                           "method": "notifications/initialized"}).encode()
        headers = {"Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream"}
        if sid:
            headers["Mcp-Session-Id"] = sid
        try:
            urllib.request.urlopen(urllib.request.Request(
                TAVILY_GATEWAY + "/mcp", data=note, headers=headers,
                method="POST"), timeout=10).read()
        except Exception:
            pass
        result, _ = _mcp_call("tools/call", {
            "name": "tavily_search",
            "arguments": {"query": query, "max_results": max_results,
                          "search_depth": "basic"}}, sid, req_id=2)
        content = result.get("result", {}).get("content", [])
        for item in content:
            if item.get("type") == "text":
                try:
                    return json.loads(item["text"])
                except json.JSONDecodeError:
                    return {"results": [{"title": item["text"][:500],
                                         "url": ""}]}
        return None
    except Exception:
        return None


def daily_summary(data, now=None):
    now = now or now_wita()
    lines = [f"Ringkasan {now.strftime('%d %B %Y %H.%M')} WITA untuk {data['owner']}:"]
    hm = next_horor_malam(now)
    lines.append(f"- Horor Malam berikutnya {hm.strftime('%d %b %H.%M')} WITA "
                 f"({countdown_text(hm, now)}), {data['horor_malam']['format']}.")
    for item in data["watchlist"]:
        when = ""
        if item.get("when"):
            t = datetime.fromisoformat(item["when"])
            when = f" — {t.strftime('%d %b %H.%M')} WITA ({countdown_text(t, now)})"
        lines.append(f"- Pantau {item['name']} ({item['kind']}){when}: {item['note']}.")
    lines.append("- Aturan: " + " ".join(data["rules"]))
    return "\n".join(lines)


def answer_command(data, text):
    """Parser perintah bahasa Indonesia sederhana, deterministik."""
    t = text.lower().strip()
    if any(k in t for k in ("ringkasan", "hari ini", "jadwal")):
        return daily_summary(data)
    if "horor" in t or "tayang" in t:
        hm = next_horor_malam()
        return (f"Horor Malam berikutnya {hm.strftime('%d %b %H.%M')} WITA "
                f"({countdown_text(hm)}). Format: {data['horor_malam']['format']}. "
                "Final ditunjukkan dulu sebelum tayang.")
    if any(k in t for k in ("mint", "wl", "whitelist", "peluang", "gratis")):
        found = tavily_search("free mint NFT whitelist gratis minggu ini")
        if found and found.get("results"):
            rows = [f"- {r.get('title','')[:90]} ({r.get('url','')})"
                    for r in found["results"][:5]]
            return ("Hasil pantauan lewat connector Tavily (verifikasi di situs resmi "
                    "sebelum mint, jangan bayar apa pun):\n" + "\n".join(rows))
        rows = [f"- {i['name']}: {i['note']}" for i in data["watchlist"]]
        return "Pantauan aktif saat ini:\n" + "\n".join(rows)
    if t.startswith("tambah pantau"):
        name = re.sub(r"^tambah pantau\s*", "", t).strip()
        if name:
            data["watchlist"].append({"name": name.title(), "kind": "pantau",
                                      "when": None, "note": "ditambah manual"})
            save_data(data)
            return f"Siap, {name.title()} masuk daftar pantau."
    if "aturan" in t:
        return "\n".join("- " + r for r in data["rules"])
    return ("Aku bisa bantu: 'ringkasan hari ini', 'jadwal horor malam', "
            "'pantau mint gratis', 'tambah pantau <nama>', 'aturan'.")


PAGE = """<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Inna Kecil — personal agent</title>
<style>body{font-family:system-ui;background:#0d0a14;color:#f2ead8;max-width:720px;
margin:40px auto;padding:0 16px}h1{color:#f5c542}pre{white-space:pre-wrap;
background:#1a1428;padding:16px;border-radius:12px}input{width:78%;padding:10px;
border-radius:8px;border:1px solid #444;background:#141020;color:#fff}
button{padding:10px 16px;border-radius:8px;border:0;background:#f5c542;font-weight:700}
</style></head><body><h1>🌙 Inna Kecil</h1>
<p>Personal agent berbahasa Indonesia untuk kreator horor &amp; pemburu peluang
gratis. Jalan di Fly Sprite, pencarian lewat Sprites connector Tavily —
kuncinya tidak pernah masuk ke Sprite.</p>
<pre id="out">__SUMMARY__</pre>
<input id="q" placeholder="Tanya: pantau mint gratis">
<button onclick="ask()">Kirim</button>
<script>async function ask(){const q=document.getElementById('q').value;
const r=await fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},
body:JSON.stringify({text:q})});const d=await r.json();
document.getElementById('out').textContent=d.answer;}</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            page = PAGE.replace("__SUMMARY__", daily_summary(load_data()))
            self._send(200, page, "text/html; charset=utf-8")
        elif self.path == "/health":
            self._send(200, json.dumps({"ok": True,
                                        "connector_tavily": bool(TAVILY_GATEWAY),
                                        "time_wita": now_wita().isoformat()}))
        elif self.path == "/api/summary":
            self._send(200, json.dumps({"summary": daily_summary(load_data())},
                                       ensure_ascii=False))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if self.path != "/api/ask":
            self._send(404, json.dumps({"error": "not found"}))
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            payload = {}
        answer = answer_command(load_data(), str(payload.get("text", "")))
        self._send(200, json.dumps({"answer": answer}, ensure_ascii=False))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Inna Kecil jalan di port {PORT}, connector Tavily: "
          f"{'aktif' if TAVILY_GATEWAY else 'belum diset (mode lokal)'}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
