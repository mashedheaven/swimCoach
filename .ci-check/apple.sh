#!/bin/bash
# Boots one simulator and drives the app in it. Usage: apple.sh light|dark|watch   (temporary, not for main)
set -uo pipefail
SUITE=$1; ROOT=$PWD; OUT=$ROOT/out; UI=$HOME/ui-out; mkdir -p "$OUT" "$UI"; HERE=$ROOT/.ci-check
cp -R "$HERE/ios/PhoneUITests" "$HERE/ios/WatchUITests" "$HERE/ios/SwimSenseiCI.xcodeproj" mobile/ios/
OSV=${OSV:-26.5}
case $SUITE in
  light) SCHEME=PhoneUITests;  DEV="iPhone 17"; TESTS="testLight testKeyboard";;
  dark)  SCHEME=PhoneUITests;  DEV="iPhone 17"; TESTS="testDark testActions";;
  watch) SCHEME=WatchUITests;  DEV="Apple Watch Series 11 (46mm)"; TESTS="testA_PairLookUnlink testB_Swim";;
esac
KIND=iOS; [ "$SUITE" = watch ] && KIND=watchOS
UDID=$(xcrun simctl list devices available -j | python3 -c "
import json,sys
d=json.load(sys.stdin)['devices']; k='SimRuntime.$KIND-'+'$OSV'.replace('.','-')
print(next(x['udid'] for r,l in d.items() if r.endswith(k) for x in l if x['name']=='''$DEV'''))")
echo "$DEV, $KIND $OSV, $UDID" | tee "$OUT/machine.txt"
python3 "$HERE/mock.py" "$OUT/requests.log" 5001 > "$OUT/mock.txt" 2>&1 & MOCK=$!
(xcrun simctl boot "$UDID"; xcrun simctl bootstatus "$UDID" -b) > "$OUT/boot.txt" 2>&1 & BOOT=$!
xcodebuild build-for-testing -project mobile/ios/SwimSenseiCI.xcodeproj -scheme $SCHEME -destination "id=$UDID" -derivedDataPath build > "$OUT/build-full.log" 2>&1
echo "build exit $?" | tee -a "$OUT/machine.txt"; grep -E "error:|BUILD" "$OUT/build-full.log" | sort -u | head -30 | tee -a "$OUT/machine.txt"; tail -30 "$OUT/build-full.log" > "$OUT/build-tail.txt"; rm "$OUT/build-full.log"
wait $BOOT; tail -3 "$OUT/boot.txt"
if [ "$SUITE" != watch ]; then xcrun simctl addmedia "$UDID" "$HERE/fixtures/clip.mp4"; fi
for t in $TESTS; do
  curl -sS http://127.0.0.1:5001/__reset > /dev/null
  xcodebuild test-without-building -project mobile/ios/SwimSenseiCI.xcodeproj -scheme $SCHEME -destination "id=$UDID" -derivedDataPath build \
    -only-testing:$SCHEME/$SCHEME/$t -resultBundlePath "$ROOT/$t.xcresult" > "$OUT/$t-full.log" 2>&1
  echo "$t exit $?" | tee -a "$OUT/machine.txt"
  grep -E "error:|Test Case|crashed|Restarting|Assertion|Failed to" "$OUT/$t-full.log" | cut -c1-400 | head -40 > "$OUT/$t.txt"; tail -25 "$OUT/$t-full.log" | cut -c1-400 >> "$OUT/$t.txt"; rm "$OUT/$t-full.log"
done
xcrun simctl io "$UDID" screenshot "$OUT/last-screen.png" > /dev/null 2>&1
cp -R "$UI/." "$OUT/" ; ls ~/Library/Logs/DiagnosticReports 2>/dev/null | grep -i swimsensei > "$OUT/crashes.txt"; for f in ~/Library/Logs/DiagnosticReports/SwimSensei*; do [ -f "$f" ] && head -c 6000 "$f" >> "$OUT/crashes.txt"; done
kill $MOCK; cat "$OUT/results.txt" 2>/dev/null || echo "no results were written"
exit 0
