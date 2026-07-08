"""Fix update_step format string - escape CSS curly braces for .format()"""
path = "/home/kalun/agv_上位机/HMI/competition_pages.py"
with open(path, "r") as f:
    content = f.read()

# The bug: QPushButton{background:{};color:{};...} is interpreted by .format() as placeholders
# Fix: double all CSS { and } that are not .format() placeholders

old_step = '''    def update_step(self, step_idx, state="active"):
        """state: active/done/error"""
        if step_idx not in self._step_btns:
            return
        btn = self._step_btns[step_idx]
        colors = {"active": ("#2a4a2a", "#0f0", True),
                  "done": ("#2a4a2a", "#0f0", False),
                  "error": ("#4a2a2a", "#f66", False)}
        bg, fg, en = colors.get(state, ("#1a1a30", "#888", False))
        btn.setStyleSheet(
            "QPushButton{background:{};color:{};text-align:left;padding:6px 10px;"
            "border:1px solid {};border-radius:4px;}}".format(bg, fg, fg))
        btn.setEnabled(en)'''

new_step = '''    def update_step(self, step_idx, state="active"):
        """state: active/done/error"""
        if step_idx not in self._step_btns:
            return
        btn = self._step_btns[step_idx]
        colors = {"active": ("#2a4a2a", "#0f0", True),
                  "done": ("#2a4a2a", "#0f0", False),
                  "error": ("#4a2a2a", "#f66", False)}
        bg, fg, en = colors.get(state, ("#1a1a30", "#888", False))
        ss = "QPushButton{{background:{};color:{};text-align:left;padding:6px 10px;border:1px solid {};border-radius:4px;}}".format(bg, fg, fg)
        btn.setStyleSheet(ss)
        btn.setEnabled(en)'''

content = content.replace(old_step, new_step)

with open(path, "w") as f:
    f.write(content)
print("Fixed CSS curly braces in format string")
