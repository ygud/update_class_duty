import customtkinter as ctk
from tkinter import messagebox, simpledialog
from tkcalendar import Calendar
import datetime
import os

# 🟢 导入我们的后端模块
import backend 

# 配色配置 (前端专属)
COLOR_BG = "#F2F2F7"
COLOR_SIDEBAR = "#FFFFFF"
COLOR_BLUE = "#007AFF"
COLOR_GREEN = "#34C759"
COLOR_RED = "#FF3B30"

ctk.set_appearance_mode("Light")

# ================= 日历弹窗组件 =================
class DateSelectionDialog(ctk.CTkToplevel):
    def __init__(self, parent, callback):
        super().__init__(parent)
        self.title("选择值日日期")
        self.geometry("320x380")
        self.callback = callback
        self.grab_set()
        
        ctk.CTkLabel(self, text="📅 请选择生成日期", font=("Microsoft YaHei", 18, "bold")).pack(pady=15)
        
        self.cal = Calendar(self, selectmode='day', date_pattern='yyyy-mm-dd', font="Arial 12", cursor="hand2")
        self.cal.pack(pady=5, padx=20, fill="both", expand=True)
        
        ctk.CTkButton(self, text="✅ 确定生成", height=45, fg_color=COLOR_GREEN, font=("Bold", 16),
                      command=self.confirm).pack(pady=20, padx=20, fill="x")

    def confirm(self):
        date_str = self.cal.get_date()
        dt = datetime.datetime.strptime(date_str, "%Y-%m-%d")
        weeks = ["一", "二", "三", "四", "五", "六", "日"]
        full_str = f"{date_str} (周{weeks[dt.weekday()]})"
        self.callback(full_str)
        self.destroy()

# ================= 结果展示窗口 =================
class ResultWindow(ctk.CTkToplevel):
    def __init__(self, parent, record):
        super().__init__(parent)
        self.title("生成结果")
        self.geometry("500x600")
        
        header = ctk.CTkFrame(self, fg_color=COLOR_BLUE, height=60, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text=f"📅 {record['日期']}", font=("Bold", 20), text_color="white").pack(pady=15)
        
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=10, pady=10)
        
        # 🟢 从 backend 读取任务配置
        for task_cfg in backend.TASK_CONFIG:
            t_name = task_cfg["name"]
            p_name = record.get(t_name, "无")
            
            card = ctk.CTkFrame(scroll, fg_color="white")
            card.pack(fill="x", pady=5, ipady=5)
            
            ctk.CTkLabel(card, text=f"{task_cfg['emoji']} {t_name}", width=150, anchor="w", text_color="gray").pack(side="left", padx=15)
            
            txt_color = COLOR_RED if "(罚)" in p_name else "#333"
            ctk.CTkLabel(card, text=p_name, font=("Bold", 16), text_color=txt_color).pack(side="left")

# ================= 主程序 =================
class MainApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"Class Duty - V{backend.CURRENT_VERSION}")
        self.geometry("960x680")
        
        # 🟢 初始化后端管理器
        self.manager = backend.DutyManager()
        
        self.setup_ui()
        self.show_home()

    def setup_ui(self):
        # (这里放原本的 sidebar 代码，简化展示)
        self.sidebar = ctk.CTkFrame(self, width=220, fg_color=COLOR_SIDEBAR, corner_radius=0)
        self.sidebar.pack(side="left", fill="y")
        
        self.content = ctk.CTkFrame(self, fg_color=COLOR_BG)
        self.content.pack(side="right", fill="both", expand=True)
        
        # Sidebar 按钮
        self.btn_home = ctk.CTkButton(self.sidebar, text="🏠 仪表盘", command=self.show_home, fg_color="transparent", text_color="#333", hover_color="#EEE")
        self.btn_home.pack(fill="x", pady=10)
        
        # 🟢 检查更新按钮
        ctk.CTkButton(self.sidebar, text="☁️ 检查更新", command=self.check_update_gui).pack(side="bottom", pady=20)

    def show_home(self):
        # 清空 content
        for w in self.content.winfo_children(): w.destroy()
        
        # 显示生成按钮
        btn = ctk.CTkButton(self.content, text="✨ 生成值日表 (日历)", height=60, font=("Bold", 20), 
                            command=self.on_generate_click)
        btn.place(relx=0.5, rely=0.5, anchor="center")

    def on_generate_click(self):
        # 1. 弹窗选日期
        DateSelectionDialog(self, self.run_generation)

    def run_generation(self, selected_date):
        if messagebox.askyesno("确认", f"生成 {selected_date} 的安排？"):
            # 🟢 2. 调用后端计算
            record = self.manager.generate_for_date(selected_date)
            # 3. 显示结果
            ResultWindow(self, record)

    def check_update_gui(self):
        ver, available = backend.AutoUpdater.check_update()
        if available:
            if messagebox.askyesno("更新", f"发现新版本 {ver}，是否更新？"):
                backend.AutoUpdater.do_update()
        else:
            messagebox.showinfo("提示", "已是最新版本")

if __name__ == "__main__":
    app = MainApp()
    app.mainloop()