"""Demo / end-to-end check of watch motion → stroke timeline → video fusion, by replaying recordings from the
Brunner et al. dataset through the API exactly as a watch would upload them.

NB: the deployed wrist model was trained on all 40 swimmers, so these recordings were seen in training.
This checks the plumbing (decode, resample, classify, link, fuse); held-out accuracy comes from the CV.

Needs the backend running on :5001 with the seed demo account (backend/db/setup_db.py), and the dataset
cache data/processed/wrist_brunner2019.npz (models/train_stroke_wrist.py builds it from the download).

    python -I models/demo_watch_replay.py setup     # upload test swims + videos, print what the server made of them
    python -I models/demo_watch_replay.py cleanup   # delete everything this script created
"""
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
import requests  # noqa: E402

from sensing import wrist_motion as wm  # noqa: E402

BASE = "http://localhost:5001/api"
STATE = ROOT / "data" / "processed" / "demo_watch_replay.json"   # git-ignored
VIDEOS = ROOT / "supporting-files" / "test-videos"


def token():
    r = requests.post(f"{BASE}/login", json={"email": "test@example.com", "password": "Test1234"}, timeout=20)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['token']}"}


def recording(z, name):
    i = list(z["names"]).index(name)
    a, b = z["offsets"][i], z["offsets"][i + 1]
    return z["x"][a:b], z["y"][a:b]


def iso(epoch):
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def upload_swim(h, x, t0, client_id, source="wear_os", pool=25.0):
    n = len(x)
    rng = np.random.default_rng(0)
    t = np.arange(n) / wm.RATE + rng.uniform(-0.003, 0.003, n)      # real sensors don't tick perfectly
    t[0] = 0.0
    motion = wm.encode_payload(t0, t, x[:, :3], x[:, 3:])
    body = {"client_id": client_id, "source": source, "started_at": iso(t0), "duration_s": n / wm.RATE,
            "distance_m": round(n / wm.RATE * 0.7), "pool_length_m": pool, "laps": int(n / wm.RATE * 0.7 // pool),
            "avg_hr": 128.4, "max_hr": 151.0, "motion": motion}
    r = requests.post(f"{BASE}/swim_sessions", json=body, headers=h, timeout=120)
    r.raise_for_status()
    return r.json(), len(json.dumps(motion))


def analyse_video(h, filename, recorded_at_epoch):
    with open(VIDEOS / filename, "rb") as f:
        r = requests.post(f"{BASE}/analyze", headers=h, files={"file": (filename, f, "video/mp4")},
                          data={"recorded_at": iso(recorded_at_epoch)}, timeout=120)
    r.raise_for_status()
    job = r.json()["job_id"]
    while True:
        time.sleep(3)
        s = requests.get(f"{BASE}/jobs/{job}", headers=h, timeout=20).json()
        if s["status"] != "running":
            if s["status"] != "done":
                raise SystemExit(f"analysis failed: {s}")
            return s["result"]


def show_swim(label, resp, size):
    s = resp["session"]
    m = s.get("motion") or {}
    print(f"\n== {label}: swim {s['id']} ({size / 1e3:.0f} kB of motion JSON) {resp.get('motion_error') or ''}")
    print("   main style:", m.get("style"), "| stroke rate:", m.get("stroke_rate"), "| time per style:", m.get("time_s"))
    for seg in m.get("segments", []):
        print(f"   {seg['start']:6.0f}–{seg['end']:6.0f}s  {seg['style']:12s} conf {seg['confidence']:.2f}  rate {seg.get('stroke_rate')}")
    if resp.get("linked_videos"):
        print("   linked videos:", resp["linked_videos"])


def show_analysis(label, a):
    c, w, m = a["classification"], a.get("watch") or {}, a["metrics"]
    print(f"\n== {label}: video {a['video_id']} → {a['stroke']} ({c['confidence']:.0%}), source {c['source']}")
    print("   video alone:", (c.get("video") or {}).get("probabilities"))
    print("   watch:", w.get("probabilities"), "| swimming", w.get("swimming_fraction"), "| aligned", w.get("aligned"),
          "| span", w.get("span_s"))
    print("   fused:", (w.get("fused") or c.get("fused") or {}).get("probabilities"), "| suggests:", w.get("suggests"))
    print("   stroke rate:", m.get("strokeRate"), "from", m.get("strokeRateSource"), "| consistency score:",
          a["scores"].get("consistency"), "| overall:", a["scores"].get("overall"))


def setup():
    h = token()
    z = np.load(ROOT / "data" / "processed" / "wrist_brunner2019.npz", allow_pickle=False)
    now = time.time()
    state = {"swims": [], "videos": []}

    # A: one swimmer's freestyle → breaststroke → backstroke, joined into a 10-minute swim; a freestyle video
    #    filmed 60 s in (the video is uploaded after the swim, the usual order)
    parts = [recording(z, n)[0] for n in ("7/Freestyle_1531501572116.csv", "7/Breaststroke_1527678873261.csv",
                                          "7/Backstroke_1527678642767.csv")]
    tA = now - 3 * 3600
    resp, size = upload_swim(h, np.concatenate(parts), tA, "replay-A")
    state["swims"].append(resp["session"]["id"])
    show_swim("Swim A (freestyle → breaststroke → backstroke)", resp, size)
    a = analyse_video(h, "freestyle_test_05.mp4", tA + 60)
    state["videos"].append(a["video_id"])
    show_analysis("Video during swim A's freestyle", a)

    # B: video first, the watch syncs later (butterfly video, butterfly swim)
    tB = now - 2 * 3600
    b = analyse_video(h, "butterfly_test_01.mp4", tB + 30)
    state["videos"].append(b["video_id"])
    show_analysis("Butterfly video, no watch swim yet", b)
    resp, size = upload_swim(h, recording(z, "13/Butterfly_1531760909691.csv")[0], tB, "replay-B", source="apple_watch")
    state["swims"].append(resp["session"]["id"])
    show_swim("Swim B (butterfly), synced after the video", resp, size)
    late = requests.get(f"{BASE}/analysis/{b['video_id']}", headers=h, timeout=60).json()
    print("   analysis page now shows the watch:", {k: late.get("watch", {}).get(k) for k in
                                                     ("style", "probabilities", "stroke_rate", "suggests")})

    STATE.write_text(json.dumps(state))
    print("\nsaved", STATE)


def cleanup():
    h = token()
    state = json.loads(STATE.read_text()) if STATE.exists() else {"swims": [], "videos": []}
    for v in state["videos"]:
        print("delete video", v, requests.delete(f"{BASE}/videos/{v}", headers=h, timeout=30).status_code)
    for s in state["swims"]:
        print("delete swim", s, requests.delete(f"{BASE}/swim_sessions/{s}", headers=h, timeout=30).status_code)
    STATE.unlink(missing_ok=True)


if __name__ == "__main__":
    {"setup": setup, "cleanup": cleanup}[sys.argv[1]]()
