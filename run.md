# Terminal 1 — Backend
cd "D:\Nexus multi tenant project management\NEXUS\backend"
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# Terminal 2 — Frontend
cd "D:\Nexus multi tenant project management\NEXUS\frontend"
npm run dev