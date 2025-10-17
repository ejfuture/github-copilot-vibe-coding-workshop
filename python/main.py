import os
import sqlite3
from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.openapi.docs import get_swagger_ui_html
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import yaml

DB_PATH = os.path.join(os.path.dirname(__file__), "sns_api.db")
OPENAPI_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "openapi.yaml")

app = FastAPI()

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Posts table
    c.execute("""
    CREATE TABLE IF NOT EXISTS posts (
        id TEXT PRIMARY KEY,
        username TEXT NOT NULL,
        content TEXT NOT NULL,
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL,
        likes INTEGER NOT NULL DEFAULT 0,
        comments INTEGER NOT NULL DEFAULT 0
    )
    """)
    # Comments table
    c.execute("""
    CREATE TABLE IF NOT EXISTS comments (
        id TEXT PRIMARY KEY,
        postId TEXT NOT NULL,
        username TEXT NOT NULL,
        content TEXT NOT NULL,
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL
    )
    """)
    # Likes table
    c.execute("""
    CREATE TABLE IF NOT EXISTS likes (
        postId TEXT NOT NULL,
        username TEXT NOT NULL,
        PRIMARY KEY (postId, username)
    )
    """)
    conn.commit()
    conn.close()

@app.on_event("startup")
def startup_event():
    init_db()

# Serve Swagger UI at root
@app.get("/", include_in_schema=False)
def swagger_ui():
    return get_swagger_ui_html(openapi_url="/openapi.yaml", title="Simple Social Media Application API")

# Serve OpenAPI YAML at /openapi.yaml
@app.get("/openapi.yaml", include_in_schema=False)
def serve_openapi_yaml():
    return FileResponse(OPENAPI_PATH, media_type="application/x-yaml")


# Pydantic models matching openapi.yaml
class Post(BaseModel):
    id: str
    username: str
    content: str
    createdAt: str
    updatedAt: str
    likes: int
    comments: int

class PostCreate(BaseModel):
    username: str
    content: str

class PostUpdate(BaseModel):
    username: str
    content: str

class Comment(BaseModel):
    id: str
    postId: str
    username: str
    content: str
    createdAt: str
    updatedAt: str

class CommentCreate(BaseModel):
    username: str
    content: str

class CommentUpdate(BaseModel):
    username: str
    content: str

class LikeCreate(BaseModel):
    username: str

class LikeDelete(BaseModel):
    username: str

# Utility functions
def dict_factory(cursor, row):
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}

# --- Post Endpoints ---
@app.get("/posts", response_model=List[Post])
def list_posts():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = dict_factory
    c = conn.cursor()
    c.execute("SELECT * FROM posts")
    posts = c.fetchall()
    conn.close()
    return posts

@app.post("/posts", response_model=Post, status_code=status.HTTP_201_CREATED)
def create_post(post: PostCreate):
    import uuid
    now = datetime.utcnow().isoformat()
    post_id = str(uuid.uuid4())
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO posts (id, username, content, createdAt, updatedAt, likes, comments) VALUES (?, ?, ?, ?, ?, 0, 0)",
              (post_id, post.username, post.content, now, now))
    conn.commit()
    c.execute("SELECT * FROM posts WHERE id=?", (post_id,))
    result = c.fetchone()
    conn.close()
    return result

@app.get("/posts/{postId}", response_model=Post)
def get_post(postId: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = dict_factory
    c = conn.cursor()
    c.execute("SELECT * FROM posts WHERE id=?", (postId,))
    post = c.fetchone()
    conn.close()
    if not post:
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    return post

@app.patch("/posts/{postId}", response_model=Post)
def update_post(postId: str, post: PostUpdate):
    now = datetime.utcnow().isoformat()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE posts SET username=?, content=?, updatedAt=? WHERE id=?",
              (post.username, post.content, now, postId))
    conn.commit()
    c.execute("SELECT * FROM posts WHERE id=?", (postId,))
    result = c.fetchone()
    conn.close()
    if not result:
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    return result

@app.delete("/posts/{postId}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(postId: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM posts WHERE id=?", (postId,))
    conn.commit()
    conn.close()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

# --- Comment Endpoints ---
@app.get("/posts/{postId}/comments", response_model=List[Comment])
def list_comments(postId: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = dict_factory
    c = conn.cursor()
    c.execute("SELECT * FROM comments WHERE postId=?", (postId,))
    comments = c.fetchall()
    conn.close()
    return comments

@app.post("/posts/{postId}/comments", response_model=Comment, status_code=status.HTTP_201_CREATED)
def create_comment(postId: str, comment: CommentCreate):
    import uuid
    now = datetime.utcnow().isoformat()
    comment_id = str(uuid.uuid4())
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO comments (id, postId, username, content, createdAt, updatedAt) VALUES (?, ?, ?, ?, ?, ?)",
              (comment_id, postId, comment.username, comment.content, now, now))
    c.execute("UPDATE posts SET comments = comments + 1 WHERE id=?", (postId,))
    conn.commit()
    c.execute("SELECT * FROM comments WHERE id=?", (comment_id,))
    result = c.fetchone()
    conn.close()
    return result

@app.get("/posts/{postId}/comments/{commentId}", response_model=Comment)
def get_comment(postId: str, commentId: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = dict_factory
    c = conn.cursor()
    c.execute("SELECT * FROM comments WHERE id=? AND postId=?", (commentId, postId))
    comment = c.fetchone()
    conn.close()
    if not comment:
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    return comment

@app.patch("/posts/{postId}/comments/{commentId}", response_model=Comment)
def update_comment(postId: str, commentId: str, comment: CommentUpdate):
    now = datetime.utcnow().isoformat()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE comments SET username=?, content=?, updatedAt=? WHERE id=? AND postId=?",
              (comment.username, comment.content, now, commentId, postId))
    conn.commit()
    c.execute("SELECT * FROM comments WHERE id=? AND postId=?", (commentId, postId))
    result = c.fetchone()
    conn.close()
    if not result:
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    return result

@app.delete("/posts/{postId}/comments/{commentId}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(postId: str, commentId: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM comments WHERE id=? AND postId=?", (commentId, postId))
    c.execute("UPDATE posts SET comments = comments - 1 WHERE id=?", (postId,))
    conn.commit()
    conn.close()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

# --- Like Endpoints ---
@app.post("/posts/{postId}/likes", status_code=status.HTTP_201_CREATED)
def like_post(postId: str, like: LikeCreate):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Check if post exists
    c.execute("SELECT id FROM posts WHERE id=?", (postId,))
    if not c.fetchone():
        conn.close()
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    # Add like
    try:
        c.execute("INSERT INTO likes (postId, username) VALUES (?, ?)", (postId, like.username))
        c.execute("UPDATE posts SET likes = likes + 1 WHERE id=?", (postId,))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return Response(status_code=status.HTTP_400_BAD_REQUEST)
    conn.close()
    return Response(status_code=status.HTTP_201_CREATED)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
@app.delete("/posts/{postId}/likes", status_code=status.HTTP_204_NO_CONTENT)
def unlike_post(postId: str, like: LikeDelete):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Check if post exists
    c.execute("SELECT id FROM posts WHERE id=?", (postId,))
    if not c.fetchone():
        conn.close()
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    # Remove like
    c.execute("DELETE FROM likes WHERE postId=? AND username=?", (postId, like.username))
    c.execute("UPDATE posts SET likes = likes - 1 WHERE id=? AND likes > 0", (postId,))
    conn.commit()
    conn.close()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
