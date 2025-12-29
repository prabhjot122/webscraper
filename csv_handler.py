import csv
import os
from datetime import datetime
from typing import List
from models import ContactInfo
import uuid


EXPORTS_DIR = "exports"


def ensure_exports_dir():
    """Ensure exports directory exists"""
    if not os.path.exists(EXPORTS_DIR):
        os.makedirs(EXPORTS_DIR)


def generate_csv(contacts: List[ContactInfo], url: str) -> str:
    """Generate CSV file from contacts and return filename"""
    ensure_exports_dir()
    
    # Generate unique filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"contacts_{timestamp}_{uuid.uuid4().hex[:8]}.csv"
    filepath = os.path.join(EXPORTS_DIR, filename)
    
    with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['Name', 'Email', 'Phone', 'Designation']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        writer.writeheader()
        for contact in contacts:
            writer.writerow({
                'Name': contact.name or '',
                'Email': contact.email or '',
                'Phone': contact.phone or '',
                'Designation': contact.designation or ''
            })
    
    return filename


def get_csv_filepath(filename: str) -> str:
    """Get full filepath for a CSV file"""
    return os.path.join(EXPORTS_DIR, filename)


def list_exports() -> List[dict]:
    """List all exported CSV files"""
    ensure_exports_dir()
    
    files = []
    for filename in os.listdir(EXPORTS_DIR):
        if filename.endswith('.csv'):
            filepath = os.path.join(EXPORTS_DIR, filename)
            stat = os.stat(filepath)
            files.append({
                'filename': filename,
                'size': stat.st_size,
                'created': datetime.fromtimestamp(stat.st_ctime).isoformat()
            })
    
    return sorted(files, key=lambda x: x['created'], reverse=True)
