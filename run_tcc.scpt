tell application "iTerm"
	activate
	create window with default profile
	tell current session of current window
		write text "zsh /Users/mac/scripts/run_tcc.command"
	end tell
end tell
