import os
import time
import sys
import ctypes
import io
import re
import math
import random
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

# --- DEPENDENCY CHECK ---
try:
    import queue
    import threading
    import numpy as np
    import sounddevice as sd
    from scipy.io.wavfile import write
    from pynput import keyboard
    from pynput.keyboard import Controller, Key, KeyCode
    from groq import Groq
    import pyperclip
except ImportError as e:
    print(f"\n❌ MISSING DEPENDENCIES: {e.name}")
    sys.exit(1)

# --- CONFIGURATION & CONSTANTS ---
CONFIG_FILE = "api_key.txt"
TRIGGER_KEYS = {Key.ctrl_l, Key.space} 

# --- WINDOWS CONTEXT UTILS ---
def get_active_window_title():
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        buff = ctypes.create_unicode_buffer(length + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
        return buff.value
    except:
        return "Unknown"

# --- ENGINE ---
class ZenoAI:
    def __init__(self, root=None, gui_callback=None):
        self.root = root 
        self.gui_callback = gui_callback 
        self.api_key = self.load_or_ask_key()
        self.client = Groq(api_key=self.api_key)
        self.keyboard_controller = Controller()
        
        # STATE FLAGS
        self.recording = False
        self.is_processing = False # <--- NEW LOCK to prevent double paste
        
        self.audio_queue = queue.Queue()
        self.current_keys = set()
        self.samplerate = 16000 
        self.current_amplitude = 0.0 
        self.vocabulary = self.load_vocabulary()

    def load_or_ask_key(self):
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r") as f:
                key = f.read().strip()
                if key.startswith("gsk_"): return key
        
        if self.root:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            top = tk.Toplevel(self.root)
            top.geometry(f"1x1+{sw//2}+{sh//2}")
            top.overrideredirect(True)
            top.attributes("-alpha", 0) 
            key = simpledialog.askstring("Zeno Setup", "Welcome to Zeno!\n\nEnter your Groq API Key (starts with gsk_):", parent=top)
            top.destroy()
        else:
            temp_root = tk.Tk()
            temp_root.withdraw()
            key = simpledialog.askstring("Zeno Setup", "Welcome to Zeno!\n\nEnter your Groq API Key (starts with gsk_):")
            temp_root.destroy()

        if key and key.startswith("gsk_"):
            with open(CONFIG_FILE, "w") as f: f.write(key)
            return key
        else:
            sys.exit(1)

    def load_vocabulary(self):
        try:
            if os.path.exists("vocabulary.txt"):
                with open("vocabulary.txt", "r") as f: return f.read().strip()
            return ""
        except: return ""

    def update_state(self, state, message=""):
        if self.gui_callback:
            self.gui_callback(state, message)

    def audio_callback(self, indata, frames, time_info, status):
        if self.recording:
            volume_norm = np.linalg.norm(indata) * 10
            self.current_amplitude = min(volume_norm, 1.0) 
            self.audio_queue.put(indata.copy())

    def normalize_audio(self, audio_data):
        max_val = np.max(np.abs(audio_data))
        if max_val == 0: return audio_data
        target = 0.8
        if max_val < target: return audio_data * (target / max_val)
        return audio_data

    def apply_smart_formatting(self, text):
        replacements = [
            (r"(?i)\b(point one|point 1|first point|number one|number 1|0\.1)\b[.,;:\-]?\s*", "\n1. "),
            (r"(?i)\b(point two|point 2|second point|number two|number 2|0\.2)\b[.,;:\-]?\s*", "\n2. "),
            (r"(?i)\b(point three|point 3|third point|number three|number 3|0\.3)\b[.,;:\-]?\s*", "\n3. "),
            (r"(?i)\b(next point|bullet point|dash point)\b[.,;:\-]?\s*", "\n- "),
            (r"(?i)\b(new line|next line)\b[.,;:\-]?\s*", "\n"),
        ]
        formatted_text = text
        for pattern, replacement in replacements:
            formatted_text = re.sub(pattern, replacement, formatted_text)
        return formatted_text.strip()

    def process_lifecycle(self):
        """Main Logic Thread."""
        try:
            self.audio_queue = queue.Queue()
            self.update_state("recording", "Listening...")
            
            # 1. RECORDING LOOP
            with sd.InputStream(samplerate=self.samplerate, channels=1, callback=self.audio_callback):
                while self.recording:
                    time.sleep(0.02)

            # 2. PROCESSING START
            self.update_state("processing", "Thinking...")
            self.current_amplitude = 0 
            
            if self.audio_queue.empty(): 
                self.reset_to_ready()
                return
                
            data = []
            while not self.audio_queue.empty(): data.append(self.audio_queue.get())
            if not data: 
                self.reset_to_ready()
                return

            audio_data = np.concatenate(data, axis=0)
            audio_data = self.normalize_audio(audio_data)
            audio_data = (audio_data * 32767).astype(np.int16)
            
            wav_buffer = io.BytesIO()
            write(wav_buffer, self.samplerate, audio_data)
            wav_buffer.seek(0)

            # 3. TRANSCRIPTION
            models = ["distil-whisper-large-v3-en", "whisper-large-v3-turbo"]
            raw_text = ""
            vocab_prompt = f"Use terms: {self.vocabulary}" if self.vocabulary else "Context: General."

            for model in models:
                try:
                    wav_buffer.seek(0)
                    transcription = self.client.audio.transcriptions.create(
                        file=("audio.wav", wav_buffer),
                        model=model,
                        prompt=vocab_prompt,
                        response_format="json",
                        language="en", 
                        temperature=0.0
                    )
                    raw_text = transcription.text.strip()
                    break
                except: continue

            if not raw_text: 
                self.reset_to_ready("No Speech")
                return

            final_text = raw_text
            
            # 4. INTELLIGENCE (Llama 3)
            clean_start = raw_text.lower().strip()
            first_word = clean_start.split(" ")[0].strip(".,!?:;")
            is_question = (first_word == "question")

            if is_question:
                system_instruction = "You are a helpful AI assistant. Answer the question concisely."
                completion = self.client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=[{"role": "system", "content": system_instruction}, {"role": "user", "content": raw_text}],
                    temperature=0.0, max_tokens=512
                )
                final_text = completion.choices[0].message.content
            else:
                final_text = self.apply_smart_formatting(raw_text)
                app_context = get_active_window_title().lower()
                if any(x in app_context for x in ['code', 'pycharm', 'studio', 'slack', 'discord']):
                    sys_prompt = "You are Zeno. Output EXACTLY what was said. Do not reply."
                    if 'code' in app_context: sys_prompt = "Format as code snippets. Do not explain."
                    
                    completion = self.client.chat.completions.create(
                        model="llama-3.1-8b-instant",
                        messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": final_text}],
                        temperature=0.0
                    )
                    final_text = completion.choices[0].message.content

            # 5. INJECTION (PASTE)
            pyperclip.copy(final_text)
            with self.keyboard_controller.pressed(Key.cmd if os.name == 'posix' else Key.ctrl):
                self.keyboard_controller.press('v')
                self.keyboard_controller.release('v')
            
            self.update_state("success", "Done")
            time.sleep(0.5)
            self.reset_to_ready()

        except Exception:
            self.update_state("error", "API Error")
            time.sleep(1)
            self.reset_to_ready()

    def reset_to_ready(self, msg="Ready"):
        """Cleanly resets flags."""
        self.is_processing = False # Unlock
        self.recording = False
        self.update_state("ready", msg)

    def start_cycle(self):
        # STRICT LOCK: Do not start if already recording OR processing
        if self.recording or self.is_processing:
            return
            
        self.recording = True
        self.is_processing = True # Lock immediately
        threading.Thread(target=self.process_lifecycle).start()

    def stop_cycle(self):
        if self.recording:
            self.recording = False 
            # Note: We do NOT set is_processing=False here. 
            # It stays True until paste finishes in process_lifecycle.

    def setup_listeners(self):
        def on_press(key):
            try:
                if hasattr(key, 'char') and key.char: self.current_keys.add(KeyCode.from_char(key.char.lower()))
                else: self.current_keys.add(key)
                if key in [Key.ctrl_l, Key.ctrl_r]: self.current_keys.add(Key.ctrl)
                if TRIGGER_KEYS.issubset(self.current_keys): self.start_cycle()
            except: pass

        def on_release(key):
            try:
                if hasattr(key, 'char') and key.char: self.current_keys.discard(KeyCode.from_char(key.char.lower()))
                else: self.current_keys.discard(key)
                if key in [Key.ctrl_l, Key.ctrl_r]: self.current_keys.discard(Key.ctrl)
                
                # Only call stop if keys are actually released
                if not TRIGGER_KEYS.issubset(self.current_keys): 
                    self.stop_cycle()
            except: pass

        listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        listener.start()

# --- SLEEK VISUALIZER GUI ---
class ZenoGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True) 
        self.root.attributes("-topmost", True)
        
        transparent_bg = "maroon" 
        self.root.configure(bg=transparent_bg)
        try:
            self.root.wm_attributes("-transparentcolor", transparent_bg)
        except: pass

        self.size = 60
        self.center_window()

        self.canvas = tk.Canvas(self.root, width=self.size, height=self.size, bg=transparent_bg, highlightthickness=0)
        self.canvas.pack()

        # Draw Interface
        self.pulse_ring = self.canvas.create_oval(5, 5, self.size-5, self.size-5, outline="#333333", width=2)
        self.main_circle = self.canvas.create_oval(10, 10, self.size-10, self.size-10, fill="#222222", outline="")
        self.status_dot = self.canvas.create_oval(25, 25, 35, 35, fill="#444444", outline="")

        # Drag Flags
        self.is_dragging = False

        # Bindings
        self.root.bind("<Button-1>", self.start_move)
        self.root.bind("<B1-Motion>", self.do_move)
        self.root.bind("<ButtonRelease-1>", self.stop_move_and_click)
        self.root.bind("<Button-3>", lambda e: sys.exit(0)) 
        
        self.agent = ZenoAI(root=self.root, gui_callback=self.update_ui_state)
        self.agent.setup_listeners()
        
        self.ui_state = "ready"
        self.animate()
        
    def center_window(self):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width // 2) - (self.size // 2)
        y = screen_height - 100 
        self.root.geometry(f'{self.size}x{self.size}+{x}+{y}')

    def start_move(self, event):
        self.x = event.x
        self.y = event.y
        self.is_dragging = False

    def do_move(self, event):
        self.is_dragging = True 
        deltax = event.x - self.x
        deltay = event.y - self.y
        x = self.root.winfo_x() + deltax
        y = self.root.winfo_y() + deltay
        self.root.geometry(f"+{x}+{y}")

    def stop_move_and_click(self, event):
        if not self.is_dragging:
            # Simple toggle logic for mouse
            if not self.agent.recording:
                self.agent.start_cycle()
            else:
                self.agent.stop_cycle()
        self.is_dragging = False

    def update_ui_state(self, state, message):
        self.root.after(0, lambda: self._apply_ui_update(state, message))

    def _apply_ui_update(self, state, message):
        self.ui_state = state
        color_map = {
            "ready": "#444444",      
            "recording": "#FF4444",  
            "processing": "#4488FF", 
            "success": "#44FF44",    
            "error": "#FF0000"       
        }
        color = color_map.get(state, "#444444")
        self.canvas.itemconfig(self.status_dot, fill=color)
        
        if state != "recording":
            self.canvas.coords(self.pulse_ring, 5, 5, self.size-5, self.size-5)
            self.canvas.itemconfig(self.pulse_ring, outline=color if state != "ready" else "#333333")

    def animate(self):
        if self.ui_state == "recording":
            amp = self.agent.current_amplitude
            pulse = 5 - (amp * 5) 
            self.canvas.coords(self.pulse_ring, pulse, pulse, self.size-pulse, self.size-pulse)
            self.canvas.itemconfig(self.pulse_ring, outline="#FF4444", width=2 + (amp * 2))
        elif self.ui_state == "processing":
            t = time.time() * 5
            pulse = 5 + math.sin(t) * 2
            self.canvas.coords(self.pulse_ring, pulse, pulse, self.size-pulse, self.size-pulse)
            self.canvas.itemconfig(self.pulse_ring, outline="#4488FF", width=3)
        self.root.after(30, self.animate)

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = ZenoGUI()
    app.run()