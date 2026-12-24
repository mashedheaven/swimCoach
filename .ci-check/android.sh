#!/bin/bash
# Boots one emulator and drives the app in it. Usage: android.sh phone|wear PART...   (temporary, not for main)
set -uo pipefail
SUITE=$1; shift; ROOT=$PWD; OUT=$ROOT/out; TMP=$RUNNER_TEMP; mkdir -p "$OUT"; HERE=$ROOT/.ci-check; SDK=$ANDROID_HOME; export JAVA_HOME=$JAVA_HOME_17_X64
export ANDROID_AVD_HOME=$HOME/.android/avd; mkdir -p "$ANDROID_AVD_HOME"     # avdmanager and the emulator otherwise look in different places
echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' | sudo tee /etc/udev/rules.d/99-kvm4all.rules > /dev/null
sudo udevadm control --reload-rules; sudo udevadm trigger --name-match=kvm
case $SUITE in
  phone) MOD=app;  IMG="system-images;android-36;google_apis;x86_64";  DEV=pixel_7;;
  wear)  MOD=wear; IMG="system-images;android-36;android-wear-signed;x86_64"; DEV=wearos_large_round;;
esac
[ $SUITE = wear ] && python3 "$HERE/trace_phase.py" mobile/android/wear/src/main/java/com/swimsensei/wear/SwimTracker.kt "$@" | tee -a "$OUT/machine.txt"
(cd mobile/android && ./gradlew --no-daemon :$MOD:assembleDebug > "$TMP/build.log" 2>&1; echo "build exit $?" >> "$OUT/machine.txt") & BUILD=$!
BT=$SDK/cmdline-tools/latest/bin; (yes 2>/dev/null | $BT/sdkmanager --install "$IMG" emulator platform-tools) > "$TMP/sdk.log" 2>&1; tail -c 600 "$TMP/sdk.log" > "$OUT/sdk.txt"
echo no | $BT/avdmanager create avd -n t -k "$IMG" -d $DEV --force >> "$OUT/sdk.txt" 2>&1
pip install -q pillow; wait $BUILD; grep -E "^e: |BUILD|FAILED" "$TMP/build.log" >> "$OUT/machine.txt"
export PATH=$SDK/platform-tools:$PATH
nohup $SDK/emulator/emulator -avd t -no-window -no-audio -no-boot-anim -no-snapshot -no-metrics -gpu swiftshader_indirect -memory 3072 > "$TMP/emulator.log" 2>&1 &
timeout 240 adb wait-for-device; for _ in $(seq 120); do [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] && break; sleep 2; done
echo "$IMG on $DEV, booted: $(adb shell getprop sys.boot_completed | tr -d '\r'), $(adb shell wm size | tr -d '\r'), $(adb shell wm density | tr -d '\r')" | tee -a "$OUT/machine.txt"; tail -c 3000 "$TMP/emulator.log" > "$OUT/emulator.txt"
if [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" != 1 ]; then cat "$OUT/machine.txt" "$OUT/emulator.txt" > "$OUT/note.txt"; python3 "$HERE/note.py" "$OUT/note.txt" "emulator did not start"; exit 0; fi
for s in "global hide_error_dialogs 1" "secure doze_always_on 0" "global ambient_enabled 0"; do adb shell settings put $s; done
adb shell input keyevent KEYCODE_WAKEUP; adb shell wm dismiss-keyguard; adb shell svc power stayon true
adb install -r mobile/android/$MOD/build/outputs/apk/debug/$MOD-debug.apk 2>&1 | tail -2 | tee -a "$OUT/machine.txt"
adb push "$HERE/fixtures/clip.mp4" /sdcard/Movies/clip.mp4 > /dev/null 2>&1; adb shell content call --uri content://media/external/file --method scan_volume --arg external_primary > /dev/null 2>&1
python3 "$HERE/mock.py" "$OUT/requests.log" 5001 > "$OUT/mock.txt" 2>&1 & MOCK=$!
sleep 1; python3 "$HERE/android_drive.py" $SUITE "$OUT" "$@"
adb logcat -d -b crash | tail -60 > "$OUT/crashes.txt"; kill $MOCK; adb emu kill > /dev/null 2>&1
cat "$OUT/machine.txt" "$OUT/results.txt" > "$OUT/note.txt"; python3 "$HERE/note.py" "$OUT/note.txt" "$SUITE $*"
exit 0
