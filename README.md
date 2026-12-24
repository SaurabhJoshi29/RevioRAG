# RevioRAG

Starter workspace for the YouTube video summarizer and transcript RAG project.

## Project layout

- `backend/app/`: FastAPI application and future backend services.
- `frontend/static/`: HTML, CSS, and browser JavaScript.
- `db/chroma/`: local ChromaDB persistence (created when the app indexes its first video; ignored by Git).
- `.env`: local Ollama/model settings. Keep this file private; `.env.example` is the shareable template with env examples also.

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
