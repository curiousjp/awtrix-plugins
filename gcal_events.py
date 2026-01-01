#!/usr/bin/env python3
"""
Google Calendar Events Display for Awtrix 3

Environment variables required:
    GOOGLE_CALENDAR_CREDENTIALS: Path to Google credentials JSON file
    GOOGLE_CALENDAR_PONE: Identifiable by email address.
    GOOGLE_CALENDAR_PTWO: Identifiable by email address.
    GOOGLE_CALENDAR_PTHREE: Identifiable by email address.
    GOOGLE_CALENDAR_WORK: Not shown on weekends.
    AWTRIX_HOST: IP/hostname of your Awtrix device

Setup:
    1. Enable Google Calendar API in Google Cloud Console
    2. Create Service Account
    3. Download credentials JSON
    4. Set GOOGLE_CALENDAR_CREDENTIALS to path of JSON file
    
    For Service Account (shared calendar):
        pip install google-auth google-api-python-client
"""

import os
import sys
from datetime import datetime, timedelta, timezone, time
import zoneinfo
from typing import List, Dict, Any, Tuple

try:
    from google.oauth2.credentials import Credentials
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
except ImportError:
    print("ERROR: Google Calendar libraries not installed")
    print("Run: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client")
    sys.exit(1)

from awtrix_client import AwtrixClient, build_app_data, logger

# Scopes required for calendar access
SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']

# Colour Scheme
COLOURS = {
    'personal_one': {
        'active':   '#4A90E2',  # Bright blue
        'dim':      '#0A1828',  # Very dark blue
    },
    'personal_two': {
        'active':   '#E24A90',  # Bright magenta/pink
        'dim':      '#280A18',  # Very dark magenta
    },
    'personal_three': {
        'active':   '#E8A641',  # Bright amber/orange
        'dim':      '#281808',  # Very dark amber
    },
    'work': {
        'active':   '#50C878',  # Bright emerald green
        'dim':      '#081810',  # Very dark green

    },
    'spacer': {
        'weekday':  '#000000',  # Black
        'weekend':  '#1A0A28',  # Very dark purple
        'today':    '#181818',  # Dark gray
    }
}

LOCAL_TZ = zoneinfo.ZoneInfo('Australia/Melbourne')

FULL_DAY = (time(0, 0), time(23, 59))

TIME_CHUNKS = [
    (time( 8, 0), time(10, 0)),
    (time(10, 0), time(12, 0)),
    (time(12, 0), time(14, 0)),
    (time(14, 0), time(16, 0)),
    (time(16, 0), time(18, 0)),
    (time(18, 0), time(20, 0)),
]

def get_calendar_service():
    """
    Authenticate and return Google Calendar service object
    
    Returns:
        Google Calendar API service instance
    """
    creds_path = os.getenv('GOOGLE_CALENDAR_CREDENTIALS')

    if not creds_path:
        raise ValueError("GOOGLE_CALENDAR_CREDENTIALS environment variable is required")
    
    try:
        creds = service_account.Credentials.from_service_account_file(creds_path, scopes=SCOPES)
        logger.info("Using service account credentials")
    except Exception as e:
        logger.error(f'Failed to initialise service account credentials from {creds_path}: {e}')
        raise
        
    return build('calendar', 'v3', credentials=creds, cache_discovery=False)

def get_week_range(week: str = 'current') -> Tuple[datetime, datetime]:
    now = datetime.now(LOCAL_TZ)
    days_since_monday = now.weekday()
    current_monday = (now - timedelta(days = days_since_monday)).replace(hour = 0, minute = 0, second = 0, microsecond = 0)
    if week == 'next':
        current_monday += timedelta(days = 7)    
    return current_monday, current_monday + timedelta(days = 7)

def fetch_events(service, id: str, start: datetime, end: datetime) -> List[Dict[str, Any]]:
    try:
        events_result = service.events().list(
            calendarId = id,
            timeMin = start.isoformat(),
            timeMax = end.isoformat(),
            singleEvents = True,
            orderBy = 'startTime'
        ).execute()
        events = events_result.get('items', [])
        return events
    except Exception as e:
        logger.error(f'Failed to fetch calendar {id}: {e}')
        return []

def fetch_calendars(service, start: datetime, end: datetime) -> Dict[str, List[Dict[str, Any]]]:
    cal_ids = {
        'personal_one'   : os.getenv('GOOGLE_CALENDAR_PONE'),
        'personal_two'   : os.getenv('GOOGLE_CALENDAR_PTWO'),
        'personal_three' : os.getenv('GOOGLE_CALENDAR_PTHREE'),
        'work'           : os.getenv('GOOGLE_CALENDAR_WORK'),
    }

    all_events = {}
    for cal_name, cal_id in cal_ids.items():
        if not cal_id:
            all_events[cal_name] = []
        else:
            all_events[cal_name] = fetch_events(service, cal_id, start, end)
    
    return all_events

def get_event_times(event: Dict[str, Any], in_tz: str) -> Tuple[datetime, datetime]:
    # where a plain date is provided, it is a "naive" date and should be considered to _already_
    # be in the local timezone - ie. don't recast it with .astimezone() or it will be off by
    # eleven hours

    if 'dateTime' in event['start']:
        start_dt = datetime.fromisoformat(event['start']['dateTime'].replace('Z', '+00:00')).astimezone(in_tz)
    else:
        start_dt = datetime.fromisoformat(event['start']['date']).replace(tzinfo = in_tz)
    
    if 'dateTime' in event['end']:
        end_dt = datetime.fromisoformat(event['end']['dateTime'].replace('Z', '+00:00')).astimezone(in_tz)
    else:
        end_dt = datetime.fromisoformat(event['end']['date']).replace(tzinfo = in_tz)

    return start_dt, end_dt

def event_overlaps_chunk(event: Dict[str, Any], day: datetime, chunk_start: time, chunk_end: time) -> bool:
    e_start, e_end = get_event_times(event, LOCAL_TZ)
    
    chunk_start_dt = datetime.combine(day.date(), chunk_start, tzinfo = LOCAL_TZ)
    chunk_end_dt = datetime.combine(day.date(), chunk_end, tzinfo = LOCAL_TZ)

    return e_start < chunk_end_dt and e_end > chunk_start_dt

def paint_visuals(all_events: Dict[str, List[Dict[str, Any]]], week_start: datetime) -> List[Dict[str, Any]]:
    draw_commands = []
    x_position = 0
    now = datetime.now(LOCAL_TZ)

    for day_offset in range(7):
        day = week_start + timedelta(days = day_offset)

        full_day_start = datetime.combine(day.date(), FULL_DAY[0], tzinfo = LOCAL_TZ)
        full_day_end = datetime.combine(day.date(), FULL_DAY[1], tzinfo = LOCAL_TZ)

        is_weekend = day.weekday() >= 5

        if day.date() == now.date():
            spacer_colour = COLOURS['spacer']['today']
        elif is_weekend:
            spacer_colour = COLOURS['spacer']['weekend']
        else:
            spacer_colour = COLOURS['spacer']['weekday']

        if is_weekend:
            to_show = ['personal_one', 'personal_two', 'personal_three']
        else:
            to_show = ['personal_one', 'personal_two', 'personal_three', 'work']
        
        for cal_index, cal_type in enumerate(to_show):
            events = all_events.get(cal_type, [])
            colours = COLOURS[cal_type]

            has_full_day = False
            time_slots = [False for slot in TIME_CHUNKS]

            for event_index, event in enumerate(events):
                # test if this is a full day event
                event_start, event_end = get_event_times(event, LOCAL_TZ)
                if event_start <= full_day_start and event_end > full_day_end:
                    has_full_day = True
                    continue
                
                for chunk_index, (chunk_start, chunk_end) in enumerate(TIME_CHUNKS):
                    if event_overlaps_chunk(event, day, chunk_start, chunk_end):
                        time_slots[chunk_index] = True

            # full day indicator
            draw_commands.append(
                {'dp': [x_position + cal_index, 0, colours['active'] if has_full_day else colours['dim']]}
            )

            # row one, the day of week indicator, is drawn later

            # draw underlay
            draw_commands.append(
                {'dl': [x_position + cal_index, 2, x_position + cal_index, 8, colours['dim']]}
            )
            previous_colour = None
            for chunk_index, has_event in enumerate(time_slots):
                pixel_colour = colours['active'] if has_event else colours['dim']
                if has_event:
                    if pixel_colour == previous_colour:
                        draw_commands[-1]['dl'][3] += 1
                    else:
                        # a length 1 line so we can extend it later if needed
                        draw_commands.append(
                            {'dl': [x_position + cal_index, chunk_index + 2, x_position + cal_index, chunk_index + 2, pixel_colour]}
                        )
                previous_colour = pixel_colour
            
        # row one - the spacer
        draw_commands.append(
            {'dl': [x_position, 1, x_position + len(to_show) - 1, 1, spacer_colour]}
        )

        x_position += len(to_show) + 1
    
    # anneal any lines of length 1 back into dots (slightly smaller)
    for index, draw_command in enumerate(draw_commands):
        if 'dl' in draw_command:
            x_start, y_start, x_end, y_end, colour = draw_command['dl']
            if x_start == x_end and y_start == y_end:
                draw_commands[index] = {'dp': [x_start, y_start, colour]}

    return draw_commands

def list_available_calendars(service):
    """List all calendars accessible to this account"""
    try:
        calendar_list = service.calendarList().list().execute()
        
        logger.info("Available calendars:")
        for calendar in calendar_list.get('items', []):
            logger.info(f"  ID: {calendar['id']}")
            logger.info(f"  Summary: {calendar.get('summary', 'N/A')}")
            logger.info(f"  Access: {calendar.get('accessRole', 'N/A')}")
            logger.info("  ---")
        
        return calendar_list.get('items', [])
    except Exception as e:
        logger.error(f"Failed to list calendars: {e}")
        return []

def main():
    """Main script logic"""  
    try:
        week_start, week_end = get_week_range('current')
        service = get_calendar_service()
        all_events = fetch_calendars(service, week_start, week_end)
        draw_commands = paint_visuals(all_events, week_start)
        app_data = {
            'draw': draw_commands,
            'duration': 15
        }
        client = AwtrixClient()
        client.update_app("calendar_week", app_data)
        
        logger.info("Calendar events updated successfully!")
        
    except Exception as e:
        logger.error(f"Failed to update calendar display: {e}")
        raise e

if __name__ == "__main__":
    main()
