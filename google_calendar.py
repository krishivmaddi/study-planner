"""Sign in to Google and change events in the Study Planner calendar.

Run this file once to sign in: python google_calendar.py
"""
from pathlib import Path

from google.auth.exceptions import RefreshError, TransportError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from httplib2 import HttpLib2Error

from google_sync import TIME_ZONE

# Kept outside the project, so these private files can't be committed.
FOLDER = Path.home() / ".study-planner"
# Only allows access to calendars this app creates, not the main calendar.
SCOPES = ["https://www.googleapis.com/auth/calendar.app.created"]
CONNECTION_ERRORS = (HttpError, HttpLib2Error, TransportError, OSError)
GONE = (404, 410)  # Google's codes for something that was deleted
RETRIES = 3


class SignInNeeded(Exception):
    """There is no saved sign-in, or it has expired."""


def sign_in():
    """Open Google's sign-in page in the browser and save the result."""
    flow = InstalledAppFlow.from_client_secrets_file(FOLDER / "credentials.json", SCOPES)
    save_sign_in(flow.run_local_server(port=0))


def save_sign_in(credentials):
    (FOLDER / "token.json").write_text(credentials.to_json())


def load_sign_in():
    """Return the saved sign-in, renewing it if it has run out."""
    token = FOLDER / "token.json"
    if not token.exists():
        raise SignInNeeded
    try:
        credentials = Credentials.from_authorized_user_file(token, SCOPES)
        if not credentials.valid:
            credentials.refresh(Request())
            save_sign_in(credentials)
    except (RefreshError, ValueError) as error:
        raise SignInNeeded from error
    return credentials


class GoogleCalendar:
    """The Study Planner calendar, with the four methods that google_sync.sync needs."""

    def __init__(self, service):
        self.service = service
        self.calendar_id = self.find() or self.create()

    def find(self):
        """Return the saved calendar's id, or None if there isn't one any more."""
        saved = FOLDER / "calendar_id.txt"
        if not saved.exists():
            return None
        calendar_id = saved.read_text()
        try:
            self.service.calendars().get(calendarId=calendar_id).execute(num_retries=RETRIES)
        except HttpError as error:
            if error.resp.status in GONE:
                return None
            raise
        return calendar_id

    def create(self):
        calendar = self.service.calendars().insert(
            body={"summary": "Study Planner", "timeZone": TIME_ZONE}).execute()
        (FOLDER / "calendar_id.txt").write_text(calendar["id"])
        return calendar["id"]

    def list_events(self):
        events = []
        request = self.service.events().list(calendarId=self.calendar_id, maxResults=2500)
        while request:  # long lists arrive in pages
            page = request.execute(num_retries=RETRIES)
            events += page.get("items", [])
            request = self.service.events().list_next(request, page)
        return events

    def add(self, event):
        self.service.events().insert(
            calendarId=self.calendar_id, body=event).execute(num_retries=RETRIES)

    def update(self, event_id, event):
        self.service.events().update(
            calendarId=self.calendar_id, eventId=event_id, body=event).execute(num_retries=RETRIES)

    def delete(self, event_id):
        try:
            self.service.events().delete(
                calendarId=self.calendar_id, eventId=event_id).execute(num_retries=RETRIES)
        except HttpError as error:
            if error.resp.status not in GONE:  # already deleted is fine
                raise


def connect():
    """Return the Study Planner calendar, ready to sync."""
    return GoogleCalendar(build("calendar", "v3", credentials=load_sign_in()))


if __name__ == "__main__":
    if (FOLDER / "credentials.json").exists():
        sign_in()
        print("Signed in. You can now click Sync to Google Calendar in the weekly view.")
    else:
        print(f"Put credentials.json in {FOLDER} first. The README explains how to get it.")
