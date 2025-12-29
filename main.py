from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import uuid
import os

from models import ScrapeRequest, ScrapeResult, ExportRequest, HistoryItem
from scraper import scraper
from csv_handler import generate_csv, get_csv_filepath, list_exports

app = FastAPI(title="Web Scraper API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory history storage
scrape_history: list[HistoryItem] = []

# Ensure static directory exists
os.makedirs("static", exist_ok=True)
os.makedirs("exports", exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main HTML page"""
    return FileResponse("static/index.html")


@app.post("/api/scrape", response_model=ScrapeResult)
async def scrape_url(request: ScrapeRequest):
    """Scrape contacts from the provided URL"""
    url = request.url.strip()
    
    if not url:
        raise HTTPException(status_code=400, detail="URL is required")
    
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    
    # Perform scraping
    contacts, error = scraper.scrape(url)
    
    scraped_at = datetime.now().isoformat()
    
    if error:
        return ScrapeResult(
            url=url,
            total_contacts=0,
            contacts=[],
            scraped_at=scraped_at,
            success=False,
            message=error
        )
    
    # Add to history
    history_item = HistoryItem(
        id=str(uuid.uuid4()),
        url=url,
        total_contacts=len(contacts),
        scraped_at=scraped_at
    )
    scrape_history.insert(0, history_item)
    
    # Keep only last 50 items
    if len(scrape_history) > 50:
        scrape_history.pop()
    
    return ScrapeResult(
        url=url,
        total_contacts=len(contacts),
        contacts=contacts,
        scraped_at=scraped_at,
        success=True,
        message=f"Successfully scraped {len(contacts)} contacts"
    )


@app.post("/api/export")
async def export_csv(request: ExportRequest):
    """Export contacts to CSV file"""
    if not request.contacts:
        raise HTTPException(status_code=400, detail="No contacts to export")
    
    filename = generate_csv(request.contacts, request.url)
    
    return {"filename": filename, "download_url": f"/api/download/{filename}"}


@app.get("/api/download/{filename}")
async def download_csv(filename: str):
    """Download a CSV file"""
    filepath = get_csv_filepath(filename)
    
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        filepath,
        media_type="text/csv",
        filename=filename
    )


@app.get("/api/history")
async def get_history():
    """Get scraping history"""
    return {"history": scrape_history}


@app.get("/api/exports")
async def get_exports():
    """Get list of exported CSV files"""
    return {"exports": list_exports()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
