import time
import threading
from DobotDllType import *

# --- 1. การตั้งค่า ---
# ตั้งค่าสถานะการทำงานเริ่มต้น
# ใช้ Dictionary เพื่อเก็บค่าความเร็วของมอเตอร์แต่ละตัว
conveyor_speeds = {'speed1': 0, 'speed2': 0}
program_state = {'running': True}
lock = threading.Lock() # สร้าง Lock เพื่อการเข้าถึงข้อมูลที่ปลอดภัยจากหลาย Thread

# ระบุพอร์ต COM ของ Dobot Magician
portName = "COM3" 

# --- ฟังก์ชันสำหรับ Thread ควบคุมมอเตอร์ ---
def conveyor_controller(api):
    """
    ฟังก์ชันนี้จะทำงานใน Thread แยก เพื่อส่งคำสั่งความเร็วล่าสุด
    ไปยังมอเตอร์ทั้งสองตัวอย่างต่อเนื่อง
    """
    while program_state['running']:
        with lock: # ล็อคข้อมูลก่อนอ่านค่า เพื่อป้องกันปัญหา Race Condition
            current_speed1 = conveyor_speeds['speed1']
            current_speed2 = conveyor_speeds['speed2']
        
        # ส่งคำสั่งความเร็วล่าสุดไปยัง Stepper แต่ละตัว
        SetEMotor(api, 0, 1, current_speed1, 1)
        SetEMotor(api, 1, 1, current_speed2, 1)
        
        dSleep(100) # หน่วงเวลาเล็กน้อยในทุกๆ รอบ

# --- 2. เชื่อมต่อกับ Dobot Magician ---
api = load()
result = ConnectDobot(api, portName, 115200)[0]

if result != DobotConnect.DobotConnect_NoError:
    print(f"❌ ไม่สามารถเชื่อมต่อได้, สถานะ: {result}")
    exit()

print(f"✅ เชื่อมต่อกับ Dobot Magician บนพอร์ต {portName} สำเร็จ!")

# --- 3. เริ่มต้นการทำงานและรับคำสั่ง ---
motor_thread = None
try:
    # เริ่มต้นระบบคิวคำสั่ง
    SetQueuedCmdClear(api)
    SetQueuedCmdStartExec(api)

    # สร้างและเริ่ม Thread ควบคุมมอเตอร์
    motor_thread = threading.Thread(target=conveyor_controller, args=(api,))
    motor_thread.start()

    # --- วิธีควบคุมแบบใหม่ ---
    print("\n--- ระบบควบคุมสายพาน ---")
    print("  [0] หยุดหมุน")
    print("  [1] หมุนย้อนกลับ (ความเร็ว -10000)")
    print("  [2] หมุนไปข้างหน้า (ความเร็ว 10000)")
    print("  [q] จบการทำงาน")
    print("-------------------------")

    # ลูปหลักสำหรับรอรับคำสั่งจากผู้ใช้
    while True:
        command = input("ใส่คำสั่ง: ")
        
        with lock: # ล็อคข้อมูลก่อนแก้ไข
            if command == '1':
                conveyor_speeds['speed1'] = -10000
                conveyor_speeds['speed2'] = -10000
                print(">> สั่งหมุนย้อนกลับ...")
            elif command == '2':
                conveyor_speeds['speed1'] = 10000
                conveyor_speeds['speed2'] = 10000
                print(">> สั่งหมุนไปข้างหน้า...")
            elif command == '0':
                conveyor_speeds['speed1'] = 0
                conveyor_speeds['speed2'] = 0
                print(">> สั่งหยุดหมุน")
            elif command.lower() == 'q':
                print("กำลังจบการทำงาน...")
                break
            else:
                print("ไม่รู้จักคำสั่งนี้!")

finally:
    # --- 4. หยุดการทำงานและปิดการเชื่อมต่อ ---
    if 'api' in locals() and result == DobotConnect.DobotConnect_NoError:
        print("กำลังสั่งหยุด Thread และปิดการเชื่อมต่อ...")
        program_state['running'] = False # ส่งสัญญาณให้ Thread หยุดทำงาน
        if motor_thread:
            motor_thread.join() # รอให้ Thread ทำงานจนจบ
        
        # ส่งคำสั่งหยุดมอเตอร์ครั้งสุดท้ายเพื่อความแน่นอน
        SetEMotor(api, 0, 1, 0, 1)
        SetEMotor(api, 1, 1, 0, 1)
        
        SetQueuedCmdStopExec(api)
        DisconnectDobot(api)
        print("ปิดการเชื่อมต่อเรียบร้อย")