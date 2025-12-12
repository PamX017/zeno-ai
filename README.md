🎙️ Zeno (Open Source Voice AI)

The minimalist, floating voice interface for your desktop.

Zeno is a sleek, context-aware voice assistant that lives as a small floating circle on your screen. It allows you to dictate text into any application with near-zero latency, powered by Groq's LPU™ technology.

🌟 Key Features

⭕ Floating Interface
A minimal, always-on-top circle that pulses when you speak.

🧠 Context Awareness
Perfect for crafting complex AI prompts with automatic formatting, making it effortless to write detailed instructions for LLMs.

⚡ Instant Dictation
Powered by distil-whisper-large-v3 for lightning-fast transcription.

❓ Question Mode
Start with "Question" (e.g., "Question: What is 2+2?") and Zeno types the answer instead of the transcription.

📝 Smart Lists
Automatically converts "Point one" into "1." and formats bullet points.

🔒 Secure
Your API Key is stored locally on your machine.

🛠️ Installation

1. Prerequisites

Windows 10 or 11.

Python 3.8+ installed.

2. Install Dependencies

Open your terminal and run:

pip install groq sounddevice numpy scipy pynput pyperclip



3. Setup

Clone the Repo:
git clone https://github.com/PamX017/zeno-ai.git

Get a Key:
Sign up at console.groq.com and generate a new key here: https://console.groq.com/keys

Run Zeno:

Double-click run_zeno.bat

OR run python zeno.py

First Run:
Enter your API Key when prompted.

🏃‍♂️ How to Use-

Zeno is designed to be invisible until you need it.

Controls-

Record: Hold Ctrl + Space  -OR-  Click & Hold the Circle

Move: Left-Click & Drag the Circle

Close: Right-Click the Circle

Visual Feedback-

⚫ Grey Ring: Ready / Idle

🔴 Red Pulse: Recording (reacts to your voice volume)

🔵 Blue Glow: Thinking / Processing

🟢 Green Dot: Success / Text Pasted

💡 Troubleshooting

Text didn't appear?
If you didn't click inside a text box (like Word or VS Code) before recording, the text won't paste automatically. Don't worry—Zeno copies everything to your clipboard, so just click where you want the text and press Ctrl + V to paste it manually.

⚙️ Customization

Teach Zeno Your Vocabulary:
Create a file named vocabulary.txt in the same folder and add your specific words (names, jargon) separated by commas.

Example Content: Zeno, Groq, API, Python, Siobhan

📜 License

MIT License. Built using Python and Groq.