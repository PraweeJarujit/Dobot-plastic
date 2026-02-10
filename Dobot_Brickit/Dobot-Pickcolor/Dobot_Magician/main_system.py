import cv2
import numpy as np
import pandas as pd
import json
import os
import threading
import sys
import time
from DobotDllType import *

# ==========================================
# ⚙️ 1. ส่วนตั้งค่า (CONFIG)
# ==========================================
PORT_NAME = "COM3"      
CAMERA_INDEX = 3        
CONFIG_FILE = 'final_tuned_config.json' 
CSV_FILE = 'BRICKIT_palette_hex_optionB_full_sorted_rgb.xlsx - palette.csv'

# สายพาน
DEFAULT_CONVEYOR_SPEED = 10000 
current_speed = 0       
belt_direction = -1     
auto_stop_enabled = True 

# --- 🤖 ตั้งค่า Dobot ---
Z_SAFE = 60    # ความสูงยกหลบสิ่งกีดขวาง

# ⚠️⚠️⚠️ จุดนี้คือปัญหา! ต้องแก้เลขนี้ให้เป็นพิกัดสายพาน ⚠️⚠️⚠️
# วิธีหา: ลากหุ่นไปที่เส้นเหลือง -> กดปุ่ม 'C' -> เอาเลขมาใส่ตรงนี้
PICK_LOCATION = [112.74,118.74,-7,46.48] 

# 📍 พิกัดทิ้งของ (Drop Locations)
DROP_LOCATIONS = {
    'Red':    [245.58,-46.61,-20.62,-10.75],
    'Blue':   [185.53,35.48,-38.02,10.83],
    'Cyan':   [185.53,35.48,-38.02,10.83],
    'Green':  [189.03,-7.95,-27.09,-2.41],
    'Orange': [184.89,-47.47,-25.99,-14.40],
    'Purple': [183.02,-83.04,-26.55,-24.41],
    'White':  [190.60,-142.01,-28.11,-36.69],
    'Yellow': [188.04,-176.09,-29.67,-43.12]
}
DEFAULT_DROP = [200, 0, 50, 0] 

# ค่าเริ่มต้นกล้อง
default_settings = {
    "roi_top": 50, "roi_bottom": 450,
    "roi_left": 284, "roi_right": 421,
    "stop_line_pct": 50, "stop_margin": 40,
    "min_area": 500, "max_area": 12000,   
    "sat_min": 45, "green_sat_min": 60, "cyan_sat_min": 80, "white_thresh": 180, 
    "ro_border": 10, "oy_border": 13, "yg_border": 30, "gc_border": 85, 
    "cb_border": 100, "bp_border": 110, "pr_border": 165     
}
current_settings = default_settings.copy()

program_running = True
is_picking = False
lock = threading.Lock()
mouse_hsv = None 

# ==========================================
# 🔌 2. ระบบเชื่อมต่อ Dobot
# ==========================================
def load_dobot():
    api = load()
    print(f"⏳ เชื่อมต่อ Dobot {PORT_NAME}...")
    state = ConnectDobot(api, PORT_NAME, 115200)[0]
    if state != DobotConnect.DobotConnect_NoError:
        print("⚠️ เชื่อมต่อ Dobot ไม่สำเร็จ (ทำงานโหมดกล้องอย่างเดียว)")
        return None
    
    ClearAllAlarmsState(api) 
    SetQueuedCmdClear(api)
    SetHOMEParams(api, 200, 200, 200, 200, isQueued=1) 
    SetPTPJointParams(api, 200, 200, 200, 200, 200, 200, 200, 200, isQueued=1)
    SetPTPCommonParams(api, 100, 100, isQueued=1) 
    return api

def motor_thread_func(api):
    global current_speed
    while program_running:
        with lock:
            if is_picking:
                vel = 0 
            else:
                vel = current_speed * belt_direction
        
        if api:
            SetEMotor(api, 0, 1, int(vel), 1)
            SetEMotor(api, 1, 1, int(vel), 1)
        dSleep(100)

# ==========================================
# 🖱️ 3. Mouse Callback
# ==========================================
def mouse_callback(event, x, y, flags, param):
    global mouse_hsv
    if event == cv2.EVENT_LBUTTONDOWN:
        frame = param
        if frame is not None:
            hsv_pixel = cv2.cvtColor(np.array([[frame[y, x]]]), cv2.COLOR_BGR2HSV)[0][0]
            mouse_hsv = f"Click: H:{hsv_pixel[0]} S:{hsv_pixel[1]} V:{hsv_pixel[2]}"
            print(f"🔍 {mouse_hsv}")

# ==========================================
# 🤖 4. สั่งหยิบ (Fix Point)
# ==========================================
def run_pick_sequence(api, color):
    global is_picking
    if not api: return

    is_picking = True
    print(f"\n🤖 ROBOT ACTION: เจอสี {color} -> เริ่มภารกิจ")

    # ใช้พิกัดหยิบจากตัวแปรด้านบน
    pick_x, pick_y, pick_z, pick_r = PICK_LOCATION
    print(f"   📍 ไปหยิบที่ (สายพาน): {pick_x}, {pick_y}, {pick_z}")
    
    # ดึงพิกัดวาง
    drop_x, drop_y, drop_z, drop_r = DROP_LOCATIONS.get(color, DEFAULT_DROP)
    print(f"   🗑️ ไปวางที่ (กล่อง): {drop_x}, {drop_y}, {drop_z}")

    # --- Step 1: ไปเหนือจุดหยิบ (สายพาน) ---
    SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, pick_x, pick_y, Z_SAFE, pick_r, isQueued=1)
    
    # --- Step 2: ลงไปดูด ---
    SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, pick_x, pick_y, pick_z, pick_r, isQueued=1)
    SetEndEffectorSuctionCup(api, True, True, isQueued=1) 
    dSleep(300) 
    
    # --- Step 3: ยกขึ้น ---
    SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, pick_x, pick_y, Z_SAFE, pick_r, isQueued=1)
    
    # --- Step 4: ไปจุดวาง (กล่อง) ---
    SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, drop_x, drop_y, Z_SAFE, drop_r, isQueued=1)
    SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, drop_x, drop_y, drop_z, drop_r, isQueued=1)
    
    # --- Step 5: ปล่อย ---
    SetEndEffectorSuctionCup(api, True, False, isQueued=1)
    dSleep(300)
    
    # --- Step 6: กลับ Home ---
    SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, drop_x, drop_y, Z_SAFE, drop_r, isQueued=1)
    SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, 200, 0, Z_SAFE, 0, isQueued=1)

    time.sleep(5) 
    
    print("✅ จบงาน! สายพานเดินต่อ...")
    is_picking = False

# ==========================================
# 💾 5. Save / Load
# ==========================================
def save_config():
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(current_settings, f, indent=4)
        print("✅ Config Saved!")
    except: pass

def load_config():
    global current_settings
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                current_settings.update(json.load(f))
            print("✅ Config Loaded!")
            update_trackbars()
        except: pass

def update_trackbars():
    try:
        for key, val in current_settings.items():
            tk_name = key.replace('_', ' ').title().replace('Roi', 'ROI').replace('Oy', 'OY').replace('Yg', 'YG').replace('Ro', 'RO').replace('Pr', 'PR').replace('Gc', 'GC').replace('Cb', 'CB').replace('Bp', 'BP')
            if key == 'stop_line_pct': tk_name = 'Stop Pos %'
            if key == 'stop_margin': tk_name = 'Stop Margin'
            cv2.setTrackbarPos(tk_name, 'Control Panel', val)
    except: pass

# ==========================================
# 🎨 6. Logic โหลดสี
# ==========================================
def load_colors(file_path, s_th, g_sat, c_sat, w_thresh, ro, oy, yg, gc, cb, bp, pr):
    try:
        df = pd.read_csv(file_path)
        colors = {}
        target_list = ['Red', 'Green', 'Blue', 'Yellow', 'Orange', 'Purple', 'Cyan', 'White']
        for name in df['color_en'].dropna().unique():
            key = name.capitalize()
            if key not in target_list: continue
            subset = df[df['color_en'] == name]
            name_lower = name.lower()
            if name_lower == 'white': colors[key] = [((0, 0, w_thresh), (180, 60, 255))]
            else:
                h_min = int(subset['hue_range_start_deg'].min() / 2)
                h_max = int(subset['hue_range_end_deg'].max() / 2)
                if np.isnan(h_min): continue
                curr_s_th = s_th
                if name_lower == 'red':
                    colors[key] = [((0, curr_s_th, 50), (ro, 255, 255)), ((pr + 1, curr_s_th, 50), (180, 255, 255))]
                    continue 
                elif name_lower == 'orange': h_min, h_max = ro + 1, oy
                elif name_lower == 'yellow': h_min, h_max, curr_s_th = oy + 1, yg, max(20, s_th - 15)
                elif name_lower == 'green': h_min, h_max, curr_s_th = yg + 1, gc, g_sat
                elif name_lower == 'cyan': h_min, h_max, curr_s_th = gc + 1, cb, c_sat
                elif name_lower == 'blue': h_min, h_max = cb + 1, bp
                elif name_lower == 'purple': h_min, h_max = bp + 1, pr

                if h_min > h_max: colors[key] = [((0, curr_s_th, 50), (h_max, 255, 255)), ((h_min, curr_s_th, 50), (179, 255, 255))]
                else: colors[key] = [((h_min, curr_s_th, 50), (h_max, 255, 255))]
        return colors
    except: return {}

# ==========================================
# 🎥 7. Main Program
# ==========================================
def nothing(x): pass

def main():
    global current_speed, belt_direction, program_running, current_settings, auto_stop_enabled, is_picking

    api = load_dobot()
    t = threading.Thread(target=motor_thread_func, args=(api,))
    t.start()

    cv2.namedWindow('Control Panel', cv2.WINDOW_NORMAL)
    cv2.resizeWindow('Control Panel', 400, 1000)

    # Sliders
    cv2.createTrackbar('Speed', 'Control Panel', DEFAULT_CONVEYOR_SPEED, 30000, nothing)
    cv2.createTrackbar('ROI Top', 'Control Panel', default_settings['roi_top'], 480, nothing)
    cv2.createTrackbar('ROI Bottom', 'Control Panel', default_settings['roi_bottom'], 480, nothing)
    cv2.createTrackbar('ROI Left', 'Control Panel', default_settings['roi_left'], 640, nothing)
    cv2.createTrackbar('ROI Right', 'Control Panel', default_settings['roi_right'], 640, nothing)
    cv2.createTrackbar('Stop Pos %', 'Control Panel', default_settings.get('stop_line_pct', 50), 100, nothing)
    cv2.createTrackbar('Stop Margin', 'Control Panel', default_settings.get('stop_margin', 40), 100, nothing)
    cv2.createTrackbar('Min Area', 'Control Panel', default_settings['min_area'], 5000, nothing)
    cv2.createTrackbar('Max Area', 'Control Panel', default_settings['max_area'], 50000, nothing) 
    cv2.createTrackbar('Sat Min', 'Control Panel', default_settings['sat_min'], 255, nothing)
    cv2.createTrackbar('Green Sat Min', 'Control Panel', default_settings['green_sat_min'], 255, nothing) 
    cv2.createTrackbar('Cyan Sat Min', 'Control Panel', default_settings['cyan_sat_min'], 255, nothing) 
    cv2.createTrackbar('White Thresh', 'Control Panel', default_settings['white_thresh'], 255, nothing)
    cv2.createTrackbar('RO Border', 'Control Panel', default_settings['ro_border'], 20, nothing)
    cv2.createTrackbar('OY Border', 'Control Panel', default_settings['oy_border'], 40, nothing)
    cv2.createTrackbar('YG Border', 'Control Panel', default_settings['yg_border'], 60, nothing)
    cv2.createTrackbar('GC Border', 'Control Panel', default_settings['gc_border'], 100, nothing)
    cv2.createTrackbar('CB Border', 'Control Panel', default_settings['cb_border'], 120, nothing)
    cv2.createTrackbar('BP Border', 'Control Panel', default_settings['bp_border'], 150, nothing)
    cv2.createTrackbar('PR Border', 'Control Panel', default_settings['pr_border'], 179, nothing)

    load_config()

    cap = cv2.VideoCapture(CAMERA_INDEX)
    cv2.namedWindow('System Control')
    cv2.setMouseCallback('System Control', mouse_callback)
    
    print("\n✅ ระบบพร้อมทำงาน! (Fixed Pick Point Mode)")
    print("-------------------------------------------------")
    print(" 🛠️  วิธีแก้จุดหยิบ (สำคัญ):")
    print(" 1. ลากหุ่นยนต์ไปที่เส้นสีเหลืองบนสายพาน")
    print(" 2. กดปุ่ม 'c' บนคีย์บอร์ด")
    print(" 3. ดูเลขใน Terminal แล้วเอาไปแก้ในโค้ดตรง 'PICK_LOCATION'")
    print("-------------------------------------------------")

    while True:
        ret, frame = cap.read()
        if not ret: break

        target_speed = cv2.getTrackbarPos('Speed', 'Control Panel')
        r_top = cv2.getTrackbarPos('ROI Top', 'Control Panel')
        r_bottom = cv2.getTrackbarPos('ROI Bottom', 'Control Panel')
        r_left = cv2.getTrackbarPos('ROI Left', 'Control Panel')
        r_right = cv2.getTrackbarPos('ROI Right', 'Control Panel')
        stop_pct = cv2.getTrackbarPos('Stop Pos %', 'Control Panel')
        stop_margin = cv2.getTrackbarPos('Stop Margin', 'Control Panel')
        
        current_settings.update({
            "roi_top":r_top, "roi_bottom":r_bottom, "roi_left":r_left, "roi_right":r_right, 
            "stop_line_pct":stop_pct, "stop_margin":stop_margin
        })

        color_db = load_colors(CSV_FILE, 
            cv2.getTrackbarPos('Sat Min', 'Control Panel'),
            cv2.getTrackbarPos('Green Sat Min', 'Control Panel'),
            cv2.getTrackbarPos('Cyan Sat Min', 'Control Panel'),
            cv2.getTrackbarPos('White Thresh', 'Control Panel'),
            cv2.getTrackbarPos('RO Border', 'Control Panel'),
            cv2.getTrackbarPos('OY Border', 'Control Panel'),
            cv2.getTrackbarPos('YG Border', 'Control Panel'),
            cv2.getTrackbarPos('GC Border', 'Control Panel'),
            cv2.getTrackbarPos('CB Border', 'Control Panel'),
            cv2.getTrackbarPos('BP Border', 'Control Panel'),
            cv2.getTrackbarPos('PR Border', 'Control Panel')
        )

        # Draw ROI & Stop Zone
        if r_top >= r_bottom: r_bottom = r_top + 10
        if r_left >= r_right: r_right = r_left + 10
        cv2.rectangle(frame, (r_left, r_top), (r_right, r_bottom), (255, 255, 0), 2)
        
        roi_h = r_bottom - r_top
        stop_y_center = r_top + int(roi_h * (stop_pct / 100.0))
        stop_y_min = stop_y_center - stop_margin
        stop_y_max = stop_y_center + stop_margin
        cv2.line(frame, (r_left, stop_y_min), (r_right, stop_y_min), (0, 255, 255), 2)
        cv2.line(frame, (r_left, stop_y_max), (r_right, stop_y_max), (0, 255, 255), 2)
        
        roi = frame[r_top:r_bottom, r_left:r_right]
        detected_obj = None
        
        if roi.size > 0:
            hsv_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            max_c_area = 0
            
            for color_name, ranges in color_db.items():
                mask = np.zeros(hsv_roi.shape[:2], dtype="uint8")
                for (lower, upper) in ranges:
                    mask = cv2.bitwise_or(mask, cv2.inRange(hsv_roi, np.array(lower, dtype="uint8"), np.array(upper, dtype="uint8")))
                mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5,5), np.uint8))
                contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                
                for cnt in contours:
                    area = cv2.contourArea(cnt)
                    if area > current_settings['max_area'] or area < current_settings['min_area']: continue 
                    if area > max_c_area:
                        max_c_area = area
                        x, y, w, h = cv2.boundingRect(cnt)
                        abs_x, abs_y = r_left + x, r_top + y
                        center_y = abs_y + (h // 2)
                        center_x = abs_x + (w // 2)
                        detected_obj = (color_name, (abs_x, abs_y, w, h), center_x, center_y)

        # Logic
        if is_picking:
            status_txt = "ROBOT WORKING..."
            status_col = (0, 0, 255)
            
        elif detected_obj:
            color, (x, y, w, h), cx, cy = detected_obj
            box_c = (0, 255, 0)
            cv2.rectangle(frame, (x, y), (x + w, y + h), box_c, 3)
            cv2.circle(frame, (cx, cy), 5, (0, 0, 255), -1)
            cv2.putText(frame, color, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, box_c, 2)
            
            if stop_y_min < cy < stop_y_max:
                if auto_stop_enabled:
                    # เบรคสายพานทันที
                    if api: 
                        SetEMotor(api, 0, 1, 0, 1)
                        SetEMotor(api, 1, 1, 0, 1)
                    
                    with lock: current_speed = 0
                    
                    t_pick = threading.Thread(target=run_pick_sequence, args=(api, color))
                    t_pick.start()
                    
                    status_txt = "PICKING STARTED!"
                    status_col = (255, 0, 0)
            else:
                with lock: current_speed = target_speed
                status_txt = "Moving to Zone..."
                status_col = (0, 255, 0)
        else:
            if not is_picking:
                with lock: current_speed = target_speed
            status_txt = "Searching..."
            status_col = (255, 255, 0)

        cv2.putText(frame, status_txt, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, status_col, 2)
        if mouse_hsv: cv2.putText(frame, mouse_hsv, (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.setMouseCallback('System Control', mouse_callback, param=frame)
        cv2.imshow('System Control', frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'): 
            program_running = False
            break
        elif key == 32: 
            with lock: 
                current_speed = 0 if current_speed != 0 else target_speed
        elif key == ord('1'): 
            with lock: belt_direction = -1
        elif key == ord('2'): 
            with lock: belt_direction = 1
        elif key == ord('a'): 
            auto_stop_enabled = not auto_stop_enabled
        elif key == ord('s'): 
            save_config()
        elif key == ord('l'): 
            load_config()
        
        # ⚠️ ปุ่ม 'c' เพื่อเช็คพิกัดปัจจุบัน
        elif key == ord('c'):
            if api:
                pose = GetPose(api)
                print(f"\n📍 Current Robot Position: [{pose[0]:.2f}, {pose[1]:.2f}, {pose[2]:.2f}, {pose[3]:.2f}]")
                print(">> เอาเลขนี้ไปใส่ในบรรทัด PICK_LOCATION ในโค้ดได้เลย")

    if t.is_alive(): t.join()
    DisconnectDobot(api)
    cv2.destroyAllWindows()
    print("👋 ปิดระบบเรียบร้อย")

if __name__ == "__main__":
    main()