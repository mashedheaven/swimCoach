"""Adds log lines to the runner's copy of SwimTracker.kt, to see in which order updates and the end of a swim arrive. Test use only."""
import sys
p = sys.argv[1]; s = open(p).read()
for old, new in (("override fun onExerciseUpdateReceived(update: ExerciseUpdate) {", 'android.util.Log.i("SwimPhase", "update \'${update.exerciseStateInfo.state.name}\' while ${_state.value.phase}")'),
                 ("_state.value = s.copy(phase = LiveSwim.Phase.ENDED, result = result)", 'android.util.Log.i("SwimPhase", "end() finished: ${_state.value.phase}")')):
    assert s.count(old) == 1, old
    s = s.replace(old, old + "\n            " + new)
open(p, "w").write(s); print("phase log lines added")
