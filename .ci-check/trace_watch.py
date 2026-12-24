"""Changes the runner's copy of the watch app's WorkoutManager.swift only: logs each step of ending a swim, and can try
another order of calls. asis, wait and stop are for the code before the fix; log (only logs) and hang (finishWorkout never
returns) for the code after it, and so are nolock, nomotion and run: log, but without the water lock, without the motion
recording, or a run without either instead of a swim. textbook is a pool swim with nothing of the app's own: no water lock,
motion, indoor flag or builder delegate; nodata a swim without live data; open an open-water swim. Usage: trace_watch.py FILE VARIANT   Test use only."""
import re, sys
p, variant = sys.argv[1:3]; s = open(p).read()
def put(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)
put("import WatchKit\n", 'import WatchKit\nimport os\n\nprivate let trace = Logger(subsystem: "swimtrace", category: "swim")\n')
N = lambda text: '            trace.notice("' + text + '")\n'
put("            try await requestAuthorization()\n", N("start: asking Health") + "            try await requestAuthorization()\n" + N("start: Health answered"))
put("            let b = s.associatedWorkoutBuilder()\n", N("start: session made, state \\(s.state.rawValue)") + "            let b = s.associatedWorkoutBuilder()\n")
put("            try await b.beginCollection(at: startDate)\n", N("start: activity started, state \\(s.state.rawValue)") + "            try await b.beginCollection(at: startDate)\n" + N("start: collecting, state \\(s.state.rawValue)"))
put("            self.error = error.localizedDescription\n            phase = .idle\n", N("session.end() called")*("session?.end()" in s) + N("start failed: \\(error.localizedDescription, privacy: .public)") + "            self.error = error.localizedDescription\n            phase = .idle\n")
if variant in ("log", "hang", "nolock", "nomotion", "run", "textbook", "nodata", "open"):
    if variant in ("nolock", "run", "textbook"): put("            WKInterfaceDevice.current().enableWaterLock()", "            //")
    if variant in ("nomotion", "run", "textbook"): put("            motion.start()", "            //")
    if variant == "textbook": put("            cfg.locationType = .indoor\n", ""); put("            b.delegate = self\n", "")
    if variant == "nodata": put("            b.dataSource = HKLiveWorkoutDataSource(healthStore: store, workoutConfiguration: cfg)\n", "")
    if variant == "open":
        put("            cfg.swimmingLocationType = .pool\n            cfg.locationType = .indoor\n", "            cfg.swimmingLocationType = .openWater\n")
        put("            cfg.lapLength = HKQuantity(unit: .meter(), doubleValue: poolLength)\n", "")
    if variant == "run":
        put("            cfg.activityType = .swimming\n            cfg.swimmingLocationType = .pool\n            cfg.locationType = .indoor\n", "            cfg.activityType = .running; cfg.locationType = .outdoor\n")
        put("            cfg.lapLength = HKQuantity(unit: .meter(), doubleValue: poolLength)\n", "")
    T = lambda text: '        trace.notice("' + text + '")\n'
    put("        session.stopActivity(with: endDate)\n", T("stopping, state \\(session.state.rawValue)") + "        session.stopActivity(with: endDate)\n")
    put("session.state == .ended }\n", "session.state == .ended }\n" + T("waited, state \\(session.state.rawValue)"))
    put("            try await builder.endCollection(at: endDate)\n", "            try await builder.endCollection(at: endDate)\n    " + T("endCollection done"))
    if variant == "hang": put("            _ = try await builder.finishWorkout()", '            trace.notice("Health stops answering"); try await Task.sleep(for: .seconds(100_000))\n            _ = try await builder.finishWorkout()')
    put("        savedToHealth = builder\n", T("Health is done, error: \\(self.error ?? \"none\", privacy: .public)") + "        savedToHealth = builder\n")
    put("        let result = makeSession(endDate)\n", T("session.end() returned, state \\(session.state.rawValue)") + "        let result = makeSession(endDate)\n" + T("saving \\(result.durationS) s, \\(result.laps ?? -1) laps"))
else:
    put("        session.end()\n", {
     "asis": '        trace.notice("end(): state \\(session.state.rawValue)")\n        session.end()\n        trace.notice("session.end() returned, state \\(session.state.rawValue)")\n',
     "wait": '        trace.notice("end(): state \\(session.state.rawValue)")\n        session.end()\n        for _ in 0..<100 where session.state != .ended { try? await Task.sleep(for: .milliseconds(100)) }\n        trace.notice("waited, state \\(session.state.rawValue)")\n',
     "stop": '        trace.notice("end(): state \\(session.state.rawValue)")\n        session.stopActivity(with: Date())\n        for _ in 0..<100 where session.state != .stopped { try? await Task.sleep(for: .milliseconds(100)) }\n        trace.notice("waited, state \\(session.state.rawValue)")\n',
    }[variant])
    put("            try await builder.endCollection(at: Date())\n", '            try await builder.endCollection(at: Date())\n            trace.notice("endCollection done")\n')
    s, n = re.subn(r"(            _ = try await builder\.finishWorkout\(\)[^\n]*\n)", lambda m: m[1] + '            trace.notice("finishWorkout done")\n' + ("            session.end()\n" if variant == "stop" else ""), s); assert n == 1
    put("        let result = makeSession()\n", '        trace.notice("making the session, error: \\(self.error ?? "none", privacy: .public)")\n        let result = makeSession()\n')
s, n = re.subn(r"(didChangeTo to: HKWorkoutSessionState, from: HKWorkoutSessionState, date: Date\) \{\n)", lambda m: m[1] + '        trace.notice("state \\(from.rawValue) -> \\(to.rawValue)")\n', s); assert n == 1
s, n = re.subn(r"(didFailWithError error: Error\) \{\n)", lambda m: m[1] + '        trace.notice("session failed: \\(error.localizedDescription, privacy: .public)")\n', s); assert n == 1
open(p, "w").write(s); print("watch trace added:", variant)
