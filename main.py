from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import create_engine, Column, Integer, String, DateTime, func
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import IntegrityError
from fastapi.responses import HTMLResponse
import random
import string
import logging
from logging.handlers import RotatingFileHandler
import os
from urllib.parse import urlparse

logger = logging.getLogger("shortener")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = RotatingFileHandler("logs.log", maxBytes=10*1024*1024, backupCount=3)
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)


DATABASE_URL = "sqlite:///./shortener.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class URL(Base):
    __tablename__ = "urls"

    id = Column(Integer, primary_key=True, index=True)
    original_url = Column(String(2048), nullable=False)
    short_key = Column(String(10), unique=True, index=True)
    created_at = Column(DateTime, default=func.now())
    clicks = Column(Integer, default=0)

Base.metadata.create_all(bind=engine)


app = FastAPI(title="URL Shortener")

templates = Jinja2Templates(directory="templates")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def is_valid_url(url: str) -> bool:
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def generate_short_key(length: int = 6) -> str:
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/shorten", response_class=HTMLResponse)
def create_short_url_form(
    request: Request,
    original_url: str = Form(...),
    custom_key: str = Form(None),
    db: Session = Depends(get_db)
):
    if not is_valid_url(original_url):
        return templates.TemplateResponse(
            "index.html",
            {"request": request, "error": "Неверный URL. Укажите, например: https://example.com"},
            status_code=400
        )

    short_key = custom_key.strip() if custom_key else None

    if short_key:
        if len(short_key) < 3 or len(short_key) > 10:
            return templates.TemplateResponse(
                "index.html",
                {"request": request, "error": "Ключ должен быть от 3 до 10 символов"},
                status_code=400
            )
        if db.query(URL).filter(URL.short_key == short_key).first():
            return templates.TemplateResponse(
                "index.html",
                {"request": request, "error": "Этот ключ уже занят. Попробуйте другой."},
                status_code=400
            )
    else:
        short_key = generate_short_key()
        while db.query(URL).filter(URL.short_key == short_key).first():
            short_key = generate_short_key()

    db_url = URL(
        original_url=original_url,
        short_key=short_key
    )
    try:
        db.add(db_url)
        db.commit()
        db.refresh(db_url)
        logger.info(f"Created short URL: {short_key} -> {original_url}")
    except IntegrityError:
        db.rollback()
        return templates.TemplateResponse(
            "index.html",
            {"request": request, "error": "Произошла ошибка. Попробуйте ещё раз."},
            status_code=500
        )

    short_url = f"http://127.0.0.1:8000/{short_key}"

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "short_url": short_url,
            "original_url": original_url,
            "clicks": db_url.clicks
        }
    )


@app.get("/{short_key}", response_class=RedirectResponse)
def redirect_to_url(short_key: str, db: Session = Depends(get_db)):
    db_url = db.query(URL).filter(URL.short_key == short_key).first()
    if not db_url:
        logger.warning(f"Short key not found: {short_key}")
        raise HTTPException(status_code=404, detail="Ссылка не найдена")

    db_url.clicks += 1
    db.commit()
    db.refresh(db_url)

    logger.info(f"Redirect: {short_key} -> {db_url.original_url} (clicks: {db_url.clicks})")
    return RedirectResponse(db_url.original_url, status_code=302)

from fastapi.responses import JSONResponse

@app.get("/api/stats/{short_key}")
def get_stats(short_key: str, db: Session = Depends(get_db)):
    db_url = db.query(URL).filter(URL.short_key == short_key).first()
    if not db_url:
        raise HTTPException(status_code=404, detail="Ссылка не найдена")
    return JSONResponse({"clicks": db_url.clicks})

if __name__ == "__main__":
    import uvicorn
    logger.info("Server started")
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)