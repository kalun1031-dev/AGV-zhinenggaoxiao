"""Add missing methods to CompetitionDisplayPage to stop traceback flood"""
path = "/home/kalun/agv_上位机/HMI/competition_pages.py"
with open(path, "r") as f:
    content = f.read()

# Add update_detect and mark_done right before update_step (line 844)
old = "    def update_step(self, step_idx, total=10):"
new = """    def update_detect(self, item_name, conf, aruco_id, zone, aruco_item):
        txt = "{}: {:.0f}% ArUco={} Zone={}".format(item_name, conf * 100, aruco_id, zone)
        self.aruco_display.setText(txt)

    def mark_done(self, item_id):
        self.update_item_status(item_id, True)

    def update_step(self, step_idx, total=10):"""

content = content.replace(old, new)

with open(path, "w") as f:
    f.write(content)
print("OK: added update_detect + mark_done")
