import base64
import os
import subprocess

from dotenv import load_dotenv
from openai import OpenAI
from pynput import keyboard

load_dotenv()
# Initialize OpenAI client
client = OpenAI()
from datetime import datetime


def capture_and_analyze():
    print("\n[!] Hotkey detected! Capturing screen...")

    os.makedirs("screenshots", exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    temp_file = f"screenshots/screenshot_{timestamp}.jpg"

    subprocess.run(["screencapture", "-x", "-t", "jpg", temp_file])

    if not os.path.exists(temp_file):
        print("[-] Error: Failed to capture screen.")
        return

    try:
        with open(temp_file, "rb") as image_file:
            base64_image = base64.b64encode(image_file.read()).decode("utf-8")

        print(f"[!] Screenshot saved: {temp_file}")
        print("[!] Sending screenshot to GPT-4o...")

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Analyze what is on this screen right now. Provide a quick summary or extract the core information visible in the browser window.",
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            },
                        },
                    ],
                }
            ],
        )

        print("\n=== GPT-4o ANALYSIS ===")
        print(response.choices[0].message.content)
        print("=======================\n")

    except Exception as e:
        print(f"[-] An error occurred: {e}")


# Define the hotkey combination
# This sets it to: Command + Shift + A
HOTKEY = {keyboard.Key.cmd, keyboard.Key.ctrl, keyboard.KeyCode(char="a")}
current_keys = set()


def on_press(key):
    if key in HOTKEY:
        current_keys.add(key)
        if all(k in current_keys for k in HOTKEY):
            capture_and_analyze()


def on_release(key):
    try:
        current_keys.remove(key)
    except KeyError:
        pass


print("Background script is running. Press 'Cmd + Shift + A' to analyze your browser.")

# Start the global keyboard listener
with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
    listener.join()
