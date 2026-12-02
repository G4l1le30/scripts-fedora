tell application "Microsoft Word"
	set n1 to name of active document
	try
		set theDoc to document "Revisi 20261106 Skripsi_Joshua_Washington_Hutasoit_rujukan (3).docx"
		set active document to theDoc
		set n2 to name of active document
	on error errMsg
		set n2 to "ERR: " & errMsg
	end try
	return n1 & " => " & n2
end tell
