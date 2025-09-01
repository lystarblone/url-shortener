from pydantic import BaseModel

class URLBase(BaseModel):
    original_url: str

class URLCreate(URLBase):
    pass

class URLResponse(URLBase):
    short_key: str
    short_url: str
    clicks: int

    class Config:
        orm_mode = True