# DocMind – AI Document Q&A Chatbot (RAG)

Ask questions about your own documents and get answers with the source file and page number.

DocMind is a Flask web app that uses Retrieval-Augmented Generation (RAG): it finds the most relevant passages in your files and asks Google's Gemini model to answer using those passages.

## Features

- Upload **PDF, DOCX and TXT** files (up to 10 MB)
- Ask questions about one document or all of them
- View the **source passages** and page numbers used for each answer
- User registration and login, with chat history saved per user
- Delete documents and clear chat
- Layout that adapts to phones, with light and dark themes

## Languages used

| Language | Used for |
|---|---|
| **Python** | Backend, AI (RAG) pipeline and tests |
| **JavaScript** | Chat interface, file upload and API requests |
| **HTML** (Jinja templates) | Page structure |
| **CSS** | Styling, responsive layout, light and dark themes |
| **SQL** | Database storage, generated through SQLAlchemy |

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, Flask, Flask-SQLAlchemy |
| AI | Google Gemini API (chat and embeddings) |
| Search | Cosine similarity with NumPy |
| Database | SQLite (default) or MySQL |
| File reading | pypdf, python-docx |
| Frontend | HTML, CSS, JavaScript |

## How it works

```
Upload -> Extract text -> Split into chunks -> Create embeddings -> Store in database

Question -> Create embedding -> Find 5 closest chunks -> Gemini answers -> Show sources
```

Chunks are up to 900 characters with a 150-character overlap, so text cut at a boundary is not lost.

## Getting started

### Requirements

- Python 3.10 or newer
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)

### Installation

```bash
git clone https://github.com/Keerthi9092/AI-Document-Q-A-Chatbot.git
cd AI-Document-Q-A-Chatbot
python -m venv venv
```

Activate the virtual environment:

```bash
venv\Scripts\activate        # Windows
source venv/bin/activate     # macOS / Linux
```

Install the packages:

```bash
pip install -r requirements.txt
```

### Configuration

Create your `.env` file from the example:

```bash
copy .env.example .env       # Windows
cp .env.example .env         # macOS / Linux
```

Then edit `.env`:

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Your Gemini API key (required) |
| `SECRET_KEY` | A long random string that protects login sessions |
| `CHAT_MODEL` | Model that writes the answers |
| `EMBED_MODEL` | Model that creates embeddings |
| `DATABASE_URL` | Optional, for MySQL |

**Never commit `.env` to Git.**

To use MySQL, create the database with `CREATE DATABASE docmind CHARACTER SET utf8mb4;` and set:

```
DATABASE_URL=mysql+pymysql://USER:PASSWORD@localhost/docmind
```

### Run

```bash
python app.py
```

Open http://127.0.0.1:5000, create an account and upload a document.

## Project structure

```
├── app.py              # Routes, database models, authentication
├── rag.py              # Text extraction, chunking, embeddings, answers
├── templates/          # HTML pages
├── static/             # CSS and JavaScript
├── tests/              # Automated tests
├── requirements.txt
└── .env.example
```

## Tests

```bash
python -m unittest discover tests
```

The tests replace the Gemini calls with stand-ins, so they need no API key.

## Security

- Passwords are stored as hashes
- CSRF tokens protect forms and requests
- Each user can access only their own documents and chats
- The API key is read from environment variables

## Limitations

- Scanned (image-only) PDFs are not supported
- Search compares every chunk in memory, which suits small collections
- Document text is sent to Google's API, so do not upload confidential files
- AI answers can be wrong; check them against the sources

## Future improvements

- OCR for scanned PDFs
- Vector database for larger collections
- Streaming answers
- Rate limiting

## Author

**Naga Keerthi** – [GitHub](https://github.com/Keerthi9092)
