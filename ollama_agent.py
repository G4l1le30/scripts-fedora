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
    """Searches memory for a specific fact."""
    try:
        if not os.path.exists(MEMORY_FILE): return "No memory found."
        with open(MEMORY_FILE, 'r') as f: all_memory = json.load(f)
        matches = [f"({m['dir']}) {m['fact']}" for m in all_memory if fact.lower() in m['fact'].lower()]
        return "\n".join(matches) if matches else f"No matches for '{fact}'."
    except Exception as e: return str(e)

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
        "Extract key facts. RULES:\n"
        "1. Use 'LOCAL' for project-specific technical details.\n"
        "2. Use 'GLOBAL' ONLY for user preferences or permanent setup info.\n"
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
    try:
        file_path = file_path.replace('\\', os.sep).replace('/', os.sep)
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
        start = (int(start_line) - 1) if start_line else 0
        end = int(end_line) if end_line else len(lines)
        return "".join(lines[start:end])
    except Exception as e: return str(e)

def write_file(file_path, content):
    try:
        file_path = file_path.replace('\\', os.sep).replace('/', os.sep)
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
        with open(file_path, 'w', encoding='utf-8') as f: f.write(new_content)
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

def web_search(query):
    """Searches the internet for information."""
    try:
        print(f"[*] Searching for: {query}")
        results = DDGS().text(query, max_results=5)
        if not results: return "No results found."
        formatted = "\n".join([f"- {r['title']}: {r['body']}\n  Source: {r['href']}" for r in results])
        return formatted
    except Exception as e: return f"Error during search: {e}"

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
    {'type': 'function', 'function': {'name': 'delete_memory', 'description': 'Delete a fact.', 'parameters': {'type': 'object', 'properties': {'index': {'type': 'integer'}}, 'required': ['index']}}},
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

def run_agent():
    current_dir = os.getcwd()
    sys_info = get_system_info()
    persistent_mem = load_memory(current_dir)
    mem_str = "\n".join([f"- {m}" for m in persistent_mem]) if persistent_mem else "No relevant memories."
    host = os.environ.get('OLLAMA_HOST', 'localhost')

    system_prompt = (
        f"You are an expert AI software engineer.\nSYSTEM INFO: {sys_info}\nRELEVANT MEMORY:\n{mem_str}\n\n"
        "RULES:\n"
        "1. For facts or technical tasks, you MUST use a tool.\n"
        "2. To use a tool, output ONLY the JSON object: {\"name\": \"tool_name\", \"arguments\": {...}}.\n"
        "3. Use 'read_memory' to search for facts about the user.\n"
        "4. Use 'web_search' for any external information.\n"
        "5. Your anchor directory is the CWD listed in SYSTEM INFO.\n"
        "6. Use /init for project onboarding."
    )
    
    messages = [{'role': 'system', 'content': system_prompt}]
    print(f"--- Ollama Agent Ready ---")
    print(f"Connecting to: {host}")
    
    while True:
        try:
            user_input = input("\nYou: ").strip()
            if not user_input or user_input.lower() in ['exit', 'quit']: break
            is_init = user_input.lower() == "/init"
            if is_init:
                active_model = MODELS["CODE"]
                user_input = "TASK: READ-ONLY scan. 1. list_files 2. read_file 3. save_memory summary."
            else: active_model = route_request(user_input)
            
            messages.append({'role': 'user', 'content': user_input})
            iterations = 0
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
                        func = globals().get(name)
                        if not func:
                            result = f"Error: Tool '{name}' not found."
                        elif is_init and name in ['write_file', 'replace', 'run_shell_command']: result = "Error: Forbidden."
                        elif name in ['write_file', 'replace', 'run_shell_command', 'delete_memory']:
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
