"""Drives the Android phone or Wear OS app in an emulator against recorded server responses. Test use only.
Usage: android_drive.py phone|wear OUTDIR [PART...]"""
import io, os, re, subprocess, sys, time, traceback, urllib.request, xml.etree.ElementTree as ET
from PIL import Image
which, OUT, PARTS = sys.argv[1], sys.argv[2], sys.argv[3:]
PKG = "com.swimsensei.app"
os.makedirs(OUT, exist_ok=True)
part, n = "", 0


def adb(*a, t=60): return subprocess.run(["adb", *a], capture_output=True, timeout=t).stdout
def sh(c, t=60): return adb("shell", c, t=t).decode(errors="replace")
def mock(cmd): urllib.request.urlopen(f"http://127.0.0.1:5001/__{cmd}").read()
def log(s):
    print(f"[{part}] {s}", flush=True)
    with open(f"{OUT}/results.txt", "a") as f: f.write(f"[{part}] {s}\n")
def shot(name):
    global n; n += 1; raw = adb("exec-out", "screencap", "-p")
    with open(f"{OUT}/{part}-{n:02d}-{name}.png", "wb") as f: f.write(raw)
    return Image.open(io.BytesIO(raw)).convert("RGB")
def check(ok, what):
    log(("PASS  " if ok else "FAIL  ") + what)
    if not ok: shot("FAIL")
    return ok


def nodes():
    """Everything on screen with a label or that takes text. None if the screen never comes to rest."""
    for _ in range(3):
        raw = sh("rm -f /sdcard/ui.xml; uiautomator dump /sdcard/ui.xml 2>&1; cat /sdcard/ui.xml", 60)
        if "<hierarchy" in raw:
            out = []
            for e in ET.fromstring(raw[raw.index("<?xml"):raw.rindex(">") + 1]).iter("node"):
                b = tuple(map(int, re.findall(r"-?\d+", e.get("bounds"))))
                out.append({"label": e.get("text") or e.get("content-desc") or "", "box": b, "cls": e.get("class").split(".")[-1], "enabled": e.get("enabled") == "true"})
            return out
        time.sleep(1)
    return None
def find(label, lowest=False, exact=False):
    hits = [x for x in nodes() or [] if (x["label"] == label if exact else label in x["label"])]
    return (max(hits, key=lambda x: x["box"][1]) if lowest else hits[0]) if hits else None
def wait(label, t=25):
    end = time.time() + t
    while time.time() < end:
        if (x := find(label)): return x
        time.sleep(0.7)
def tap(x):
    if x: a, b, c, d = x["box"]; sh(f"input tap {(a + c) // 2} {(b + d) // 2}"); time.sleep(1)
    return x
def hide_keyboard():
    if "mInputShown=true" in sh("dumpsys input_method | grep -m3 mInputShown"): sh("input keyevent KEYCODE_BACK"); time.sleep(1)   # Back would leave the app otherwise
def fields(): return [x for x in nodes() or [] if x["cls"] == "EditText"]
def size(): return tuple(map(int, re.findall(r"(\d+)x(\d+)", sh("wm size"))[-1]))
def density(): return int(re.findall(r"(\d+)", sh("wm density"))[-1]) / 160
def swipe(up=True, frac=0.45):
    w, h = size(); a, b = (0.72, 0.72 - frac) if up else (0.3, 0.3 + frac)
    sh(f"input swipe {w // 2} {int(h * a)} {w // 2} {int(h * b)} 250"); time.sleep(0.8)
def to_end(k=9):
    for _ in range(k): swipe(frac=0.55)
def lum(c): f = lambda v: v / 12.92 if (v := v / 255) <= .04045 else ((v + .055) / 1.055) ** 2.4; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2])
SEEN = {}
def remember():
    """Keeps the greatest height seen for the short labels that must stay on one line."""
    for x in nodes() or []:
        if re.fullmatch(r"Fix first|Watch|On target|\d+:\d\d /100m", x["label"]): SEEN[x["label"]] = max(SEEN.get(x["label"], 0), (x["box"][3] - x["box"][1]) / density())
def one_line(label, where):
    x = find(label); h = (x["box"][3] - x["box"][1]) / density() if x else 0
    check(bool(x) and h < 30, f"\"{label}\" fits on one line {where} ({h:.0f} dp high)")


def phone_start(dark=False, empty=False):
    mock("empty" if empty else "reset"); sh(f"cmd uimode night {'yes' if dark else 'no'}")
    sh(f"am force-stop {PKG}; pm clear {PKG}; am start -W -n {PKG}/.MainActivity"); return wait("Your AI swim coach")
def phone_login(password="Test1234"):
    e, p = fields()[:2]
    tap(e); sh("input keyevent KEYCODE_MOVE_END; input text test@example.com"); tap(p); sh(f"input text {password}"); time.sleep(0.5)
    hide_keyboard()
    tap(find("Log in", lowest=True, exact=True))
def status_bar(img, where):
    w, _ = img.size; h = int(36 * density()); px = list(img.crop((0, 0, w, h)).getdata())
    bg = max(set(px[::7]), key=px[::7].count); ls = [lum(p) for p in set(px)]; b = lum(bg)
    c = max((max(l, b) + .05) / (min(l, b) + .05) for l in ls)
    check(c >= 4.5, f"the clock and battery stand out {where} ({c:.1f}:1)")


def walkthrough(name, dark=False):
    global part; part = name; SEEN.clear()
    check(bool(phone_start(dark)), "the login screen appears"); status_bar(shot("login"), "on the login screen"); phone_login()
    check(bool(wait("Hi Alex")), "logging in opens Home"); time.sleep(1); status_bar(shot("home"), "on Home")
    t = find("SwimSensei"); top = t["box"][1] / density() if t else 999
    check(top < 100, f"Home starts right under the status bar, without an empty band (title at {top:.0f} dp)")
    tiles = [find(q) for q in ("Sessions", "Average", "Watch swims")]
    check(all(tiles) and tiles[2]["box"][3] - tiles[2]["box"][1] < 24 * density(), "\"Watch swims\" takes one line in its tile")
    to_end(); shot("home-end"); [swipe(False) for _ in range(6)]
    for _ in range(4):
        if (row := find("freestyle_with_watch")): break
        swipe()
    tap(row); check(bool(wait("Technique")), "an analysis opens"); time.sleep(2); shot("analysis")
    for q in ("Yes, correct", "Wrong stroke?"): one_line(q, f"at {size()[0] / density():.0f} dp wide")
    tap(find("Wrong stroke?")); shot("which-stroke")
    for q in ("Breaststroke", "Butterfly"): one_line(q, "as a choice")
    for i in range(2, 6): swipe(); shot(f"analysis-{i}"); remember()
    to_end(6); shot("analysis-end")
    tap(find("Home", lowest=True)); wait("Hi Alex"); tap(find("Watch", lowest=True, exact=True))
    check(bool(wait("Linked devices")), "the Watch tab lists linked watches"); shot("watch"); swipe(); shot("watch-2"); remember(); swipe(); remember(); to_end(5); shot("watch-end"); remember()
    tall = {k: round(v) for k, v in SEEN.items() if v >= 30}
    check(not tall and len(SEEN) > 2, f"tags and paces each stay on one line at {size()[0] / density():.0f} dp wide ({'too tall: ' + str(tall) if tall else ', '.join(SEEN)})")
    tap(find("Analyze", lowest=True, exact=True)); wait("Analyse a swim"); shot("analyze")
    tap(find("Settings", lowest=True, exact=True)); wait("Account"); shot("settings")
    tap(find("Log out")); check(bool(wait("Your AI swim coach")), "logging out returns to login")


def actions():
    global part; part = "actions"
    phone_start(); phone_login("wrong"); check(bool(wait("Wrong email or password")), "a wrong password is explained"); shot("wrong-password")
    phone_start(); phone_login(); wait("Hi Alex"); time.sleep(1)
    for _ in range(4):
        if (row := find("freestyle_with_watch")): break
        swipe()
    tap(row); wait("Technique"); tap(find("Yes, correct"))
    check(bool(wait("You confirmed Freestyle")), "confirming the stroke shows it as confirmed")
    [swipe(False) for _ in range(3)]; tap(find("Back")); check(bool(wait("Hi Alex")), "Back returns to Home")
    tap(find("Watch", lowest=True, exact=True)); wait("Linked devices")
    tap(fields()[0]); sh("input text ZZZZZZ"); tap(find("Link", exact=True))
    check(bool(wait("wrong or has expired")), "a wrong watch code is explained"); hide_keyboard(); shot("wrong-code")
    for _ in range(5):
        if (r := find("Refresh")): break
        swipe(frac=0.25)
    tap(r); time.sleep(2); [swipe(False) for _ in range(4)]
    check(find("wrong or has expired") is None, "a successful refresh clears the old error")
    f = fields()[0]; tap(f); sh("input keyevent KEYCODE_MOVE_END "); [sh("input keyevent KEYCODE_DEL") for _ in range(6)]
    sh("input text ABCDEF"); tap(find("Link", exact=True)); check(bool(wait("Watch linked")), "the right code links the watch"); hide_keyboard(); shot("linked")
    # Analyse a clip picked with the system photo picker.
    tap(find("Analyze", lowest=True, exact=True)); tap(wait("Choose a video")); time.sleep(4); shot("picker")
    clip = find("Video taken") or find("Video"); w, h = size()
    tap(clip) if clip else sh(f"input tap {w // 6} {int(h * .45)}"); time.sleep(2); shot("picker-2")
    for q in ("Add", "Done", "Select"):
        if (b := find(q)) and not find("Analyse a swim"): tap(b)
    wait("Analyse a swim"); time.sleep(1); shot("picked")
    tap(max((x for x in nodes() if x["cls"] == "CheckBox"), key=lambda x: x["box"][1], default=None)); shot("consent"); swipe()
    tap(find("Analyse", lowest=True, exact=True)); time.sleep(2); shot("analysing")
    check(bool(wait("Technique", 45)), "the finished analysis opens by itself"); shot("analysed")


def empty():
    global part; part = "empty"
    phone_start(empty=True); phone_login(); wait("Hi Alex"); time.sleep(2); shot("home")
    check(find("Nothing here yet") is not None, "a new user's Analyses card says it's empty")


def idle(pictures=True):
    """Does the analysis page come to rest once its pictures have loaded (or failed)? If not, it keeps redrawing and costs battery."""
    global part; part = "idle" if pictures else "nopics"
    phone_start(); None if pictures else mock("nopics"); phone_login(); wait("Hi Alex"); time.sleep(1)
    for _ in range(4):
        if (row := find("freestyle_with_watch")): break
        swipe()
    tap(row); time.sleep(3)
    for _ in range(12):
        x = find("Annotated frames")
        if x and x["box"][3] < size()[1] * 0.55: break
        swipe(frac=0.3)
    time.sleep(3); shot("frames"); sh(f"dumpsys gfxinfo {PKG} reset"); time.sleep(4)
    k = int((re.search(r"Total frames rendered: (\d+)", sh(f"dumpsys gfxinfo {PKG}")) or [0, -1])[1])
    check(0 <= k < 30, f"with the pictures {'loaded' if pictures else 'missing'} and nobody touching it, the page stops redrawing ({k} frames in 4 s)")


def wear():
    global part; part = "wear"; mock("reset")
    for p in ("ACTIVITY_RECOGNITION", "BODY_SENSORS", "POST_NOTIFICATIONS", "health.READ_HEART_RATE"): sh(f"pm grant {PKG} android.permission.{p}")
    sh(f"am start -W -n {PKG}/com.swimsensei.wear.MainActivity"); time.sleep(3)
    check(bool(wait("Enter this code", 40)), "an unlinked watch shows a pairing code"); shot("pairing")
    check(bool(wait("Pool swim", 60)), "it opens Home once the code is linked"); time.sleep(2); shot("home")
    seen = ""
    for i in range(2, 6): swipe(frac=0.35); shot(f"home-{i}"); seen += " | ".join(x["label"] for x in nodes() or [] if x["label"]) + "\n"
    check("1 swim ·" in seen, "one swim reads \"1 swim\""); log("info  " + seen.replace("\n", " // ")[:600])
    for _ in range(6): swipe(False, 0.4)
    sh("am broadcast -a whs.USE_SYNTHETIC_PROVIDERS com.google.android.wearable.healthservices")
    for swim in ("first", "second"):       # the second is ended while paused
        tap(find("Pool swim")); wait("Pool length"); shot("pool-length")
        tap(find("25 m")); time.sleep(6); sh("am broadcast -a whs.synthetic.user.START_SWIMMING com.google.android.wearable.healthservices"); shot("after-start")
        if not wait("bpm", 30): check(False, f"{swim} swim: starts"); break
        time.sleep(15 if swim == "first" else 4); shot("live"); check(True, f"{swim} swim: starts")
        tap(find("Pause")); check(bool(wait("Paused", 15)), f"{swim} swim: pauses"); shot("paused")
        if swim == "first": tap(find("Resume")); time.sleep(2)
        tap(find("End swim")); time.sleep(1); ok = bool(wait("Swim saved", 25)); time.sleep(8)
        check(ok and bool(find("Swim saved")), f"{swim} swim: ending shows the summary, and it stays"); shot("summary")
        for i in range(2, 4): swipe(frac=0.35); shot(f"summary-{i}")
        d = None
        for _ in range(4):
            if (d := find("Done")): break
            swipe(frac=0.35)
        tap(d); check(bool(wait("Pool swim", 20)), f"{swim} swim: Done returns to Home")
        if not d: break
    trace = [l.split("SwimPhase:")[-1].strip() for l in adb("logcat", "-d", "-s", "SwimPhase").decode(errors="replace").splitlines() if "SwimPhase:" in l]
    log("info  state changes: " + " / ".join(a for a, b in zip(trace, [None] + trace) if a != b)[:900])
    for _ in range(8):
        if (u := find("Unlink watch")) and u["box"][3] < size()[1] * 0.85: break
        swipe(frac=0.35)
    tap(u); check(bool(wait("Enter this code", 20)), "unlinking goes back to the pairing code"); shot("after-unlinking")


def run(f, *a, **k):
    try: f(*a, **k)
    except Exception: log("FAIL  the test itself stopped: " + traceback.format_exc()[-600:]); shot("stopped")


sh("settings put global window_animation_scale 0; settings put global transition_animation_scale 0")
if which == "wear": run(wear)
else:
    for p in PARTS:
        if p == "narrow": sh("wm density 480")      # 360 dp wide, a common Android width
        {"light": lambda: run(walkthrough, "light"), "dark": lambda: run(walkthrough, "dark", dark=True), "narrow": lambda: run(walkthrough, "narrow"),
         "actions": lambda: run(actions), "empty": lambda: run(empty), "idle": lambda: run(idle), "nopics": lambda: run(idle, False)}[p]()
        if p == "narrow": sh("wm density reset")
crash = adb("logcat", "-d", "-b", "crash").decode(errors="replace").splitlines()
part = "end"; log("info  crashes: " + (" / ".join(l for l in crash if "FATAL" in l or "Exception" in l)[:800] or "none"))
