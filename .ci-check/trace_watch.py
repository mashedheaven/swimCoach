"""Changes the runner's copy of the watch app's WorkoutManager.swift only: logs each step of starting and ending a swim, and can
take something away. asis is for the code before the fix, the others for the code after it: log only logs, hang never lets
finishWorkout return, nolock and nomotion leave out the water lock and the motion recording, run is a run without either instead
of a swim, textbook a pool swim with nothing of the app's own (no water lock, motion, indoor flag or builder delegate), nodata a
swim without live data, open an open-water swim. Usage: trace_watch.py FILE VARIANT   Test use only."""
import re, sys
p, variant = sys.argv[1:3]; s = open(p).read()
def put(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old)
    s = s.replace(old, new)
def log(text, indent=12): return " " * indent + 'trace.notice("' + text + '")\n'
def before(old, text, indent=12): put(old, log(text, indent) + old)
def after(old, text, indent=12): put(old, old + log(text, indent))
STATE = "\\(session.state.rawValue)"

put("import WatchKit\n", 'import WatchKit\nimport os\n\nprivate let trace = Logger(subsystem: "swimtrace", category: "swim")\n')
if variant in ("nolock", "run", "textbook"): put("            WKInterfaceDevice.current().enableWaterLock()", "            //")
if variant in ("nomotion", "run", "textbook"): put("            motion.start()", "            //")
if variant == "textbook": put("            cfg.locationType = .indoor\n", ""); put("            b.delegate = self\n", "")
if variant == "nodata": put("            b.dataSource = HKLiveWorkoutDataSource(healthStore: store, workoutConfiguration: cfg)\n", "")
if variant in ("open", "run"): put("            cfg.lapLength = HKQuantity(unit: .meter(), doubleValue: poolLength)\n", "")
if variant == "open": put("            cfg.swimmingLocationType = .pool\n            cfg.locationType = .indoor\n", "            cfg.swimmingLocationType = .openWater\n")
if variant == "run": put("            cfg.activityType = .swimming\n            cfg.swimmingLocationType = .pool\n            cfg.locationType = .indoor\n", "            cfg.activityType = .running; cfg.locationType = .outdoor\n")

before("            try await requestAuthorization()\n", "start: asking Health"); after("            try await requestAuthorization()\n", "start: Health answered")
before("            let b = s.associatedWorkoutBuilder()\n", "start: session made, state \\(s.state.rawValue)")
after("            s.startActivity(with: startDate)\n", "start: activity started, state \\(s.state.rawValue)")
before("            motion.start()" if "            motion.start()" in s else "            phase = .running\n", "start: collecting, state \\(s.state.rawValue)")
before("            self.error = error.localizedDescription\n            phase = .idle\n", "start failed: \\(error.localizedDescription, privacy: .public)")
if variant == "asis":
    before("        session.end()\n", "end(): state " + STATE, 8)
    after("            try await builder.endCollection(at: Date())\n", "endCollection done")
    after("            _ = try await builder.finishWorkout()   // saved to the Health app too\n", "finishWorkout done")
    before("        let result = makeSession()\n", "making the session, error: \\(self.error ?? \"none\", privacy: .public)", 8)
else:
    before("                session.stopActivity(with: endDate)\n", "stopping, state " + STATE, 16)
    before("                try await builder.endCollection(at: endDate)\n", "waited, state " + STATE, 16)
    after("                try await builder.endCollection(at: endDate)\n", "endCollection done", 16)
    after("                _ = try await builder.finishWorkout()   // saved to the Health app too\n", "finishWorkout done", 16)
    if variant == "hang": put("                _ = try await builder.finishWorkout()", log("Health stops answering", 16) + "                try await Task.sleep(for: .seconds(100_000))\n                _ = try await builder.finishWorkout()")
    after("        let result = makeSession(endDate)\n", "saving \\(result.durationS) s, \\(result.laps ?? -1) laps, error: \\(self.error ?? \"none\", privacy: .public)", 8)
s, n = re.subn(r"(didChangeTo to: HKWorkoutSessionState, from: HKWorkoutSessionState, date: Date\) \{\n)", lambda m: m[1] + log("state \\(from.rawValue) -> \\(to.rawValue)", 8), s); assert n == 1
s, n = re.subn(r"(didFailWithError error: Error\) \{\n)", lambda m: m[1] + log("session failed: \\(error.localizedDescription, privacy: .public)", 8), s); assert n == 1
open(p, "w").write(s); print("watch trace added:", variant)
