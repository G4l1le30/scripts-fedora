tell application "iTerm"
	activate
	create window with default profile command "zsh /Users/mac/scripts/run_tcc.command > /Users/mac/scripts/ran.log 2>&1"
end tell
