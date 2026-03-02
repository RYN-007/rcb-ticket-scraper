from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import asyncio
import resend

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Scheduler
scheduler = AsyncIOScheduler()

# Initialize Resend
resend.api_key = os.environ.get('RESEND_API_KEY')
SENDER_EMAIL = os.environ.get('SENDER_EMAIL', 'onboarding@resend.dev')
RECIPIENT_EMAIL = os.environ.get('RECIPIENT_EMAIL', 'ai.ryn.mee@gmail.com')

# Models
class ScraperStatus(BaseModel):
    model_config = ConfigDict(extra="ignore")
    is_running: bool = False
    last_check: Optional[str] = None
    next_check: Optional[str] = None
    tickets_found: bool = False
    last_update: str

class ScrapingLog(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str
    status: str
    message: str
    tickets_found: bool = False
    event_name: Optional[str] = None
    event_date: Optional[str] = None
    event_venue: Optional[str] = None

class NotificationHistory(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str
    message: str
    status: str

class SlackConfig(BaseModel):
    webhook_url: str

class TriggerResponse(BaseModel):
    message: str
    log_id: str

# Global state
slack_webhook_url = None

# Scraper Functions
async def scrape_bookmyshow():
    """Scrape BookMyShow for RCB IPL tickets in Bangalore"""
    try:
        # BookMyShow URLs for IPL in Bangalore
        search_urls = [
            "https://in.bookmyshow.com/explore/sports-bengaluru",
            "https://in.bookmyshow.com/sports/cricket/bengaluru",
            "https://in.bookmyshow.com/explore/cricket-bengaluru"
        ]
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        tickets_found = False
        event_details = []
        
        for url in search_urls:
            try:
                response = requests.get(url, headers=headers, timeout=10)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Search for RCB, IPL, cricket keywords
                    text_content = soup.get_text().lower()
                    
                    if 'rcb' in text_content or 'royal challengers' in text_content:
                        # Look for event cards or listings
                        event_cards = soup.find_all(['div', 'a'], class_=lambda x: x and ('event' in x or 'card' in x or 'listing' in x))
                        
                        for card in event_cards:
                            card_text = card.get_text().lower()
                            if 'rcb' in card_text or 'royal challengers' in card_text or 'ipl' in card_text:
                                tickets_found = True
                                event_details.append({
                                    'name': card.get_text()[:100],
                                    'url': url
                                })
            except Exception as e:
                logger.error(f"Error scraping {url}: {str(e)}")
                continue
        
        # Create log entry
        log_entry = ScrapingLog(
            timestamp=datetime.now(timezone.utc).isoformat(),
            status="success",
            message=f"Scraped {len(search_urls)} URLs. {'Tickets found!' if tickets_found else 'No tickets found.'}",
            tickets_found=tickets_found,
            event_name=event_details[0]['name'] if event_details else None,
            event_venue="Bangalore"
        )
        
        # Save to database
        log_dict = log_entry.model_dump()
        await db.scraping_logs.insert_one(log_dict)
        
        # Send Slack notification if tickets found
        if tickets_found and slack_webhook_url:
            await send_slack_notification(
                f"🎉 RCB IPL Tickets Available! 🎉\n\nTickets for RCB have been found on BookMyShow in Bangalore!\n\nCheck now: https://in.bookmyshow.com/explore/sports-bengaluru"
            )
        
        # Send Email notification if tickets found
        if tickets_found:
            await send_email_notification(
                subject="🎉 RCB IPL Tickets Available in Bangalore!",
                event_name=event_details[0]['name'] if event_details else "RCB IPL Match",
                event_url=event_details[0]['url'] if event_details else "https://in.bookmyshow.com/explore/sports-bengaluru"
            )
        
        logger.info(f"Scraping completed. Tickets found: {tickets_found}")
        return log_entry
        
    except Exception as e:
        logger.error(f"Scraping error: {str(e)}")
        log_entry = ScrapingLog(
            timestamp=datetime.now(timezone.utc).isoformat(),
            status="error",
            message=f"Scraping failed: {str(e)}",
            tickets_found=False
        )
        log_dict = log_entry.model_dump()
        await db.scraping_logs.insert_one(log_dict)
        return log_entry

async def send_slack_notification(message: str):
    """Send notification to Slack webhook"""
    if not slack_webhook_url:
        logger.warning("Slack webhook URL not configured")
        return
    
    try:
        payload = {
            "text": message,
            "username": "RCB Ticket Bot",
            "icon_emoji": ":ticket:"
        }
        
        response = requests.post(slack_webhook_url, json=payload, timeout=10)
        
        # Log notification
        notification = NotificationHistory(
            timestamp=datetime.now(timezone.utc).isoformat(),
            message=message,
            status="success" if response.status_code == 200 else "failed"
        )
        
        notification_dict = notification.model_dump()
        await db.notifications.insert_one(notification_dict)
        
        logger.info(f"Slack notification sent: {response.status_code}")
        
    except Exception as e:
        logger.error(f"Failed to send Slack notification: {str(e)}")
        notification = NotificationHistory(
            timestamp=datetime.now(timezone.utc).isoformat(),
            message=message,
            status="error"
        )
        notification_dict = notification.model_dump()
        await db.notifications.insert_one(notification_dict)

async def send_email_notification(subject: str, event_name: str, event_url: str):
    """Send email notification using Resend"""
    try:
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; background-color: #050505; color: #ffffff; margin: 0; padding: 20px; }}
                .container {{ max-width: 600px; margin: 0 auto; background-color: #0A0A0A; border: 2px solid #22c55e; padding: 30px; }}
                .header {{ text-align: center; margin-bottom: 30px; }}
                .header h1 {{ color: #22c55e; font-size: 32px; margin: 0; text-transform: uppercase; }}
                .ticket-icon {{ font-size: 60px; margin: 20px 0; }}
                .content {{ margin: 20px 0; line-height: 1.6; }}
                .event-details {{ background-color: #111111; border-left: 4px solid #22c55e; padding: 15px; margin: 20px 0; }}
                .event-details strong {{ color: #22c55e; }}
                .button {{ display: inline-block; background-color: #22c55e; color: #000000; padding: 15px 40px; text-decoration: none; font-weight: bold; text-transform: uppercase; margin: 20px 0; border-radius: 2px; }}
                .footer {{ text-align: center; margin-top: 30px; padding-top: 20px; border-top: 1px solid #27272a; color: #a1a1aa; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <div class="ticket-icon">🎟️</div>
                    <h1>RCB Tickets Available!</h1>
                </div>
                
                <div class="content">
                    <p>Great news! RCB IPL tickets are now available on BookMyShow for Bangalore matches!</p>
                    
                    <div class="event-details">
                        <strong>Event:</strong> {event_name}<br>
                        <strong>Location:</strong> Bangalore<br>
                        <strong>Status:</strong> <span style="color: #22c55e;">BOOKING OPEN</span>
                    </div>
                    
                    <p>Don't miss out - tickets may sell out quickly!</p>
                    
                    <div style="text-align: center;">
                        <a href="{event_url}" class="button">Book Tickets Now</a>
                    </div>
                </div>
                
                <div class="footer">
                    <p>You're receiving this because you subscribed to RCB ticket alerts</p>
                    <p>RCB Ticket Scraper Command Center</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        params = {
            "from": SENDER_EMAIL,
            "to": [RECIPIENT_EMAIL],
            "subject": subject,
            "html": html_content
        }
        
        # Run sync SDK in thread to keep FastAPI non-blocking
        email = await asyncio.to_thread(resend.Emails.send, params)
        
        # Log notification
        notification = NotificationHistory(
            timestamp=datetime.now(timezone.utc).isoformat(),
            message=f"Email sent to {RECIPIENT_EMAIL}: {subject}",
            status="success"
        )
        notification_dict = notification.model_dump()
        await db.notifications.insert_one(notification_dict)
        
        logger.info(f"Email notification sent successfully to {RECIPIENT_EMAIL}")
        
    except Exception as e:
        logger.error(f"Failed to send email notification: {str(e)}")
        notification = NotificationHistory(
            timestamp=datetime.now(timezone.utc).isoformat(),
            message=f"Failed to send email: {str(e)}",
            status="error"
        )
        notification_dict = notification.model_dump()
        await db.notifications.insert_one(notification_dict)

# Scheduled job
async def scheduled_scrape():
    """Run scraping on schedule"""
    logger.info("Starting scheduled scrape...")
    await scrape_bookmyshow()

# API Endpoints
@api_router.get("/")
async def root():
    return {"message": "RCB Ticket Scraper API"}

@api_router.get("/scraper/status")
async def get_scraper_status():
    """Get current scraper status"""
    # Get last log
    last_log = await db.scraping_logs.find_one(
        {},
        {"_id": 0},
        sort=[("timestamp", -1)]
    )
    
    # Get next scheduled run
    next_run = None
    if scheduler.get_jobs():
        next_run = scheduler.get_jobs()[0].next_run_time.isoformat() if scheduler.get_jobs()[0].next_run_time else None
    
    return {
        "is_running": scheduler.running,
        "last_check": last_log["timestamp"] if last_log else None,
        "next_check": next_run,
        "tickets_found": last_log["tickets_found"] if last_log else False,
        "last_update": datetime.now(timezone.utc).isoformat(),
        "slack_configured": slack_webhook_url is not None,
        "email_configured": bool(resend.api_key and RECIPIENT_EMAIL),
        "email_recipient": RECIPIENT_EMAIL
    }

@api_router.post("/scraper/trigger", response_model=TriggerResponse)
async def trigger_manual_scrape():
    """Manually trigger a scrape"""
    logger.info("Manual scrape triggered")
    log_entry = await scrape_bookmyshow()
    return TriggerResponse(
        message="Scraping completed",
        log_id=log_entry.id
    )

@api_router.get("/scraper/logs")
async def get_scraping_logs(limit: int = 50):
    """Get recent scraping logs"""
    logs = await db.scraping_logs.find(
        {},
        {"_id": 0}
    ).sort("timestamp", -1).limit(limit).to_list(limit)
    
    return {"logs": logs}

@api_router.get("/notifications")
async def get_notifications(limit: int = 50):
    """Get notification history"""
    notifications = await db.notifications.find(
        {},
        {"_id": 0}
    ).sort("timestamp", -1).limit(limit).to_list(limit)
    
    return {"notifications": notifications}

@api_router.post("/config/slack")
async def configure_slack(config: SlackConfig):
    """Configure Slack webhook URL"""
    global slack_webhook_url
    slack_webhook_url = config.webhook_url
    
    # Save to database
    await db.config.update_one(
        {"key": "slack_webhook"},
        {"$set": {"value": config.webhook_url, "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True
    )
    
    # Send test notification
    await send_slack_notification("✅ Slack webhook configured successfully! You'll receive notifications here when RCB tickets are available.")
    
    return {"message": "Slack webhook configured successfully"}

@api_router.get("/config/slack")
async def get_slack_config():
    """Get current Slack configuration status"""
    config = await db.config.find_one({"key": "slack_webhook"}, {"_id": 0})
    return {
        "configured": config is not None,
        "webhook_url": config["value"][:20] + "..." if config else None
    }

# Include router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    """Initialize scheduler and load config on startup"""
    global slack_webhook_url
    
    # Load Slack webhook from database
    config = await db.config.find_one({"key": "slack_webhook"})
    if config:
        slack_webhook_url = config["value"]
        logger.info("Slack webhook loaded from database")
    
    # Start scheduler
    scheduler.add_job(
        scheduled_scrape,
        'interval',
        minutes=45,
        id='scraper_job',
        replace_existing=True
    )
    scheduler.start()
    logger.info("Scheduler started - scraping every 45 minutes")
    
    # Run initial scrape
    asyncio.create_task(scrape_bookmyshow())

@app.on_event("shutdown")
async def shutdown_event():
    scheduler.shutdown()
    client.close()
    logger.info("Application shutdown complete")