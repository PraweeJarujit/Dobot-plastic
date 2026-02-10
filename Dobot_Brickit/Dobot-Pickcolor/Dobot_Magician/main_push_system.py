import cv2
import numpy as np
import pandas as pd
import json
import os
import threading
import time
from DobotDllType import *

# ==========================================
# ⚙️ CONFIG
# ==========================================
PORT_NAME = "COM3"      
CAMERA_INDEX = 3        
CONFIG_FILE = 'final_tuned_config.json' 
CSV_FILE = r'C:\Users\apsrt\Desktop\Dobot_Brickit\Dobot-Pickcolor\Dobot_Magician\BRICKIT_palette_hex_optionB_full_sorted_rgb.xlsx - palette.csv'

# 📁 NEW: Load ROI config and arm positions
ROI_CONFIG_FILE = r'C:\Users\apsrt\Desktop\Dobot_Brickit\Dobot-Pickcolor\roi_config_realsense.json'
ARM_POSITIONS_FILE = r'C:\Users\apsrt\Desktop\Dobot_Brickit\Dobot-Pickcolor\roi_arm_positions.json'

# --- 🤖 Dobot Settings ---
Z_SAFE = 60
PUSH_DISTANCE = 100  # push forward +x distance

# Conveyor
DEFAULT_CONVEYOR_SPEED = 10000 
current_speed = 0       
belt_direction = -1     
auto_stop_enabled = True 

# Default camera settings
default_settings = {
    "stop_line_pct": 50, "stop_margin": 40,
    "min_area": 500, "max_area": 12000,   
    "sat_min": 45, "green_sat_min": 60, "cyan_sat_min": 80, "white_thresh": 180, 
    "ro_border": 10, "oy_border": 13, "yg_border": 30, "gc_border": 85, 
    "cb_border": 100, "bp_border": 110, "pr_border": 165     
}
current_settings = default_settings.copy()

program_running = True
is_pushing = False
lock = threading.Lock()
mouse_hsv = None 

# ==========================================
# 📥 LOAD CONFIG & ARM POSITIONS
# ==========================================
def load_roi_config(filepath):
    """Load ROI config from JSON"""
    try:
        if not os.path.isabs(filepath):
            filepath = os.path.join(os.path.dirname(__file__), filepath)
        with open(filepath, 'r') as f:
            data = json.load(f)
            rois = {}
            for k, v in data.items():
                if isinstance(v, list) and len(v) == 4:
                    rois[k] = tuple(v)  # (x, y, w, h)
            return rois
    except Exception as e:
        print(f"❌ Failed to load ROI config: {e}")
        return {}


def load_arm_positions(filepath):
    """Load arm positions from JSON"""
    try:
        if not os.path.isabs(filepath):
            filepath = os.path.join(os.path.dirname(__file__), filepath)
        with open(filepath, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"❌ Failed to load arm positions: {e}")
        return {}


# ==========================================
# 🔌 DOBOT CONNECTION
# ==========================================
def load_dobot():
    api = load()
    print(f"⏳ Connecting to Dobot {PORT_NAME}...")
    state = ConnectDobot(api, PORT_NAME, 115200)[0]
    if state != DobotConnect.DobotConnect_NoError:
        print("⚠️ Dobot connection failed (camera-only mode)")
        return None
    
    ClearAllAlarmsState(api) 
    SetQueuedCmdClear(api)
    SetQueuedCmdStartExec(api)  # Start queue system for SetEMotor
    SetHOMEParams(api, 200, 200, 200, 200, isQueued=1) 
    SetPTPJointParams(api, 200, 200, 200, 200, 200, 200, 200, 200, isQueued=1)
    SetPTPCommonParams(api, 100, 100, isQueued=1) 
    print("✅ Dobot connected (queue system active)")
    return api


def motor_thread_func(api):
    """Control conveyor belt motor in background"""
    global current_speed, belt_direction, is_pushing
    while program_running:
        with lock:
            if is_pushing:
                vel = 0 
            else:
                vel = int(current_speed * belt_direction)
        
        if api:
            # SetEMotor(api, motor_id, is_enabled, speed, isQueued)
            SetEMotor(api, 0, 1, vel, 1)
            SetEMotor(api, 1, 1, vel, 1)
        dSleep(100)


# ==========================================
# 🎨 COLOR DETECTION
# ==========================================
def load_colors(file_path, s_th, g_sat, c_sat, w_thresh, ro, oy, yg, gc, cb, bp, pr):
    """Load color detection model from CSV"""
    try:
        df = pd.read_csv(file_path)
        colors = {}
        target_list = ['Red', 'Green', 'Blue', 'Yellow', 'Orange', 'Purple', 'Cyan', 'White']
        for name in df['color_en'].dropna().unique():
            key = name.capitalize()
            if key not in target_list: continue
            subset = df[df['color_en'] == name]
            name_lower = name.lower()
            if name_lower == 'white': 
                colors[key] = [((0, 0, w_thresh), (180, 60, 255))]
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

                if h_min > h_max: 
                    colors[key] = [((0, curr_s_th, 50), (h_max, 255, 255)), ((h_min, curr_s_th, 50), (179, 255, 255))]
                else: 
                    colors[key] = [((h_min, curr_s_th, 50), (h_max, 255, 255))]
        return colors
    except Exception as e:
        print(f"❌ Error loading colors: {e}")
        return {}


# ==========================================
# 🤖 ROBOT PUSH ACTION
# ==========================================
def push_object(api, arm_pos, push_distance=PUSH_DISTANCE, z_safe=Z_SAFE):
    """Move to position, push forward +x, return to safe"""
    global is_pushing
    if not api or not arm_pos: 
        print("❌ Push failed: no API or arm position")
        return
    
    try:
        with lock:
            is_pushing = True
        
        x, y, z, r = arm_pos
        print(f"\n🚩 PUSH ACTION START: Target position [{x:.2f}, {y:.2f}, {z:.2f}, {r:.2f}]")
        print(f"   → Push distance: {push_distance} mm")
        
        # 1. Move to safe height above target
        print(f"   Step 1: Moving to safe height above target...")
        SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, x, y, z_safe, r, isQueued=0)
        time.sleep(0.5)
        print(f"   ✓ Reached safe height")
        
        # 2. Move down to target
        print(f"   Step 2: Moving down to target position...")
        SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, x, y, z, r, isQueued=0)
        time.sleep(0.3)
        print(f"   ✓ Reached target position")
        
        # 3. Push forward (linear motion +x)
        print(f"   Step 3: Pushing forward (+x {push_distance})...")
        SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, x + push_distance, y, z, r, isQueued=0)
        time.sleep(0.5)
        print(f"   ✓ Push completed, new X: {x + push_distance:.2f}")
        
        # 4. Return to safe height
        print(f"   Step 4: Returning to safe height...")
        SetPTPCmd(api, PTPMode.PTPMOVLXYZMode, x, y, z_safe, r, isQueued=0)
        time.sleep(0.3)
        print(f"   ✓ Returned to safe height")
        
        print("✅ PUSH ACTION COMPLETE\n")
        
    except Exception as e:
        print(f"❌ Push action error: {e}\n")
    finally:
        with lock:
            is_pushing = False


# ==========================================
# 🎥 MAIN PROGRAM
# ==========================================
def nothing(x): 
    pass


def main():
    global current_speed, belt_direction, program_running, current_settings, auto_stop_enabled, is_pushing

    # Load configurations
    print("\n" + "="*60)
    print("🚀 PUSH SYSTEM - Loading Configurations")
    print("="*60)
    
    rois = load_roi_config(ROI_CONFIG_FILE)
    arm_positions = load_arm_positions(ARM_POSITIONS_FILE)
    
    if not rois:
        print("⚠️ No ROIs loaded. Exiting.")
        return
    
    print(f"✅ Loaded {len(rois)} ROI configs: {list(rois.keys())}")
    print(f"✅ Loaded {len(arm_positions)} arm positions")
    
    # Build color -> slot mapping
    color_to_slot = {}
    desired_order = ['Red','Orange','Yellow','Green','Blue','Indigo','Violet','Black_Sensor']
    for i, color in enumerate(desired_order):
        if color in rois:
            color_to_slot[color] = str(i + 1)
    print(f"✅ Color->Slot mapping: {color_to_slot}")
    
    # Connect Dobot
    api = load_dobot()
    
    # Initialize motor speed from trackbar default
    global current_speed
    with lock:
        current_speed = DEFAULT_CONVEYOR_SPEED
    
    t = threading.Thread(target=motor_thread_func, args=(api,), daemon=True)
    t.start()
    time.sleep(0.5)  # Give motor thread time to start

    # Setup CV windows & controls
    cv2.namedWindow('Control Panel', cv2.WINDOW_NORMAL)
    cv2.resizeWindow('Control Panel', 400, 800)
    
    cv2.createTrackbar('Speed', 'Control Panel', DEFAULT_CONVEYOR_SPEED, 30000, nothing)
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

    cap = cv2.VideoCapture(CAMERA_INDEX)
    cv2.namedWindow('Camera Feed')
    
    print("\n" + "="*60)
    print("✅ System Ready - Push Mode Active")
    print("="*60)
    print("Controls:")
    print("  1: Speed 5000")
    print("  2: Speed 10000 (default)")
    print("  3: Speed 15000")
    print("  4: Speed 20000")
    print("  5: Toggle auto-stop")
    print("  6: Quit")
    print("="*60 + "\n")

    last_detected = {}  # Track detection state per color

    while True:
        ret, frame = cap.read()
        if not ret: 
            break

        # Get trackbar values
        target_speed = cv2.getTrackbarPos('Speed', 'Control Panel')
        stop_pct = cv2.getTrackbarPos('Stop Pos %', 'Control Panel')
        stop_margin = cv2.getTrackbarPos('Stop Margin', 'Control Panel')
        
        current_settings.update({
            "stop_line_pct": stop_pct, "stop_margin": stop_margin
        })

        # Load color detection model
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

        display_frame = frame.copy()
        
        # Draw all ROI boxes from config
        for color_name, (rx, ry, rw, rh) in rois.items():
            x1, y1 = int(rx), int(ry)
            x2, y2 = int(rx + rw), int(ry + rh)
            cv2.rectangle(display_frame, (x1, y1), (x2, y2), (150, 150, 150), 2)
            cv2.putText(display_frame, color_name, (x1, max(20, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (150, 150, 150), 2)

        # === Main Detection Loop ===
        detected_this_frame = {}
        
        for color_name, (rx, ry, rw, rh) in rois.items():
            x1, y1 = int(rx), int(ry)
            x2, y2 = int(rx + rw), int(ry + rh)
            
            # Extract ROI region
            roi = frame[y1:y2, x1:x2]
            if roi.size == 0: 
                continue
            
            hsv_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            max_area = 0
            best_center = None
            
            # Check if this color is in detection model
            if color_name not in color_db:
                continue
            
            ranges = color_db[color_name]
            mask = np.zeros(hsv_roi.shape[:2], dtype="uint8")
            for (lower, upper) in ranges:
                mask = cv2.bitwise_or(mask, cv2.inRange(hsv_roi, np.array(lower, dtype="uint8"), np.array(upper, dtype="uint8")))
            
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5,5), np.uint8))
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > current_settings['max_area'] or area < current_settings['min_area']: 
                    continue 
                if area > max_area:
                    max_area = area
                    M = cv2.moments(cnt)
                    if M['m00'] > 0:
                        cx = int(M['m10'] / M['m00'])
                        cy = int(M['m01'] / M['m00'])
                        best_center = (x1 + cx, y1 + cy)
            
            if best_center:
                detected_this_frame[color_name] = best_center
                # Draw detection on main frame
                cx, cy = best_center
                cv2.circle(display_frame, (cx, cy), 8, (0, 255, 0), -1)
                cv2.putText(display_frame, f"{color_name} ✓", (cx - 30, cy - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                print(f"🔍 Detected {color_name} in its ROI at position ({cx}, {cy})")

        # === Push Logic ===
        if is_pushing:
            status_txt = "ROBOT PUSHING..."
            status_col = (0, 0, 255)
            print("⏳ Robot is currently pushing...")
        elif detected_this_frame and auto_stop_enabled:
            # Check each detected color and execute push action
            pushed = False
            for color_name, (cx, cy) in detected_this_frame.items():
                print(f"  📍 {color_name}: Center at ({cx}, {cy})")
                
                # Check if this object is NOT in its own ROI anymore (trigger push)
                slot_key = color_to_slot.get(color_name)
                
                # When object is detected in its ROI, trigger push
                if color_name not in last_detected or not last_detected[color_name]:
                    # First time detecting this color - prepare to push
                    print(f"  🎯 {color_name} DETECTED in its ROI! Slot: {slot_key}")
                    
                    # Get push position from arm_positions
                    if slot_key and slot_key in arm_positions:
                        push_pos = arm_positions[slot_key]
                        print(f"  ✓ Found push position for {color_name}: {push_pos}")
                        
                        # Stop belt
                        print(f"  🛑 Stopping conveyor belt...")
                        if api:
                            SetEMotor(api, 0, 1, 0, 1)
                            SetEMotor(api, 1, 1, 0, 1)
                        with lock: 
                            current_speed = 0
                        
                        # Run push in thread
                        print(f"  ➡️ Starting push thread for {color_name}...")
                        t_push = threading.Thread(target=push_object, args=(api, push_pos, PUSH_DISTANCE), daemon=True)
                        t_push.start()
                        
                        last_detected[color_name] = True
                        status_txt = f"PUSHING {color_name}!"
                        status_col = (255, 0, 0)
                        pushed = True
                        break
                    else:
                        print(f"  ❌ No push position found for {color_name} (slot: {slot_key})")
                else:
                    print(f"  ℹ️ {color_name} already pushed, waiting for next object...")
                
                last_detected[color_name] = True
            
            if not pushed:
                with lock: 
                    current_speed = target_speed
                status_txt = "Scanning..."
                status_col = (255, 255, 0)
        else:
            # Resume belt when no detection or auto-stop disabled
            if not is_pushing:
                with lock: 
                    current_speed = target_speed
                print("🔄 Resuming conveyor belt...")
            status_txt = "Scanning..." if not detected_this_frame else "Moving..."
            status_col = (255, 255, 0)
            # Reset last_detected for all colors when no detection
            if not detected_this_frame:
                last_detected.clear()
        
        # Always sync trackbar speed to current_speed
        with lock:
            if current_speed != target_speed and not is_pushing:
                current_speed = target_speed

        # Draw status
        cv2.putText(display_frame, status_txt, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, status_col, 2)
        cv2.putText(display_frame, f"Belt: {'ON' if current_speed != 0 else 'OFF'}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        
        cv2.imshow('Camera Feed', display_frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('6'):  # Quit
            program_running = False
            break
        elif key == ord('1'):  # Speed 5000
            with lock: 
                current_speed = 5000
            print("Speed set to 5000")
        elif key == ord('2'):  # Speed 10000
            with lock: 
                current_speed = 10000
            print("Speed set to 10000")
        elif key == ord('3'):  # Speed 15000
            with lock: 
                current_speed = 15000
            print("Speed set to 15000")
        elif key == ord('4'):  # Speed 20000
            with lock: 
                current_speed = 20000
            print("Speed set to 20000")
        elif key == ord('5'):  # Toggle auto-stop
            auto_stop_enabled = not auto_stop_enabled
            print(f"Auto-stop: {'ON' if auto_stop_enabled else 'OFF'}")

    # Cleanup
    program_running = False
    if t.is_alive(): 
        t.join()
    if api:
        DisconnectDobot(api)
    cap.release()
    cv2.destroyAllWindows()
    print("\n👋 System shutdown complete")


if __name__ == "__main__":
    main()
