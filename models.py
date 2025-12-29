from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime


class ScrapeRequest(BaseModel):
    url: str


class ContactInfo(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    designation: Optional[str] = None


class ScrapeResult(BaseModel):
    url: str
    total_contacts: int
    contacts: List[ContactInfo]
    scraped_at: str
    success: bool
    message: str


class HistoryItem(BaseModel):
    id: str
    url: str
    total_contacts: int
    scraped_at: str
    csv_filename: Optional[str] = None


class ExportRequest(BaseModel):
    contacts: List[ContactInfo]
    url: str
