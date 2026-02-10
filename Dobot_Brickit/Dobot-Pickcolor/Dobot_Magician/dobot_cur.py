import pyrealsense2 as rs
import numpy as np
import cv2
import json
from pydobot import Dobot

# --- 1. การตั้งค่า Dobot Magician ---
# ตรวจสอบ Port ให้ถูกต้อง (เช่น 'COM3', 'COM4' หรือ '/dev/ttyUSB0')
PORT = 'COM3' 
try:
    device = Dobot(port=PORT, verbose=False)
    print(f"🤖 Dobot Connected on {PORT}!")
except Exception as e:
    print(f"❌ Connection Error: {e}")
    exit()

# --- 2. การตั้งค่า Intel RealSense ---
pipeline = rs.pipeline()
config = rs.config()
config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
pipeline.start(config)

# --- 3. ข้อมูล Configuration ---
config_data = {
    "ROIs": {},      # เก็บ [x, y, w, h] ของภาพ
    "ARM_SAFE": {}   # เก็บ [x, y, z, r] ของ Dobot
}

labels = {
    '1': 'Red', '2': 'Orange', '3': 'Yellow', '4': 'Green',
    '5': 'Blue', '6': 'Indigo', '7': 'Violet', '8': 'Black_Sensor'
}

current_slot = None
drawing = False
ix, iy = -1, -1

# ฟังก์ชันสำหรับจัดการการวาด ROI ด้วยเมาส์
def mouse_callback(event, x, y, flags, param):
    global ix, iy, drawing, current_slot
    if current_slot is None: return

    if event == cv2.EVENT_LBUTTONDOWN:
        drawing = True
        ix, iy = x, y
    elif event == cv2.EVENT_LBUTTONUP:
        drawing = False
        w, h = abs(x - ix), abs(y - iy)
        rx, ry = min(ix, x), min(iy, y)
        config_data["ROIs"][labels[current_slot]] = [rx, ry, w, h]
        print(f"🖼️ ROI สำหรับ '{labels[current_slot]}' ถูกบันทึกแล้ว")

cv2.namedWindow('Sorting System Setup')
cv2.setMouseCallback('Sorting System Setup', mouse_callback)

print("\n" + "="*30)
print("  DOBOT MASTER SETUP GUIDE")
print("="*30)
print("1-8   : เลือก Slot สีที่ต้องการตั้งค่า")
print("Mouse : ลากเพื่อกำหนดขอบเขต (ROI) บนสายพาน")
print("Space : บันทึกพิกัด Dobot ปัจจุบัน ให้เป็นจุด Safe ของสีนั้น")
print("0     : บันทึกพิกัด Dobot เป็น 'GLOBAL_SAFE' (จุดพักแขน)")
print("S     : เซฟไฟล์ master_config.json")
print("Q     : ออกจากโปรแกรม")
print("="*30)

try:
    while True:
        # ดึงภาพจาก RealSense
        frames = pipeline.wait_for_frames()
        color_frame = frames.get_color_frame()
        if not color_frame: continue
        frame = np.asanyarray(color_frame.get_data())
        display_frame = frame.copy()

        # --- แก้ไขจุด Error: ดึงพิกัดจาก Dobot ผ่าน Index ---
        pose = device.pose() 
        # pose จะคืนค่าเป็น tuple (x, y, z, r, j1, j2, j3, j4)
        current_pose = [round(pose[0], 2), round(pose[1], 2), round(pose[2], 2), round(pose[3], 2)]

        # --- ส่วนการวาด UI ---
        # วาด ROI ทั้งหมดที่ตั้งค่าไว้
        for name, rect in config_data["ROIs"].items():
            x, y, w, h = rect
            cv2.rectangle(display_frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(display_frame, name, (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        # แสดงสถานะปัจจุบันบนจอ
        active_color = labels.get(current_slot, "None (Press 1-8)")
        cv2.putText(display_frame, f"Active Color: {active_color}", (10, 30), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        cv2.putText(display_frame, f"Dobot X:{current_pose[0]} Y:{current_pose[1]} Z:{current_pose[2]}", 
                    (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

        # วาดเส้นไกด์ขณะลากเมาส์
        if drawing:
            cv2.rectangle(display_frame, (ix, iy), (ix + (display_frame.shape[1]//10), iy + (display_frame.shape[0]//10)), (255, 0, 0), 1)

        cv2.imshow('Sorting System Setup', display_frame)

        key = cv2.waitKey(1) & 0xFF
        
        # เลือก Slot 1-8
        if chr(key) in labels:
            current_slot = chr(key)
            print(f"📍 เปลี่ยนไปที่ Slot: {labels[current_slot]}")

        # บันทึกพิกัดแขนกล (Space สำหรับ 1-8)
        elif key == ord(' '):
            if current_slot:
                config_data["ARM_SAFE"][labels[current_slot]] = current_pose
                print(f"🦾 บันทึกพิกัด Safe ของ {labels[current_slot]} สำเร็จ!")
        
        # บันทึก Global Safe (0)
        elif key == ord('0'):
            config_data["ARM_SAFE"]["GLOBAL_SAFE"] = current_pose
            print(f"🏠 บันทึกจุดพักแขน (GLOBAL_SAFE) สำเร็จ!")

        # เซฟไฟล์
        elif key == ord('s'):
            with open('master_config.json', 'w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=4, ensure_ascii=False)
            print("💾 บันทึกไฟล์ 'master_config.json' เรียบร้อยแล้ว!")

        # ออก
        elif key == ord('q'):
            break

finally:
    pipeline.stop()
    device.close()
    cv2.destroyAllWindows()