import re
import time
from bs4 import BeautifulSoup
from typing import List, Tuple, Optional
from models import ContactInfo
import logging
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Compiled regex patterns for efficiency
EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_PATTERN = re.compile(r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{2,4}[-.\s]?\d{2,4}(?:[-.\s]?\d{1,4})?')

# Common designation keywords
DESIGNATION_KEYWORDS = [
    'advocate', 'lawyer', 'attorney', 'counsel', 'solicitor', 'barrister',
    'ceo', 'cto', 'cfo', 'coo', 'director', 'manager', 'president', 'vice president',
    'vp', 'head', 'lead', 'senior', 'junior', 'associate', 'assistant', 'executive',
    'officer', 'coordinator', 'specialist', 'analyst', 'engineer', 'developer',
    'designer', 'consultant', 'advisor', 'founder', 'co-founder', 'partner',
    'professor', 'doctor', 'dr.', 'mr.', 'mrs.', 'ms.', 'chief', 'principal'
]


class WebScraper:
    def __init__(self):
        self.driver = None
    
    def _get_driver(self):
        """Create a headless Chrome driver with stealth settings"""
        if self.driver:
            return self.driver
        
        options = Options()
        options.add_argument('--headless=new')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        # Anti-detection settings
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option('excludeSwitches', ['enable-automation'])
        options.add_experimental_option('useAutomationExtension', False)
        
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=options)
        
        # Execute anti-detection JavaScript
        self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': '''
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
            '''
        })
        
        return self.driver
    
    def _close_driver(self):
        """Close the browser driver"""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None
    
    def fetch_page_with_js(self, url: str, wait_time: int = 3) -> Tuple[Optional[str], Optional[str]]:
        """Fetch page content after JavaScript execution"""
        try:
            driver = self._get_driver()
            driver.get(url)
            
            # Wait for page to load and JavaScript to execute
            time.sleep(wait_time)
            
            # Additional wait - look for emails to appear (they replace [email protected])
            # Wait up to 5 more seconds for emails to be revealed
            for _ in range(10):
                page_source = driver.page_source
                if '[email' not in page_source.lower() or EMAIL_PATTERN.search(page_source):
                    break
                time.sleep(0.5)
            
            # Scroll to load any lazy content
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)
            driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(0.5)
            
            # Get final page source with decoded emails
            html = driver.page_source
            
            return html, None
            
        except Exception as e:
            logger.error(f"Error fetching page: {e}")
            return None, f"Failed to fetch page: {str(e)}"
    
    def extract_emails(self, text: str) -> List[str]:
        """Extract all email addresses from text"""
        emails = EMAIL_PATTERN.findall(text)
        # Filter out common false positives and [email protected] placeholders
        filtered = [
            e for e in emails 
            if not e.endswith('.png') 
            and not e.endswith('.jpg')
            and 'protected' not in e.lower()
            and 'example.com' not in e.lower()
        ]
        return list(set(filtered))
    
    def extract_phones(self, text: str) -> List[str]:
        """Extract phone numbers from text"""
        phones = PHONE_PATTERN.findall(text)
        # Filter: must have at least 7 digits
        filtered = [p for p in phones if sum(c.isdigit() for c in p) >= 7]
        return list(set(filtered))
    
    def is_likely_name(self, text: str) -> bool:
        """Check if text is likely a person's name"""
        text = text.strip()
        if not text or len(text) < 2 or len(text) > 100:
            return False
        # Should have mostly letters and spaces
        if not re.match(r'^[A-Za-z\s\.\-\']+$', text):
            return False
        # Should have at least 2 parts (first and last name) or be reasonably long
        parts = text.split()
        if len(parts) < 2 and len(text) < 15:
            return False
        return True
    
    def is_likely_designation(self, text: str) -> bool:
        """Check if text is likely a job designation"""
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in DESIGNATION_KEYWORDS)
    
    def extract_contacts_from_cards(self, soup: BeautifulSoup) -> List[ContactInfo]:
        """Extract contacts from card-like structures (common on directory sites)"""
        contacts = []
        
        # Look for card containers - adjust selectors based on common patterns
        card_selectors = [
            'div[class*="card"]',
            'div[class*="member"]',
            'div[class*="profile"]',
            'div[class*="lawyer"]',
            'div[class*="advocate"]',
            'div[class*="attorney"]',
            'div[class*="item"]',
            'div[class*="listing"]',
            'article',
            'li[class*="member"]',
        ]
        
        cards = []
        for selector in card_selectors:
            try:
                found = soup.select(selector)
                if found:
                    cards.extend(found)
            except:
                pass
        
        # Also look for divs that contain both phone and email patterns
        if not cards:
            all_divs = soup.find_all('div')
            for div in all_divs:
                text = div.get_text()
                if '@' in text and any(c.isdigit() for c in text):
                    # This div likely contains contact info
                    cards.append(div)
        
        seen_emails = set()
        
        for card in cards:
            text = card.get_text(' ', strip=True)
            
            # Extract email
            emails = self.extract_emails(text)
            if not emails:
                # Try to find email in href
                email_links = card.find_all('a', href=re.compile(r'mailto:'))
                for link in email_links:
                    href = link.get('href', '')
                    if 'mailto:' in href:
                        email = href.replace('mailto:', '').split('?')[0]
                        if EMAIL_PATTERN.match(email):
                            emails.append(email)
            
            # Skip if no email found or already seen
            if not emails:
                continue
            
            email = emails[0]
            if email in seen_emails:
                continue
            seen_emails.add(email)
            
            contact = ContactInfo(email=email)
            
            # Extract phone - look for tel: links first
            phone_links = card.find_all('a', href=re.compile(r'tel:'))
            if phone_links:
                href = phone_links[0].get('href', '')
                contact.phone = href.replace('tel:', '').strip()
            else:
                phones = self.extract_phones(text)
                if phones:
                    contact.phone = phones[0]
            
            # Extract name - look in headings or strong tags
            name_found = False
            for tag in card.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'strong', 'b', 'a']):
                tag_text = tag.get_text(strip=True)
                # Skip if it contains email or phone
                if '@' in tag_text or any(c.isdigit() for c in tag_text[:5]):
                    continue
                if self.is_likely_name(tag_text):
                    contact.name = tag_text
                    name_found = True
                    break
            
            # If no name in headings, try to find from text before email
            if not name_found:
                lines = text.split('\n')
                for line in lines:
                    line = line.strip()
                    if self.is_likely_name(line) and '@' not in line:
                        contact.name = line
                        break
            
            # Extract designation
            for tag in card.find_all(['span', 'p', 'div', 'small']):
                tag_text = tag.get_text(strip=True)
                if len(tag_text) < 100 and self.is_likely_designation(tag_text):
                    # Clean up - remove "VERIFIED" or similar badges
                    if 'verified' not in tag_text.lower():
                        contact.designation = tag_text
                        break
            
            if contact.email:
                contacts.append(contact)
        
        return contacts
    
    def extract_contacts_from_table(self, soup: BeautifulSoup) -> List[ContactInfo]:
        """Extract contact info from HTML tables"""
        contacts = []
        tables = soup.find_all('table')
        
        for table in tables:
            rows = table.find_all('tr')
            headers = []
            
            for row in rows:
                cells = row.find_all(['td', 'th'])
                cell_texts = [cell.get_text(strip=True) for cell in cells]
                
                # Detect header row
                if row.find_all('th') or (not headers and len(cell_texts) >= 2):
                    lower_texts = [t.lower() for t in cell_texts]
                    if any(h in ' '.join(lower_texts) for h in ['name', 'email', 'phone', 'title', 'designation', 'position']):
                        headers = lower_texts
                        continue
                
                if not cell_texts or len(cell_texts) < 2:
                    continue
                
                contact = ContactInfo()
                row_text = ' '.join(cell_texts)
                
                # Extract email from row
                emails = self.extract_emails(row_text)
                if emails:
                    contact.email = emails[0]
                
                # Extract phone from row
                phones = self.extract_phones(row_text)
                if phones:
                    contact.phone = phones[0]
                
                # Try to find name and designation
                for i, cell_text in enumerate(cell_texts):
                    cell_text = cell_text.strip()
                    
                    if headers and i < len(headers):
                        header = headers[i]
                        if 'name' in header and self.is_likely_name(cell_text):
                            contact.name = cell_text
                        elif any(h in header for h in ['title', 'designation', 'position', 'role']):
                            contact.designation = cell_text
                    else:
                        if not contact.name and self.is_likely_name(cell_text):
                            contact.name = cell_text
                        elif not contact.designation and self.is_likely_designation(cell_text):
                            contact.designation = cell_text
                
                if contact.name or contact.email or contact.phone:
                    contacts.append(contact)
        
        return contacts
    
    def extract_all_emails_with_context(self, soup: BeautifulSoup) -> List[ContactInfo]:
        """Extract all emails and try to find associated info nearby"""
        contacts = []
        seen_emails = set()
        
        # Find all text nodes containing emails
        text = soup.get_text(' ', strip=True)
        all_emails = self.extract_emails(text)
        all_phones = self.extract_phones(text)
        
        for email in all_emails:
            if email in seen_emails:
                continue
            seen_emails.add(email)
            
            contact = ContactInfo(email=email)
            
            # Find element containing this email
            email_elements = soup.find_all(string=re.compile(re.escape(email)))
            for elem in email_elements:
                if elem.parent:
                    parent = elem.parent
                    # Go up a few levels to find card container
                    for _ in range(5):
                        if parent.parent:
                            parent = parent.parent
                            parent_text = parent.get_text(' ', strip=True)
                            
                            # Look for name
                            for tag in parent.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'strong', 'b']):
                                tag_text = tag.get_text(strip=True)
                                if self.is_likely_name(tag_text):
                                    contact.name = tag_text
                                    break
                            
                            # Look for phone
                            phones = self.extract_phones(parent_text)
                            if phones:
                                contact.phone = phones[0]
                            
                            if contact.name or contact.phone:
                                break
            
            contacts.append(contact)
        
        return contacts
    
    def scrape(self, url: str) -> Tuple[List[ContactInfo], Optional[str]]:
        """Main scraping method - uses browser to handle JavaScript"""
        try:
            logger.info(f"Fetching URL with JavaScript support: {url}")
            html, error = self.fetch_page_with_js(url)
            
            if error:
                return [], error
            
            soup = BeautifulSoup(html, 'lxml')
            
            # Remove script and style elements
            for element in soup(['script', 'style', 'noscript']):
                element.decompose()
            
            all_contacts = []
            
            # Strategy 1: Card-based extraction (most common for directory sites)
            card_contacts = self.extract_contacts_from_cards(soup)
            all_contacts.extend(card_contacts)
            logger.info(f"Found {len(card_contacts)} contacts from cards")
            
            # Strategy 2: Table extraction
            table_contacts = self.extract_contacts_from_table(soup)
            all_contacts.extend(table_contacts)
            logger.info(f"Found {len(table_contacts)} contacts from tables")
            
            # Strategy 3: Generic email extraction with context
            if len(all_contacts) < 5:
                generic_contacts = self.extract_all_emails_with_context(soup)
                all_contacts.extend(generic_contacts)
                logger.info(f"Found {len(generic_contacts)} contacts from generic extraction")
            
            # Deduplicate by email
            seen_emails = set()
            unique_contacts = []
            for contact in all_contacts:
                if contact.email:
                    if contact.email not in seen_emails:
                        seen_emails.add(contact.email)
                        unique_contacts.append(contact)
                else:
                    unique_contacts.append(contact)
            
            logger.info(f"Total unique contacts: {len(unique_contacts)}")
            return unique_contacts, None
            
        except Exception as e:
            logger.error(f"Scraping error: {e}")
            return [], str(e)
        finally:
            # Close driver after each scrape to free resources
            self._close_driver()


# Singleton instance
scraper = WebScraper()
