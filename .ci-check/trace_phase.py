"""Changes the runner's copy of SwimTracker.kt only: logs in which order updates and the end of a swim arrive, and two seconds
after the end delivers the last updates once more, as Health Services sometimes does. Test use only."""
import sys
p = sys.argv[1]; s = open(p).read()
def put(old, new, before=False):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new + old if before else old + new)
put("override fun onExerciseUpdateReceived(update: ExerciseUpdate) {", '''
            seen += update
            android.util.Log.i("SwimPhase", "update '${update.exerciseStateInfo.state.name}' while ${_state.value.phase}")''')
put("    private val callback = object : ExerciseUpdateCallback {", "    private val seen = mutableListOf<ExerciseUpdate>()\n", before=True)
put("_state.value = s.copy(phase = LiveSwim.Phase.ENDED, result = result)", '''
        android.util.Log.i("SwimPhase", "end() finished: ${_state.value.phase}")
        kotlinx.coroutines.CoroutineScope(kotlinx.coroutines.Dispatchers.Main).launch {
            kotlinx.coroutines.delay(2000)
            seen.filter { it.exerciseStateInfo.state.name in setOf("ENDING", "ENDED") }.takeLast(2).forEach { callback.onExerciseUpdateReceived(it) }
            seen.clear(); android.util.Log.i("SwimPhase", "after the late updates: ${_state.value.phase}")
        }''')
put("import java.util.UUID\n", "import kotlinx.coroutines.launch\n", before=True)
open(p, "w").write(s); print("phase log and late updates added")
