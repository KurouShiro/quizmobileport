# quiz_kivy.py
import os
import json
import random
import sqlite3
from datetime import datetime

import requests
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.properties import NumericProperty, StringProperty, ListProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import ScreenManager, Screen, NoTransition
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.slider import Slider
from kivy.uix.textinput import TextInput

# Set a comfortable window size for desktop testing (will be ignored on Android)
Window.size = (900, 640)

# -------------------
# Config / Paths
# -------------------
API_URL = "http://127.0.0.1:5000"  # replace with deployed API URL (https recommended)
SETTINGS_FILE = "settings.json"
DB_FILE = "leaderboard.db"
MUSIC_FILE = "background.mp3"
HOVER_SFX = "hover.wav"
CLICK_SFX = "click.wav"

# -------------------
# Settings helpers
# -------------------
def load_settings():
    defaults = {"music_volume": 0.3, "sfx_volume": 0.3}
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                defaults["music_volume"] = float(data.get("music_volume", defaults["music_volume"]))
                defaults["sfx_volume"] = float(data.get("sfx_volume", defaults["sfx_volume"]))
        except Exception:
            pass
    return defaults

def save_settings(s):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

settings = load_settings()

# -------------------
# Sounds
# -------------------
music = None
hover_sound = None
click_sound = None

def try_load_sounds():
    global music, hover_sound, click_sound
    try:
        if os.path.exists(MUSIC_FILE):
            music = SoundLoader.load(MUSIC_FILE)
            if music:
                music.loop = True
                music.volume = settings["music_volume"]
                music.play()
    except Exception:
        music = None
    try:
        if os.path.exists(HOVER_SFX):
            hover_sound = SoundLoader.load(HOVER_SFX)
            if hover_sound:
                hover_sound.volume = settings["sfx_volume"]
    except Exception:
        hover_sound = None
    try:
        if os.path.exists(CLICK_SFX):
            click_sound = SoundLoader.load(CLICK_SFX)
            if click_sound:
                click_sound.volume = settings["sfx_volume"]
    except Exception:
        click_sound = None

try_load_sounds()

def play_hover():
    if hover_sound:
        try:
            hover_sound.play()
        except Exception:
            pass

def play_click():
    if click_sound:
        try:
            click_sound.play()
        except Exception:
            pass

# -------------------
# DB helpers (SQLite fallback)
# -------------------
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            score INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

init_db()

def save_score_local(name, score):
    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("INSERT INTO scores (name, score) VALUES (?, ?)", (name, score))
        conn.commit()
        conn.close()
    except Exception as e:
        print("Local save failed:", e)

def load_scores_local(limit=10):
    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("SELECT name, score FROM scores ORDER BY score DESC LIMIT ?", (limit,))
        rows = c.fetchall()
        conn.close()
        return [(r[0], r[1]) for r in rows]
    except Exception as e:
        print("Local load failed:", e)
        return []

# -------------------
# Online API helpers
# -------------------
def save_score(name, score):
    """Try to save online; fallback to local DB."""
    payload = {"name": name, "score": int(score)}
    try:
        resp = requests.post(f"{API_URL}/submit", json=payload, timeout=4)
        if resp.status_code == 200:
            return True
    except Exception as e:
        pass
    save_score_local(name, score)
    return False

def load_scores(limit=10):
    """Try to load from online API, fallback to local."""
    try:
        resp = requests.get(f"{API_URL}/top", timeout=4)
        if resp.status_code == 200:
            data = resp.json()
            out = []
            for item in data:
                if isinstance(item, (list, tuple)) and len(item) >= 2:
                    out.append((str(item[0]), int(item[1])))
            return out[:limit]
    except Exception:
        pass
    return load_scores_local(limit)

# -------------------
# Questions (abbreviated)
# -------------------
questions = {
    "Python Dasar": [
        {"question": "Apa itu Python?",
         "choices": ["Bahasa Pemrograman", "Jenis Ular", "Sistem Operasi", "Aplikasi Musik"],
         "answer": "Bahasa Pemrograman"},
        # ... (rest omitted for brevity)
    ],
    "Python Lanjutan": [
        {"question": "Manakah yang BUKAN method list?",
         "choices": ["append", "remove", "delete", "pop"],
         "answer": "delete"},
    ],
    "Algoritma & Logika": [
        {"question": "Manakah yang termasuk perulangan di Python?",
         "choices": ["if", "else", "for", "try"],
         "answer": "for"},
    ]
}

# -------------------
# UI components (Screens)
# -------------------
class MenuScreen(Screen):
    def on_enter(self):
        pass

class CategoryScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.layout = BoxLayout(orientation="vertical", padding=20, spacing=10)
        self.add_widget(self.layout)

    def on_pre_enter(self):
        self.layout.clear_widgets()
        self.layout.add_widget(Label(text="Pilih Kategori", font_size=32, size_hint_y=None, height=dp(60)))
        for cat in questions.keys():
            btn = Button(text=cat, size_hint_y=None, height=dp(56))
            btn.bind(on_release=self.select_cat)
            self.layout.add_widget(btn)
        self.layout.add_widget(Button(
            text="Kembali",
            size_hint_y=None,
            height=dp(56),
            on_release=lambda *a: setattr(self.manager, "current", "menu")
        ))

    def select_cat(self, btn):
        play_click()
        self.manager.get_screen("quiz").start_quiz(btn.text)
        self.manager.current = "quiz"

class QuizScreen(Screen):
    question_text = StringProperty("")
    choices = ListProperty([])
    total_questions = NumericProperty(0)
    current_index = NumericProperty(0)
    score = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.category = None
        self.quiz_questions = []
        self.layout = BoxLayout(orientation="vertical", padding=20, spacing=10)
        self.hq = Label(text="", font_size=22, size_hint_y=None, height=dp(90))
        self.layout.add_widget(self.hq)
        self.choices_grid = GridLayout(cols=1, spacing=8, size_hint_y=None)
        self.choices_grid.bind(minimum_height=self.choices_grid.setter('height'))
        scroll = ScrollView(size_hint=(1, 1))
        scroll.add_widget(self.choices_grid)
        self.layout.add_widget(scroll)
        bottom = BoxLayout(size_hint_y=None, height=dp(60))
        self.progress_label = Label(text="", size_hint_x=0.7)
        bottom.add_widget(self.progress_label)
        bottom.add_widget(Button(text="Keluar", size_hint_x=0.3, on_release=self.exit_quiz))
        self.layout.add_widget(bottom)
        self.add_widget(self.layout)

    def start_quiz(self, category):
        self.category = category
        self.quiz_questions = questions.get(category, [])[:]
        random.shuffle(self.quiz_questions)
        self.total_questions = len(self.quiz_questions)
        self.current_index = 0
        self.score = 0
        Clock.schedule_once(lambda dt: self.show_question(), 0)

    def show_question(self):
        if self.current_index >= self.total_questions:
            self.finish_quiz()
            return
        q = self.quiz_questions[self.current_index]
        self.hq.text = f"[b]{q['question']}[/b]"
        self.choices_grid.clear_widgets()
        for i, ch in enumerate(q['choices'], start=1):
            b = Button(text=f"{i}. {ch}", size_hint_y=None, height=dp(56))
            b.bind(on_release=lambda inst, choice=ch: self.answer(choice))
            self.choices_grid.add_widget(b)
        self.progress_label.text = f"{self.category} — Soal {self.current_index+1}/{self.total_questions}"
        self.question_text = q['question']

    def answer(self, choice):
        q = self.quiz_questions[self.current_index]
        if choice == q['answer']:
            self.score += 1
        self.current_index += 1
        play_click()
        self.show_question()

    def finish_quiz(self):
        content = BoxLayout(orientation='vertical', spacing=10, padding=10)
        ti = TextInput(text="", multiline=False, hint_text="Masukkan Nama (Enter untuk OK)")
        content.add_widget(ti)
        btns = BoxLayout(size_hint_y=None, height=dp(40), spacing=10)
        ok = Button(text="OK")
        cancel = Button(text="Batal")
        btns.add_widget(ok)
        btns.add_widget(cancel)
        content.add_widget(btns)
        popup = Popup(title=f"Selesai! Skor {self.score}/{self.total_questions}", content=content, size_hint=(0.8, 0.4))
        def do_ok(*a):
            name = ti.text.strip() if ti.text.strip() else "Pemain"
            save_score(name, self.score)
            popup.dismiss()
            self.manager.current = "leaderboard"
        def do_cancel(*a):
            popup.dismiss()
            self.manager.current = "menu"
        ok.bind(on_release=do_ok)
        cancel.bind(on_release=do_cancel)
        popup.open()

    def exit_quiz(self, *a):
        self.manager.current = "menu"

class LeaderboardScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.layout = BoxLayout(orientation="vertical", padding=20, spacing=10)
        self.add_widget(self.layout)

    def on_pre_enter(self):
        self.layout.clear_widgets()
        self.layout.add_widget(Label(text="🏆 Leaderboard", font_size=28, size_hint_y=None, height=dp(60)))
        rows = load_scores(10)
        if not rows:
            self.layout.add_widget(Label(text="Belum ada skor tersimpan.", size_hint_y=None, height=dp(40)))
        else:
            for i, (name, score) in enumerate(rows, start=1):
                lbl = Label(text=f"{i:>2}. {name} — {score}", size_hint_y=None, height=dp(36))
                self.layout.add_widget(lbl)
        self.layout.add_widget(Button(text="Refresh", size_hint_y=None, height=dp(48), on_release=lambda *a: self.on_pre_enter()))
        self.layout.add_widget(Button(
            text="Kembali",
            size_hint_y=None,
            height=dp(48),
            on_release=lambda *a: setattr(self.manager, "current", "menu")
        ))

class SettingsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation="vertical", padding=20, spacing=10)
        layout.add_widget(Label(text="⚙️ Pengaturan", font_size=28, size_hint_y=None, height=dp(60)))
        layout.add_widget(Label(text="Volume Musik", size_hint_y=None, height=dp(30)))
        self.music_slider = Slider(min=0, max=1, value=settings["music_volume"])
        self.music_slider.bind(value=self.on_music_change)
        layout.add_widget(self.music_slider)
        layout.add_widget(Label(text="Volume Efek Suara", size_hint_y=None, height=dp(30)))
        self.sfx_slider = Slider(min=0, max=1, value=settings["sfx_volume"])
        self.sfx_slider.bind(value=self.on_sfx_change)
        layout.add_widget(self.sfx_slider)
        layout.add_widget(Button(
            text="Kembali",
            size_hint_y=None,
            height=dp(48),
            on_release=lambda *a: setattr(self.manager, "current", "menu")
        ))
        self.add_widget(layout)

    def on_music_change(self, inst, val):
        settings["music_volume"] = float(val)
        save_settings(settings)
        if music:
            music.volume = settings["music_volume"]
        play_hover()

    def on_sfx_change(self, inst, val):
        settings["sfx_volume"] = float(val)
        save_settings(settings)
        if hover_sound: hover_sound.volume = settings["sfx_volume"]
        if click_sound: click_sound.volume = settings["sfx_volume"]
        play_hover()

# -------------------
# Screen Manager and App
# -------------------
class QuizApp(App):
    def build(self):
        sm = ScreenManager(transition=NoTransition())
        menu = Screen(name="menu")
        root = BoxLayout(orientation="vertical", padding=20, spacing=12)
        root.add_widget(Label(text="🎮 Quiz Pemrograman", font_size=40, size_hint_y=None, height=dp(90)))
        buttons = BoxLayout(orientation="vertical", spacing=10)
        bstart = Button(text="Mulai Quiz", size_hint_y=None, height=dp(56))
        bstart.bind(on_release=lambda *a: self.open_category())
        bview = Button(text="Lihat Leaderboard", size_hint_y=None, height=dp(56))
        bview.bind(on_release=lambda *a: setattr(sm, "current", "leaderboard"))
        bsettings = Button(text="Pengaturan", size_hint_y=None, height=dp(56))
        bsettings.bind(on_release=lambda *a: setattr(sm, "current", "settings"))
        bexit = Button(text="Keluar", size_hint_y=None, height=dp(56))
        bexit.bind(on_release=lambda *a: self.stop())
        buttons.add_widget(bstart)
        buttons.add_widget(bview)
        buttons.add_widget(bsettings)
        buttons.add_widget(bexit)
        root.add_widget(buttons)
        root.add_widget(Label(text="↑/↓ pilih, Enter konfirmasi (desktop)", size_hint_y=None, height=dp(30)))
        menu.add_widget(root)
        sm.add_widget(menu)

        sm.add_widget(CategoryScreen(name="category"))
        sm.add_widget(QuizScreen(name="quiz"))
        sm.add_widget(LeaderboardScreen(name="leaderboard"))
        sm.add_widget(SettingsScreen(name="settings"))

        self.sm = sm
        return sm

    def open_category(self):
        play_click()
        self.sm.current = "category"

if __name__ == "__main__":
    QuizApp().run()
