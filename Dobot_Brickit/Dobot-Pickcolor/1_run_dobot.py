import pydobot
import time

# --- 1. การตั้งค่า ---
# พอร์ตเชื่อมต่อ
port = 'COM6'

# พิกัดจุดที่ 1 (x, y, z, r) จากข้อมูลที่ให้มา
point1 = (143.98,-4.39,43.82,-1.75)

# พิกัดจุดที่ 2 (x, y, z, r) จากข้อมูลที่ให้มา
point2 = (144.32,74.21,35.97,27.21)

# กำหนดความสูงที่ปลอดภัย (Safe Z) สำหรับการเคลื่อนที่
# แขนกลจะยกตัวขึ้นมาที่ความสูงนี้ก่อนจะเคลื่อนที่ในแนวราบ
safe_z = 30

# --- 2. เชื่อมต่อกับแขนกล ---
try:
    print(f"กำลังเชื่อมต่อกับ Dobot ที่พอร์ต: {port}...")
    device = pydobot.Dobot(port=port, verbose=False)
    print("เชื่อมต่อสำเร็จ!")
except Exception as e:
    print(f"เกิดข้อผิดพลาดในการเชื่อมต่อ: {e}")
    exit()

# --- 3. โปรแกรมหลัก ---
try:
    print("\nเริ่มต้นการทำงานแบบ Loop (กด Ctrl+C เพื่อหยุด)")
    # ตั้งค่าความเร็วและความเร่ง (ปรับค่าได้ตามต้องการ)
    device.speed(1000, 1000)

    # วนลูปการทำงานไปเรื่อยๆ
    while True:

        # --- รอบที่ 1: หยิบจาก Point 1 -> วางที่ Point 2 ---
        print("กำลังเคลื่อนที่: หยิบจากจุดที่ 1 -> วางที่จุดที่ 2")

        # 1. ไปยังตำแหน่งเหนือจุดที่ 1
        print("  - เคลื่อนที่ไปเหนือจุดที่ 1")
        device.move_to(point1[0], point1[1], safe_z, point1[3], wait=True)

        # 2. ลดระดับลงเพื่อหยิบ
        print("  - ลดระดับลงเพื่อหยิบ")
        device.move_to(point1[0], point1[1], point1[2], point1[3], wait=True)

        # 3. เปิด Suction Cup
        print("  - เปิด Suction Cup (ดูด)")
        device.suck(True)
        time.sleep(0.5) # รอครู่หนึ่งเพื่อให้ดูดติด

        # 4. ยกตัวขึ้น
        print("  - ยกตัวขึ้น")
        device.move_to(point1[0], point1[1], safe_z, point1[3], wait=True)

        # 5. ไปยังตำแหน่งเหนือจุดที่ 2
        print("  - เคลื่อนที่ไปเหนือจุดที่ 2")
        device.move_to(point2[0], point2[1], safe_z, point2[3], wait=True)

        # 6. ลดระดับลงเพื่อวาง
        print("  - ลดระดับลงเพื่อวาง")
        device.move_to(point2[0], point2[1], point2[2], point2[3], wait=True)

        # 7. ปิด Suction Cup
        print("  - ปิด Suction Cup (ปล่อย)")
        device.suck(False)
        time.sleep(0.5) # รอครู่หนึ่งเพื่อให้ปล่อยสนิท

        # 8. ยกตัวขึ้นเพื่อจบการทำงานรอบนี้
        print("  - ยกตัวขึ้น")
        device.move_to(point2[0], point2[1], safe_z, point2[3], wait=True)
        print("-" * 20)
        time.sleep(1) # พัก 1 วินาที

        # --- รอบที่ 2: หยิบจาก Point 2 -> วางที่ Point 1 ---
        print("กำลังเคลื่อนที่: หยิบจากจุดที่ 2 -> วางที่จุดที่ 1")

        # 1. ไปยังตำแหน่งเหนือจุดที่ 2
        print("  - เคลื่อนที่ไปเหนือจุดที่ 2")
        device.move_to(point2[0], point2[1], safe_z, point2[3], wait=True)

        # 2. ลดระดับลงเพื่อหยิบ
        print("  - ลดระดับลงเพื่อหยิบ")
        device.move_to(point2[0], point2[1], point2[2], point2[3], wait=True)

        # 3. เปิด Suction Cup
        print("  - เปิด Suction Cup (ดูด)")
        device.suck(True)
        time.sleep(0.5)

        # 4. ยกตัวขึ้น
        print("  - ยกตัวขึ้น")
        device.move_to(point2[0], point2[1], safe_z, point2[3], wait=True)

        # 5. ไปยังตำแหน่งเหนือจุดที่ 1
        print("  - เคลื่อนที่ไปเหนือจุดที่ 1")
        device.move_to(point1[0], point1[1], safe_z, point1[3], wait=True)

        # 6. ลดระดับลงเพื่อวาง
        print("  - ลดระดับลงเพื่อวาง")
        device.move_to(point1[0], point1[1], point1[2], point1[3], wait=True)

        # 7. ปิด Suction Cup
        print("  - ปิด Suction Cup (ปล่อย)")
        device.suck(False)
        time.sleep(0.5)

        # 8. ยกตัวขึ้นเพื่อจบการทำงานรอบนี้
        print("  - ยกตัวขึ้น")
        device.move_to(point1[0], point1[1], safe_z, point1[3], wait=True)
        print("-" * 20)
        time.sleep(1) # พัก 1 วินาที

except KeyboardInterrupt:
    # ดักจับการกด Ctrl+C เพื่อออกจาก Loop
    print("\nผู้ใช้สั่งหยุดการทำงาน")

finally:
    # --- 4. ปิดการเชื่อมต่อ ---
    if 'device' in locals() and device.is_connected():
        print("กำลังปิดการเชื่อมต่อ...")
        # ปิด Suction Cup ก่อนปิดการเชื่อมต่อ
        device.suck(False)
        # กลับไปยังตำแหน่งเริ่มต้น (Home)
        # device.home() # คุณสามารถ uncomment บรรทัดนี้ถ้าต้องการให้กลับ Home ก่อนปิด
        device.close()
        print("ปิดการเชื่อมต่อเรียบร้อย")