#!/usr/bin/env python3 
import os
import json
import ollama
import sys
import re
import subprocess
import fnmatch

# Configuration
DEFAULT_MODEL = 'qwen2.5-coder:7b'
MEMORY_FILE = 'memory.json'
MODELS = {
    "ROUTER": "gemma:2b",
    "CODE": "qwen2.5-coder:7b",
    "GENERAL": "llama3.1:8b",
}

def load_memory():
    """Loads persistent facts from memory.json."""
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, 'r') as f: return json.load(f)
        except: return []
    return []

def save_memory(fact):
    """Appends a new fact to the persistent memory file."""
    memory = load_memory()
    memory.append(fact)
    try:
        with open(MEMORY_FILE, 'w') as f: json.dump(memory, f, indent=2)
        return f"Fact saved to memory: {fact}"
    except Exception as e: return f"Error saving memory: {str(e)}"

def get_available_models():
    """Lists locally available Ollama models."""
    try:
        response = ollama.list()
        models = response.get('models', [])
        names = []
        for m in models:
            if isinstance(m, dict): names.append(m.get('name', m.get('model', '')))
            elif hasattr(m, 'model'): names.append(m.model)
            else: names.append(str(m))
        return names
    except: return []

def route_request(user_input):
    """Uses a fast model to decide which expert model to use."""
    available = get_available_models()
    router_name = MODELS["ROUTER"]
    if not any(router_name in n for n in available): return MODELS["CODE"]
        
    prompt = (
        "Classify the following user request as CODE or GENERAL.\n"
        "EXAMPLES:\n"
        "User: 'list files'\nCategory: CODE\n"
        "User: 'delete script.py'\nCategory: CODE\n"
        "User: 'Who is Einstein?'\nCategory: GENERAL\n"
        f"User: '{user_input}'\nCategory:"
    )
    try:
        response = ollama.chat(model=router_name, messages=[{'role': 'user', 'content': prompt}])
        raw_output = response['message']['content'].strip().upper()
        category = "GENERAL" if "GENERAL" in raw_output else "CODE"
        print(f"[DEBUG] Router categorized as: {category}")
        selected = MODELS.get(category, MODELS["CODE"])
        if any(selected in n for n in available): return selected
        return MODELS["CODE"]
    except: return MODELS["CODE"]

def summarize_history(messages):
    """Uses the router model to compress the conversation history."""
    if len(messages) < 10: return messages
    print("[*] Compressing context...")
    # Keep the system prompt (0) and the last 4 messages
    to_summarize = messages[1:-4]
    summary_prompt = "Summarize the key progress and decisions made in the following interaction concisely:\n" + json.dumps(to_summarize)
    try:
        response = ollama.chat(model=MODELS["ROUTER"], messages=[{'role': 'user', 'content': summary_prompt}])
        summary = response['message']['content'].strip()
        new_history = [messages[0]] # System prompt
        new_history.append({'role': 'assistant', 'content': f"--- SUMMARY OF PREVIOUS STEPS ---\n{summary}"})
        new_history.extend(messages[-4:]) # Last few turns
        return new_history
    except: return messages # Fallback to original if summary fails

def list_files(dir_path='.'):
    try:
        if not dir_path or dir_path == '/path/to/directory': dir_path = '.'
        files = os.listdir(dir_path)
        return "\n".join(files) if files else "Directory is empty."
    except Exception as e: return f"Error: {str(e)}"

def read_file(file_path, start_line=None, end_line=None):
    try:
        with open(file_path, 'r') as f: lines = f.readlines()
        if len(lines) > 500 and (start_line is None and end_line is None):
            return f"Error: File is too large. Use start_line and end_line."
        start = (int(start_line) - 1) if start_line else 0
        end = int(end_line) if end_line else len(lines)
        return "".join(lines[start:end])
    except Exception as e: return f"Error: {str(e)}"

def write_file(file_path, content):
    try:
        with open(file_path, 'w') as f: f.write(content)
        return f"Successfully wrote to {file_path}"
    except Exception as e: return f"Error: {str(e)}"

def replace(file_path, old_string, new_string, allow_multiple=False):
    try:
        with open(file_path, 'r') as f: content = f.read()
        count = content.count(old_string)
        if count == 0: return f"Error: '{old_string}' not found."
        if count > 1 and not allow_multiple: return f"Error: Multiple occurrences."
        new_content = content.replace(old_string, new_string)
        with open(file_path, 'w') as f: f.write(new_content)
        return f"Successfully replaced {count} occurrence(s)."
    except Exception as e: return f"Error: {str(e)}"

def grep_search(pattern, include_pattern='*', dir_path='.'):
    results = []
    try:
        regex = re.compile(pattern, re.IGNORECASE)
        for root, dirs, files in os.walk(dir_path):
            for file in fnmatch.filter(files, include_pattern):
                full_path = os.path.join(root, file)
                try:
                    with open(full_path, 'r', errors='ignore') as f:
                        for i, line in enumerate(f, 1):
                            if regex.search(line):
                                results.append(f"{full_path}:{i}: {line.strip()}")
                except: continue
        return "\n".join(results[:50]) if results else "No matches found."
    except Exception as e: return f"Error: {str(e)}"

def run_shell_command(command, dir_path='.'):
    try:
        result = subprocess.run(command, shell=True, cwd=dir_path, capture_output=True, text=True, timeout=60)
        return f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}\nExit Code: {result.returncode}"
    except Exception as e: return f"Error: {str(e)}"

def ask_user(question):
    print(f"\n[?] Agent Question: {question}")
    return input("Your Response: ")

tools = [
    {'type': 'function', 'function': {'name': 'list_files', 'description': 'List files.', 'parameters': {'type': 'object', 'properties': {'dir_path': {'type': 'string'}}}}},
    {'type': 'function', 'function': {'name': 'read_file', 'description': 'Read file.', 'parameters': {'type': 'object', 'properties': {'file_path': {'type': 'string'}, 'start_line': {'type': 'integer'}, 'end_line': {'type': 'integer'}}, 'required': ['file_path']}}},
    {'type': 'function', 'function': {'name': 'write_file', 'description': 'Write file.', 'parameters': {'type': 'object', 'properties': {'file_path': {'type': 'string'}, 'content': {'type': 'string'}}, 'required': ['file_path', 'content']}}},
    {'type': 'function', 'function': {'name': 'replace', 'description': 'Surgical edit.', 'parameters': {'type': 'object', 'properties': {'file_path': {'type': 'string'}, 'old_string': {'type': 'string'}, 'new_string': {'type': 'string'}, 'allow_multiple': {'type': 'boolean'}}, 'required': ['file_path', 'old_string', 'new_string']}}},
    {'type': 'function', 'function': {'name': 'grep_search', 'description': 'Search files.', 'parameters': {'type': 'object', 'properties': {'pattern': {'type': 'string'}, 'include_pattern': {'type': 'string'}, 'dir_path': {'type': 'string'}}, 'required': ['pattern']}}},
    {'type': 'function', 'function': {'name': 'run_shell_command', 'description': 'Run shell.', 'parameters': {'type': 'object', 'properties': {'command': {'type': 'string'}, 'dir_path': {'type': 'string'}}, 'required': ['command']}}},
    {'type': 'function', 'function': {'name': 'ask_user', 'description': 'Ask user.', 'parameters': {'type': 'object', 'properties': {'question': {'type': 'string'}}, 'required': ['question']}}},
    {'type': 'function', 'function': {'name': 'save_memory', 'description': 'Save a fact or preference forever.', 'parameters': {'type': 'object', 'properties': {'fact': {'type': 'string'}}, 'required': ['fact']}}},
]

def parse_manual_tool_call(content):
    if not content: return None
    if "```json" in content: content = content.split("```json")[1].split("```")[0]
    elif "```" in content: content = content.split("```")[1].split("```")[0]
    try:
        start = content.find('{')
        end = content.rfind('}')
        if start != -1 and end != -1:
            data = json.loads(content[start:end+1])
            if 'name' in data and 'arguments' in data: return [{'function': data}]
            if 'tool' in data and 'parameters' in data: return [{'function': {'name': data['tool'], 'arguments': data['parameters']}}]
    except: pass
    return None

def run_agent():
    current_dir = os.getcwd()
    persistent_mem = load_memory()
    mem_str = "\n".join([f"- {m}" for m in persistent_mem]) if persistent_mem else "No persistent memories yet."
    
    system_prompt = (
        f"You are an expert AI software engineer. Current working directory: {current_dir}\n"
        f"PERSISTENT MEMORY (Facts to remember):\n{mem_str}\n\n"
        "RULES:\n"
        "1. For general chat/facts, answer DIRECTLY. For file/shell tasks, use tools.\n"
        "2. Do NOT be timid. If the user says 'delete x', just do it.\n"
        "3. Your anchor directory is the one listed above. Use '.' for current directory operations.\n"
        "4. Use save_memory for important facts you want to remember in future sessions."
    )
    
    messages = [{'role': 'system', 'content': system_prompt}]
    print(f"--- Ollama Agent Ready (Memory & Routing Enabled) ---")
    
    while True:
        try:
            user_input = input("\nYou: ").strip()
            if not user_input or user_input.lower() in ['exit', 'quit']: break
            messages.append({'role': 'user', 'content': user_input})
            
            active_model = route_request(user_input)
            if active_model != DEFAULT_MODEL: print(f"[*] Routing to: {active_model}")

            last_tool_call_content = None
            iterations = 0
            while iterations < 15:
                response = ollama.chat(model=active_model, messages=messages, tools=tools)
                msg = response.get('message', {})
                tool_calls = msg.get('tool_calls') or parse_manual_tool_call(msg.get('content', ''))

                if tool_calls:
                    iterations += 1
                    messages.append(msg)
                    for tool in tool_calls:
                        name = tool['function'].get('name')
                        args = tool['function'].get('arguments', {})
                        if not name: continue
                        
                        print(f"[*] Executing: {name}({json.dumps(args)})")
                        
                        if name in ['write_file', 'replace', 'run_shell_command']:
                            if input("Confirm? (y/n): ").lower() != 'y': result = "Error: Cancelled."
                            else: result = globals().get(name)(**args)
                        else: result = globals().get(name)(**args)
                        
                        print(f"[+] Result: {result}")
                        messages.append({'role': 'tool', 'content': str(result), 'name': name})
                    continue
                else:
                    if msg.get('content'): print(f"AI: {msg['content']}")
                    messages.append(msg)
                    break
            
            # Context Compression
            if len(messages) > 20:
                messages = summarize_history(messages)
                
        except KeyboardInterrupt: break
        except Exception as e: print(f"Error: {e}")

if __name__ == "__main__":
    run_agent()
