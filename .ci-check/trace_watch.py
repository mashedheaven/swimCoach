"""Changes the runner's copy of the watch app's WorkoutManager.swift only: logs each step of ending a swim, and can try
another order of calls. Usage: trace_watch.py FILE asis|wait|stop   Test use only."""
import re, sys
p, variant = sys.argv[1:3]; s = open(p).read()
def put(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)
put("import WatchKit\n", 'import WatchKit\nimport os\n\nprivate let trace = Logger(subsystem: "swimtrace", category: "swim")\n')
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
