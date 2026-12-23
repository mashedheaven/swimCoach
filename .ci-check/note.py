"""Shows a results file as a note on the run, so it can be read before everything has finished."""
import os, sys
p, title = sys.argv[1:3]; s = open(p).read() if os.path.exists(p) else "no results were written"
print(f"::notice title={title}::" + s[-20000:].replace("%", "%25").replace("\r", "").replace("\n", "%0A"))
