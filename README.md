# VARMBLIXT Rainbow

วนสีรุ้งแบบลื่นต่อเนื่องให้หลอด IKEA VARMBLIXT (table/wall lamp, Matter) ที่อยู่ใน Apple Home
โดยให้ Mac สั่งสีผ่าน Matter โดยตรง และมีสวิตช์ **VARMBLIXT Rainbow** ใน Apple Home ไว้เปิด/ปิด

## ภาพรวม

```mermaid
flowchart LR
    subgraph Phone["iPhone"]
        HomeApp["แอป Home / Siri"]
    end

    subgraph Hub["HomePod / Apple TV"]
        BR["Home hub +<br/>Thread border router"]
    end

    subgraph Mac["Mac (repo นี้)"]
        SW["rainbow-switch.mjs<br/>สวิตช์ Matter เสมือน<br/>UDP 5550"]
        XY["xyloop.py<br/>คำนวณจุดสี xy"]
        SH["matter.js shell<br/>controller (node 1)<br/>~/.matter/shell-0"]
        SW -- "On: spawn<br/>Off: SIGINT" --> XY
        XY -- "stdin: คำสั่ง shell" --> SH
    end

    Lamp["หลอด VARMBLIXT<br/>ExtendedColorLight<br/>endpoint 1"]

    HomeApp --> BR
    BR -- "Matter (fabric ของ Apple)" --> SW
    BR -- "Matter over Thread<br/>(fabric ของ Apple)" --> Lamp
    SH -- "Matter over Thread ผ่าน border router<br/>(fabric ที่สอง: matter.js Shell)" --> Lamp
```

หลอดถูก pair ไว้สองที่พร้อมกัน (Matter multi-admin): Apple Home ใช้คุมปกติ และ matter.js บน Mac ใช้วนสี
ส่วนสวิตช์ Rainbow เป็นอุปกรณ์ Matter ที่ Mac สร้างขึ้นเองแล้วเพิ่มเข้า Apple Home

## ลำดับการทำงานเมื่อกดเปิด Rainbow

```mermaid
sequenceDiagram
    actor U as ผู้ใช้
    participant H as Apple Home
    participant S as rainbow-switch.mjs
    participant X as xyloop.py
    participant M as matter.js shell
    participant L as หลอด VARMBLIXT

    U->>H: เปิดสวิตช์ Rainbow
    H->>S: OnOff = On
    S->>X: spawn python3 xyloop.py
    X->>M: nodes connect 1
    X->>M: ColorLoopSet (ปิด loop ในตัวหลอด)
    M->>L: ColorLoopSet
    X->>M: OnOff on
    M->>L: On
    loop ทุก period/steps วินาที (ค่าเริ่มต้น 20/36 ≈ 0.56 วิ)
        X->>M: MoveToColor x, y, transitionTime
        M->>L: หลอด fade ไปสีถัดไป
    end
    U->>H: ปิดสวิตช์ Rainbow
    H->>S: OnOff = Off
    S->>X: SIGINT
    X->>M: exit
    Note over L: ค้างที่สีสุดท้าย
```

## ทำไมไม่ใช้ ColorLoop ในตัวหลอด

หลอดรองรับคำสั่ง `ColorLoopSet` ของ Matter (`loop.sh`) และวนเองได้โดยไม่ต้องมีเครื่องไหนเปิดค้าง
แต่จากการอ่านค่าจากหลอดทุก ~0.5 วินาที (ความเร็ว 20 วิ/รอบ) และจากที่สังเกตด้วยตา:

| ช่วงสี | อาการ |
|---|---|
| แดง → ส้ม | เห็นแสงขาวกระตุก ตรงจังหวะที่ hue วนจาก ~358° กลับเป็น 0° |
| แดง | ค้าง ~2 วิ |
| เหลือง | ผ่านเร็ว ~1 วิ |
| เขียว | ค้าง ~1.5–2 วิ |
| น้ำเงินเข้ม | ค้าง ~1 วิ |

`xyloop.py` จึงสั่งสีเองเป็นพิกัด CIE xy จากวงล้อ sRGB ที่แบ่งเท่าๆ กัน (ค่าเริ่มต้น 36 จุด/รอบ)
และให้หลอด fade ระหว่างจุดด้วย `transitionTime` เท่ากับช่วงห่างระหว่างจุด ไม่มีการวน hue จึงไม่กระตุก
ข้อแลกเปลี่ยนคือเครื่องที่รันต้องเปิดอยู่ตลอดที่วนสี

## ไฟล์

| ไฟล์ | หน้าที่ |
|---|---|
| `xyloop.py` | วนสีรุ้งด้วย `MoveToColor` (ตัวหลัก) |
| `rainbow-switch.mjs` | สวิตช์ Matter เสมือนสำหรับ Apple Home: On = รัน `xyloop.py`, Off = หยุด |
| `loop.sh` | สั่ง ColorLoop ในตัวหลอด: `start` / `speed` / `stop` / `off` / `status` |
| `cycle.py` | วิธีแรกผ่าน Shortcuts 12 ตัว (`Varm Hue 00`–`11`) เปลี่ยนสีเป็นขั้นๆ ไม่ลื่น |

## ติดตั้ง

ทดสอบกับ macOS, Node 24 และ Python 3.9 (ที่มากับ macOS) ไม่ต้องลง package Python เพิ่ม

```sh
npm install
```

## 1. Pair หลอดเข้า matter.js (ทำครั้งเดียว)

1. แอป Home → หลอด VARMBLIXT → Accessory Settings → **Turn On Pairing Mode** → จด setup code 11 หลัก
2. รัน (แทน `<CODE>` ด้วยโค้ดที่ได้):

```sh
(sleep 4; echo "commission pair --pairingCode <CODE> --nodeId 1"; sleep 150; echo exit) \
  | node node_modules/@matter/nodejs-shell/dist/esm/app.js
```

เห็น `Commissioned Node: 1` แปลว่าสำเร็จ หลอดยังอยู่ใน Apple Home ตามเดิม
ทุกสคริปต์ในนี้ถือว่าหลอดเป็น node 1, endpoint 1

## 2. วนสีจาก command line

```sh
python3 xyloop.py                  # 20 วิ/รอบ ไม่หยุด (Ctrl+C หยุด)
python3 xyloop.py --period 40      # ช้าลงเป็น 40 วิ/รอบ
python3 xyloop.py --steps 48       # ละเอียดขึ้น (ต้องไม่ต่ำกว่า 0.3 วิ/จุด)
python3 xyloop.py --duration 120   # วน 2 นาทีแล้วหยุด
```

## 3. สวิตช์ใน Apple Home

```sh
node rainbow-switch.mjs            # หรือ npm run switch
node rainbow-switch.mjs --period 40   # อาร์กิวเมนต์ต่อท้ายส่งต่อให้ xyloop.py
```

- ครั้งแรกจะสร้าง `switch.config.json` (passcode + discriminator สุ่ม, อยู่ใน `.gitignore`) แล้วพิมพ์
  `Add to Apple Home with code: ...`
- แอป Home → **+** → **Add Accessory** → **More options…** → ใส่โค้ด → ขึ้นเตือน Uncertified Accessory ให้กด **Add Anyway**
- ครั้งถัดไปจะขึ้น `Already paired with Apple Home. Waiting for commands...`
- ข้อมูลของสวิตช์อยู่ที่ `~/.matter/varmblixt-rainbow` ใช้ UDP พอร์ต 5550

## ข้อควรระวัง

- `xyloop.py`, `loop.sh` และสวิตช์ตอนเปิดอยู่ ใช้ `~/.matter/shell-0` ชุดเดียวกัน **รันได้ทีละตัว**
  (เช่น อย่าสั่ง `./loop.sh status` ระหว่างที่สวิตช์ Rainbow เปิดอยู่)
- ถ้าเครื่องที่รันปิดหรือ sleep สวิตช์ใน Home จะไม่ตอบสนองและหลอดหยุดวน
- ย้ายไปเครื่องอื่นที่เปิดตลอดได้โดย copy repo, `~/.matter/` และ `switch.config.json` ไปด้วย
  แล้วรันที่เครื่องนั้นเครื่องเดียว
- `switch.config.json` และ `~/.matter/` คือกุญแจของ fabric อย่า commit หรือแชร์

## `loop.sh`

```sh
./loop.sh start [วินาทีต่อรอบ]   # ค่าเริ่มต้น 30
./loop.sh speed <วินาที>         # เปลี่ยนความเร็วระหว่างวน
./loop.sh stop                   # หยุดวน
./loop.sh off                    # หยุดวนแล้วปิดไฟ
./loop.sh status                 # colorLoopActive, colorLoopTime, currentHue
```

แต่ละคำสั่งใช้เวลา ~10–20 วิ เพราะต้องเชื่อมต่อหลอดใหม่ทุกครั้ง
