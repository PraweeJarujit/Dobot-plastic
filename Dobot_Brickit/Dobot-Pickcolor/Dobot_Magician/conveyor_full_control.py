import time
import threading
import sys
from DobotDllType import *

# ==========================================
# ⚙️ ส่วนตั้งค่า (CONFIG)
# ==========================================
PORT_NAME = "COM5"      # พอร์ตของ Dobot
DEFAULT_SPEED = 10000   # ความเร็วเริ่มต้น
SPEED_STEP = 2000       # เพิ่ม/ลด ความเร็วทีละเท่าไหร่
MAX_SPEED = 30000       # ความเร็วสูงสุดที่ยอมให้ปรับได้

# ==========================================

# ตัวแปร Global สำหรับแชร์ข้อมูลระหว่าง Thread
control_data = {
    'running': True,        # สถานะโปรแกรม
    'direction': 0,         # 0=หยุด, 1=หน้า, -1=หลัง
    'speed_val': DEFAULT_SPEED  # ค่าความเร็วปัจจุบัน (Absolute value)
}
lock = threading.Lock()

def load_dobot():
    api = load()
    print(f"⏳ กำลังเชื่อมต่อ {PORT_NAME}...")
    state = ConnectDobot(api, PORT_NAME, 115200)[0]
    if state != DobotConnect.DobotConnect_NoError:
        print("❌ เชื่อมต่อ Dobot ไม่สำเร็จ!")
        sys.exit()
    print("✅ เชื่อมต่อสำเร็จ!")
    return api

# --- Thread ควบคุมมอเตอร์ (ทำงานเบื้องหลังตลอดเวลา) ---
def motor_thread_func(api):
    while control_data['running']:
        with lock:
            # คำนวณความเร็วจริง (ทิศทาง * ความเร็ว)
            # direction: 1=Forward, -1=Backward, 0=Stop
            current_vel = control_data['speed_val'] * control_data['direction']
        
        # ส่งคำสั่งไปที่มอเตอร์ (STEPPER)
        # index 0 = Stepper 1, index 1 = Stepper 2 (สั่งทั้งคู่เผื่อไว้)
        SetEMotor(api, 0, 1, current_vel, 1)
        SetEMotor(api, 1, 1, current_vel, 1)
        
        dSleep(100) # ส่งคำสั่งทุกๆ 0.1 วินาที เพื่อให้หมุนต่อเนื่อง

# --- Main Program ---
def main():
    api = load_dobot()
    
    # เริ่ม Thread มอเตอร์
    t = threading.Thread(target=motor_thread_func, args=(api,))
    t.start()

    print("\n" + "="*40)
    print("   🎮 แผงควบคุมสายพาน (Conveyor Control)")
    print("="*40)
    print("   [1] หมุนไปข้างหน้า (Forward)")
    print("   [2] หมุนถอยหลัง   (Backward)")
    print("   [0] หยุด          (Stop)")
    print("-" * 40)
    print("   [+] เพิ่มความเร็ว")
    print("   [-] ลดความเร็ว")
    print("-" * 40)
    print("   [q] จบการทำงาน")
    print("="*40)

    try:
        while True:
            # แสดงสถานะปัจจุบัน
            with lock:
                d_str = "STOP ⏹️"
                if control_data['direction'] == 1: d_str = "FORWARD ⏩"
                elif control_data['direction'] == -1: d_str = "BACKWARD ⏪"
                
                s_val = control_data['speed_val']
            
            print(f"\rสถานะ: {d_str} | ความเร็ว: {s_val}   ", end="")
            
            # รับคำสั่ง
            cmd = input("\n>> ใส่คำสั่ง: ").strip().lower()

            with lock:
                # เลือกทิศทาง
                if cmd == '1':
                    control_data['direction'] = 1
                    print(f"สั่งการ: เดินหน้า (Speed {control_data['speed_val']})")
                elif cmd == '2':
                    control_data['direction'] = -1
                    print(f"สั่งการ: ถอยหลัง (Speed {control_data['speed_val']})")
                elif cmd == '0':
                    control_data['direction'] = 0
                    print("สั่งการ: หยุด")
                
                # ปรับความเร็ว
                elif cmd == '+':
                    if control_data['speed_val'] + SPEED_STEP <= MAX_SPEED:
                        control_data['speed_val'] += SPEED_STEP
                        print(f"ปรับความเร็วขึ้นเป็น: {control_data['speed_val']}")
                    else:
                        print("⚠️ ความเร็วสูงสุดแล้ว!")
                elif cmd == '-':
                    if control_data['speed_val'] - SPEED_STEP >= 0:
                        control_data['speed_val'] -= SPEED_STEP
                        print(f"ลดความเร็วเหลือ: {control_data['speed_val']}")
                    else:
                        print("⚠️ ความเร็วต่ำสุดแล้ว (0)")
                
                # ออกจากโปรแกรม
                elif cmd == 'q':
                    print("กำลังปิดระบบ...")
                    control_data['running'] = False
                    break
                else:
                    print("❌ คำสั่งไม่ถูกต้อง")

    except KeyboardInterrupt:
        print("\nบังคับหยุดโปรแกรม...")
        control_data['running'] = False

    finally:
        # รอให้ Thread จบ
        if t.is_alive():
            t.join()
        
        # สั่งหยุดมอเตอร์ครั้งสุดท้ายก่อนปิด
        SetEMotor(api, 0, 1, 0, 1)
        SetEMotor(api, 1, 1, 0, 1)
        DisconnectDobot(api)
        print("✅ ปิดการเชื่อมต่อเรียบร้อย")

if __name__ == "__main__":
    main()