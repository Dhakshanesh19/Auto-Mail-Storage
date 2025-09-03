# Advanced Email Fetcher with Rich Content Support

A comprehensive Python-based email fetching system that connects to IMAP servers, extracts rich email content including attachments and images, categorizes emails intelligently, and stores everything in MongoDB with a powerful REST API interface.

## Features

### Core Email Processing
- **IMAP Connection** with connection pooling and retry logic
- **Automatic Email Fetching** every 5 minutes with scheduler
- **Duplicate Prevention** using cached message IDs
- **Connection Resilience** with multiple server fallbacks

### Rich Content Extraction
- **Full Email Content** (up to 100KB per email)
- **HTML Content Preservation** with original formatting
- **Image Extraction** and Base64 storage (inline and attachments)
- **Attachment Processing** (up to 10MB each) with metadata
- **Link Extraction** from both HTML and plain text
- **Thread Tracking** with Message-ID and In-Reply-To headers

### Advanced Categorization
- **14 Smart Categories**: work, finance, promotional, social, shopping, travel, news, spam, education, security, health, personal, legal, technical
- **Priority Detection**: high, normal, low based on keywords
- **Importance Levels**: based on sender domain and content
- **Content Statistics**: word count, character count, paragraphs

### Search & Analytics
- **Full-Text Search** with MongoDB text indexes
- **Advanced Filtering** by category, sender, attachments, priority
- **Comprehensive Statistics** with content metrics
- **Performance Monitoring** with detailed timing logs

## Technology Stack

- **FastAPI** - Modern web framework for APIs
- **MongoDB** - Document database with Motor async driver
- **IMAP** - Email protocol with imaplib
- **APScheduler** - Background job scheduling
- **BeautifulSoup** - HTML parsing
- **scikit-learn** - Text classification (optional)
- **NLTK** - Natural language processing

## Quick Start

### 1. Installation

```bash
# Clone or download the project
git clone <repository-url>
cd email-fetcher

# Install dependencies
pip install fastapi uvicorn motor pymongo python-dotenv imaplib2 beautifulsoup4 scikit-learn nltk apscheduler
```

### 2. Environment Setup

Create a `.env` file in the project root:

```env
# MongoDB Configuration
MONGODB_URI=mongodb://localhost:27017
DATABASE_NAME=emaildb
COLLECTION_NAME=emails
ATTACHMENTS_COLLECTION=attachments

# Email Configuration (Gmail/Google Workspace)
IMAP_SERVER=imap.gmail.com
IMAP_PORT=993
EMAIL_ADDRESS=your.email@domain.com
EMAIL_PASSWORD=your_app_password_here

# Advanced Content Settings
MAX_CONTENT_SIZE=100000
MAX_ATTACHMENT_SIZE=10485760
STORE_IMAGES=true
STORE_ATTACHMENTS=true
EXTRACT_LINKS=true
FULL_HTML_CONTENT=true

# Performance Tuning (Optional)
MAX_EMAILS_PER_FETCH=30
FETCH_DAYS=3
SOCKET_TIMEOUT=30
```

### 3. Email Setup (Gmail/Google Workspace)

#### For Gmail:
1. Enable 2-Step Verification in your Google Account
2. Go to Google Account Settings > Security > App Passwords
3. Generate an App Password for "Mail"
4. Use the 16-character app password (without spaces) in your `.env` file

#### For Google Workspace (College Email):
1. Log into your organization's Google Workspace
2. Go to Security settings
3. Enable 2-Step Verification
4. Generate App Password for Mail applications
5. Enable IMAP access in Gmail settings

#### IMAP Settings for Other Providers:
```env
# Outlook/Hotmail
IMAP_SERVER=outlook.office365.com
IMAP_PORT=993

# Yahoo Mail
IMAP_SERVER=imap.mail.yahoo.com
IMAP_PORT=993

# Custom/Corporate Email
IMAP_SERVER=mail.yourcompany.com
IMAP_PORT=993
```

### 4. Database Setup

#### Option A: Local MongoDB
```bash
# Install MongoDB locally
# Download from: https://www.mongodb.com/try/download/community

# Use default connection
MONGODB_URI=mongodb://localhost:27017
```

#### Option B: MongoDB Atlas (Cloud)
```bash
# Create free account at https://cloud.mongodb.com
# Get connection string from Atlas dashboard
MONGODB_URI=mongodb+srv://username:password@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
```

### 5. Run the Application

```bash
# Start the email fetcher
python main.py

# The API will be available at:
# http://localhost:8000
# API Documentation: http://localhost:8000/docs
```

## API Endpoints

### Core Endpoints

#### Get Email List
```bash
GET /emails
GET /emails/advanced?has_attachments=true&priority=high&limit=20
```

#### Get Full Email Content
```bash
GET /emails/{email_id}/full
```

#### Search Emails
```bash
GET /emails/search?query=meeting&limit=10
```

#### Manual Fetch
```bash
POST /fetch-emails
```

#### Statistics
```bash
GET /stats                    # Basic stats
GET /stats/advanced          # Comprehensive stats
GET /configuration           # Current settings
```

### Advanced Endpoints

#### Attachments
```bash
GET /attachments/{email_id}   # Get all attachments for an email
```

#### Filtering
```bash
GET /emails/advanced?category=work&sender=boss@company.com
GET /emails/advanced?has_attachments=true&priority=high
```

## Configuration Options

### Content Processing
- `MAX_CONTENT_SIZE`: Maximum email content to store (default: 100KB)
- `MAX_ATTACHMENT_SIZE`: Maximum attachment size to process (default: 10MB)
- `STORE_IMAGES`: Extract and store images (true/false)
- `STORE_ATTACHMENTS`: Process and store attachments (true/false)
- `EXTRACT_LINKS`: Extract links from email content (true/false)
- `FULL_HTML_CONTENT`: Store complete HTML content (true/false)

### Performance Tuning
- `MAX_EMAILS_PER_FETCH`: Number of emails to process per fetch (default: 30)
- `FETCH_DAYS`: How many days back to search for emails (default: 3)
- `SOCKET_TIMEOUT`: Network timeout in seconds (default: 30)

### Database
- `DATABASE_NAME`: MongoDB database name
- `COLLECTION_NAME`: Main emails collection name
- `ATTACHMENTS_COLLECTION`: Attachments collection name

## Example Usage

### Test Connection
```python
import requests

# Test if the system is working
response = requests.get("http://localhost:8000/")
print(response.json())

# Check email statistics
stats = requests.get("http://localhost:8000/stats/advanced")
print(stats.json())
```

### Fetch Emails Manually
```python
# Trigger immediate email fetch
response = requests.post("http://localhost:8000/fetch-emails")
print("Fetch started:", response.json())

# Wait a moment, then check results
import time
time.sleep(30)
emails = requests.get("http://localhost:8000/emails/advanced?limit=5")
print("Latest emails:", emails.json())
```

### Search and Filter
```python
# Search for specific content
search_results = requests.get("http://localhost:8000/emails/search?query=meeting")

# Filter by attachments
emails_with_files = requests.get("http://localhost:8000/emails/advanced?has_attachments=true")

# Get high priority work emails
urgent_work = requests.get("http://localhost:8000/emails/advanced?category=work&priority=high")
```

### Get Full Email Content
```python
# Get complete email with attachments
email_id = "60a7c8f5e8b9c123456789"
full_email = requests.get(f"http://localhost:8000/emails/{email_id}/full")
email_data = full_email.json()

print("Subject:", email_data["subject"])
print("HTML Content:", email_data["content_html"])
print("Attachments:", len(email_data["attachments"]))
print("Images:", len(email_data["images"]))
print("Links:", email_data["links"])
```

## Troubleshooting

### Common Issues

#### IMAP Connection Fails
```
ERROR: Connection timeout to imap.gmail.com:993
```
**Solutions:**
1. Check if you're using an App Password (not regular password)
2. Enable IMAP access in Gmail settings
3. Try different network (college networks often block IMAP)
4. Test with mobile hotspot
5. Contact IT department for firewall whitelist

#### Authentication Errors
```
ERROR: IMAP error: [AUTHENTICATIONFAILED]
```
**Solutions:**
1. Generate new App Password
2. Enable 2-Step Verification first
3. Check email address format
4. Verify credentials in `.env` file

#### MongoDB Connection Issues
```
ERROR: Failed to connect to MongoDB
```
**Solutions:**
1. Check MongoDB is running (local install)
2. Verify connection string format
3. Check network connectivity to MongoDB Atlas
4. Verify authentication credentials

#### No Emails Being Fetched
```
INFO: Found 0 emails from the last 3 days
```
**Solutions:**
1. Increase `FETCH_DAYS` in `.env`
2. Check if emails exist in the time range
3. Verify IMAP folder selection
4. Test with manual fetch

### Network Testing

Create a test script to verify connectivity:

```python
# test_connection.py
import socket
import os
from dotenv import load_dotenv

load_dotenv()

def test_connection():
    servers = [
        ("imap.gmail.com", 993),
        ("imap.googlemail.com", 993),
    ]
    
    for server, port in servers:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(10)
            result = sock.connect_ex((server, port))
            sock.close()
            
            if result == 0:
                print(f"✅ {server}:{port} - REACHABLE")
            else:
                print(f"❌ {server}:{port} - BLOCKED")
        except Exception as e:
            print(f"❌ {server}:{port} - ERROR: {e}")

if __name__ == "__main__":
    test_connection()
```

### Performance Optimization

For faster processing:
```env
# Fast mode settings
MAX_EMAILS_PER_FETCH=20
FETCH_DAYS=1
SOCKET_TIMEOUT=15
MAX_CONTENT_SIZE=50000
STORE_IMAGES=false
FULL_HTML_CONTENT=false
```

## Security Considerations

### Email Credentials
- Always use App Passwords, never regular passwords
- Store credentials in `.env` file, never in code
- Add `.env` to `.gitignore`

### MongoDB Security
- Use authentication for production MongoDB
- Enable TLS/SSL connections
- Restrict network access with firewall rules

### Data Privacy
- Be aware of email content sensitivity
- Consider encryption for stored attachments
- Implement access controls for API endpoints

## Deployment

### Production Setup
```bash
# Install production WSGI server
pip install gunicorn

# Run with gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker main:app --bind 0.0.0.0:8000

# Or use Docker
docker build -t email-fetcher .
docker run -p 8000:8000 --env-file .env email-fetcher
```

### Environment Variables for Production
```env
# Production MongoDB
MONGODB_URI=mongodb://username:password@production-host:27017/emaildb?authSource=admin

# Performance settings
MAX_EMAILS_PER_FETCH=100
FETCH_DAYS=7

# Security
API_KEY=your-secret-api-key
ALLOWED_ORIGINS=https://yourdomain.com
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and questions:
1. Check the troubleshooting section
2. Review API documentation at `/docs`
3. Test connectivity with provided scripts
4. Open an issue with detailed error logs

## Changelog

### Version 3.0.0 (Current)
- Added rich content extraction
- Image and attachment processing
- Advanced categorization (14 categories)
- Full-text search capabilities
- Thread tracking
- Enhanced statistics

### Version 2.0.0
- Optimized performance with connection pooling
- Cached duplicate checking
- Batch processing
- Enhanced error handling

### Version 1.0.0
- Basic email fetching
- Simple categorization
- MongoDB storage
- REST API
