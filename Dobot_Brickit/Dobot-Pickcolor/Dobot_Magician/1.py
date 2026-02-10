import cv2
import numpy as np
import pandas as pd
import json
import os

# --- 1. ตั้งค่าพื้นฐาน ---
CONFIG_FILE = 'precision_config.json'
CSV_FILE = 'BRICKIT_palette_hex_optionB_full_sorted_rgb.xlsx - palette.csv'

# ค่าเริ่มต้น
default_settings = {
    "roi_top": 50, "roi_bottom": 450,
    "roi_left": 100, "roi_right": 540,
    "min_area": 500,    
    "max_area": 15000,
    "sat_min": 45,
    "oy_border": 22,     
    "yg_border": 35      
}
current_settings = default_settings.copy()

def nothing(x): pass

# --- 2. ฟังก์ชัน Save / Load ---

def save_config():
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(current_settings, f, indent=4)
        print("✅ Config Saved!")
    except Exception as e:
        print(f"❌ Save Failed: {e}")

def load_config():
    global current_settings
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                current_settings.update(json.load(f))
            print("✅ Config Loaded!")
            
            # ⚠️ สำคัญ: อัปเดตตำแหน่ง Slider ให้ตรงกับค่าที่โหลดมา
            cv2.setTrackbarPos('ROI Top', 'Settings', current_settings['roi_top'])
            cv2.setTrackbarPos('ROI Bottom', 'Settings', current_settings['roi_bottom'])
            cv2.setTrackbarPos('ROI Left', 'Settings', current_settings['roi_left'])
            cv2.setTrackbarPos('ROI Right', 'Settings', current_settings['roi_right'])
            cv2.setTrackbarPos('Min Area', 'Settings', current_settings['min_area'])
            cv2.setTrackbarPos('Max Area', 'Settings', current_settings['max_area'])
            cv2.setTrackbarPos('Sat Min', 'Settings', current_settings['sat_min'])
            cv2.setTrackbarPos('OY Border', 'Settings', current_settings['oy_border'])
            cv2.setTrackbarPos('YG Border', 'Settings', current_settings['yg_border'])
            
        except Exception as e:
            print(f"❌ Load Failed: {e}")
    else:
        print("⚠️ No saved config found.")

# --- 3. ฟังก์ชันโหลดสี ---
def load_colors(file_path, s_th, oy_border, yg_border):
    try:
        df = pd.read_csv(file_path)
        colors = {}
        target_list = ['Red', 'Green', 'Blue', 'Yellow', 'White', 'Orange', 'Purple', 'Cyan']
        
        for name in df['color_en'].dropna().unique():
            key = name.capitalize()
            if key not in target_list: continue

            subset = df[df['color_en'] == name]
            name_lower = name.lower()
            
            if name_lower == 'white':
                colors[key] = [((0, 0, 180), (180, 60, 255))]
            
            else:
                h_min = int(subset['hue_range_start_deg'].min() / 2)
                h_max = int(subset['hue_range_end_deg'].max() / 2)
                if np.isnan(h_min): continue
                
                # Logic ปรับเส้นแบ่งสี
                if name_lower == 'orange':
                    h_max = oy_border
                elif name_lower == 'yellow':
                    h_min = oy_border + 1
                    h_max = yg_border
                    s_th = max(25, s_th - 10) 
                elif name_lower == 'green':
                    h_min = yg_border + 1
                    s_th = max(25, s_th - 10)

                if h_min > h_max:
                    colors[key] = [((0, s_th, 50), (h_max, 255, 255)), ((h_min, s_th, 50), (179, 255, 255))]
                else:
                    colors[key] = [((h_min, s_th, 50), (h_max, 255, 255))]
                    
        return colors
    except Exception as e: 
        return {}

# --- 4. เริ่มระบบ GUI ---
cv2.namedWindow('Settings', cv2.WINDOW_NORMAL)
cv2.resizeWindow('Settings', 400, 700)

cv2.createTrackbar('ROI Top', 'Settings', current_settings['roi_top'], 480, nothing)
cv2.createTrackbar('ROI Bottom', 'Settings', current_settings['roi_bottom'], 480, nothing)
cv2.createTrackbar('ROI Left', 'Settings', current_settings['roi_left'], 640, nothing)
cv2.createTrackbar('ROI Right', 'Settings', current_settings['roi_right'], 640, nothing)
cv2.createTrackbar('Min Area', 'Settings', current_settings['min_area'], 5000, nothing)
cv2.createTrackbar('Max Area', 'Settings', current_settings['max_area'], 50000, nothing) 
cv2.createTrackbar('Sat Min', 'Settings', current_settings['sat_min'], 255, nothing)
cv2.createTrackbar('OY Border', 'Settings', current_settings['oy_border'], 40, nothing)
cv2.createTrackbar('YG Border', 'Settings', current_settings['yg_border'], 60, nothing)

# โหลดค่าครั้งแรกตอนเปิดโปรแกรม
load_config()

cap = cv2.VideoCapture(1) # ⚠️ เปลี่ยนเป็น 1 ถ้าจอมืด

print("--- Controls ---")
print(" [s] Save Config : บันทึกค่าปัจจุบัน")
print(" [l] Load Config : โหลดค่าที่เซฟไว้ (ดีด Slider กลับ)")
print(" [q] Quit        : ออกจากโปรแกรม")

while True:
    ret, frame = cap.read()
    if not ret: break

    # อ่านค่า Settings จาก Slider
    r_top = cv2.getTrackbarPos('ROI Top', 'Settings')
    r_bottom = cv2.getTrackbarPos('ROI Bottom', 'Settings')
    r_left = cv2.getTrackbarPos('ROI Left', 'Settings')
    r_right = cv2.getTrackbarPos('ROI Right', 'Settings')
    min_area = cv2.getTrackbarPos('Min Area', 'Settings')
    max_area = cv2.getTrackbarPos('Max Area', 'Settings')
    sat_min = cv2.getTrackbarPos('Sat Min', 'Settings')
    oy_border = cv2.getTrackbarPos('OY Border', 'Settings')
    yg_border = cv2.getTrackbarPos('YG Border', 'Settings')
    
    current_settings.update({
        "roi_top":r_top, "roi_bottom":r_bottom, "roi_left":r_left, "roi_right":r_right, 
        "min_area":min_area, "max_area":max_area, "sat_min":sat_min, 
        "oy_border":oy_border, "yg_border":yg_border
    })

    if oy_border >= yg_border: yg_border = oy_border + 2

    color_db = load_colors(CSV_FILE, sat_min, oy_border, yg_border)

    # วาด ROI
    if r_top >= r_bottom: r_bottom = r_top + 10
    if r_left >= r_right: r_right = r_left + 10
    cv2.rectangle(frame, (r_left, r_top), (r_right, r_bottom), (255, 255, 0), 2)
    
    roi = frame[r_top:r_bottom, r_left:r_right]
    
    if roi.size > 0:
        hsv_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        detected_obj = None
        max_c_area = 0
        
        for color_name, ranges in color_db.items():
            mask = np.zeros(hsv_roi.shape[:2], dtype="uint8")
            for (lower, upper) in ranges:
                mask = cv2.bitwise_or(mask, cv2.inRange(hsv_roi, np.array(lower, dtype="uint8"), np.array(upper, dtype="uint8")))
            
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5,5), np.uint8))
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > max_area or area < min_area: continue 

                if area > max_c_area:
                    max_c_area = area
                    x, y, w, h = cv2.boundingRect(cnt)
                    detected_obj = (color_name, (r_left+x, r_top+y, w, h), area)

        if detected_obj:
            color, (x, y, w, h), area = detected_obj
            box_color = (0, 255, 0)
            if color == 'Orange': box_color = (0, 165, 255)
            elif color == 'Yellow': box_color = (0, 255, 255)
            elif color == 'Green': box_color = (0, 200, 0)

            cv2.rectangle(frame, (x, y), (x + w, y + h), box_color, 3)
            label = f"{color}"
            cv2.putText(frame, label, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, box_color, 2)

    cv2.imshow('Final Detection', frame)
    
    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'): break
    elif key == ord('s'): save_config()
    elif key == ord('l'): load_config() # ปุ่ม Load

cap.release()
cv2.destroyAllWindows()