#!/bin/bash
# Boots one simulator and drives the app in it. Usage: apple.sh light|dark|actions|watch|week   (temporary, not for main)
set -uo pipefail
SUITE=$1; ROOT=$PWD; OUT=$ROOT/out; UI=$HOME/ui-out; TMP=$RUNNER_TEMP; mkdir -p "$OUT" "$UI"; HERE=$ROOT/.ci-check
cp -R "$HERE/ios/PhoneUITests" "$HERE/ios/WatchUITests" "$HERE/ios/SwimSenseiCI.xcodeproj" mobile/ios/
SCHEME=PhoneUITests; KIND=iOS; LOOK=light
at() { echo "$(date +%T) $*" | tee -a "$OUT/machine.txt"; }
limit() { local s=$1; shift; "$@" & local p=$!; (sleep "$s"; kill "$p" 2>/dev/null && { at "stopped after $s s: $1 $2 $3"; sleep 8; kill -9 "$p" 2>/dev/null; }) > /dev/null 2>&1 & local w=$!; wait "$p"; local r=$?; kill "$w" 2>/dev/null; return $r; }
early() { [ -n "${SEQ:-}" ] && { at "interim report: $1"; bash "$HERE/publish.sh" > /dev/null 2>&1 & }; true; }   # in case the machine freezes
case $SUITE in
  light) TESTS="testLight";; dark) TESTS="testDark"; LOOK=dark;; actions) TESTS="testKeyboard testActions";;
  watch) TESTS="testA_PairLookUnlink testB_Swim"; SCHEME=WatchUITests; KIND=watchOS;;
  swims) TESTS="testF_SwimsInARow testC_PlainSwim"; SCHEME=WatchUITests; KIND=watchOS;;
  fresh) TESTS="testC_PlainSwim testD_PausedSwim testE_EndWhilePaused"; SCHEME=WatchUITests; KIND=watchOS;;   # restarts the watch before each
  swim)  TESTS="testC_PlainSwim"; SCHEME=WatchUITests; KIND=watchOS;;
  keyboard) TESTS="testKeyboard";;
  look) TESTS=""; LOOK=dark;;   # no driving, only starts the app on each tab and takes pictures: for machines too slow for more
  week)  TESTS="testA_PairLookUnlink"; SCHEME=WatchUITests; KIND=watchOS; export WEEK=long;;
esac
[ "$SUITE" = look ] && sed -i '' 's/@State private var tab: Tab = .home/@State private var tab = Tab(rawValue: UserDefaults.standard.string(forKey: "firstTab") ?? "") ?? .home/' mobile/ios/SwimSensei/SwimSenseiApp.swift && grep -n firstTab mobile/ios/SwimSensei/SwimSenseiApp.swift | tee "$OUT/patch.txt"
[ -n "${TRACE:-}" ] && python3 "$HERE/trace_watch.py" mobile/ios/SwimSenseiWatch/WorkoutManager.swift "$TRACE"
xcodebuild -version | tr '\n' ' ' > "$OUT/machine.txt"
IFS=$'\t' read -r UDID WHAT < <(python3 "$HERE/pick_device.py" $KIND "${OSV:-}" "${DEVICE:-}" 2> "$OUT/pick.txt"); echo "$WHAT, $UDID" | tee -a "$OUT/machine.txt"
[ -z "$UDID" ] && { { cat "$OUT/pick.txt" | tail -3; xcrun simctl list runtimes; xcrun simctl list devices available | grep -E "^--|iPhone" | head -20; } >> "$OUT/machine.txt" 2>&1; python3 "$HERE/note.py" "$OUT/machine.txt" "$SUITE: no simulator"; exit 0; }
python3 "$HERE/mock.py" "$UI/requests.log" 5001 > "$OUT/mock.txt" 2>&1 & MOCK=$!
([ -n "${SEQ:-}" ] && until [ -f "$TMP/built" ]; do sleep 2; done; limit 200 xcrun simctl boot "$UDID"; limit 400 xcrun simctl bootstatus "$UDID" -b; at "booted") > "$OUT/boot.txt" 2>&1 & BOOT=$!
at "building"; limit 780 xcodebuild build-for-testing -project mobile/ios/SwimSenseiCI.xcodeproj -scheme $SCHEME -destination "id=$UDID" -derivedDataPath build -IDEBuildingContinueBuildingAfterErrors=YES > "$TMP/build.log" 2>&1
at "build exit $?"; touch "$TMP/built"; early built; grep -E "error:|BUILD|\.swift:[0-9]+:[0-9]+: warning:" "$TMP/build.log" | sort -u | sed "s#$ROOT/##" | head -30 | tee -a "$OUT/machine.txt"; tail -30 "$TMP/build.log" > "$OUT/build-tail.txt"
wait $BOOT; at "simulator ready"; [ $KIND = iOS ] && TEST_LIMIT=780
load() { uptime | sed 's/.*averages: //; s/[ ,].*//; s/\..*//'; }
[ -n "${SEQ:-}" ] && { for i in $(seq ${SETTLE:-36}); do [ "$(load)" -lt 7 ] && break; sleep 15; done; at "load $(load)"; early booted; }
[ $KIND = iOS ] && { limit 100 xcrun simctl ui "$UDID" appearance $LOOK; at "appearance set"; [ "$SUITE" = actions ] && limit 90 xcrun simctl addmedia "$UDID" "$HERE/fixtures/clip.mp4"; at "clip added"; }
[ $KIND = iOS ] && (while sleep 45; do xcrun simctl io "$UDID" screenshot "$OUT/progress-$(date +%H%M%S).png"; done) > /dev/null 2>&1 & PROGRESS=$!
if [ "$SUITE" = look ]; then
  (while sleep 40; do date +%T; uptime; ps -Ao pcpu,comm -r | head -9; done) > "$OUT/top.txt" 2>&1 & TOP=$!
  APP=$(find build/Build/Products -maxdepth 2 -name SwimSensei.app | head -1); limit 240 xcrun simctl install "$UDID" "$APP"; at "installed ($?) $APP"
  for page in Home Analyze Watch Settings Login; do
    args=(-token.unsignedBuildFallback phone-token -firstTab $page); [ $page = Login ] && args=()
    limit 100 xcrun simctl launch --terminate-running-process "$UDID" com.swimsensei.app "${args[@]}" > /dev/null 2>> "$OUT/boot.txt"; at "launched $page ($?)"
    for i in 1 2; do sleep 25; limit 60 xcrun simctl io "$UDID" screenshot "$OUT/look-$page-$i.png" > /dev/null 2>&1; done; at "pictures of $page"; early "$page"
  done
  kill $TOP
fi
for t in $TESTS; do
  curl -sS http://127.0.0.1:5001/__reset > /dev/null
  [ "$SUITE" = swims ] && sleep 20
  [ "$SUITE" = fresh ] && [ "$t" != testC_PlainSwim ] && { xcrun simctl shutdown "$UDID"; xcrun simctl boot "$UDID"; limit 300 xcrun simctl bootstatus "$UDID" -b > /dev/null 2>&1; sleep 15; at "restarted"; }
  limit ${TEST_LIMIT:-600} xcodebuild test-without-building -project mobile/ios/SwimSenseiCI.xcodeproj -scheme $SCHEME -destination "id=$UDID" -derivedDataPath build \
    -only-testing:$SCHEME/$SCHEME/$t -resultBundlePath "$TMP/$t.xcresult" > "$TMP/$t.log" 2>&1
  at "$t exit $?"; tail -25 "$TMP/$t.log" | cut -c1-300 > "$OUT/$t-tail.txt"; cp -R "$UI/." "$OUT/"; early "$t"
  grep -E "error:|Test Case|crashed|Restarting|Assertion" "$TMP/$t.log" | cut -c1-400 | sort -u | head -30 > "$OUT/$t.txt"; grep -m1 -A12 "crashed" "$TMP/$t.log" >> "$OUT/$t.txt"
done
limit 30 xcrun simctl io "$UDID" screenshot "$OUT/last-screen.png" > /dev/null 2>&1; kill $PROGRESS 2>/dev/null
[ $KIND = watchOS ] && xcrun simctl spawn "$UDID" log show --last 25m --style compact --predicate 'process IN {"runningboardd", "launchd_sim", "ReportCrash", "carousel"} AND eventMessage CONTAINS[c] "swimsensei"' 2>/dev/null \
  | grep -iE "exit|terminat|jetsam|crash|kill" | cut -c1-420 | tail -40 > "$OUT/exits.txt"
if [ $KIND = watchOS ]; then
  xcrun simctl spawn "$UDID" log show --last 25m --style compact --predicate 'subsystem == "swimtrace"' 2>/dev/null | grep swimtrace | sed -E 's/^[0-9-]+ //; s/ Df .*swim\]/ /' > "$OUT/trace.txt"
  xcrun simctl spawn "$UDID" log show --last 25m --style compact --predicate '(process == "healthd" OR subsystem == "com.apple.HealthKit") AND (messageType == error OR messageType == fault)' 2>/dev/null | cut -c1-330 | awk '{k=substr($0,60); if (!(k in s)) { s[k]=1; print }}' | tail -70 > "$OUT/health.txt"
fi
cp -R "$UI/." "$OUT/"; for f in ~/Library/Logs/DiagnosticReports/SwimSensei*; do [ -f "$f" ] && { echo "$f"; head -c 6000 "$f"; } >> "$OUT/crashes.txt"; done
kill $MOCK; { cat "$OUT/machine.txt"; cat "$OUT/results.txt" "$OUT/trace.txt" 2>/dev/null; grep "swim:" "$OUT/requests.log"; cat "$OUT"/test*.txt | grep -E "error:|crash" ; [ -f "$OUT/crashes.txt" ] && echo "APP CRASH REPORTS FOUND"; } > "$OUT/note.txt"
python3 "$HERE/note.py" "$OUT/note.txt" "$SUITE"
exit 0
