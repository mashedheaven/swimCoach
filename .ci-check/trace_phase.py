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
if "failstart" in sys.argv:     # the first swim: Android refuses the background service after Health Services has started the exercise
    put("            context.startForegroundService(Intent(context, ExerciseService::class.java))", """            if (!refused) { refused = true; android.util.Log.i("SwimPhase", "start() failed halfway"); throw IllegalStateException("Not allowed in the background") }\n""", before=True)
    put("    private val callback = object : ExerciseUpdateCallback {", "    private var refused = false\n", before=True)
open(p, "w").write(s); print("phase log and late updates added" + (", and the first start fails halfway" if "failstart" in sys.argv else ""))
