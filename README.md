# DocMind – Document Q&A Chatbot (RAG)

Upload PDF, DOCX or TXT files and ask questions. Answers come with the source file and page.

**Stack:** Python, Flask, SQLAlchemy (SQLite or MySQL), Google Gemini API, NumPy, HTML, CSS, JavaScript

## Run it
1. Install Python 3.10 or newer.
2. Open a terminal in this folder:
   ```
   python -m venv venv
   venv\Scripts\activate          # Windows
   source venv/bin/activate       # Mac / Linux
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and add your key from https://aistudio.google.com/apikey
4. `python app.py`, then open http://127.0.0.1:5000

### MySQL (optional)
Run `CREATE DATABASE docmind CHARACTER SET utf8mb4;` and set `DATABASE_URL` in `.env`.

## How it works
1. Text is extracted page by page.
2. It is split into 900-character chunks with a 150-character overlap.
3. Each chunk becomes an embedding (a list of numbers that captures meaning).
4. Your question is embedded too; cosine similarity picks the 5 closest chunks.
5. The model answers using only those chunks and cites them.

## Tests
`python -m unittest discover tests`

## Deploy (for example on Render)
- Build: `pip install -r requirements.txt`
- Start: `gunicorn "app:create_app()" --timeout 120`
- Set `GEMINI_API_KEY`, `SECRET_KEY` and `DATABASE_URL` as environment variables.
  Without a hosted database, SQLite data may be lost on restart.

## Limits
- Scanned (image-only) PDFs are not supported.
- Search compares every chunk in memory: fine for small collections; use a vector database for large ones.
- Document text is sent to Google's API. Do not upload confidential files.

## Interview questions to prepare
- **Why RAG instead of sending the whole file?** Lower cost, and only relevant text reaches the model.
- **Why overlap chunks?** So a sentence cut at a boundary is still found.
- **What is cosine similarity?** A measure of how closely two vectors point in the same direction.
- **How do you reduce wrong answers?** Answer only from excerpts, cite them, admit when not found. This lowers errors but does not remove them.
- **How is data kept private?** Hashed passwords, CSRF tokens, and every query filtered by user.
- **What would you improve?** OCR, a vector database, streaming answers, rate limiting.
