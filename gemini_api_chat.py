#!/usr/bin/env python3
"""
gemini_api_chat.py
Interactive CLI chat with Google Gemini using official API & environment variables.
"""

import argparse
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load .env from script directory or current working directory
script_dir = Path(__file__).resolve().parent
dotenv_path = script_dir / ".env"
if dotenv_path.exists():
    load_dotenv(dotenv_path=dotenv_path)
else:
    load_dotenv()

try:
    import google.generativeai as genai
    from google.api_core.exceptions import GoogleAPIError, PermissionDenied
except ImportError:
    print("\033[91m[Error] 'google-generativeai' is not installed.\033[0m")
    print("Please run: pip install google-generativeai python-dotenv")
    sys.exit(1)


def get_api_key(cli_key: str = None) -> str:
    key = cli_key or os.getenv("GEMINI_API_KEY") or os.getenv("FIREBASE_API_KEY")
    if not key:
        print("\033[91m[Error] No API key found!\033[0m")
        print("Please set GEMINI_API_KEY in your .env file or pass it via --api-key.")
        sys.exit(1)
    return key.strip()


def handle_api_error(e: Exception):
    error_str = str(e)
    print("\n\033[91m[API Error]\033[0m", error_str)
    if any(k in error_str for k in ("API_KEY_SERVICE_BLOCKED", "SERVICE_DISABLED", "has not been used in project", "PERMISSION_DENIED")):
        print("\n\033[93m" + "=" * 65)
        print("💡 HOW TO ENABLE GEMINI FOR THIS API KEY:")
        print("The Generative Language (Gemini) API is blocked or not enabled for this project (592320684488).")
        print("\nOption 1: Enable the API on your existing Google Cloud project:")
        print("   https://console.developers.google.com/apis/api/generativelanguage.googleapis.com/overview?project=592320684488")
        print("\nOption 2: Generate a dedicated free Gemini API key:")
        print("   https://aistudio.google.com/app/apikey")
        print("   Then update GEMINI_API_KEY in scripts/.env (or run with --api-key <YOUR_KEY>).")
        print("=" * 65 + "\033[0m\n")


def run_interactive(model_name: str, api_key: str):
    genai.configure(api_key=api_key)
    try:
        model = genai.GenerativeModel(model_name)
        chat = model.start_chat(history=[])
    except Exception as e:
        handle_api_error(e)
        return

    print("=" * 65)
    print(f"✨ \033[1;36mGoogle Gemini Chat (Model: {model_name})\033[0m")
    print("=" * 65)
    print("Commands:")
    print("  • Type your question and press Enter")
    print("  • \033[90m/clear\033[0m  : Reset conversation context")
    print("  • \033[90m/model <name>\033[0m : Switch model (e.g. gemini-1.5-flash, gemini-1.5-pro)")
    print("  • \033[90mexit\033[0m / \033[90mquit\033[0m  : Close chat")
    print("-" * 65 + "\n")

    while True:
        try:
            prompt = input("\033[1;32mYou > \033[0m").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\033[90mExiting chat session...\033[0m")
            break

        if not prompt:
            continue

        if prompt.lower() in ("exit", "quit", "q"):
            print("\033[90mGoodbye!\033[0m")
            break

        if prompt.lower() == "/clear":
            chat = model.start_chat(history=[])
            print("\033[93m[✓] Chat history reset.\033[0m\n")
            continue

        if prompt.startswith("/model "):
            parts = prompt.split(maxsplit=1)
            if len(parts) > 1 and parts[1].strip():
                model_name = parts[1].strip()
                try:
                    model = genai.GenerativeModel(model_name)
                    chat = model.start_chat(history=[])
                    print(f"\033[93m[✓] Switched model to {model_name} and reset history.\033[0m\n")
                except Exception as e:
                    print(f"\033[91m[Error switching model]: {e}\033[0m\n")
            continue

        print("\033[1;35mGemini > \033[0m", end="", flush=True)
        try:
            response = chat.send_message(prompt, stream=True)
            for chunk in response:
                print(chunk.text, end="", flush=True)
            print("\n")
        except Exception as e:
            handle_api_error(e)


def run_single_prompt(prompt: str, model_name: str, api_key: str):
    genai.configure(api_key=api_key)
    try:
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(prompt)
        print(response.text)
    except Exception as e:
        handle_api_error(e)


def main():
    parser = argparse.ArgumentParser(description="Chat with Google Gemini via API.")
    parser.add_argument("prompt", nargs="*", default=[], help="Optional single prompt to send directly.")
    parser.add_argument("--model", "-m", default="gemini-1.5-flash", help="Gemini model name (default: gemini-1.5-flash).")
    parser.add_argument("--api-key", "-k", default=None, help="Google Gemini API key (defaults to .env).")

    args = parser.parse_args()
    key = get_api_key(args.api_key)

    if args.prompt:
        single_msg = " ".join(args.prompt)
        run_single_prompt(single_msg, args.model, key)
    else:
        run_interactive(args.model, key)


if __name__ == "__main__":
    main()
