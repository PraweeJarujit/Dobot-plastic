import time
import threading
from DobotDllType import *

# --- 1. การตั้งค่า ---
# ตั้งค่าสถานะการทำงานเริ่มต้น
conveyor_speeds = {'speed1': 0, 'speed2': 0}
program_state = {'running': True}
lock = threading.Lock() 

# ระบุพอร์ต
portName = "COM6" 
SENSOR_PORT = 5  # ใช้ GP5 ตามที่เราทดสอบแล้วว่าเวิร์ค

# --- ฟังก์ชันสำหรับ Thread ควบคุมมอเตอร์ + เซนเซอร์ ---
def conveyor_controller(api):
    """
    ฟังก์ชันนี้ทำงานใน Thread แยก:
    1. อ่านค่า Sensor
    2. ถ้าเจอของ -> หยุดมอเตอร์
    3. ถ้าไม่เจอของ -> หมุนตามคำสั่ง user
    """
    is_object_detected = False # ตัวแปรกัน Print รัวๆ

    while program_state['running']:
        
        # 1. อ่านค่าจาก Sensor GP5 (ค่า 0=เจอ, 1=ว่าง)
        sensor_result = GetIODI(api, SENSOR_PORT)
        # ป้องกัน error กรณีอ่านค่าผิดพลาด
        if len(sensor_result) > 0:
            sensor_val = sensor_result[-1]
        else:
            sensor_val = 1 # ถ้าอ่านไม่ได้ ให้ถือว่าว่างไว้ก่อน

        # 2. อ่านค่าความเร็วที่ User ตั้งไว้
        with lock: 
            target_speed1 = conveyor_speeds['speed1']
            target_speed2 = conveyor_speeds['speed2']

        # 3. ตัดสินใจว่าจะส่งความเร็วเท่าไหร่
        if sensor_val == 0: 
            # 🔴 กรณี: เจอวัตถุ -> บังคับหยุดทันที
            final_speed1 = 0
            final_speed2 = 0
            
            if not is_object_detected:
                print("\n🔴 เซนเซอร์เจอวัตถุ! -> หยุดสายพานชั่วคราว")
                is_object_detected = True
        else:
            # 🟢 กรณี: ทางสะดวก -> ใช้ความเร็วตาม User
            final_speed1 = target_speed1
            final_speed2 = target_speed2
            
            if is_object_detected:
                print("\n🟢 วัตถุถูกนำออกแล้ว -> สายพานทำงานต่อ...")
                is_object_detected = False
        
        # 4. ส่งคำสั่งไปยังมอเตอร์
        SetEMotor(api, 0, 1, final_speed1, 1)
        SetEMotor(api, 1, 1, final_speed2, 1)
        
        dSleep(100) # หน่วงเวลา update loop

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
    # เริ่มต้นระบบ
    SetQueuedCmdClear(api)
    
    # *** ตั้งค่า GP5 เป็น Input Mode ***
    SetIOMultiplexing(api, SENSOR_PORT, 3, 1) 
    
    SetQueuedCmdStartExec(api)

    # สร้างและเริ่ม Thread
    motor_thread = threading.Thread(target=conveyor_controller, args=(api,))
    motor_thread.start()

    # --- เมนูควบคุม ---
    print("\n--- ระบบควบคุมสายพาน (พร้อมระบบหยุดอัตโนมัติ) ---")
    print("  [0] หยุดหมุน (Manual Stop)")
    print("  [1] หมุนย้อนกลับ (-10000)")
    print("  [2] หมุนไปข้างหน้า (10000)")
    print("  [q] จบการทำงาน")
    print("------------------------------------------------")

    # ลูปหลักรอรับคำสั่ง User
    while True:
        # ใช้ input ธรรมดา (มันจะรอ enter)
        command = input("ใส่คำสั่ง: ")
        
        with lock:
            if command == '1':
                conveyor_speeds['speed1'] = -10000
                conveyor_speeds['speed2'] = -10000
                print(">> ตั้งค่า: หมุนย้อนกลับ")
            elif command == '2':
                conveyor_speeds['speed1'] = 10000
                conveyor_speeds['speed2'] = 10000
                print(">> ตั้งค่า: หมุนไปข้างหน้า")
            elif command == '0':
                conveyor_speeds['speed1'] = 0
                conveyor_speeds['speed2'] = 0
                print(">> ตั้งค่า: หยุดหมุน")
            elif command.lower() == 'q':
                print("กำลังจบการทำงาน...")
                break
            else:
                print("ไม่รู้จักคำสั่งนี้!")

finally:
    # --- 4. หยุดการทำงาน ---
    if 'api' in locals() and result == DobotConnect.DobotConnect_NoError:
        print("กำลังปิดระบบ...")
        program_state['running'] = False # สั่งหยุด Thread
        if motor_thread:
            motor_thread.join() # รอ Thread จบ
        
        # หยุดมอเตอร์ถาวร
        SetEMotor(api, 0, 1, 0, 1)
        SetEMotor(api, 1, 1, 0, 1)
        
        SetQueuedCmdStopExec(api)
        DisconnectDobot(api)
        print("ปิดการเชื่อมต่อเรียบร้อย")