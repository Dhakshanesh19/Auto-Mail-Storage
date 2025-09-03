# advanced_main.py - Enhanced email fetcher with images, attachments, and rich content

import imaplib
import email
from email.header import decode_header
import os
import re
import asyncio
import socket
import base64
import mimetypes
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import logging
from bs4 import BeautifulSoup
import nltk
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
import pickle
import hashlib
import json

from fastapi import FastAPI, HTTPException, BackgroundTasks
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, EmailStr
from dotenv import load_dotenv
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Download required NLTK data
try:
    nltk.data.find('tokenizers/punkt')
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('punkt')
    nltk.download('stopwords')

from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize

app = FastAPI(title="Advanced Email Fetcher with Rich Content", version="3.0.0")

# MongoDB Configuration
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "emaildb")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "emails")
ATTACHMENTS_COLLECTION = os.getenv("ATTACHMENTS_COLLECTION", "attachments")

# Email Configuration
IMAP_SERVER = os.getenv("IMAP_SERVER", "imap.gmail.com")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")

# Advanced Configuration
MAX_CONTENT_SIZE = int(os.getenv("MAX_CONTENT_SIZE", "100000"))  # 100KB full content
MAX_ATTACHMENT_SIZE = int(os.getenv("MAX_ATTACHMENT_SIZE", "10485760"))  # 10MB attachments
STORE_IMAGES = os.getenv("STORE_IMAGES", "true").lower() == "true"
STORE_ATTACHMENTS = os.getenv("STORE_ATTACHMENTS", "true").lower() == "true"
EXTRACT_LINKS = os.getenv("EXTRACT_LINKS", "true").lower() == "true"
FULL_HTML_CONTENT = os.getenv("FULL_HTML_CONTENT", "true").lower() == "true"

# Global variables
client = None
db = None
collection = None
attachments_collection = None
scheduler = AsyncIOScheduler()
cached_message_ids = set()

# Enhanced Pydantic Models
class AttachmentModel(BaseModel):
    filename: str
    content_type: str
    size: int
    content_id: Optional[str] = None
    data: Optional[str] = None  # Base64 encoded
    is_inline: bool = False

class EmailModel(BaseModel):
    message_id: str
    sender_email: str
    sender_name: Optional[str] = None
    recipient_emails: List[str] = []
    cc_emails: List[str] = []
    bcc_emails: List[str] = []
    subject: str
    content_text: str
    content_html: Optional[str] = None
    full_content: str
    category: str = "uncategorized"
    priority: str = "normal"
    received_date: datetime
    sent_date: Optional[datetime] = None
    created_at: datetime = None
    is_read: bool = False
    has_attachments: bool = False
    attachment_count: int = 0
    attachments: List[AttachmentModel] = []
    images: List[Dict[str, Any]] = []
    links: List[str] = []
    content_stats: Dict[str, int] = {}
    thread_id: Optional[str] = None
    in_reply_to: Optional[str] = None
    importance: str = "normal"

class EmailResponse(BaseModel):
    id: str
    sender_email: str
    sender_name: Optional[str]
    subject: str
    category: str
    received_date: datetime
    is_read: bool
    has_attachments: bool
    attachment_count: int
    content_preview: str

# Advanced Email Categorizer
class AdvancedEmailCategorizer:
    def __init__(self):
        self.category_patterns = {
            'work': re.compile(r'\b(meeting|project|deadline|work|office|team|manager|report|task|conference|presentation|colleague|client|business|professional|corporate)\b', re.IGNORECASE),
            'finance': re.compile(r'\b(bank|payment|invoice|bill|money|credit|account|transaction|loan|tax|salary|investment|financial|budget|expense)\b', re.IGNORECASE),
            'promotional': re.compile(r'\b(sale|discount|offer|deal|promotion|coupon|save|free|limited time|special offer|marketing|advertisement)\b', re.IGNORECASE),
            'social': re.compile(r'\b(facebook|twitter|linkedin|instagram|social|friend|follow|like|share|post|comment|networking)\b', re.IGNORECASE),
            'shopping': re.compile(r'\b(order|delivery|shipping|cart|purchase|buy|store|amazon|flipkart|product|ecommerce|retail)\b', re.IGNORECASE),
            'travel': re.compile(r'\b(flight|hotel|booking|travel|trip|vacation|reservation|airline|train|bus|tourism|holiday)\b', re.IGNORECASE),
            'news': re.compile(r'\b(news|update|newsletter|breaking|announcement|press|media|article|blog|journalism)\b', re.IGNORECASE),
            'spam': re.compile(r'\b(urgent|act now|limited time|winner|congratulations|click here|verify now|suspended|phishing|scam)\b', re.IGNORECASE),
            'education': re.compile(r'\b(university|college|course|exam|grade|assignment|student|teacher|education|class|academic|learning)\b', re.IGNORECASE),
            'security': re.compile(r'\b(otp|password|security|login|verification|authenticate|code|pin|2fa|two.factor|breach)\b', re.IGNORECASE),
            'health': re.compile(r'\b(health|medical|doctor|hospital|medicine|treatment|wellness|fitness|diet|exercise)\b', re.IGNORECASE),
            'personal': re.compile(r'\b(family|friend|personal|private|birthday|wedding|celebration|party|relationship)\b', re.IGNORECASE),
            'legal': re.compile(r'\b(legal|law|court|attorney|lawyer|contract|agreement|terms|policy|compliance)\b', re.IGNORECASE),
            'technical': re.compile(r'\b(software|hardware|technical|programming|code|development|bug|fix|update|system)\b', re.IGNORECASE)
        }
        
        self.priority_keywords = {
            'high': re.compile(r'\b(urgent|asap|immediate|critical|important|priority|deadline|emergency)\b', re.IGNORECASE),
            'low': re.compile(r'\b(fyi|info|notification|reminder|update|newsletter)\b', re.IGNORECASE)
        }
    
    def categorize_email(self, subject: str, content: str, sender: str = "") -> Dict[str, str]:
        """Advanced categorization with priority detection"""
        text = f"{subject} {content} {sender}".lower()
        
        # Categorization
        category = 'other'
        for cat, pattern in self.category_patterns.items():
            if pattern.search(text):
                category = cat
                break
        
        # Priority detection
        priority = 'normal'
        if self.priority_keywords['high'].search(text):
            priority = 'high'
        elif self.priority_keywords['low'].search(text):
            priority = 'low'
        
        # Importance based on sender and content
        importance = 'normal'
        if any(domain in sender.lower() for domain in ['@company.com', '@bank', '@government']):
            importance = 'high'
        elif 'no-reply' in sender.lower() or 'noreply' in sender.lower():
            importance = 'low'
        
        return {
            'category': category,
            'priority': priority,
            'importance': importance
        }

categorizer = AdvancedEmailCategorizer()

# Enhanced Database Operations
async def load_existing_message_ids():
    """Load existing message IDs into cache"""
    global cached_message_ids
    try:
        cursor = collection.find({}, {"message_id": 1})
        message_ids = await cursor.to_list(length=None)
        cached_message_ids = {doc["message_id"] for doc in message_ids}
        logger.info(f"Cached {len(cached_message_ids)} existing message IDs")
    except Exception as e:
        logger.error(f"Failed to load existing message IDs: {e}")
        cached_message_ids = set()

# Database connection
@app.on_event("startup")
async def startup_db_client():
    global client, db, collection, attachments_collection
    try:
        client = AsyncIOMotorClient(
            MONGODB_URI,
            maxPoolSize=50,
            waitQueueTimeoutMS=5000,
            serverSelectionTimeoutMS=5000
        )
        db = client[DATABASE_NAME]
        collection = db[COLLECTION_NAME]
        attachments_collection = db[ATTACHMENTS_COLLECTION]
        
        await client.admin.command('ping')
        logger.info("MongoDB connection successful with enhanced features")
        
        # Enhanced indexes
        await collection.create_index("message_id", unique=True)
        await collection.create_index([("received_date", -1)])
        await collection.create_index("sender_email")
        await collection.create_index("category")
        await collection.create_index("has_attachments")
        await collection.create_index("priority")
        await collection.create_index([("subject", "text"), ("content_text", "text")])  # Text search
        
        # Attachment collection indexes
        await attachments_collection.create_index("message_id")
        await attachments_collection.create_index("filename")
        await attachments_collection.create_index("content_type")
        
        await load_existing_message_ids()
        
        scheduler.start()
        scheduler.add_job(
            fetch_new_emails_job,
            "interval",
            minutes=5,
            id="fetch_emails",
            replace_existing=True
        )
        
        logger.info("Advanced email fetcher started with rich content support")
        
    except Exception as e:
        logger.error(f"Failed to connect to MongoDB: {e}")

@app.on_event("shutdown")
async def shutdown_db_client():
    global client
    if client:
        client.close()
    scheduler.shutdown()

def extract_email_addresses(header_value: str) -> List[str]:
    """Extract email addresses from header"""
    if not header_value:
        return []
    
    email_pattern = r'[\w\.-]+@[\w\.-]+'
    return re.findall(email_pattern, header_value)

def extract_sender_name(from_header: str) -> tuple:
    """Extract sender name and email"""
    if not from_header:
        return "", ""
    
    # Parse "Name <email@domain.com>" format
    match = re.match(r'^(.+?)\s*<(.+?)>$', from_header.strip())
    if match:
        name = match.group(1).strip(' "\'')
        email_addr = match.group(2).strip()
        return name, email_addr
    else:
        # Just email address
        email_match = re.search(r'[\w\.-]+@[\w\.-]+', from_header)
        if email_match:
            return "", email_match.group(0)
        return "", from_header.strip()

def process_attachments(email_message) -> List[Dict[str, Any]]:
    """Extract and process all attachments including images"""
    attachments = []
    images = []
    
    if not email_message.is_multipart():
        return attachments, images
    
    for part in email_message.walk():
        content_disposition = part.get("Content-Disposition", "")
        content_type = part.get_content_type()
        content_id = part.get("Content-Id", "")
        
        # Check if it's an attachment
        if "attachment" in content_disposition or content_id:
            filename = part.get_filename()
            if not filename:
                # Try to get filename from Content-Id
                if content_id:
                    filename = f"inline_{content_id.strip('<>')}"
                else:
                    filename = f"attachment_{len(attachments) + 1}"
            
            try:
                # Decode filename if needed
                if filename:
                    filename = decode_header(filename)[0][0]
                    if isinstance(filename, bytes):
                        filename = filename.decode('utf-8', errors='ignore')
                
                # Get attachment content
                payload = part.get_payload(decode=True)
                if payload and len(payload) <= MAX_ATTACHMENT_SIZE:
                    
                    attachment_data = {
                        "filename": filename,
                        "content_type": content_type,
                        "size": len(payload),
                        "content_id": content_id.strip('<>') if content_id else None,
                        "is_inline": "inline" in content_disposition or bool(content_id),
                        "data": base64.b64encode(payload).decode('utf-8') if STORE_ATTACHMENTS else None
                    }
                    
                    attachments.append(attachment_data)
                    
                    # If it's an image, add to images list
                    if content_type.startswith('image/') and STORE_IMAGES:
                        images.append({
                            "filename": filename,
                            "content_type": content_type,
                            "size": len(payload),
                            "content_id": content_id.strip('<>') if content_id else None,
                            "data": base64.b64encode(payload).decode('utf-8'),
                            "is_inline": bool(content_id)
                        })
                
            except Exception as e:
                logger.error(f"Error processing attachment {filename}: {e}")
                continue
    
    return attachments, images

def extract_links(html_content: str, text_content: str) -> List[str]:
    """Extract all links from email content"""
    links = set()
    
    if html_content:
        soup = BeautifulSoup(html_content, 'html.parser')
        for link in soup.find_all('a', href=True):
            href = link['href']
            if href.startswith(('http://', 'https://', 'mailto:')):
                links.add(href)
    
    # Extract URLs from plain text
    url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+[^\s<>"{}|\\^`\[\].,;!?]'
    text_urls = re.findall(url_pattern, text_content)
    links.update(text_urls)
    
    return list(links)

def extract_enhanced_content(email_message) -> Dict[str, Any]:
    """Extract comprehensive content including HTML, text, and metadata"""
    content_data = {
        "text": "",
        "html": "",
        "full_content": "",
        "stats": {"characters": 0, "words": 0, "lines": 0, "paragraphs": 0}
    }
    
    if email_message.is_multipart():
        for part in email_message.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition", ""))
            
            if "attachment" not in content_disposition:
                try:
                    body = part.get_payload(decode=True)
                    if body:
                        decoded_content = body.decode('utf-8', errors='ignore')
                        
                        if content_type == "text/plain":
                            content_data["text"] += decoded_content
                        elif content_type == "text/html":
                            content_data["html"] += decoded_content
                            
                except Exception as e:
                    logger.debug(f"Error decoding part: {e}")
    else:
        content_type = email_message.get_content_type()
        try:
            body = email_message.get_payload(decode=True)
            if body:
                decoded_content = body.decode('utf-8', errors='ignore')
                if content_type == "text/plain":
                    content_data["text"] = decoded_content
                elif content_type == "text/html":
                    content_data["html"] = decoded_content
        except Exception as e:
            logger.debug(f"Error decoding email body: {e}")
    
    # Create full content
    if content_data["text"]:
        content_data["full_content"] = content_data["text"][:MAX_CONTENT_SIZE]
    elif content_data["html"]:
        soup = BeautifulSoup(content_data["html"], 'html.parser')
        content_data["full_content"] = soup.get_text()[:MAX_CONTENT_SIZE]
        content_data["text"] = content_data["full_content"]  # For consistency
    
    # Calculate content statistics
    full_text = content_data["full_content"]
    content_data["stats"] = {
        "characters": len(full_text),
        "words": len(full_text.split()),
        "lines": full_text.count('\n') + 1,
        "paragraphs": len([p for p in full_text.split('\n\n') if p.strip()])
    }
    
    return content_data

async def process_single_email_advanced(email_id, mail) -> Optional[Dict[str, Any]]:
    """Advanced email processing with rich content extraction"""
    try:
        result, message_data = mail.fetch(email_id, "(RFC822)")
        if result != "OK":
            return None
            
        raw_email = message_data[0][1]
        email_message = email.message_from_bytes(raw_email)
        
        # Basic email info
        message_id = email_message.get("Message-ID", "")
        if not message_id or message_id in cached_message_ids:
            return None
        
        # Enhanced header extraction
        from_header = email_message.get("From", "")
        sender_name, sender_email = extract_sender_name(from_header)
        
        recipient_emails = extract_email_addresses(email_message.get("To", ""))
        cc_emails = extract_email_addresses(email_message.get("Cc", ""))
        bcc_emails = extract_email_addresses(email_message.get("Bcc", ""))
        
        subject_header = email_message.get("Subject", "No Subject")
        subject = decode_header(subject_header)[0][0]
        if isinstance(subject, bytes):
            subject = subject.decode('utf-8', errors='ignore')
        
        # Date handling
        received_date = datetime.now()
        sent_date = None
        
        date_header = email_message.get("Date")
        if date_header:
            try:
                received_date = email.utils.parsedate_to_datetime(date_header)
                sent_date = received_date
            except:
                pass
        
        # Thread information
        thread_id = email_message.get("Message-ID", "")
        in_reply_to = email_message.get("In-Reply-To", "")
        
        # Enhanced content extraction
        content_data = extract_enhanced_content(email_message)
        
        # Process attachments and images
        attachments, images = process_attachments(email_message)
        
        # Extract links if enabled
        links = []
        if EXTRACT_LINKS:
            links = extract_links(content_data["html"], content_data["text"])
        
        # Advanced categorization
        categorization = categorizer.categorize_email(
            subject, 
            content_data["full_content"], 
            sender_email
        )
        
        email_data = {
            "message_id": message_id,
            "sender_email": sender_email,
            "sender_name": sender_name,
            "recipient_emails": recipient_emails,
            "cc_emails": cc_emails,
            "bcc_emails": bcc_emails,
            "subject": subject,
            "content_text": content_data["text"][:10000],  # Limit for database
            "content_html": content_data["html"] if FULL_HTML_CONTENT else None,
            "full_content": content_data["full_content"],
            "category": categorization["category"],
            "priority": categorization["priority"],
            "importance": categorization["importance"],
            "received_date": received_date,
            "sent_date": sent_date,
            "created_at": datetime.now(),
            "is_read": False,
            "has_attachments": len(attachments) > 0,
            "attachment_count": len(attachments),
            "attachments": attachments[:5],  # Limit stored attachments
            "images": images[:10],  # Limit stored images
            "links": links[:50],  # Limit stored links
            "content_stats": content_data["stats"],
            "thread_id": thread_id,
            "in_reply_to": in_reply_to
        }
        
        return email_data
        
    except Exception as e:
        logger.error(f"Error processing email {email_id}: {str(e)}")
        return None

# IMAP connection (reuse from optimized version)
class IMAPConnectionPool:
    def __init__(self):
        self.connection = None
        self.last_used = datetime.now()
    
    def get_connection(self):
        try:
            if (self.connection and 
                (datetime.now() - self.last_used).seconds < 300):
                try:
                    self.connection.noop()
                    self.last_used = datetime.now()
                    return self.connection
                except:
                    self.connection = None
            
            socket.setdefaulttimeout(30)
            mail = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT)
            mail.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            self.connection = mail
            self.last_used = datetime.now()
            return mail
            
        except Exception as e:
            logger.error(f"Failed to create IMAP connection: {e}")
            raise

imap_pool = IMAPConnectionPool()

async def fetch_new_emails_advanced():
    """Advanced email fetching with rich content support"""
    try:
        start_time = datetime.now()
        logger.info("Starting ADVANCED email fetch with rich content...")
        
        mail = imap_pool.get_connection()
        mail.select("INBOX")
        
        # Search for recent emails
        days_ago = (datetime.now() - timedelta(days=3)).strftime("%d-%b-%Y")
        result, message_ids = mail.search(None, f'(SINCE "{days_ago}")')
        
        if result != "OK":
            logger.error("Failed to search emails")
            return []
        
        email_ids = message_ids[0].split() if message_ids[0] else []
        logger.info(f"Found {len(email_ids)} emails from the last 3 days")
        
        if not email_ids:
            return []
        
        # Process recent emails
        recent_email_ids = email_ids[-30:]  # Process last 30 emails
        emails = []
        
        for i, email_id in enumerate(recent_email_ids):
            email_data = await process_single_email_advanced(email_id, mail)
            if email_data:
                emails.append(email_data)
            
            if (i + 1) % 10 == 0:
                logger.info(f"Processed {i + 1}/{len(recent_email_ids)} emails...")
        
        processing_time = (datetime.now() - start_time).total_seconds()
        logger.info(f"Advanced processing completed in {processing_time:.2f} seconds")
        
        # Enhanced database insertion
        if emails:
            try:
                result = await collection.insert_many(emails, ordered=False)
                logger.info(f"Successfully inserted {len(result.inserted_ids)} rich emails")
                
                # Update cache
                for email_data in emails:
                    cached_message_ids.add(email_data['message_id'])
                
                # Log sample with rich details
                for email_data in emails[:2]:
                    logger.info(f"📧 From: {email_data['sender_name']} <{email_data['sender_email']}>")
                    logger.info(f"   Subject: {email_data['subject'][:50]}...")
                    logger.info(f"   Content: {email_data['content_stats']['words']} words, {email_data['attachment_count']} attachments")
                    
            except Exception as e:
                logger.warning(f"Batch insert had issues: {e}")
                inserted_count = 0
                for email_data in emails:
                    try:
                        await collection.insert_one(email_data)
                        cached_message_ids.add(email_data['message_id'])
                        inserted_count += 1
                    except:
                        continue
                logger.info(f"Inserted {inserted_count} emails with rich content")
        
        total_time = (datetime.now() - start_time).total_seconds()
        logger.info(f"🚀 ADVANCED FETCH COMPLETED: {total_time:.2f} seconds")
        
        return emails
        
    except Exception as e:
        logger.error(f"Error in advanced email fetch: {str(e)}")
        return []

async def fetch_new_emails_job():
    """Background job for advanced fetching"""
    try:
        start_time = datetime.now()
        logger.info("🔥 ADVANCED scheduled email fetch started")
        emails = await fetch_new_emails_advanced()
        
        job_time = (datetime.now() - start_time).total_seconds()
        if emails:
            total_attachments = sum(email.get('attachment_count', 0) for email in emails)
            total_images = sum(len(email.get('images', [])) for email in emails)
            logger.info(f"🔥 ADVANCED fetch completed in {job_time:.2f}s: {len(emails)} emails, {total_attachments} attachments, {total_images} images")
        else:
            logger.info(f"🔥 ADVANCED fetch completed in {job_time:.2f}s: no new emails")
    except Exception as e:
        logger.error(f"Error in advanced scheduled fetch: {str(e)}")

# API Routes
@app.get("/")
async def root():
    return {
        "message": "ADVANCED Email Fetcher API with Rich Content", 
        "version": "3.0.0",
        "features": [
            "Full email content (up to 100KB)",
            "Image extraction and storage",
            "Attachment processing (up to 10MB)",
            "HTML content preservation",
            "Link extraction",
            "Enhanced categorization",
            "Priority detection",
            "Thread tracking",
            "Content statistics",
            "Full-text search support"
        ],
        "status": "active"
    }

@app.post("/fetch-emails")
async def manual_fetch_emails_advanced(background_tasks: BackgroundTasks):
    """Manually trigger ADVANCED email fetching with rich content"""
    background_tasks.add_task(fetch_new_emails_advanced)
    return {
        "message": "ADVANCED email fetching started with rich content support",
        "features": [
            "Images and attachments",
            "Full HTML content", 
            "Link extraction",
            "Enhanced categorization"
        ]
    }

@app.get("/emails/advanced", response_model=List[EmailResponse])
async def get_emails_advanced(
    skip: int = 0,
    limit: int = 20,
    category: Optional[str] = None,
    sender: Optional[str] = None,
    has_attachments: Optional[bool] = None,
    priority: Optional[str] = None,
    search: Optional[str] = None
):
    """Get emails with advanced filtering and rich content preview"""
    query = {}
    
    if category:
        query["category"] = category
    if sender:
        query["sender_email"] = {"$regex": sender, "$options": "i"}
    if has_attachments is not None:
        query["has_attachments"] = has_attachments
    if priority:
        query["priority"] = priority
    if search:
        query["$text"] = {"$search": search}
    
    cursor = collection.find(query).skip(skip).limit(limit).sort("received_date", -1)
    emails = await cursor.to_list(length=limit)
    
    return [
        EmailResponse(
            id=str(email["_id"]),
            sender_email=email["sender_email"],
            sender_name=email.get("sender_name"),
            subject=email["subject"],
            category=email["category"],
            received_date=email["received_date"],
            is_read=email["is_read"],
            has_attachments=email["has_attachments"],
            attachment_count=email["attachment_count"],
            content_preview=email["full_content"][:200] + "..." if len(email["full_content"]) > 200 else email["full_content"]
        )
        for email in emails
    ]

@app.get("/emails/{email_id}/full")
async def get_full_email_content(email_id: str):
    """Get complete email with all rich content"""
    from bson import ObjectId
    
    try:
        email_doc = await collection.find_one({"_id": ObjectId(email_id)})
        if not email_doc:
            raise HTTPException(status_code=404, detail="Email not found")
        
        # Mark as read
        await collection.update_one(
            {"_id": ObjectId(email_id)},
            {"$set": {"is_read": True}}
        )
        
        return {
            "id": str(email_doc["_id"]),
            "message_id": email_doc["message_id"],
            "sender_email": email_doc["sender_email"],
            "sender_name": email_doc.get("sender_name"),
            "recipient_emails": email_doc.get("recipient_emails", []),
            "cc_emails": email_doc.get("cc_emails", []),
            "subject": email_doc["subject"],
            "content_text": email_doc["content_text"],
            "content_html": email_doc.get("content_html"),
            "full_content": email_doc["full_content"],
            "category": email_doc["category"],
            "priority": email_doc.get("priority", "normal"),
            "importance": email_doc.get("importance", "normal"),
            "received_date": email_doc["received_date"],
            "sent_date": email_doc.get("sent_date"),
            "attachments": email_doc.get("attachments", []),
            "images": email_doc.get("images", []),
            "links": email_doc.get("links", []),
            "content_stats": email_doc.get("content_stats", {}),
            "thread_id": email_doc.get("thread_id"),
            "in_reply_to": email_doc.get("in_reply_to"),
            "is_read": True
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/emails/search")
async def search_emails(
    query: str,
    limit: int = 20,
    skip: int = 0
):
    """Full-text search in email content"""
    try:
        search_query = {
            "$text": {"$search": query}
        }
        
        cursor = collection.find(
            search_query,
            {"score": {"$meta": "textScore"}}
        ).sort([("score", {"$meta": "textScore"})]).skip(skip).limit(limit)
        
        results = await cursor.to_list(length=limit)
        
        return [
            {
                "id": str(result["_id"]),
                "sender_email": result["sender_email"],
                "subject": result["subject"],
                "content_preview": result["full_content"][:200] + "...",
                "received_date": result["received_date"],
                "relevance_score": result.get("score", 0)
            }
            for result in results
        ]
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Search failed: {str(e)}")

@app.get("/attachments/{email_id}")
async def get_email_attachments(email_id: str):
    """Get all attachments for a specific email"""
    from bson import ObjectId
    
    try:
        email_doc = await collection.find_one({"_id": ObjectId(email_id)})
        if not email_doc:
            raise HTTPException(status_code=404, detail="Email not found")
        
        return {
            "email_id": email_id,
            "subject": email_doc["subject"],
            "attachment_count": email_doc.get("attachment_count", 0),
            "attachments": email_doc.get("attachments", []),
            "images": email_doc.get("images", [])
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/stats/advanced")
async def get_advanced_email_stats():
    """Get comprehensive email statistics with rich content metrics"""
    try:
        pipeline = [
            {
                "$facet": {
                    "basic_stats": [
                        {
                            "$group": {
                                "_id": None,
                                "total_emails": {"$sum": 1},
                                "total_attachments": {"$sum": "$attachment_count"},
                                "emails_with_attachments": {
                                    "$sum": {"$cond": [{"$gt": ["$attachment_count", 0]}, 1, 0]}
                                },
                                "total_words": {"$sum": "$content_stats.words"},
                                "total_characters": {"$sum": "$content_stats.characters"},
                                "avg_content_length": {"$avg": "$content_stats.characters"}
                            }
                        }
                    ],
                    "category_stats": [
                        {"$group": {"_id": "$category", "count": {"$sum": 1}}},
                        {"$sort": {"count": -1}}
                    ],
                    "priority_stats": [
                        {"$group": {"_id": "$priority", "count": {"$sum": 1}}}
                    ],
                    "sender_stats": [
                        {"$group": {"_id": "$sender_email", "count": {"$sum": 1}}},
                        {"$sort": {"count": -1}},
                        {"$limit": 10}
                    ],
                    "content_stats": [
                        {
                            "$group": {
                                "_id": None,
                                "emails_with_html": {
                                    "$sum": {"$cond": [{"$ne": ["$content_html", None]}, 1, 0]}
                                },
                                "emails_with_links": {
                                    "$sum": {"$cond": [{"$gt": [{"$size": {"$ifNull": ["$links", []]}}, 0]}, 1, 0]}
                                },
                                "total_links": {"$sum": {"$size": {"$ifNull": ["$links", []]}}}
                            }
                        }
                    ]
                }
            }
        ]
        
        result = await collection.aggregate(pipeline).to_list(1)
        stats = result[0] if result else {}
        
        basic_stats = stats.get("basic_stats", [{}])[0]
        category_stats = stats.get("category_stats", [])
        priority_stats = stats.get("priority_stats", [])
        sender_stats = stats.get("sender_stats", [])
        content_stats = stats.get("content_stats", [{}])[0]
        
        return {
            "total_emails": basic_stats.get("total_emails", 0),
            "total_attachments": basic_stats.get("total_attachments", 0),
            "emails_with_attachments": basic_stats.get("emails_with_attachments", 0),
            "total_words": basic_stats.get("total_words", 0),
            "total_characters": basic_stats.get("total_characters", 0),
            "avg_content_length": round(basic_stats.get("avg_content_length", 0), 2),
            "emails_with_html": content_stats.get("emails_with_html", 0),
            "emails_with_links": content_stats.get("emails_with_links", 0),
            "total_links": content_stats.get("total_links", 0),
            "categories": category_stats,
            "priorities": priority_stats,
            "top_senders": sender_stats,
            "cache_size": len(cached_message_ids),
            "features_enabled": {
                "store_images": STORE_IMAGES,
                "store_attachments": STORE_ATTACHMENTS,
                "extract_links": EXTRACT_LINKS,
                "full_html_content": FULL_HTML_CONTENT
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Stats calculation failed: {str(e)}")

@app.get("/configuration")
async def get_configuration():
    """Get current configuration settings"""
    return {
        "max_content_size": MAX_CONTENT_SIZE,
        "max_attachment_size": MAX_ATTACHMENT_SIZE,
        "store_images": STORE_IMAGES,
        "store_attachments": STORE_ATTACHMENTS,
        "extract_links": EXTRACT_LINKS,
        "full_html_content": FULL_HTML_CONTENT,
        "email_server": IMAP_SERVER,
        "email_port": IMAP_PORT,
        "database": DATABASE_NAME,
        "collections": {
            "emails": COLLECTION_NAME,
            "attachments": ATTACHMENTS_COLLECTION
        }
    }

# Keep other endpoints from the original version
@app.get("/emails", response_model=List[EmailResponse])
async def get_emails(
    skip: int = 0,
    limit: int = 50,
    category: Optional[str] = None,
    sender: Optional[str] = None
):
    """Get emails with basic filtering (backwards compatibility)"""
    return await get_emails_advanced(skip, limit, category, sender)

@app.get("/stats")
async def get_email_stats():
    """Basic stats endpoint (backwards compatibility)"""
    advanced_stats = await get_advanced_email_stats()
    
    return {
        "total_emails": advanced_stats["total_emails"],
        "unread_emails": await collection.count_documents({"is_read": False}),
        "recent_emails_24h": await collection.count_documents({
            "received_date": {"$gte": datetime.now() - timedelta(days=1)}
        }),
        "categories": advanced_stats["categories"]
    }

# Fallback to advanced fetch
async def fetch_new_emails():
    return await fetch_new_emails_advanced()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)