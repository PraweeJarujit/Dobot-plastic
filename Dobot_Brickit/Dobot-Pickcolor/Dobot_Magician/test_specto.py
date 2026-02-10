import time
import sys
from DobotDllType import *

# --- ตั้งค่า ---
portName = "COM6"
SENSOR_PORT = 5  # สรุปใช้ GP5

api = load()
print(f"⏳ กำลังเชื่อมต่อ {portName}...")
state = ConnectDobot(api, portName, 115200)[0]

if state != DobotConnect.DobotConnect_NoError:
    print("❌ เชื่อมต่อไม่ได้")
    sys.exit()

print("✅ เชื่อมต่อสำเร็จ! เริ่มระบบตรวจจับวัตถุ...")

try:
    # 1. เคลียร์ค่าและตั้งค่า GP5 เป็นโหมดอ่านค่า Digital (Input)
    SetQueuedCmdClear(api)
    SetIOMultiplexing(api, SENSOR_PORT, 3, 1) # Mode 3 = General I/O
    SetQueuedCmdStartExec(api)
    
    print("⏳ รอเซ็นเซอร์พร้อม 1 วินาที...")
    dSleep(1000)

    print("🚀 พร้อมทำงาน! (กด Ctrl+C เพื่อหยุด)")
    print("-----------------------------------")
    
    last_val = -1 # ตัวแปรกัน Print รัว

    while True:
        # อ่านค่าจาก GP5
        # ค่าที่ได้: 1 = ว่าง (มีแสง), 0 = เจอวัตถุ (มืด/โดนบัง)
        val = GetIODI(api, SENSOR_PORT)[-1]
        
        # แสดงผล (Refresh ตลอดเวลาเพื่อให้เห็นสถานะ Realtime)
        if val == 0:
            # เจอวัตถุ (Logic 0)
            print(f"🔴 ตรวจพบวัตถุ! (Status: {val})    ", end='\r')
        else:
            # ว่าง (Logic 1)
            print(f"⚪ ..ว่าง..      (Status: {val})    ", end='\r')
            
        time.sleep(0.1)

except KeyboardInterrupt:
    print("\n🛑 หยุดโปรแกรม")

finally:
    DisconnectDobot(api)
    print("ปิดการเชื่อมต่อเรียบร้อย")