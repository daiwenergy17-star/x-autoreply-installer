python -c 'from pathlib import Path; s=Path("static/inbox.js").read_text(); print(repr(s[s.find("messagesBox.innerHTML = messages.length"):s.find("messagesBox.innerHTML = messages.length")+700]))'
python - <<'PY'
from pathlib import Path

p = Path("static/inbox.js")
s = p.read_text(encoding="utf-8")

start = s.find("messagesBox.innerHTML = messages.length")
end = s.find("if (item && Number(item.unread_count", start)

assert start >= 0 and end > start, "ไม่พบตำแหน่งที่ต้องการแก้ไข"

new = '''messagesBox.innerHTML = messages.length ? messages.map(msg => `
      <div class="chat-row ${msg.direction === "outbound" ? "outbound" : "inbound"}">
        <div class="chat-bubble">
          <div class="message-sender">${safe(msg.sender || "")}</div>
          <div class="message-content">${safe(msg.content || "")}</div>
          <div class="chat-time">${msg.created_at ? new Date(msg.created_at).toLocaleString("th-TH") : ""}</div>
        </div>
      </div>`).join("") : `<div class="empty">ยังไม่มีข้อความ</div>`;
    messagesBox.scrollTop = messagesBox.scrollHeight;
    '''

s = s[:start] + new + s[end:]
p.write_text(s, encoding="utf-8")

print("CHAT DISPLAY UPDATED")
PY

grep -n "chat-row\|chat-bubble\|scrollTop" static/inbox.js
cat >> static/inbox.css <<'EOF'

/* Message composer */
.message-composer {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  padding: 12px;
  border-top: 1px solid var(--border);
  background: var(--panel);
}

.message-composer textarea {
  flex: 1;
  min-width: 0;
  min-height: 44px;
  max-height: 120px;
  resize: vertical;
  padding: 11px 13px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--panel2);
  color: var(--text);
  font: inherit;
  outline: none;
}

.message-composer textarea:focus {
  border-color: #5289e8;
}

.message-composer button {
  min-height: 44px;
  padding: 0 18px;
  border: 0;
  border-radius: 12px;
  background: #315fba;
  color: white;
  font-weight: 600;
  cursor: pointer;
}

.message-composer button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.send-status {
  font-size: 11px;
  color: var(--muted);
}

.message-sender {
  font-size: 11px;
  font-weight: 600;
  margin-bottom: 4px;
  opacity: 0.8;
}

.message-content {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.chat-time {
  font-size: 10px;
  opacity: 0.65;
}

@media (max-width: 650px) {
  .message-composer {
    gap: 7px;
    padding: 9px;
  }

  .message-composer button {
    padding: 0 13px;
  }
}
EOF

tail -n 45 static/inbox.css
uvicorn app.main:app --host 127.0.0.1 --port 8000
sed -n '1,150p' static/inbox.css
cat >> static/inbox.css <<'EOF'

/* ==================================
   THE METRIC CHAT - PREMIUM UI
   ================================== */

#unified-inbox {
  --metric-bg: #0b1120;
  --metric-panel: #111b2e;
  --metric-panel-hover: #182740;
  --metric-border: #263650;
  --metric-blue: #438cff;
  --metric-blue-light: #69a7ff;
}

/* Toolbar */
#unified-inbox .inbox-toolbar {
  gap: 10px;
  margin-bottom: 16px;
}

#unified-inbox .inbox-toolbar input {
  min-height: 44px;
  border-radius: 12px;
  border-color: var(--metric-border);
  background: var(--metric-panel);
  transition: border-color .2s, box-shadow .2s;
}

#unified-inbox .inbox-toolbar input:focus {
  outline: none;
  border-color: var(--metric-blue);
  box-shadow: 0 0 0 3px #438cff22;
}

#unified-inbox .inbox-toolbar button {
  border: 1px solid var(--metric-border);
  border-radius: 11px;
  background: var(--metric-panel);
  color: var(--text);
  font-weight: 600;
  cursor: pointer;
  transition: .2s;
}

#unified-inbox .inbox-toolbar button:hover {
  border-color: var(--metric-blue);
  background: var(--metric-panel-hover);
}

/* Main panels */
#unified-inbox .inbox-list,
#unified-inbox .chat-panel {
  background: var(--metric-panel);
  border: 1px solid var(--metric-border);
  border-radius: 17px;
  box-shadow: 0 12px 35px #00000022;
}

#unified-inbox .inbox-list {
  scrollbar-width: thin;
  scrollbar-color: #405574 transparent;
}

/* Conversation items */
#unified-inbox .conversation-item {
  padding: 16px;
  border-bottom-color: var(--metric-border);
  transition: background .18s;
}

#unified-inbox .conversation-item:hover {
  background: var(--metric-panel-hover);
}

#unified-inbox .conversation-item.active {
  background: linear-gradient(90deg, #438cff20, transparent);
  box-shadow: inset 3px 0 var(--metric-blue);
}

#unified-inbox .conversation-top strong {
  font-size: 14px;
  font-weight: 700;
}

#unified-inbox .conversation-preview {
  line-height: 1.5;
  margin-top: 8px;
}

/* Chat header */
#unified-inbox .chat-header {
  min-height: 68px;
  padding: 15px 17px;
  background: linear-gradient(110deg, #172944, #111b2e);
  border-bottom: 1px solid var(--metric-border);
}

#unified-inbox .chat-header-title {
  font-size: 15px;
  letter-spacing: .2px;
}

#unified-inbox .chat-header-meta {
  margin-top: 4px;
}

/* Message area */
#unified-inbox .chat-messages {
  flex: 1;
  min-height: 330px;
  max-height: 520px;
  background:
    radial-gradient(ellipse at top, #1b31501c, transparent 65%),
    var(--metric-bg);
  scrollbar-width: thin;
  scrollbar-color: #405574 transparent;
}

/* Message bubbles */
#unified-inbox .chat-row {
  width: 100%;
  animation: metricMessageIn .18s ease-out;
}

#unified-inbox .chat-bubble {
  max-width: 82%;
  padding: 11px 14px;
  border: 1px solid var(--metric-border);
  border-radius: 15px 15px 15px 5px;
  background: #17243a;
  color: #e7efff;
  box-shadow: 0 4px 12px #00000018;
}

#unified-inbox .chat-row.outbound .chat-bubble {
  border-color: #438cff55;
  border-radius: 15px 15px 5px 15px;
  background: linear-gradient(135deg, #2865bd, #214b91);
  color: #ffffff;
}

#unified-inbox .message-sender {
  color: #a9caff;
}

#unified-inbox .chat-time {
  text-align: right;
  color: #b6c9e8;
}

/* Composer */
#unified-inbox .message-composer {
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
  padding: 13px;
  background: var(--metric-panel);
  border-top: 1px solid var(--metric-border);
}

#unified-inbox .message-composer textarea {
  min-height: 46px;
  border: 1px solid var(--metric-border);
  border-radius: 13px;
  background: #0b1425;
  color: #ffffff;
  line-height: 1.5;
}

#unified-inbox .message-composer textarea:focus {
  border-color: var(--metric-blue);
  box-shadow: 0 0 0 3px #438cff20;
}

#unified-inbox .message-composer button {
  min-width: 82px;
  min-height: 46px;
  border-radius: 13px;
  background: linear-gradient(135deg, #438cff, #2861c0);
  box-shadow: 0 4px 13px #438cff30;
  transition: transform .15s, opacity .15s;
}

#unified-inbox .message-composer button:active {
  transform: scale(.96);
}

#unified-inbox .send-status {
  flex-basis: 100%;
  padding-left: 4px;
}

/* Animation */
@keyframes metricMessageIn {
  from {
    opacity: 0;
    transform: translateY(5px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* Mobile */
@media (max-width: 650px) {
  #unified-inbox .inbox-layout {
    gap: 11px;
  }

  #unified-inbox .inbox-list {
    max-height: 250px;
    border-radius: 14px;
  }

  #unified-inbox .chat-panel {
    min-height: 430px;
    border-radius: 14px;
  }

  #unified-inbox .chat-messages {
    min-height: 300px;
    max-height: 55vh;
    padding: 12px;
  }

  #unified-inbox .chat-bubble {
    max-width: 88%;
  }

  #unified-inbox .message-composer {
    padding: 10px;
  }
}
EOF

grep -n "PREMIUM UI\|metricMessageIn\|Mobile" static/inbox.css
curl -s -o /dev/null -w "CSS HTTP STATUS: %{http_code}\nCSS SIZE: %{size_download} bytes\n" http://127.0.0.1:8000/ui/inbox.css
ps -ef | grep -E "uvicorn|python.*app.main" | grep -v grep
cd ~/the-metric-chat/backend
source venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000
cd ~/the-metric-chat/backend
source venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000
cd ~/the-metric-chat/backend
source venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000
cd ~/the-metric-chat/backend
source venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
proot-distro install ubuntu
termux-setup-storage
proot-distro install ubuntu
pkg install proot-distro -y
proot-distro install ubuntu
proot-distro login ubuntu
pkg install -y aapt2
proot-distro login ubuntu
find /sdcard -type f \( -iname "*.gguf" -o -iname "*.tflite" -o -iname "*.task" -o -iname "*.litertlm" -o -iname "*.onnx" -o -iname "*.safetensors" -o -iname "*.pte" \) -printf '%p | %s bytes\n' 2>/dev/null
termux-setup-storage
ls -la ~/storage
ls -ld /sdcard
find ~/storage/shared -type f \( -iname "*.gguf" -o -iname "*.tflite" -o -iname "*.task" -o -iname "*.litertlm" -o -iname "*.onnx" -o -iname "*.safetensors" -o -iname "*.pte" -o -iname "*.bin" \) -printf '%p | %s bytes\n' 2>/dev/null
find ~/storage/shared -type f -size +100M -printf '%s bytes | %p\n' 2>/dev/null | sort -rn | head -100
find "$HOME" -type f \( -iname "*.gguf" -o -iname "*.bin" -o -iname "*.tflite" -o -iname "*.task" -o -iname "*.onnx" -o -iname "*.safetensors" -o -iname "*.pte" -o -iname "*.model" \) -printf '%p | %s bytes\n' 2>/dev/null
du -ah ~/THOTH_MIGRATION_IMPORT/THOTH_KHEPRI_X/models | sort -h
find ~/THOTH_MIGRATION_IMPORT/THOTH_KHEPRI_X/models -maxdepth 3 -type f -printf '%p | %s bytes\n'
find "$HOME" -type f -size +100M -printf '%s bytes | %p\n' 2>/dev/null | sort -rn
termux-setup-storage
cp ~/THOTH_MIGRATION_IMPORT/THOTH_KHEPRI_X/models/qwen2.5-1.5b-instruct-q4_k_m.gguf ~/storage/downloads/
termux-setup-storage
ls -ld ~/storage ~/storage/downloads
cp "$HOME/THOTH_MIGRATION_IMPORT/THOTH_KHEPRI_X/models/qwen2.5-1.5b-instruct-q4_k_m.gguf" "$HOME/storage/downloads/"
ls -lh "$HOME/storage/downloads/qwen2.5-1.5b-instruct-q4_k_m.gguf"
sha256sum "$HOME/THOTH_MIGRATION_IMPORT/THOTH_KHEPRI_X/models/qwen2.5-1.5b-instruct-q4_k_m.gguf" "$HOME/storage/downloads/qwen2.5-1.5b-instruct-q4_k_m.gguf"
find "$HOME" -type f \( -name "debug.keystore" -o -name "debug.keystore.base64" -o -name "*.jks" -o -name "*.keystore" \) 2>/dev/null
keytool -list -v -keystore "$HOME/.android/debug.keystore" -alias androiddebugkey
find "$HOME" -type f \( -name "debug.keystore" -o -name "debug.keystore.base64" -o -name "*.jks" -o -name "*.keystore" \) 2>/dev/null
termux-setup-storage
find ~/storage/shared -type f \( -name "debug.keystore" -o -name "debug.keystore.base64" -o -name "*.jks" -o -name "*.keystore" \) 2>/dev/null
termux-setup-storage
find ~/storage/shared -type f \( -name "debug.keystore" -o -name "debug.keystore.base64" -o -name "*.jks" -o -name "*.keystore" \) 2>/dev/null
mkdir -p "$HOME/.athens-signing"
chmod 700 "$HOME/.athens-signing"
keytool -genkeypair -v   -keystore "$HOME/.athens-signing/athens-debug.keystore"   -alias androiddebugkey   -keyalg RSA   -keysize 2048   -validity 10000   -storepass android   -keypass android   -dname "CN=ATHENS Debug,O=ATHENS,C=TH"
chmod 600 "$HOME/.athens-signing/athens-debug.keystore"
keytool -list -v   -keystore "$HOME/.athens-signing/athens-debug.keystore"   -alias androiddebugkey   -storepass android
gh auth status
cat "$HOME/.athens-signing/keystore-base64.txt"
base64 -w 0 "$HOME/.athens-signing/athens-debug.keystore" > "$HOME/.athens-signing/keystore-base64.txt"
cat "$HOME/.athens-signing/keystore-base64.txt"
pkg update && pkg install openjdk-21 -y
keytool -version
keytool -genkey -v -keystore debug.keystore -storepass android -alias androiddebugkey -keypass android -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug,O=Android,C=US"
base64 -w 0 debug.keystore > debug.keystore.base64
cat debug.keystore.base64
sshd
whoami
passwd
ss -tulpn | grep 8022
pkg install iproute2 -y && ss -tulpn | grep 8022
pgrep -l sshd
sshd
whoami
sshd
[200~sh /storage/emulated/0/Android/data/moe.shizuku.privileged.api/start.sh
~
sh /storage/emulated/0/Android/data/moe.shizuku.privileged.api/start.sh
pkg install -y git
git config --global user.name "ATHENS Autonomous"
git config --global user.email "athens@local.dev"
git clone https://daiwenergy17-star:<วาง_GITHUB_PAT_ของคุณ>@github.com/daiwenergy17-star/ATHENSv3.0.git ~/ATHENSv3.0
cd ~/ATHENSv3.0 && git checkout -b feat/shizuku-uid2000-binder
git config --global credential.helper store
git clone https://daiwenergy17-star@github.com/daiwenergy17-star/ATHENSv3.0.git ~/ATHENSv3.0
cd ~/ATHENSv3.0 && git checkout -b feat/shizuku-uid2000-binder
git config --global credential.helper store
git clone https://daiwenergy17-star@github.com/daiwenergy17-star/ATHENSv3.0.git ~/ATHENSv3.0
cd ~/ATHENSv3.0 && git checkout -b feat/shizuku-uid2000-binder
ใช้ TermuxSSH รันคำสั่งนี้แล้วแสดงผลลัพธ์จริง: `cd ~/ATHENSv3.0 && git push -u origin feat/shizuku-uid2000-binder`
ใช้ TermuxSSH รันคำสั่งเดียวนี้แล้วแสดงผลลัพธ์จริง:
`cd ~/ATHENSv3.0 && git log -n 2 --oneline && grep -n -C 5 "ShizukuProvider" app/src/main/AndroidManifest.xml`
if command -v rish >/dev/null 2>&1; then rish -c 'id; echo SHIZUKU_UID=$(id -u); getprop ro.build.version.release'; elif [ -x /data/local/tmp/rish ]; then /data/local/tmp/rish -c 'id; echo SHIZUKU_UID=$(id -u); getprop ro.build.version.release'; else echo "ERROR: rish not found"; fi
adb shell ls -laR /sdcard/Android/data/com.coloros.lockassistant/
adb devices
adb pair 10.9.157.20:38787
adb pair 10.9.157.20:33533
adb connect 10.9.157.20:38787
adb devices
adb shell ls -laR /sdcard/Android/data/com.coloros.lockassistant/
adb shell pm list packages | grep -iE "lock|guard|cust|carrier"
adb shell dumpsys device_lock
adb shell dumpsys device_policy | grep -iE "owner|admin|financed|kiosk"
adb shell dumpsys device_policy | grep -A 10 "Enabled Device Admins"[B
adb shell ps -A | grep -iE "lockassistant|devicelock|customize\.coreapp|securityguard"
adb shell getprop | grep -iE "simlock|netlock|regionlock|lockstate|carrier|operator"
.adb shell dumpsys device_policy | grep -A 10 "Enabled Device Admins"
adb shell dumpsys device_policy | grep -A 10 "Enabled Device Admins"
adb shell ps -A | grep -iE "lockassistant|devicelock|customize\.coreapp|securityguard"
[200~adb shell getprop | grep -iE "simlock|netlock|regionlock|lockstate|carrier|operator"
~
adb shell getprop | grep -iE "simlock|netlock|regionlock|lockstate|carrier|operator"
adb shell settings list global | grep -iE "lock|sim|carrier|region|oplus"
adb shell settings list secure | grep -iE "lock|sim|carrier|region|oplus"
adb shell dumpsys phone | grep -iE "simlock|allowedCarriers|carrierRestriction|lockState" | head -n 40
adb shell dumpsys activity services com.coloros.lockassistant
adb shell dumpsys jobscheduler | grep -A 5 "com.coloros.lockassistant"
# 1. ปลดล็อกและเปิดใช้งานแพ็กเกจระบบ
pm enable com.android.virtualization.terminal
# 2. ให้สิทธิ์การจัดการไฟล์และการเข้าถึง
pm grant com.android.virtualization.terminal android.permission.MANAGE_EXTERNAL_STORAGE
# 3. เรียกหน้าจอเริ่มต้นติดตั้ง Linux Image (Installer)
am start -n com.android.virtualization.terminal/com.android.virtualization.terminal.InstallerActivity
# หรือเปิดตัวแอปหลัก (Launcher)
am start -n com.android.virtualization.terminal/com.android.virtualization.terminal.LauncherActivity
# ให้สิทธิ์ Termux เข้าถึง Storage (หากยังไม่เคยทำ)
termux-setup-storage
# คัดลอกไฟล์ rish และ rish_dex.jar มาไว้ที่ bin ของ Termux
cp /sdcard/Download/rish* $PREFIX/bin/
# ให้สิทธิ์ execute กับไฟล์คำสั่ง
chmod +x $PREFIX/bin/rish
cp /sdcard/Download/rish* $PREFIX/bin/
cp /sdcard/rish/rish* $PREFIX/bin/
chmod +x $PREFIX/bin/rish
rish
/[200~chmod 444 $PREFIX/bin/rish*dex*
echo 'export RISH_APPLICATION_ID="com.termux"' >> ~/.bashrc
export RISH_APPLICATION_ID="com.termux"
~
rish
pkg install curl -y
curl -i http://127.0.0.1:45217/
curl -i -H "Origin: http://localhost:45217" http://localhost:45217/
curl -k -i https://localhost:45217/
rish
logcat -d | grep -iE "45217|token=|key=|auth=|loadurl|navigate" | tail -n 30
pkg update && pkg install gh openssh -y && gh auth login
echo "deb https://packages-cf.termux.dev/apt/termux-main stable main" > $PREFIX/etc/apt/sources.list && apt update && apt install -y gh openssh && gh auth login
gh cs create -r daiwenergy17-star/ATHENSv3.0 -m standardLinux32gb && gh cs ssh
gh auth refresh -h github.com -s codespace
gh cs create -R daiwenergy17-star/ATHENSv3.0 -m standardLinux32gb && gh cs ssh
gh cs delete -c stunning-meme
gh cs delete
gh cs create -R daiwenergy17-star/ATHENSv3.0 -m standardLinux32gb && gh cs ssh
