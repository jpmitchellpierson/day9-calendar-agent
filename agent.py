import os
import json
from datetime import datetime, timedelta
from anthropic import Anthropic
from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

load_dotenv()

claude = Anthropic()

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


# --- STEP 1: Authenticate with Google Calendar ---
def authenticate_calendar():
    creds = None

    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json", SCOPES
            )
            creds = flow.run_local_server(port=0)

        with open("token.json", "w") as token:
            token.write(creds.to_json())

    return build("calendar", "v3", credentials=creds)


# --- STEP 2: Fetch upcoming events ---
def fetch_upcoming_events(service, days_ahead=30):
    now = datetime.utcnow()
    future = now + timedelta(days=days_ahead)

    print(f"\n📅 Fetching events for next {days_ahead} days...")

    events_result = service.events().list(
        calendarId="primary",
        timeMin=now.isoformat() + "Z",
        timeMax=future.isoformat() + "Z",
        maxResults=50,
        singleEvents=True,
        orderBy="startTime"
    ).execute()

    events = events_result.get("items", [])

    formatted = []
    for event in events:
        start = event["start"].get("dateTime", event["start"].get("date"))
        end = event["end"].get("dateTime", event["end"].get("date"))
        formatted.append({
            "title": event.get("summary", "Untitled"),
            "start": start,
            "end": end,
            "description": event.get("description", ""),
            "location": event.get("location", "")
        })

    return formatted


# --- STEP 3: Format events for Claude ---
def format_events(events):
    if not events:
        return "No upcoming events found."

    formatted = ""
    for event in events:
        formatted += f"\n- {event['title']}"
        formatted += f"\n  Start: {event['start']}"
        formatted += f"\n  End: {event['end']}"
        if event['location']:
            formatted += f"\n  Location: {event['location']}"
        if event['description']:
            formatted += f"\n  Notes: {event['description'][:200]}"
        formatted += "\n"

    return formatted


# --- STEP 4: Answer questions about schedule ---
def answer_schedule_question(events, question):
    events_text = format_events(events)
    today = datetime.now().strftime("%A, %B %d %Y")

    response = claude.messages.create(
        model="claude-opus-4-5",
        max_tokens=1024,
        system=f"""You are a personal calendar assistant. Today is {today}.

You have access to the user's upcoming calendar events. Use them to answer 
questions about their schedule clearly and specifically.

If asked about availability, check for conflicts.
If asked for suggestions, be proactive and specific.
Always reference actual events when relevant.""",
        messages=[{
            "role": "user",
            "content": f"""Here are my upcoming events:

{events_text}

Question: {question}"""
        }]
    )

    return response.content[0].text


# --- STEP 5: Proactive insights ---
# This is the core of the savings app concept — the agent notices
# things you haven't asked about and surfaces them proactively
def generate_proactive_insights(events):
    events_text = format_events(events)
    today = datetime.now().strftime("%A, %B %d %Y")

    response = claude.messages.create(
        model="claude-opus-4-5",
        max_tokens=1024,
        system=f"""You are a proactive personal assistant. Today is {today}.

Analyze the user's calendar and identify:
1. Busy periods that might cause stress or require preparation
2. Gaps in the schedule that could be used productively
3. Upcoming events that require advance planning or purchases
4. Seasonal opportunities — if summer is approaching, mention kids activities.
   If holidays are near, mention shopping or travel planning.
5. Anything that could save them time or money with advance planning

Be specific and actionable. Reference actual events from their calendar.
Lead with the most time-sensitive insights.""",
        messages=[{
            "role": "user",
            "content": f"""Here are my upcoming events:

{events_text}

What should I be aware of or planning for that I might not have thought about?"""
        }]
    )

    return response.content[0].text


# --- STEP 6: Interactive session ---
def run_calendar_agent():
    print("\n🤖 Calendar Agent — Day 9")
    print("Connecting to Google Calendar...")

    service = authenticate_calendar()
    print("✅ Connected to Google Calendar")

    events = fetch_upcoming_events(service, days_ahead=30)
    print(f"📅 Found {len(events)} upcoming events")

    # Generate proactive insights automatically on startup
    print("\n🔍 Analyzing your schedule for proactive insights...")
    insights = generate_proactive_insights(events)
    print("\n💡 Proactive Insights:")
    print("=" * 60)
    print(insights)
    print("=" * 60)

    print("\nAsk me anything about your schedule. Type 'quit' to exit.\n")

    while True:
        question = input("Your question: ").strip()

        if question.lower() in ["quit", "exit", "q"]:
            print("Goodbye!")
            break

        if not question:
            continue

        answer = answer_schedule_question(events, question)

        print("\n📝 Answer:")
        print("=" * 60)
        print(answer)
        print("\n")