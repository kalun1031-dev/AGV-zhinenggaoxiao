import subprocess, numpy as np, cv2

print("cv2 version:", cv2.__version__)

# ffmpeg capture a frame
result = subprocess.run(
    ["ffmpeg", "-f", "v4l2", "-i", "/dev/video0",
     "-vframes", "1", "-f", "rawvideo", "-pix_fmt", "bgr24",
     "-s", "640x480", "-"],
    capture_output=True, timeout=10
)

if result.returncode == 0 and len(result.stdout) > 0:
    frame = np.frombuffer(result.stdout, dtype=np.uint8).reshape((480, 640, 3))
    print("ffmpeg capture OK, shape:", frame.shape)
    print("mean pixel:", frame.mean())
else:
    print("ffmpeg failed")
    if result.stderr:
        print(result.stderr.decode()[:200])
