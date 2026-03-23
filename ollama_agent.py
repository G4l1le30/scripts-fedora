#!/usr/bin/env python3 
import os
import json
import ollama
import sys
import re
import subprocess
import fnmatch
import platform
from ddgs import DDGS

# Configuration
DEFAULT_MODEL = 'qwen2.5-coder:7b'
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MEMORY_FILE = os.path.join(SCRIPT_DIR, 'memory.json')
MODELS = {
    "ROUTER": "gemma:2b",
    "CODE": "qwen2.5-coder:7b",
    "GENERAL": "llama3.1:8b",
}

def log_shell_equiv(command):
    """Helper to print what the shell equivalent of a Python action is."""
    # Using Cyan (\033[96m) for better visibility
    print(f"\033[96m[*] Shell equivalent: {command}\033[0m")

def get_system_info():
    return json.dumps({
        "os": platform.system(),
        "shell": os.environ.get('SHELL', os.environ.get('COMSPEC', 'unknown')),
        "cwd": os.getcwd(),
        "ollama_host": os.environ.get('OLLAMA_HOST', 'localhost (default)')
    })

def get_input(prompt):
    try:
        line = input(prompt)
        if line.strip().startswith('"""'):
            lines = [line.lstrip()[3:]]
            if lines[0].strip().endswith('"""') and len(line.strip()) >= 6:
                return lines[0].strip()[:-3]
            while True:
                next_line = input()
                if next_line.strip().endswith('"""'):
                    lines.append(next_line.rstrip()[:-3])
                    break
                lines.append(next_line)
            return "\n".join(lines)
        return line
    except EOFError:
        return ""
    except KeyboardInterrupt:
        print()
        return ""

def load_memory(current_dir=None):
    if not os.path.exists(MEMORY_FILE): return []
    try:
        if not os.path.exists(MEMORY_FILE): return []
        with open(MEMORY_FILE, 'r') as f: all_memory = json.load(f)
        return [item['fact'] for item in all_memory if not item.get('dir') or item.get('dir') == "GLOBAL" or item.get('dir') == current_dir]
    except: return []

def save_memory(fact, is_global=False):
    try:
        if not os.path.exists(MEMORY_FILE): all_memory = []
        else:
            with open(MEMORY_FILE, 'r') as f: all_memory = json.load(f)
        cwd = "GLOBAL" if is_global else os.getcwd()
        if any(m['fact'].lower() == fact.lower() and m['dir'] == cwd for m in all_memory): return "Fact exists."
        all_memory.append({"fact": fact, "dir": cwd})
        with open(MEMORY_FILE, 'w') as f: json.dump(all_memory, f, indent=2)
        return f"Saved: {fact}"
    except Exception as e: return f"Error: {e}"

def read_memory(fact):
    try:
        if not os.path.exists(MEMORY_FILE): return "No memory found."
        with open(MEMORY_FILE, 'r') as f: all_memory = json.load(f)
        matches = [f"({m['dir']}) {m['fact']}" for m in all_memory if fact.lower() in m['fact'].lower()]
        return "\n".join(matches) if matches else f"No matches for '{fact}'."
    except Exception as e: return str(e)

def list_files(dir_path='.', recursive=False):
    # Shell Equivalent Logging
    cmd = "ls -R" if recursive else "ls"
    log_shell_equiv(f"{cmd} {dir_path}")
    
    try:
        if not dir_path or dir_path == '/path/to/directory': dir_path = '.'
        ignore_patterns = ['.git', '__pycache__', 'venv', 'node_modules', '.vscode', '.gemini']
        if recursive:
            res = []
            for root, dirs, files in os.walk(dir_path):
                dirs[:] = [d for d in dirs if d not in ignore_patterns and not d.startswith('.')]
                for d in dirs: res.append(os.path.relpath(os.path.join(root, d), dir_path) + os.sep)
                for f in files:
                    if not f.startswith('.'): res.append(os.path.relpath(os.path.join(root, f), dir_path))
            return "\n".join(sorted(res)) if res else "Empty."
        else:
            items = os.listdir(dir_path)
            res = []
            for item in items:
                if item in ignore_patterns: continue
                full_path = os.path.join(dir_path, item)
                res.append(item + (os.sep if os.path.isdir(full_path) else ""))
            return "\n".join(sorted(res)) if res else "Empty."
    except Exception as e: return str(e)

def read_file(file_path, start_line=None, end_line=None):
    # Shell Equivalent Logging
    if start_line or end_line:
        start_val = start_line or 1
        end_val = end_line or "$"
        log_shell_equiv(f"sed -n '{start_val},{end_val}p' {file_path}")
    else:
        log_shell_equiv(f"cat {file_path}")

    try:
        file_path = file_path.replace('\\', os.sep).replace('/', os.sep)
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
        start = (int(start_line) - 1) if start_line else 0
        end = int(end_line) if end_line else len(lines)
        return "".join(lines[start:end])
    except Exception as e: return str(e)

def write_file(file_path, content):
    # Shell Equivalent Logging
    log_shell_equiv(f"cat << 'EOF' > {file_path}\n{content[:50]}...\nEOF")

    try:
        file_path = file_path.replace('\\', os.sep).replace('/', os.sep)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"Wrote to {file_path}"
    except Exception as e: return str(e)

def replace(file_path, old_string, new_string, allow_multiple=False):
    # Shell Equivalent Logging
    log_shell_equiv(f"sed -i 's/{old_string}/{new_string}/g' {file_path}")

    try:
        file_path = file_path.replace('\\', os.sep).replace('/', os.sep)
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        if old_string not in content: 
            return f"Error: The text '{old_string}' was not found inside the file."
        if content.count(old_string) > 1 and not allow_multiple: 
            return "Error: Multiple occurrences found. Use allow_multiple=True."
        new_content = content.replace(old_string, new_string)
        with open(file_path, 'w', encoding='utf-8') as f: f.write(new_content)
        return "Replaced successfully."
    except Exception as e: return str(e)

def run_shell_command(command, dir_path='.'):
    # This one is already a shell command!
    log_shell_equiv(f"cd {dir_path} && {command}")
    try:
        result = subprocess.run(command, shell=True, cwd=dir_path, capture_output=True, text=True, timeout=60, errors='replace')
        return f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}\nCode: {result.returncode}"
    except Exception as e: return str(e)

def web_search(query):
    try:
        print(f"[*] Searching for: {query}")
        results = DDGS().text(query, max_results=5)
        if not results: return "No results found."
        formatted = "\n".join([f"- {r['title']}: {r['body']}\n  Source: {r['href']}" for r in results])
        return formatted
    except Exception as e: return f"Error during search: {e}"

def ask_user(question):
    print(f"\n[?] Agent: {question}")
    return get_input("Response: ")

tools = [
    {'type': 'function', 'function': {'name': 'list_files', 'description': 'List files.', 'parameters': {'type': 'object', 'properties': {'dir_path': {'type': 'string'}, 'recursive': {'type': 'boolean'}}}}},
    {'type': 'function', 'function': {'name': 'read_file', 'description': 'Read file.', 'parameters': {'type': 'object', 'properties': {'file_path': {'type': 'string'}, 'start_line': {'type': 'integer'}, 'end_line': {'type': 'integer'}}, 'required': ['file_path']}}},
    {'type': 'function', 'function': {'name': 'write_file', 'description': 'Write file.', 'parameters': {'type': 'object', 'properties': {'file_path': {'type': 'string'}, 'content': {'type': 'string'}}, 'required': ['file_path', 'content']}}},
    {'type': 'function', 'function': {'name': 'replace', 'description': 'Surgical edit.', 'parameters': {'type': 'object', 'properties': {'file_path': {'type': 'string'}, 'old_string': {'type': 'string'}, 'new_string': {'type': 'string'}, 'allow_multiple': {'type': 'boolean'}}, 'required': ['file_path', 'old_string', 'new_string']}}},
    {'type': 'function', 'function': {'name': 'run_shell_command', 'description': 'Run shell command.', 'parameters': {'type': 'object', 'properties': {'command': {'type': 'string'}, 'dir_path': {'type': 'string'}}, 'required': ['command']}}},
    {'type': 'function', 'function': {'name': 'ask_user', 'description': 'Ask user.', 'parameters': {'type': 'object', 'properties': {'question': {'type': 'string'}}, 'required': ['question']}}},
    {'type': 'function', 'function': {'name': 'save_memory', 'description': 'Save fact.', 'parameters': {'type': 'object', 'properties': {'fact': {'type': 'string'}, 'is_global': {'type': 'boolean'}}, 'required': ['fact']}}},
    {'type': 'function', 'function': {'name': 'read_memory', 'description': 'Search memory for a fact.', 'parameters': {'type': 'object', 'properties': {'fact': {'type': 'string'}}, 'required': ['fact']}}},
    {'type': 'function', 'function': {'name': 'list_memory', 'description': 'List all facts.', 'parameters': {'type': 'object', 'properties': {}}}},
    {'type': 'function', 'function': {'name': 'get_system_info', 'description': 'Get system info.', 'parameters': {'type': 'object', 'properties': {}}}},
    {'type': 'function', 'function': {'name': 'web_search', 'description': 'Search the web.', 'parameters': {'type': 'object', 'properties': {'query': {'type': 'string'}}, 'required': ['query']}}},
]

def parse_manual_tool_call(content):
    if not content: return None
    try:
        match = re.search(r'(\{.*\})', content, re.DOTALL)
        if match:
            json_str = match.group(1)
            try:
                data = json.loads(json_str)
                name = data.get('name')
                if name and ('arguments' in data or 'parameters' in data):
                    args = data.get('arguments') or data.get('parameters')
                    return [{'function': {'name': name, 'arguments': args}}]
            except:
                count = 0
                for i, char in enumerate(json_str):
                    if char == '{': count += 1
                    elif char == '}': count -= 1
                    if count == 0:
                        try:
                            data = json.loads(json_str[:i+1])
                            name = data.get('name')
                            if name and ('arguments' in data or 'parameters' in data):
                                args = data.get('arguments') or data.get('parameters')
                                return [{'function': {'name': name, 'arguments': args}}]
                        except: break
    except: pass
    return None

def proactive_memory_check(user_input, ai_response):
    if "/init" in user_input.lower(): return
    prompt = (
        "Extract key facts. Use 'LOCAL' for technical details, 'GLOBAL' for user preferences.\n"
        "Output ONLY JSON list: [{\"fact\": \"...\", \"type\": \"GLOBAL|LOCAL\"}] or 'NONE'.\n"
        f"User: {user_input}\nAI: {ai_response}\n\nFacts:"
    )
    try:
        response = ollama.chat(model=MODELS["CODE"], messages=[{'role': 'user', 'content': prompt}])
        content = response['message']['content'].strip()
        if "NONE" in content.upper(): return
        match = re.search(r'\[.*\]', content, re.DOTALL)
        if match:
            for item in json.loads(match.group()):
                save_memory(item['fact'], is_global=(item.get('type') == "GLOBAL"))
                print(f"[*] Memory: {item['fact']}")
    except: pass

def get_available_models():
    try:
        response = ollama.list()
        return [m.get('name', m.get('model', '')) if isinstance(m, dict) else str(m) for m in response.get('models', [])]
    except: return []

def run_agent():
    current_dir = os.getcwd()
    sys_info = get_system_info()
    persistent_mem = load_memory(current_dir)
    mem_str = "\n".join([f"- {m}" for m in persistent_mem]) if persistent_mem else "No relevant memories."
    host = os.environ.get('OLLAMA_HOST', 'localhost')

    system_prompt = (
        f"You are an expert AI software engineer.\nSYSTEM INFO: {sys_info}\nRELEVANT MEMORY:\n{mem_str}\n\n"
        "RULES:\n"
        "1. Use tools for all technical tasks. 2. Output ONLY the JSON object for tool calls.\n"
        "3. If you have enough information to answer, provide the final answer as plain text.\n"
        "4. Use 'read_memory' ONLY for user-specific facts, not general knowledge.\n"
        "5. Use 'web_search' for current events or unknown facts.\n"
        "6. Your anchor directory is the CWD listed in SYSTEM INFO."
    )
    
    messages = [{'role': 'system', 'content': system_prompt}]
    print(f"--- Ollama Agent Ready ---")
    print(f"Connecting to: {host}")
    
    while True:
        try:
            user_input = get_input("\nYou: ").strip()
            if not user_input or user_input.lower() in ['exit', 'quit']: break
            is_init = user_input.lower() == "/init"
            if is_init:
                active_model = MODELS["CODE"]
                user_input = "TASK: READ-ONLY scan. 1. list_files 2. read_file 3. save_memory summary."
            else:
                available = get_available_models()
                router_name = MODELS["ROUTER"]
                if not any(router_name in n for n in available): active_model = MODELS["CODE"]
                else:
                    response = ollama.chat(model=router_name, messages=[{'role': 'user', 'content': f"CODE or GENERAL? '{user_input[:500]}'" }])
                    active_model = MODELS["GENERAL"] if "GENERAL" in response['message']['content'].upper() else MODELS["CODE"]
            
            messages.append({'role': 'user', 'content': user_input})
            iterations = 0
            msg_content = ""
            executed_calls = set()
            while iterations < 15:
                response = ollama.chat(model=active_model, messages=messages, tools=tools)
                msg = response.get('message', {})
                msg_content = msg.get('content', '')
                tool_calls = msg.get('tool_calls') or parse_manual_tool_call(msg_content)
                
                if tool_calls:
                    iterations += 1
                    messages.append(msg)
                    for tool in tool_calls:
                        name, args = tool['function'].get('name'), tool['function'].get('arguments', {})
                        call_key = f"{name}:{json.dumps(args, sort_keys=True)}"
                        if call_key in executed_calls:
                            result = f"Error: You already called {name} with these arguments. Use the information you already have."
                        else:
                            executed_calls.add(call_key)
                            func = globals().get(name)
                            if not func: result = f"Error: Tool '{name}' not found."
                            elif is_init and name in ['write_file', 'replace', 'run_shell_command']: result = "Error: Forbidden."
                            elif name in ['write_file', 'replace', 'run_shell_command']:
                                print(f"[*] REQUEST: {name}({json.dumps(args)})")
                                if input("Confirm? (y/n): ").strip().lower() != 'y': result = "Cancelled."
                                else: result = func(**args)
                            else:
                                print(f"[*] Executing: {name}({json.dumps(args)})")
                                result = func(**args)
                        print(f"[+] Result: {result}")
                        messages.append({'role': 'tool', 'content': str(result), 'name': name})
                    continue
                else:
                    if msg_content: print(f"AI: {msg_content.strip()}")
                    messages.append(msg)
                    break
            if len(messages) > 30: messages = [messages[0]] + messages[-20:]
            proactive_memory_check(user_input, msg_content)
        except KeyboardInterrupt: break
        except Exception as e: print(f"Error: {e}")

if __name__ == "__main__":
    run_agent()
