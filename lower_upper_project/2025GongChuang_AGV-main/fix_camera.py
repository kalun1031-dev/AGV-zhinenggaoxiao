"""Fix camera index and optimize capture settings"""
path = "/home/kalun/agv_上位机/video_processor.py"
with open(path, "r") as f:
    content = f.read()

# 1. Fix camera index
content = content.replace("camera_index=2", "camera_index=0")

# 2. Optimize camera capture: lower resolution, set FPS, V4L2 backend
old_init = "frame_queue_size=30, camera_index=0, qr_camera_index=0"
new_init = "frame_queue_size=10, camera_index=0, qr_camera_index=0"
content = content.replace(old_init, new_init)

with open(path, "w") as f:
    f.write(content)
print("Done: camera index fixed to 0, queue reduced to 10")
