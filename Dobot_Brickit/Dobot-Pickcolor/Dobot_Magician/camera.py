import pyrealsense2 as rs
import numpy as np
import cv2
import json
import os
from pydobot import Dobot

# --- การตั้งค่าไฟล์ ---
ROI_FILE = 'Dobot-Pickcolor\roi_config_realsense.json'
ARM_FILE = 'arm_safe_config.json'

# --- 1. ตั้งค่า Dobot Magician ---
PORT = 'COM3' # <--- เปลี่ยนตาม Port ของคุณ
try:
    device = Dobot(port=PORT, verbose=False)
    print(f"🤖 Dobot Connected on {PORT}")
except Exception as e:
    print(f"❌ Dobot Connection Error: {e}")
    device = None

# --- 2. ตั้งค่า RealSense ---
pipeline = rs.pipeline()
config = rs.config()
config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
pipeline.start(config)

# --- 3. โหลดพิกัด ROI จากไฟล์ ---
def load_rois():
    if os.path.exists(ROI_FILE):
        with open(ROI_FILE, 'r') as f:
            return json.load(f)
    print("⚠️ ไม่พบไฟล์ ROI กรุณาตรวจสอบชื่อไฟล์")
    return {}

rois = load_rois()
arm_points = {} # เก็บพิกัดแขนกล [x, y, z, r]
current_slot = None

labels = {
    '0': 'GLOBAL_SAFE',
    '1': 'Red', '2': 'Orange', '3': 'Yellow', '4': 'Green',
    '5': 'Blue', '6': 'Indigo', '7': 'Violet', '8': 'Black_Sensor'
}

print("\n" + "="*40)
print("  ARM POSITION CALIBRATION TOOL")
print("="*40)
print("1. ดูหน้าจอเพื่อเทียบตำแหน่ง ROI บนสายพาน")
print("2. ขยับ Dobot ไปยังจุด Safe หรือจุดปัด ของสีนั้นๆ")
print("3. กด 0-8 : เพื่อดึงพิกัด Dobot มาเก็บไว้ในชื่อสีนั้น")
print("4. กด 's'  : เพื่อบันทึกพิกัดแขนกลทั้งหมดลง JSON")
print("5. กด 'q'  : ออก")
print("="*40)

try:
    while True:
        # ดึงภาพจาก RealSense
        frames = pipeline.wait_for_frames()
        color_frame = frames.get_color_frame()
        if not color_frame: continue
        frame = np.asanyarray(color_frame.get_data())
        display_frame = frame.copy()

        # ดึงพิกัด Dobot (ใช้ index เพื่อป้องกัน AttributeError)
        if device:
            pose = device.pose()
            cur_x, cur_y, cur_z, cur_r = round(pose[0], 2), round(pose[1], 2), round(pose[2], 2), round(pose[3], 2)
            arm_pose_text = f"Dobot Pose: X:{cur_x} Y:{cur_y} Z:{cur_z}"
        else:
            cur_x = cur_y = cur_z = cur_r = 0
            arm_pose_text = "Dobot: Disconnected"

        # --- ส่วนการวาด (Plot) ROI จากไฟล์ JSON ---
        for name, rect in rois.items():
            x, y, w, h = rect
            # วาดกรอบสีชมพูเพื่อให้เห็นชัดเจน
            cv2.rectangle(display_frame, (x, y), (x + w, y + h), (255, 0, 255), 2)
            cv2.putText(display_frame, f"ROI: {name}", (x, y - 10), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 255), 1)

        # แสดงสถานะปัจจุบันบนจอ
        cv2.putText(display_frame, arm_pose_text, (20, 30), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        
        if current_slot:
            cv2.putText(display_frame, f"Last Recorded: {labels[current_slot]}", (20, 60), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        cv2.imshow('Calibration Monitor', display_frame)

        key = cv2.waitKey(1) & 0xFF
        
        # กด 0-8 เพื่อบันทึกพิกัดแขนกล
        if chr(key) in labels:
            current_slot = chr(key)
            slot_name = labels[current_slot]
            arm_points[slot_name] = [cur_x, cur_y, cur_z, cur_r]
            print(f"📍 Recorded ARM position for {slot_name}: {arm_points[slot_name]}")

        # กด 's' เพื่อเซฟไฟล์แขนกล
        elif key == ord('s'):
            with open(ARM_FILE, 'w') as f:
                json.dump(arm_points, f, indent=4)
            print(f"💾 Saved ARM config to '{ARM_FILE}'!")

        elif key == ord('q'):
            break

finally:
    pipeline.stop()
    if device: device.close()
    cv2.destroyAllWindows()