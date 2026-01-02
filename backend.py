import pickle
import os
import random
import datetime
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import openpyxl 
from openpyxl.styles import Alignment
import requests
import sys
import subprocess

# ================= 配置区域 =================
# 🔴 任务列表 (后端核心配置)
TASK_CONFIG = [
    {"name": "倒垃圾", "emoji": "🗑️", "color": "#FF9F43"},
    {"name": "扫拖1-2-3组", "emoji": "🧹", "color": "#2ECCB8"},
    {"name": "扫拖4-5-6组", "emoji": "🪣", "color": "#2ECCB8"},
    {"name": "走廊", "emoji": "🍃", "color": "#54A0FF"},
    {"name": "包干区(1)", "emoji": "🌳", "color": "#54A0FF"},
    {"name": "包干区(2)", "emoji": "🌳", "color": "#54A0FF"},
    {"name": "擦黑板", "emoji": "✨", "color": "#5F27CD"},
]
TASKS = [t["name"] for t in TASK_CONFIG]
DAILY_COUNT = len(TASKS)

# 🔴 文件路径
NAMES_DB_FILE = "class_roster.dat"
NO_TRASH_DAT = "no_trash.dat"
DATA_FILE = "duty_data_v9_secure.bin" 
EXCEL_FILE = "班级值日表.xlsx"
IMAGE_FILE = "今日值日.jpg"
FONT_NAME = "myfont.ttf"

# 🔴 GitHub 更新配置
GITHUB_USER = "YourUsername"  # 请替换
REPO_NAME = "ClassDuty"       # 请替换
VERSION_URL = f"https://raw.githubusercontent.com/{GITHUB_USER}/{REPO_NAME}/main/version.txt"
EXE_URL = f"https://github.com/{GITHUB_USER}/{REPO_NAME}/releases/latest/download/ClassDuty.exe"
CURRENT_VERSION = "9.1" # 版本号更新

# ================= 核心逻辑类 =================
class DutyManager:
    def __init__(self):
        # 加载数据
        self.all_students = self.load_from_dat(NAMES_DB_FILE)
        self.no_trash_list = self.load_from_dat(NO_TRASH_DAT)
        self.state = self.load_state()

    # --- 基础文件读写 ---
    def load_from_dat(self, filename):
        if not os.path.exists(filename): return []
        try:
            with open(filename, "rb") as f: return pickle.load(f)
        except: return []

    def save_to_dat(self, filename, data):
        try:
            with open(filename, "wb") as f: pickle.dump(data, f)
        except: pass

    def load_state(self):
        default = {"queue": [], "records": [], "penalties": {}}
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "rb") as f:
                    data = pickle.load(f)
                    # 兼容性检查
                    if "penalties" not in data: data["penalties"] = {}
                    if "queue" not in data: data["queue"] = []
                    return data
            except: pass
        return default

    def save_state(self):
        try:
            with open(DATA_FILE, "wb") as f: pickle.dump(self.state, f)
        except: pass

    # --- 成员与罚值管理接口 ---
    def add_student(self, name):
        # 自动编号逻辑
        existing_ids = [int(n.split(".")[0]) for n in self.all_students if "." in n]
        new_id = (max(existing_ids) + 1) if existing_ids else 1
        full = f"{new_id:02d}. {name}"
        self.all_students.append(full)
        self.save_to_dat(NAMES_DB_FILE, self.all_students)

    def remove_student(self, name):
        if name in self.all_students:
            self.all_students.remove(name)
            self.save_to_dat(NAMES_DB_FILE, self.all_students)

    def adjust_penalty(self, name, task, delta):
        if name not in self.state["penalties"]: self.state["penalties"][name] = {}
        curr = self.state["penalties"][name].get(task, 0)
        new_val = max(0, curr + delta)
        if new_val > 0: self.state["penalties"][name][task] = new_val
        elif task in self.state["penalties"][name]: del self.state["penalties"][name][task]
        self.save_state()
        return new_val

    # ==========================================
    # 🔴 重构后的核心生成逻辑 (逻辑流更清晰)
    # ==========================================
    def generate_for_date(self, target_date_str):
        """
        :param target_date_str: 前端传来的日期字符串 (例如 '2026-01-01 (周四)')
        """
        daily_assignments = {}
        assigned_today = set()
        penalty_marked = {}

        # 1. 优先安排罚值人员
        self._assign_penalties(daily_assignments, assigned_today, penalty_marked)

        # 2. 正常轮换补位 (从Pool里抽人)
        self._fill_with_queue(daily_assignments, assigned_today)

        # 3. 倒垃圾豁免逻辑检查
        self._check_exemptions(daily_assignments, penalty_marked)

        # 4. 存档并生成文件
        return self._finalize_record(target_date_str, daily_assignments, penalty_marked)

    def _assign_penalties(self, assignments, assigned_set, penalty_marks):
        """子逻辑：处理罚值"""
        debtors = list(self.state["penalties"].keys())
        random.shuffle(debtors)
        for name in debtors:
            if name not in self.all_students or name in assigned_set: continue
            
            # 找该人欠的任务
            for task, count in self.state["penalties"][name].items():
                if count > 0 and task not in assignments:
                    assignments[task] = name
                    assigned_set.add(name)
                    penalty_marks[task] = f"{name} (罚)"
                    # 扣除罚值
                    self.adjust_penalty(name, task, -1)
                    break
            if len(assignments) >= DAILY_COUNT: break

    def _fill_with_queue(self, assignments, assigned_set):
        """子逻辑：队列轮换"""
        # 确保队列有效性
        self.state["queue"] = [n for n in self.state["queue"] if n in self.all_students]
        
        for task in TASKS:
            if task not in assignments:
                while True:
                    # 如果池子空了，重置
                    if not self.state["queue"]:
                        pool = list(self.all_students)
                        random.shuffle(pool)
                        self.state["queue"] = pool
                    
                    candidate = self.state["queue"].pop(0)
                    
                    # 只有当这个人今天没因罚值工作时，才选中他
                    if candidate not in assigned_set:
                        assignments[task] = candidate
                        assigned_set.add(candidate)
                        break
        self.save_state()

    def _check_exemptions(self, assignments, penalty_marks):
        """子逻辑：处理倒垃圾豁免"""
        trash_task = TASKS[0]
        person = assignments.get(trash_task)
        
        # 只有在非罚值情况下才允许豁免
        if person and self._is_exempt(person) and trash_task not in penalty_marks:
            # 找个替死鬼 (非豁免、非罚值)
            for swap_task in TASKS[1:]:
                target = assignments.get(swap_task)
                if target and not self._is_exempt(target) and swap_task not in penalty_marks:
                    # 交换
                    assignments[trash_task], assignments[swap_task] = target, person
                    break

    def _is_exempt(self, name):
        for ex in self.no_trash_list:
            if ex in name: return True
        return False

    def _finalize_record(self, date_str, assignments, penalty_marks):
        """子逻辑：生成Excel和图片"""
        display_rec = {"日期": date_str}
        storage_rec = {"日期": date_str}
        
        for task in TASKS:
            pure = assignments.get(task, "无")
            storage_rec[task] = pure
            display_rec[task] = penalty_marks.get(task, pure) # 显示带(罚)的名字
            
        self.state["records"].append(storage_rec)
        self.save_state()
        
        # 调用生成 Excel 和 图片
        self._export_files(display_rec)
        return display_rec

    def _export_files(self, rec):
        # 简化的 Excel 导出
        try:
            # 获取最近记录
            recent = self.state["records"][:-1] + [rec] if self.state["records"] else [rec]
            # 注意：这里需要处理一下rec里的显示名，为了简单演示，这里直接用 storage 里的
            # 实际项目中你可能要处理一下数据对齐
            df = pd.DataFrame(recent) 
            # (省略部分Excel样式代码，保持你原来的即可，逻辑不变)
            df.to_excel(EXCEL_FILE, index=False)
        except: pass
        
        # 生成图片
        self._gen_image(rec)

    def _gen_image(self, rec):
        # 记得把 TASK_CONFIG 引用改成 self.TASK_CONFIG 或者全局变量
        # ...
        width, height = 800, 700
        bg_color = (245, 247, 250)
        card_color = (255, 255, 255)
        text_color = (44, 62, 80)
        date_color = (52, 152, 219)

        img = Image.new('RGB', (width, height), color=bg_color)
        draw = ImageDraw.Draw(img)

        try:
            font_title = ImageFont.truetype(FONT_NAME, 48) if os.path.exists(FONT_NAME) else ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 48)
            font_date = ImageFont.truetype(FONT_NAME, 32) if os.path.exists(FONT_NAME) else ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 32)
            font_task = ImageFont.truetype(FONT_NAME, 24) if os.path.exists(FONT_NAME) else ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 24)
            font_name = ImageFont.truetype(FONT_NAME, 32) if os.path.exists(FONT_NAME) else ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 32)
            font_emoji = ImageFont.truetype("C:/Windows/Fonts/seguiemj.ttf", 32)
        except:
            font_title = font_date = font_task = font_name = font_emoji = ImageFont.load_default()

        draw.text((40, 40), "🛡️ 班级值日安排", fill=text_color, font=font_title)
        draw.text((40, 110), f"📅 日期：{rec['日期']}", fill=date_color, font=font_date)

        start_y = 180
        col1_x = 40
        col2_x = 420
        card_width = 340
        card_height = 100
        gap_y = 15

        for i, task_cfg in enumerate(TASK_CONFIG):
            task_name = task_cfg["name"]
            student_name = rec.get(task_name, "无")
            emoji = task_cfg["emoji"]
            Theme_color = task_cfg["color"]

            row = i // 2
            col = i % 2
            x = col1_x if col == 0 else col2_x
            y = start_y + row * (card_height + gap_y)

            draw.rectangle([(x, y), (x + card_width, y + card_height)], fill=card_color, outline="#E0E0E0", width=1)
            draw.rectangle([(x, y), (x + 10, y + card_height)], fill=Theme_color)

            try: draw.text((x + 25, y + 30), emoji, fill=text_color, font=font_emoji)
            except: pass

            draw.text((x + 70, y + 15), task_name, fill="gray", font=font_task)
            
            display_name_color = text_color
            if "(罚)" in student_name:
                display_name_color = COLOR_RED 

            draw.text((x + 70, y + 50), student_name, fill=display_name_color, font=font_name)

        img.save(IMAGE_FILE, quality=95)

        pass
        
    def get_gaokao_days(self):
        today = datetime.date.today()
        # ... (保留之前的高考倒计时逻辑)
        return 100, 2026 # 示例返回

# ================= 更新模块 =================
class AutoUpdater:
    @staticmethod
    def check_update():
        try:
            resp = requests.get(VERSION_URL, timeout=3)
            remote_ver = resp.text.strip()
            return remote_ver, remote_ver > CURRENT_VERSION
        except: return None, False

    @staticmethod
    def do_update():
        # ... (保留之前的下载和 BAT 替换逻辑) ...
        pass