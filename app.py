import os
import secrets
from datetime import datetime, timezone
from functools import wraps

import numpy as np
from dotenv import load_dotenv
from flask import Flask, abort, g, jsonify, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

import rag

load_dotenv()
db = SQLAlchemy()


def now():
    return datetime.now(timezone.utc)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    documents = db.relationship("Document", cascade="all, delete-orphan")
    messages = db.relationship("Message", cascade="all, delete-orphan")


class Document(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    pages = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=now)
    chunks = db.relationship("Chunk", cascade="all, delete-orphan", backref="document")


class Chunk(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("document.id"), nullable=False, index=True)
    page = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    embedding = db.Column(db.LargeBinary, nullable=False)


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    role = db.Column(db.String(10), nullable=False)
    content = db.Column(db.Text, nullable=False)
    sources = db.Column(db.JSON, default=list)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            if request.path.startswith("/api/"):
                return jsonify(error="Please log in again."), 401
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def create_app(config=None):
    # Vercel only allows writing to /tmp.
    on_vercel = bool(os.getenv("VERCEL"))
    app = Flask(__name__, instance_path="/tmp/instance" if on_vercel else None)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL") or "sqlite:///docmind.db",
        MAX_CONTENT_LENGTH=10 * 1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    app.config.update(config or {})
    db.init_app(app)
    with app.app_context():
        db.create_all()

    @app.before_request
    def load_user():
        uid = session.get("user_id")
        g.user = db.session.get(User, uid) if uid else None
        session.setdefault("csrf", secrets.token_hex(16))
        if request.method in ("POST", "DELETE"):
            sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf")
            if sent != session["csrf"]:
                abort(400, "Your session expired. Refresh the page.")

    @app.errorhandler(rag.AIError)
    def ai_error(exc):
        return jsonify(error=str(exc)), 400

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="File is too large. The limit is 10 MB."), 413

    def sign_in(user):
        session.clear()
        session["user_id"] = user.id
        return redirect(url_for("home"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        error = None
        if request.method == "POST":
            name = request.form.get("name", "").strip()[:80]
            email = request.form.get("email", "").strip().lower()[:160]
            password = request.form.get("password", "")
            if not name or "@" not in email or len(password) < 8:
                error = "Enter your name, a valid email and a password of 8+ characters."
            elif User.query.filter_by(email=email).first():
                error = "That email is already registered."
            else:
                user = User(name=name, email=email, password_hash=generate_password_hash(password))
                db.session.add(user)
                db.session.commit()
                return sign_in(user)
        return render_template("auth.html", mode="register", error=error)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            user = User.query.filter_by(email=request.form.get("email", "").strip().lower()).first()
            if user and check_password_hash(user.password_hash, request.form.get("password", "")):
                return sign_in(user)
            error = "Wrong email or password."
        return render_template("auth.html", mode="login", error=error)

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/")
    @login_required
    def home():
        return render_template("chat.html", user=g.user)

    def doc_json(d):
        return {"id": d.id, "name": d.name, "pages": d.pages}

    @app.get("/api/state")
    @login_required
    def state():
        docs = Document.query.filter_by(user_id=g.user.id).order_by(Document.id.desc()).all()
        msgs = Message.query.filter_by(user_id=g.user.id).order_by(Message.id).all()
        return jsonify(
            documents=[doc_json(d) for d in docs],
            messages=[{"role": m.role, "content": m.content, "sources": m.sources} for m in msgs],
        )

    @app.post("/api/documents")
    @login_required
    def upload():
        file = request.files.get("file")
        if not file or not file.filename:
            return jsonify(error="Choose a file to upload."), 400
        name = os.path.basename(file.filename)[-200:]
        pages = rag.extract_pages(name, file.read())
        if not pages:
            return jsonify(error="No text found. Scanned image PDFs are not supported."), 400
        chunks = rag.split_chunks(pages)
        if len(chunks) > rag.MAX_CHUNKS:
            return jsonify(error="Document is too long. Try a file under about 80 pages."), 400
        vectors = rag.embed([text for _, text in chunks], "RETRIEVAL_DOCUMENT")
        doc = Document(user_id=g.user.id, name=name, pages=len(pages))
        for (page, text), vector in zip(chunks, vectors):
            doc.chunks.append(Chunk(page=page, text=text, embedding=vector.tobytes()))
        db.session.add(doc)
        db.session.commit()
        return jsonify(doc_json(doc)), 201

    @app.delete("/api/documents/<int:doc_id>")
    @login_required
    def delete_document(doc_id):
        doc = Document.query.filter_by(id=doc_id, user_id=g.user.id).first_or_404()
        db.session.delete(doc)
        db.session.commit()
        return "", 204

    @app.post("/api/ask")
    @login_required
    def ask():
        data = request.get_json(silent=True) or {}
        question = str(data.get("question", "")).strip()[:1000]
        if not question:
            return jsonify(error="Type a question first."), 400
        query = Chunk.query.join(Document).filter(Document.user_id == g.user.id)
        if data.get("document_id"):
            query = query.filter(Document.id == data["document_id"])
        chunks = query.all()
        if not chunks:
            return jsonify(error="Upload a document first."), 400

        matrix = np.stack([np.frombuffer(c.embedding, dtype=np.float32) for c in chunks])
        query_vector = rag.embed([question], "RETRIEVAL_QUERY")[0]
        sources = [
            {"document": chunks[i].document.name, "page": chunks[i].page,
             "text": chunks[i].text, "score": round(score, 3)}
            for i, score in rag.top_matches(query_vector, matrix)
        ]
        recent = Message.query.filter_by(user_id=g.user.id).order_by(Message.id.desc()).limit(6).all()
        history = [{"role": m.role, "content": m.content} for m in reversed(recent)]
        answer = rag.generate_answer(question, sources, history)

        db.session.add(Message(user_id=g.user.id, role="user", content=question))
        db.session.add(Message(user_id=g.user.id, role="assistant", content=answer, sources=sources))
        db.session.commit()
        return jsonify(answer=answer, sources=sources)

    @app.delete("/api/messages")
    @login_required
    def clear_messages():
        Message.query.filter_by(user_id=g.user.id).delete()
        db.session.commit()
        return "", 204

    return app


app = create_app()  # Vercel looks for this top-level "app"

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
