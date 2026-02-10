import pydobot

# ตั้งค่าพอร์ต
port = 'COM3'

try:
    device = pydobot.Dobot(port=port, verbose=False)
    print("-----------------------------------------")

    while True:
        input("กด [Enter] เพื่ออ่านค่าพิกัดปัจจุบัน...")
        
        # ดึงค่าพิกัดปัจจุบัน (x, y, z, r, j1, j2, j3, j4)
        pose = device.pose()
        
        # แสดงเฉพาะค่า x, y, z, r
        print(f"{pose[0]:.2f},{pose[1]:.2f},{pose[2]:.2f},{pose[3]:.2f}")

except KeyboardInterrupt:
    print("\nหยุดการทำงาน")
finally:
    if 'device' in locals():
        device.close()
