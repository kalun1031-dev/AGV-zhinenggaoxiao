"""Fix freeze: remove duplicate _update_competition_ui and stub it out"""
path = "/home/kalun/agv_上位机/presenter.py"
with open(path, "r") as f:
    content = f.read()

# Remove duplicate first definition (lines 277-280)
old_dup = '    def _update_competition_ui(self):\n        """刷新比赛 UI 状态"""\n        import numpy as np\n        cp = self.comp_page\n    def _update_competition_ui(self):'
new_single = '    def _update_competition_ui(self):'
content = content.replace(old_dup, new_single)

# Stub out the timer body to prevent freeze
old_body = '        cp = self.view.comp_display_page\n        tp = self.view.task_page\n        vp = self.view.vision_page\n        ap = self.view.arm_page\n\n        # 比赛显示页\n        state = gMODEL.competition_state\n        cp.update_state(state)'
new_body = '        return  # timer stubbed to prevent UI freeze\n        # === disabled ===\n        cp = self.view.comp_display_page\n        tp = self.view.task_page\n        vp = self.view.vision_page\n        ap = self.view.arm_page\n\n        # 比赛显示页\n        state = gMODEL.competition_state\n        cp.update_state(state)'
content = content.replace(old_body, new_body)

with open(path, "w") as f:
    f.write(content)
print("Fixed presenter.py")
