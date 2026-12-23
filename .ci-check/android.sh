#!/bin/bash
# Boots one emulator and drives the app in it. Usage: android.sh phone|wear PART...   (temporary, not for main)
set -uo pipefail
SUITE=$1; shift; ROOT=$PWD; OUT=$ROOT/out; mkdir -p "$OUT"; HERE=$ROOT/.ci-check; SDK=$ANDROID_HOME; export JAVA_HOME=$JAVA_HOME_17_X64
echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' | sudo tee /etc/udev/rules.d/99-kvm4all.rules > /dev/null
sudo udevadm control --reload-rules; sudo udevadm trigger --name-match=kvm
case $SUITE in
  phone) MOD=app;  IMG="system-images;android-36;google_apis;x86_64";  DEV=pixel_7;;
  wear)  MOD=wear; IMG="system-images;android-36;android-wear-signed;x86_64"; DEV=wearos_large_round;;
esac
(cd mobile/android && ./gradlew --no-daemon :$MOD:assembleDebug > "$OUT/build-full.log" 2>&1; echo "build exit $?" >> "$OUT/machine.txt") & BUILD=$!
BT=$SDK/cmdline-tools/latest/bin; (yes 2>/dev/null | $BT/sdkmanager --install "$IMG" emulator platform-tools) > "$OUT/sdk.txt" 2>&1; tail -c 600 "$OUT/sdk.txt" > "$OUT/sdk2.txt"; mv "$OUT/sdk2.txt" "$OUT/sdk.txt"
echo no | $BT/avdmanager create avd -n t -k "$IMG" -d $DEV --force >> "$OUT/sdk.txt" 2>&1
pip install -q pillow; wait $BUILD; grep -E "^e: |BUILD|FAILED" "$OUT/build-full.log" >> "$OUT/machine.txt"; rm "$OUT/build-full.log"
export PATH=$SDK/platform-tools:$PATH
nohup $SDK/emulator/emulator -avd t -no-window -no-audio -no-boot-anim -no-snapshot -no-metrics -gpu swiftshader_indirect -memory 3072 > "$OUT/emulator.txt" 2>&1 &
timeout 300 adb wait-for-device; for _ in $(seq 150); do [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] && break; sleep 2; done
echo "$IMG on $DEV, booted: $(adb shell getprop sys.boot_completed | tr -d '\r'), $(adb shell wm size | tr -d '\r'), $(adb shell wm density | tr -d '\r')" | tee -a "$OUT/machine.txt"; tail -c 3000 "$OUT/emulator.txt" > "$OUT/e2.txt"; mv "$OUT/e2.txt" "$OUT/emulator.txt"
adb shell input keyevent KEYCODE_WAKEUP; adb shell wm dismiss-keyguard; adb shell svc power stayon true
adb install -r mobile/android/$MOD/build/outputs/apk/debug/$MOD-debug.apk 2>&1 | tail -2 | tee -a "$OUT/machine.txt"
adb push "$HERE/fixtures/clip.mp4" /sdcard/Movies/clip.mp4 > /dev/null 2>&1; adb shell content call --uri content://media/external/file --method scan_volume --arg external_primary > /dev/null 2>&1
python3 "$HERE/mock.py" "$OUT/requests.log" 5001 > "$OUT/mock.txt" 2>&1 & MOCK=$!
sleep 1; python3 "$HERE/android_drive.py" $SUITE "$OUT" "$@"
adb logcat -d -b crash | tail -60 > "$OUT/crashes.txt"; kill $MOCK; adb emu kill > /dev/null 2>&1
exit 0
