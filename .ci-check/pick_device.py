"""Prints the simulator to use: pick_device.py iOS|watchOS [VERSION] [NAME]. Newest runtime this Xcode can build for;
a device type that has no simulator yet is created. Test use only."""
import json, re, subprocess, sys
run = lambda *a: subprocess.check_output(["xcrun", *a], text=True)
kind, ver, name = (sys.argv[1:] + ["", ""])[:3]
sdk = run("--sdk", "iphonesimulator" if kind == "iOS" else "watchsimulator", "--show-sdk-version").strip()
num = lambda s: tuple(map(int, re.findall(r"\d+", s)))[:2]
rts = [r for r in json.loads(run("simctl", "list", "runtimes", "available", "-j"))["runtimes"] if f"SimRuntime.{kind}-" in r["identifier"]]
rts = sorted((r for r in rts if (num(r["version"]) == num(ver) if ver else num(r["version"]) <= num(sdk))), key=lambda r: num(r["version"]))
rt = rts[-1]; devs = json.loads(run("simctl", "list", "devices", "available", "-j"))["devices"].get(rt["identifier"], [])
want = re.escape(name) if name else (r"^iPhone \d+$" if kind == "iOS" else r"\(46mm\)")
hit = next((d for d in devs if re.search(want, d["name"])), None)
if hit: udid, label = hit["udid"], hit["name"]
else:
    t = [t for t in json.loads(run("simctl", "list", "devicetypes", "-j"))["devicetypes"] if re.search(want, t["name"])][-1]
    udid, label = run("simctl", "create", "ci-" + t["name"], t["identifier"], rt["identifier"]).strip(), t["name"] + " (created)"
print(udid, f"{label}, {kind} {rt['version']}, SDK {sdk}", sep="\t")
