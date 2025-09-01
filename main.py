from fastapi import FastAPI, HTTPException, Request, Depends, Form
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
import random
import string
from database import SessionLocal, Base, engine
from models import URL
from schemas import URLCreate, URLResponse

Base.metadata.create_all(bind=engine)

app = FastAPI(title="URL Shortener")
templates = Jinja2Templates(directory="templates")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def generate_short_key(length: int = 6) -> str:
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))

def is_valid_url(url: str) -> bool:
    from urllib.parse import urlparse
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except:
        return False

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/shorten", response_model=URLResponse)
def create_short_url(url: URLCreate, db: Session = Depends(get_db)):
    if not is_valid_url(url.original_url):
        raise HTTPException(status_code=400, detail="Invalid URL")

    short_key = generate_short_key()
    while db.query(URL).filter(URL.short_key == short_key).first():
        short_key = generate_short_key()

    db_url = URL(
        original_url=url.original_url,
        short_key=short_key
    )
    db.add(db_url)
    db.commit()
    db.refresh(db_url)

    return {
        "original_url": db_url.original_url,
        "short_key": db_url.short_key,
        "short_url": f"http://127.0.0.1:8000/{short_key}",
        "clicks": db_url.clicks
    }

@app.get("/{short_key}", response_class=RedirectResponse)
def redirect_to_url(short_key: str, db: Session = Depends(get_db)):
    db_url = db.query(URL).filter(URL.short_key == short_key).first()
    if not db_url:
        raise HTTPException(status_code=404, detail="URL not found")
    
    db_url.clicks += 1
    db.commit()
    return RedirectResponse(db_url.original_url, status_code=302)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)