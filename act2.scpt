tell application "Microsoft Word"
	set out to ""
	repeat with w in windows
		set out to out & "WIN: " & (name of w) & linefeed
	end repeat
	repeat with d in documents
		set out to out & "DOC: " & (name of d) & linefeed
	end repeat
	return out
end tell
