#!/usr/bin/env python3 
import os
import json
import ollama
import sys
import re
import subprocess
import fnmatch
import platform

# Configuration
DEFAULT_MODEL = 'qwen2.5-coder:7b'
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MEMORY_FILE = os.path.join(SCRIPT_DIR, 'memory.json')
MODELS = {
    "ROUTER": "gemma:2b",
    "CODE": "qwen2.5-coder:7b",
    "GENERAL": "llama3.1:8b",
}

def get_system_info():
    """Returns detailed system information for AI context."""
    return json.dumps({
        "os": platform.system(),
        "os_release": platform.release(),
        "shell": os.environ.get('SHELL', os.environ.get('COMSPEC', 'unknown')),
        "venv": os.environ.get('VIRTUAL_ENV', 'None'),
        "cwd": os.getcwd(),
        "ollama_host": os.environ.get('OLLAMA_HOST', 'localhost (default)')
    })

def load_memory(current_dir=None):
    if not os.path.exists(MEMORY_FILE): return []
    try:
        with open(MEMORY_FILE, 'r') as f: all_memory = json.load(f)
        return [item['fact'] for item in all_memory if not item.get('dir') or item.get('dir') == "GLOBAL" or item.get('dir') == current_dir]
    except: return []

def save_memory(fact, is_global=False):
    if not os.path.exists(MEMORY_FILE): all_memory = []
    else:
        try:
            with open(MEMORY_FILE, 'r') as f: all_memory = json.load(f)
        except: all_memory = []
    cwd = "GLOBAL" if is_global else os.getcwd()
    if any(m['fact'] == fact and m['dir'] == cwd for m in all_memory): return "Fact exists."
    all_memory.append({"fact": fact, "dir": cwd})
    try:
        with open(MEMORY_FILE, 'w') as f: json.dump(all_memory, f, indent=2)
        return "Saved."
    except Exception as e: return f"Error: {e}"

def delete_memory(index):
    try:
        with open(MEMORY_FILE, 'r') as f: all_memory = json.load(f)
        if 0 <= index < len(all_memory):
            removed = all_memory.pop(index)
            with open(MEMORY_FILE, 'w') as f: json.dump(all_memory, f, indent=2)
            return f"Deleted: {removed['fact']}"
        return "Invalid index."
    except Exception as e: return str(e)

def list_memory():
    if not os.path.exists(MEMORY_FILE): return "Empty."
    try:
        with open(MEMORY_FILE, 'r') as f: all_memory = json.load(f)
        return "\n".join([f"[{i}] ({m['dir']}) {m['fact']}" for i, m in enumerate(all_memory)])
    except: return "Error."

def proactive_memory_check(user_input, ai_response):
    if "/init" in user_input.lower(): return
    prompt = (
        "Extract new facts or user preferences. Output JSON list: [{\"fact\": \"...\", \"type\": \"GLOBAL|LOCAL\"}] or 'NONE'.\n"
        f"User: {user_input}\nAI: {ai_response}\n\nFacts:"
    )
    try:
        response = ollama.chat(model=MODELS["ROUTER"], messages=[{'role': 'user', 'content': prompt}])
        content = response['message']['content'].strip()
        if "NONE" in content.upper(): return
        match = re.search(r'\[.*\]', content, re.DOTALL)
        if match:
            for item in json.loads(match.group()):
                save_memory(item['fact'], is_global=(item.get('type') == "GLOBAL"))
                print(f"[*] Auto-saving {item.get('type')} memory: {item['fact']}")
    except: pass

def route_request(user_input):
    available = get_available_models()
    router_name = MODELS["ROUTER"]
    if not any(router_name in n for n in available): return MODELS["CODE"]
    prompt = f"Classify as CODE or GENERAL. User: '{user_input[:500]}'\nCategory:"
    try:
        response = ollama.chat(model=router_name, messages=[{'role': 'user', 'content': prompt}])
        category = "GENERAL" if "GENERAL" in response['message']['content'].upper() else "CODE"
        print(f"[DEBUG] Router: {category}")
        selected = MODELS.get(category, MODELS["CODE"])
        if any(selected in n for n in available): return selected
        return MODELS["CODE"]
    except: return MODELS["CODE"]

def get_available_models():
    try:
        response = ollama.list()
        models = response.get('models', [])
        return [m.get('name', m.get('model', '')) if isinstance(m, dict) else str(m) for m in models]
    except: return []

def list_files(dir_path='.', recursive=False):
    try:
        if not dir_path or dir_path == '/path/to/directory': dir_path = '.'
        ignore_patterns = ['.git', '__pycache__', 'venv', 'node_modules', '.vscode', '.gemini']
        
        if recursive:
            res = []
            for root, dirs, files in os.walk(dir_path):
                dirs[:] = [d for d in dirs if d not in ignore_patterns and not d.startswith('.')]
                for d in dirs:
                    res.append(os.path.relpath(os.path.join(root, d), dir_path) + os.sep)
                for f in files:
                    if not f.startswith('.'):
                        res.append(os.path.relpath(os.path.join(root, f), dir_path))
            return "\n".join(sorted(res)) if res else "Empty."
        else:
            items = os.listdir(dir_path)
            res = []
            for item in items:
                if item in ignore_patterns: continue
                full_path = os.path.join(dir_path, item)
                if os.path.isdir(full_path):
                    res.append(item + os.sep)
                else:
                    res.append(item)
            return "\n".join(sorted(res)) if res else "Empty."
    except Exception as e: return str(e)

def read_file(file_path, start_line=None, end_line=None):
    try:
        file_path = file_path.replace('\\', os.sep).replace('/', os.sep)
        if '/path/to/' in file_path: file_path = os.path.basename(file_path)
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
        start = (int(start_line) - 1) if start_line else 0
        end = int(end_line) if end_line else len(lines)
        return "".join(lines[start:end])
    except Exception as e: return str(e)

def write_file(file_path, content):
    try:
        file_path = file_path.replace('\\', os.sep).replace('/', os.sep)
        if '/path/to/' in file_path: file_path = os.path.basename(file_path)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"Wrote to {file_path}"
    except Exception as e: return str(e)

def replace(file_path, old_string, new_string, allow_multiple=False):
    try:
        file_path = file_path.replace('\\', os.sep).replace('/', os.sep)
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        if old_string not in content: return "Error: Not found."
        if content.count(old_string) > 1 and not allow_multiple: return "Error: Ambiguous."
        new_content = content.replace(old_string, new_string)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(new_content)
        return "Replaced successfully."
    except Exception as e: return str(e)

def run_shell_command(command, dir_path='.'):
    try:
        result = subprocess.run(command, shell=True, cwd=dir_path, capture_output=True, text=True, timeout=60, errors='replace')
        return f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}\nCode: {result.returncode}"
    except Exception as e: return str(e)

def ask_user(question):
    print(f"\n[?] Agent: {question}")
    return input("Response: ")

tools = [
    {'type': 'function', 'function': {'name': 'list_files', 'description': 'List files.', 'parameters': {'type': 'object', 'properties': {'dir_path': {'type': 'string'}, 'recursive': {'type': 'boolean'}}}}},
    {'type': 'function', 'function': {'name': 'read_file', 'description': 'Read file.', 'parameters': {'type': 'object', 'properties': {'file_path': {'type': 'string'}, 'start_line': {'type': 'integer'}, 'end_line': {'type': 'integer'}}, 'required': ['file_path']}}},
    {'type': 'function', 'function': {'name': 'write_file', 'description': 'Write file.', 'parameters': {'type': 'object', 'properties': {'file_path': {'type': 'string'}, 'content': {'type': 'string'}}, 'required': ['file_path', 'content']}}},
    {'type': 'function', 'function': {'name': 'replace', 'description': 'Surgical edit.', 'parameters': {'type': 'object', 'properties': {'file_path': {'type': 'string'}, 'old_string': {'type': 'string'}, 'new_string': {'type': 'string'}, 'allow_multiple': {'type': 'boolean'}}, 'required': ['file_path', 'old_string', 'new_string']}}},
    {'type': 'function', 'function': {'name': 'run_shell_command', 'description': 'Run shell command.', 'parameters': {'type': 'object', 'properties': {'command': {'type': 'string'}, 'dir_path': {'type': 'string'}}, 'required': ['command']}}},
    {'type': 'function', 'function': {'name': 'ask_user', 'description': 'Ask user.', 'parameters': {'type': 'object', 'properties': {'question': {'type': 'string'}}, 'required': ['question']}}},
    {'type': 'function', 'function': {'name': 'save_memory', 'description': 'Save fact.', 'parameters': {'type': 'object', 'properties': {'fact': {'type': 'string'}, 'is_global': {'type': 'boolean'}}, 'required': ['fact']}}},
    {'type': 'function', 'function': {'name': 'list_memory', 'description': 'List facts.', 'parameters': {'type': 'object', 'properties': {}}}},
    {'type': 'function', 'function': {'name': 'delete_memory', 'description': 'Delete fact.', 'parameters': {'type': 'object', 'properties': {'index': {'type': 'integer'}}, 'required': ['index']}}},
    {'type': 'function', 'function': {'name': 'get_system_info', 'description': 'Get system info.', 'parameters': {'type': 'object', 'properties': {}}}},
]

def parse_manual_tool_call(content):
    if not content: return None
    try:
        # Strategy 1: Look for JSON in code blocks
        match = re.search(r'```json\s*(\{.*?\})\s*```', content, re.DOTALL)
        if match:
            data = json.loads(match.group(1))
            if 'name' in data and 'arguments' in data: return [{'function': data}]
        
        # Strategy 2: Look for raw JSON starting with { and containing "name" and "arguments"
        match = re.search(r'(\{.*?\})', content, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                if 'name' in data and 'arguments' in data: return [{'function': data}]
            except: pass
            
        # Strategy 3: Try parsing the whole thing if it's strictly JSON
        try:
            data = json.loads(content.strip())
            if 'name' in data and 'arguments' in data: return [{'function': data}]
        except: pass
    except: pass
    return None

def run_agent():
    current_dir = os.getcwd()
    sys_info = get_system_info()
    persistent_mem = load_memory(current_dir)
    mem_str = "\n".join([f"- {m}" for m in persistent_mem]) if persistent_mem else "No relevant memories."
    host = os.environ.get('OLLAMA_HOST', 'localhost')

    system_prompt = (
        f"You are an expert AI software engineer.\nSYSTEM INFO: {sys_info}\nRELEVANT MEMORY:\n{mem_str}\n\n"
        "RULES:\n1. Answer directly for general chat. Use tools for technical tasks.\n"
        "2. To use a tool, you MUST output a JSON object like this: {\"name\": \"tool_name\", \"arguments\": {\"arg\": \"val\"}}.\n"
        "3. Your anchor directory is the CWD listed in SYSTEM INFO.\n"
        "4. Use /init for onboarding. During onboarding, focus ONLY on research (Read-Only)."
    )
    
    messages = [{'role': 'system', 'content': system_prompt}]
    print(f"--- Ollama Agent Ready ---")
    print(f"Connecting to: {host}")
    print(f"Platform: {platform.system()} ({platform.release()})")
    print("Commands: /init, \"\"\" (Multiline), exit")
    
    while True:
        try:
            user_input = input("\nYou: ").strip()
            if not user_input: continue
            if user_input.lower() in ['exit', 'quit']: break
            
            is_init = user_input.lower() == "/init"
            if is_init:
                print("[*] Initializing project onboarding...")
                active_model = MODELS["CODE"]
                user_input = (
                    "TASK: Perform a READ-ONLY research scan of this directory.\n"
                    "1. Use list_files to see the directory contents.\n"
                    "2. Use read_file to understand entry points and main logic.\n"
                    "3. Summarize project goals and SAVE this summary to LOCAL memory.\n"
                    "STRICT: You are FORBIDDEN from using write_file, replace, or run_shell_command. ONLY list_files and read_file."
                )
            else:
                active_model = route_request(user_input)
            
            if user_input.startswith('"""'):
                print("(Multiline Mode: Type \"\"\" to finish)")
                lines = [user_input.lstrip('"""')]
                while True:
                    line = input()
                    if '"""' in line: lines.append(line.split('"""')[0]); break
                    lines.append(line)
                user_input = "\n".join(lines).strip()
            
            messages.append({'role': 'user', 'content': user_input})
            iterations = 0
            final_response = ""
            last_tool_calls = None
            
            while iterations < 15:
                response = ollama.chat(model=active_model, messages=messages, tools=tools)
                msg = response.get('message', {})
                msg_content = msg.get('content', '')
                
                tool_calls = msg.get('tool_calls') or parse_manual_tool_call(msg_content)
                
                if tool_calls:
                    if tool_calls == last_tool_calls: break
                    last_tool_calls = tool_calls
                    iterations += 1
                    messages.append(msg)
                    
                    for tool in tool_calls:
                        name, args = tool['function'].get('name'), tool['function'].get('arguments', {})
                        tool_id = tool.get('id')
                        if not name: continue
                        
                        if is_init and name in ['write_file', 'replace', 'run_shell_command']:
                            result = f"Error: {name} is forbidden during research."
                        elif name in ['write_file', 'replace', 'run_shell_command', 'delete_memory']:
                            print(f"[*] REQUEST: {name}({json.dumps(args)})")
                            if input("Confirm? (y/n): ").strip().lower() != 'y': result = "Error: Cancelled."
                            else: result = globals().get(name)(**args)
                        else:
                            print(f"[*] Executing: {name}({json.dumps(args)})")
                            result = globals().get(name)(**args)
                        
                        print(f"[+] Result: {result}")
                        tool_msg = {'role': 'tool', 'content': str(result), 'name': name}
                        if tool_id: tool_msg['tool_call_id'] = tool_id
                        messages.append(tool_msg)
                    continue
                else:
                    if msg_content:
                        final_response += msg_content + "\n"
                        print(f"AI: {msg_content.strip()}")
                    messages.append(msg)
                    break
            
            if final_response: proactive_memory_check(user_input, final_response)
            if len(messages) > 30: messages = [messages[0]] + messages[-20:]
        except KeyboardInterrupt: break
        except Exception as e: print(f"Error: {e}")

if __name__ == "__main__":
    run_agent()
