import threading
import DobotDllType as dType

CON_STR = {
    dType.DobotConnect.DobotConnect_NoError:   "DobotConnect_NoError",
    dType.DobotConnect.DobotConnect_NotFound: "DobotConnect_NotFound",
    dType.DobotConnect.DobotConnect_Occupied: "DobotConnect_Occupied"}

# โหลด Dll
api = dType.load()

# --- แก้ไขตรงนี้ ---
# ระบุพอร์ต COM8 โดยตรงเพื่อข้ามการค้นหาอัตโนมัติ
state = dType.ConnectDobot(api, "COM8", 115200)[0] 
print("Connect status:", CON_STR[state])

if (state == dType.DobotConnect.DobotConnect_NoError):
    
    # ล้างคิวคำสั่ง
    dType.SetQueuedCmdClear(api)
    
    # ตั้งค่าพารามิเตอร์การเคลื่อนที่
    dType.SetHOMEParams(api, 200, 200, 200, 200, isQueued = 1)
    dType.SetPTPJointParams(api, 200, 200, 200, 200, 200, 200, 200, 200, isQueued = 1)
    dType.SetPTPCommonParams(api, 100, 100, isQueued = 1)

    # กลับสู่ตำแหน่ง Home
    dType.SetHOMECmd(api, temp = 0, isQueued = 1)

    # วนลูปเพื่อส่งคำสั่งเคลื่อนที่
    for i in range(0, 5):
        if i % 2 == 0:
            offset = 50
        else:
            offset = -50
        lastIndex = dType.SetPTPCmd(api, dType.PTPMode.PTPMOVLXYZMode, 200 + offset, offset, offset, offset, isQueued = 1)[0]

    # เริ่มทำงานตามคิวคำสั่ง
    dType.SetQueuedCmdStartExec(api)

    # รอจนกว่าคำสั่งสุดท้ายจะทำงานเสร็จ
    while lastIndex > dType.GetQueuedCmdCurrentIndex(api)[0]:
        dType.dSleep(100)

    # หยุดการทำงาน
    dType.SetQueuedCmdStopExec(api)

# ตัดการเชื่อมต่อ
dType.DisconnectDobot(api)