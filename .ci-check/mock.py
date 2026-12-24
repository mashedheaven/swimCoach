#!/usr/bin/env python3
"""Stand-in for the SwimSensei backend: replays responses recorded from the real one, and logs every request.
Usage: mock.py LOGFILE [PORT]. Test use only."""
import json, os, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = open(sys.argv[1], "a", buffering=1); PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 5001
fx = lambda n: json.load(open(os.path.join(HERE, "fixtures", n + ".json")))
LOCK, S = threading.RLock(), {}
STAGES = ["Extracting frames", "Detecting pose", "Running stroke classifiers", "Measuring biomechanics", "Rendering feedback"]
WATCH = "watch-token"   # the phone signs in with the recorded token, a linked watch with this one


def reset(empty=False):
    S.clear()
    S.update(summary=0, polls=0, link_after=3, revoked=False, down=False, nopics=False, job=0, confirmed={},
             videos=[] if empty else fx("videos")["videos"], swims=[] if empty else fx("swim_sessions")["sessions"],
             devices=[] if empty else fx("devices")["devices"])


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a): pass

    def reply(self, code, obj, ctype="application/json"):
        b = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        LOG.write(f"{time.time():.2f} {self.command} {self.path.split('?')[0]} {code}\n")
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def handle_any(self):
        raw = b""
        if "chunked" in (self.headers.get("Transfer-Encoding") or ""):
            while (n := int(self.rfile.readline().strip() or b"0", 16)): raw += self.rfile.read(n); self.rfile.readline()
            self.rfile.readline()
        elif self.headers.get("Content-Length"): raw = self.rfile.read(int(self.headers["Content-Length"]))
        p, m = self.path.split("?")[0], self.command
        try: body = json.loads(raw) if raw[:1] == b"{" else {}
        except ValueError: body = {}
        with LOCK: code, obj, *t = self.route(m, p, body, raw)
        self.reply(code, obj, *t)

    def route(self, m, p, body, raw):
        if p.startswith("/__"):   # test controls
            if p == "/__reset": reset(); return 200, {}
            if p == "/__empty": reset(empty=True); return 200, {}
            if p == "/__down": S["down"] = True; return 200, {}
            if p == "/__up": S["down"] = False; return 200, {}
            if p == "/__nopics": S["nopics"] = True; return 200, {}
            if p == "/__state": return 200, {k: S[k] for k in ("summary", "polls", "revoked")}
        if S["down"]: return 503, {"error": "The server is having a rest"}
        if p == "/api/login":
            ok = body.get("email") == "test@example.com" and body.get("password") == "Test1234"
            return (200, fx("login")) if ok else (401, {"error": "Wrong email or password"})
        if p.startswith("/api/media/") and S["nopics"]: return 404, {"error": "Not found"}
        if p.startswith("/api/media/"): return 200, open(os.path.join(HERE, "fixtures", "frame.jpg"), "rb").read(), "image/jpeg"
        if p == "/api/device/code": S.update(polls=0, revoked=False); return 200, fx("device_code")
        if p == "/api/device/token":
            S["polls"] += 1
            return (200, {"status": "linked", "token": WATCH, "user": fx("login")["user"]}) if S["polls"] >= S["link_after"] else (202, {"status": "pending"})
        auth = (self.headers.get("Authorization") or "").replace("Bearer ", "")
        if not auth or (auth == WATCH and S["revoked"]): return 401, {"error": "Please log in"}
        if p == "/api/me": return 200, fx("me")
        if p == "/api/videos": return 200, {"status": "success", "videos": S["videos"]}
        if p == "/api/devices": return 200, {"devices": S["devices"]}
        if p == "/api/watch/summary":   # the week's swims count the loads, so a reload is visible on screen
            S["summary"] += 1; d = fx("watch_summary"); d["week"]["sessions"] = S["summary"]
            if os.environ.get("WEEK") == "long": d["week"].update(duration_s=7260, distance_m=12350)   # a busy week: 2:01:00
            if not S["videos"]: d["latest_analysis"] = None
            return 200, d
        if p == "/api/swim_sessions" and m == "GET": return 200, {"sessions": S["swims"]}
        if p == "/api/swim_sessions":
            s = {k: v for k, v in body.items() if k != "motion"}; LOG.write("  swim: " + json.dumps({k: body.get(k) for k in ("duration_s", "distance_m", "laps", "strokes", "avg_hr")}) + "\n"); s["id"] = 100 + len(S["swims"]); S["swims"].insert(0, s)
            return 201, {"status": "success", "session": s}
        if p == "/api/device/link":
            return (200, {"status": "linked", "device": S["devices"][0]}) if body.get("code") == "ABCDEF" else (404, {"error": "That code is wrong or has expired. Get a new one on the watch."})
        if p == "/api/device" and m == "DELETE": S["revoked"] = True; S["link_after"] = 60; return 200, {"status": "unlinked"}
        if (k := re.fullmatch(r"/api/devices/(\d+)", p)): S["devices"] = [d for d in S["devices"] if d["id"] != int(k[1])]; return 200, {"status": "unlinked"}
        if (k := re.fullmatch(r"/api/swim_sessions/(\d+)", p)): S["swims"] = [d for d in S["swims"] if d["id"] != int(k[1])]; return 200, {"status": "deleted"}
        if (k := re.fullmatch(r"/api/analysis/(\d+)/stroke", p)):
            S["confirmed"][int(k[1])] = body.get("stroke"); return 200, {"status": "confirmed", "stroke": body.get("stroke")}
        if (k := re.fullmatch(r"/api/analysis/(\d+)", p)):
            i = int(k[1])
            if i > 7: return 404, {"error": "Analysis not found"}
            d = fx(f"analysis_{i}")
            if i in S["confirmed"]: d["confirmed_stroke"] = S["confirmed"][i]
            return 200, d
        if p == "/api/analyze":
            LOG.write(f"  upload: {len(raw)} bytes\n"); S["job"] = 0; return 202, {"job_id": "job1", "status": "queued"}
        if p == "/api/jobs/job1":
            S["job"] += 1; i = S["job"] - 1
            if i < len(STAGES): return 200, {"status": "running", "stage": STAGES[i], "stage_progress": 0.5}
            r = fx("analysis_7"); r["video_id"] = 7
            return 200, {"status": "done", "stage": "Done", "stage_progress": 1, "result": r}
        return 404, {"error": f"No recording for {m} {p}"}

    do_GET = do_POST = do_DELETE = handle_any


reset()
print(f"replaying on {PORT}", flush=True)
ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
