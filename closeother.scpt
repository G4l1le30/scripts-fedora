tell application "Microsoft Word"
	try
		close document "Revisi 20261106 Skripsi_Joshua_Washington_Hutasoit.docx" saving no
		return "closed"
	on error errMsg
		return "ERR: " & errMsg
	end try
end tell
