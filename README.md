# RevioRAG

Starter workspace for the YouTube video summarizer and transcript RAG project.

## Project layout

- `backend/app/`: FastAPI application and future backend services.
- `frontend/static/`: HTML, CSS, and browser JavaScript.
- `db/chroma/`: local ChromaDB persistence (created when the app indexes its first video; ignored by Git).
- `.env`: local Ollama/model settings. Keep this file private; `.env.example` is the shareable template with env examples also.

## Installations..
## 1. Install tools

Install Python 3.11 or newer and Visual Studio Code. In VS Code, install the Microsoft **Python** extension. Git is recommended so you can save milestones. This frontend uses plain files, so Node.js is not required.

Open this folder in VS Code, then choose **Terminal → New Terminal**. The commands below are for the default Windows PowerShell terminal.

## 2. Create and activate a virtual environment
```powershell
py -3 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

If PowerShell activation is blocked, open a new terminal and use Command Prompt with `.venv\Scripts\activate.bat`, or run the Python executable directly as `.\.venv\Scripts\python.exe`.

## 3. Install Python dependencies
With `.venv` active:

```powershell
python -m pip install "fastapi[standard]" chromadb sentence-transformers youtube-transcript-api python-dotenv openai
python -m pip freeze > requirements.txt
```

The first sentence-transformers model load downloads model files, so that first run needs an internet connection and may take a little longer. `youtube-transcript-api` works with a **video ID**, not a full URL; your code should validate the URL and extract its ID first.

## 4. Choose how to run the language model
### Recommended for no per-request charge: Ollama locally
Install Ollama for Windows from [ollama.com/download/windows](https://ollama.com/download/windows), then open a terminal and download a model, for example:

```powershell
ollama pull qwen3:8b
```

Ollama serves the model on your computer. The `openai` Python package above can call its OpenAI-compatible local endpoint; the model runs on your hardware, so response speed depends on your RAM/CPU/GPU. The model download uses disk space. Keep Ollama running while you use RevioRAG.

Use these settings in `.env`:

```dotenv
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
CHAT_MODEL=qwen3:8b
CHROMA_PATH=./data/chroma
```

The `ollama` value is a required placeholder for the client and is ignored by the local server. This route has no charge per URL/question; you provide the compute.

## 5. Add environment settings
For the recommended local Ollama setup, put placeholder values in `.env.example`:

```dotenv
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
CHAT_MODEL=qwen3:8b
CHROMA_PATH=./data/chroma
```

## Current milestone
The app serves the frontend, validates YouTube URLs, fetches timestamped English or Hindi captions, groups them into timestamped chunks, creates local embeddings, saves them in ChromaDB, generates a summary and timestamped topics, and answers questions with retrieved transcript passages using the local Ollama model. Transcript data and summaries are cached by video ID in `db/cache/`, so repeat visits reuse the saved index and summary.

After installing Python and the listed packages, run from this project folder:

```powershell
python -m uvicorn app.main:app --reload --app-dir backend
```

Open `http://127.0.0.1:8000` in your browser. The API docs are at `http://127.0.0.1:8000/docs`.

## limitations for now

it works well with videos with english or hindi captions but wont work if theres no captions to video..

## future improvements
 
will add the feature where it listens to the video and then generates transcripts just by listening. 
