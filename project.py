from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import datetime, timedelta
from collections import defaultdict
import hashlib
from difflib import SequenceMatcher
import time

app = FastAPI(title="Notification Prioritization Engine")

# ✅ ADD HERE
@app.get("/")
def home():
    return {"message": "Notification Prioritization Engine Running 🚀"}

# ---- rest of your code ----

# ------------------------------
# In-memory storage (simulate DB)
# ------------------------------
user_history = defaultdict(list)
dedupe_store = {}
audit_logs = []

# ------------------------------
# Configurable Rules (Editable)
# ------------------------------
RULES = [
    {"event_type": "security_alert", "action": "Now", "reason": "Critical security alert"},
    {"event_type": "otp", "action": "Now", "reason": "OTP must be immediate"},
    {"event_type": "promotion", "action": "Never", "reason": "Low-value promotional content"},
]

# ------------------------------
# Models
# ------------------------------
class NotificationEvent(BaseModel):
    user_id: int
    event_type: str
    message: str
    source: Optional[str] = None
    priority_hint: Optional[str] = None
    timestamp: datetime
    channel: str
    metadata: Optional[Dict] = {}
    dedupe_key: Optional[str] = None
    expires_at: Optional[datetime] = None


# ------------------------------
# Utility Functions
# ------------------------------
def generate_dedupe_key(event):
    base = f"{event.user_id}_{event.event_type}_{event.message}"
    return hashlib.md5(base.encode()).hexdigest()


def similarity(a, b):
    return SequenceMatcher(None, a, b).ratio()


# ------------------------------
# Deduplication Engine
# ------------------------------
def is_duplicate(event):
    key = event.dedupe_key or generate_dedupe_key(event)
    now = time.time()

    # Exact duplicate (5 min window)
    if key in dedupe_store and now - dedupe_store[key] < 300:
        return True, "Exact duplicate"

    # Near duplicate
    for past in user_history[event.user_id]:
        if similarity(event.message, past["message"]) > 0.9:
            return True, "Near duplicate"

    dedupe_store[key] = now
    return False, None


# ------------------------------
# Context Engine
# ------------------------------
def get_user_context(user_id):
    history = user_history[user_id]
    now = datetime.now()

    recent = [e for e in history if (now - e["timestamp"]).seconds < 600]

    return {
        "recent_count": len(recent),
        "last_active": history[-1]["timestamp"] if history else None
    }


# ------------------------------
# Rule Engine
# ------------------------------
def apply_rules(event, context):
    reasons = []

    # Expired
    if event.expires_at and datetime.now() > event.expires_at:
        return "Never", ["Notification expired"]

    # Configurable rules
    for rule in RULES:
        if event.event_type == rule["event_type"]:
            return rule["action"], [rule["reason"]]

    # Fatigue control
    if context["recent_count"] > 5:
        return "Later", ["Too many notifications recently"]

    return None, reasons


# ------------------------------
# AI Scoring (Simulated)
# ------------------------------
def score_event(event, context):
    urgency = 0.3
    relevance = 0.5
    engagement = 0.5

    if event.event_type in ["alert", "security_alert"]:
        urgency = 0.9
    elif event.event_type == "reminder":
        urgency = 0.6

    if "important" in event.message.lower():
        relevance = 0.8

    if context["recent_count"] > 3:
        engagement -= 0.2

    return (urgency * 0.5) + (relevance * 0.3) + (engagement * 0.2)


# ------------------------------
# Channel Optimization
# ------------------------------
def optimize_channel(event):
    current_hour = datetime.now().hour

    # Avoid push at night
    if 23 <= current_hour or current_hour <= 7:
        return "email", "Night time → switched to email"

    return event.channel, None


# ------------------------------
# Decision Engine
# ------------------------------
def decide(event: NotificationEvent):
    reasons = []

    # 1. Deduplication
    duplicate, reason = is_duplicate(event)
    if duplicate:
        return "Never", [reason], event.channel

    # 2. Context
    context = get_user_context(event.user_id)

    # 3. Rules
    rule_decision, rule_reasons = apply_rules(event, context)
    if rule_decision:
        return rule_decision, rule_reasons, event.channel

    # 4. AI scoring (fail-safe)
    try:
        score = score_event(event, context)

        if score > 0.7:
            decision = "Now"
        elif score > 0.4:
            decision = "Later"
        else:
            decision = "Never"

        reasons.append(f"AI score: {round(score,2)}")

    except Exception:
        decision = "Later"
        reasons.append("AI failed → fallback applied")

    # 5. Channel optimization
    new_channel, channel_reason = optimize_channel(event)
    if channel_reason:
        reasons.append(channel_reason)

    # 6. Save history
    user_history[event.user_id].append({
        "message": event.message,
        "timestamp": event.timestamp
    })

    return decision, reasons, new_channel


# ------------------------------
# API Endpoints
# ------------------------------
@app.post("/notifications/evaluate")
def evaluate(event: NotificationEvent):
    decision, reasons, channel = decide(event)

    log = {
        "user_id": event.user_id,
        "decision": decision,
        "channel": channel,
        "reasons": reasons,
        "timestamp": datetime.now().isoformat()
    }

    audit_logs.append(log)

    return log


@app.get("/audit")
def get_audit():
    return audit_logs