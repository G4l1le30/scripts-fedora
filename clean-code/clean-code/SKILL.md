---
name: clean-code
description: Ensures all code blocks are provided without line numbers or prefixes. Automatically copies the generated code to the user's macOS system clipboard (and Raycast) using pbcopy.
---

# Clean Code Guidelines

To ensure the user can get code without line numbers or indentation errors:

1. **Auto-Copy to Clipboard**: Whenever providing code or configuration, the agent MUST run a shell command to copy the raw text to the system clipboard:
   `printf 'RAW_CODE' | pbcopy`
2. **Flush Left**: Ensure the code inside the `printf` string is correctly indented (4 spaces for Python) but starts flush-left.
3. **Notify User**: Inform the user that the code has been copied to their clipboard and is ready to paste.
4. **No Backticks**: If the viewer adds line numbers to code blocks, still provide the text in the response body as raw text for visual reference, but the "Master" version is the one sent to the clipboard.
