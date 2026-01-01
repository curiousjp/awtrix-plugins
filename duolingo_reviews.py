#!/usr/bin/env python3
"""
Duolingo Streak Display for Awtrix 3

Fetches streak information from Duolingo and displays on Awtrix.

Environment variables required:
    DUOLINGO_USER: Your Duolingo username
    DUOLINGO_COOKIE: Full cookie string from browser session
    DUOLINGO_TZ: Timezone for calculating midnight (e.g., 'Australia/Melbourne')
    AWTRIX_HOST: IP/hostname of your Awtrix device
"""

import os
import sys
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from awtrix_client import AwtrixClient, build_app_data, logger

# Icon IDs
ICON_AUTH_FAILED = '10528'
ICON_STREAK_EXTENDED = '55815'
ICON_STREAK_NOT_EXTENDED = '17911'
ICON_STREAK_WARN = '54542'

def get_duolingo_data() -> dict:
    username = os.getenv('DUOLINGO_USER')
    cookie = os.getenv('DUOLINGO_COOKIE')

    print(cookie)

    if not username:
        raise ValueError("DUOLINGO_USER environment variable is required")
    if not cookie:
        raise ValueError("DUOLINGO_COOKIE environment variable is required")
    
    headers = {
        'Cookie': cookie,
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    logger.info(f"Fetching Duolingo data for user: {username}")
    
    try:
        response = requests.get(
            f'https://www.duolingo.com/users/{username}',
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 401:
            logger.warning("Authentication failed - cookie may be expired")
            return {'auth_failed': True}
        
        response.raise_for_status()
        data = response.json()
        
        return {
            'auth_failed': False,
            'streak_extended_today': data.get('streak_extended_today', False),
            'site_streak': data.get('site_streak', 0)
        }
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {e}")
        return {'auth_failed': True}

def calculate_time_until_midnight() -> tuple[str, str]:
    """Calculate time remaining until midnight in the configured timezone.
    Returns (formatted_time, color_code)"""
    
    tz_str = os.getenv('DUOLINGO_TZ', 'UTC')
    try:
        tz = ZoneInfo(tz_str)
    except Exception:
        logger.warning(f"Invalid timezone {tz_str}, using UTC")
        tz = ZoneInfo('UTC')
    
    now = datetime.now(tz)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    remaining = midnight - now
    
    hours = int(remaining.total_seconds() // 3600)
    minutes = int((remaining.total_seconds() % 3600) // 60)
    seconds = int(remaining.total_seconds() % 60)
    
    formatted = f"{hours:02d}:{minutes:02d}"
    
    # Determine color based on hours remaining
    if hours >= 4:
        color = '#FFFFFF'  # White
    elif hours >= 1:
        color = '#FFA500'  # Orange
    else:
        color = '#FF0000'  # Red
    
    return formatted, color

def format_duolingo_display(data: dict) -> dict:
    if data.get('auth_failed'):
        # Authentication failed - show cookie reminder
        return build_app_data(
            text='',
            draw=[
                {'dt': [9, 1, 'JWT'.center(8, ' '), '#FFFFFF']}
            ],
            icon=ICON_AUTH_FAILED,
            duration=15
        )
    
    streak_extended = data.get('streak_extended_today', False)
    
    if streak_extended:
        # Streak extended - show streak count in green
        site_streak = str(data.get('site_streak', 0)).center(8, ' ')
        return build_app_data(
            text='',
            draw=[
                {'dt': [9, 1, site_streak, '#00FF00']}
            ],
            icon=ICON_STREAK_EXTENDED,
            duration=15
        )
    else:
        # Streak not extended - show countdown
        time_str, color = calculate_time_until_midnight()
        return build_app_data(
            text='',
            draw=[
                {'dt': [9, 1, time_str.center(8, ' '), color]}
            ],
            icon=ICON_STREAK_WARN if color == '#FF0000' else ICON_STREAK_NOT_EXTENDED,
            duration=15
        )

def main():
    try:
        data = get_duolingo_data()
        
        if data.get('auth_failed'):
            logger.info("Displaying authentication failure message")
        else:
            logger.info(f"Duolingo data: streak_extended={data['streak_extended_today']}, "
                       f"site_streak={data['site_streak']}")
        
        app_data = format_duolingo_display(data)
        
        client = AwtrixClient()
        client.update_app("duolingo", app_data)
        
        logger.info("Duolingo display updated successfully!")
        
    except Exception as e:
        logger.error(f"Failed to update Duolingo display: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()