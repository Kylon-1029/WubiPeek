Option Explicit

Dim shell, fso, scriptDir, pythonw, scriptPath
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Python\pythoncore-3.14-64\pythonw.exe"
If Not fso.FileExists(pythonw) Then
  pythonw = "pythonw.exe"
End If

scriptPath = fso.BuildPath(scriptDir, "pyside_app.py")
shell.Run """" & pythonw & """ """ & scriptPath & """", 1, False
