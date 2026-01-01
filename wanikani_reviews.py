#!/usr/bin/env python3
"""
WaniKani Reviews Display for Awtrix 3

Fetches outstanding review count from WaniKani and displays on Awtrix.

Environment variables required:
    WANIKANI_API_KEY: Your WaniKani API v2 token
    AWTRIX_HOST: IP/hostname of your Awtrix device
"""

import os
import sys
import requests
from datetime import datetime, timezone
from awtrix_client import AwtrixClient, build_app_data, logger

def get_wanikani_reviews() -> dict:
    api_key = os.getenv('WANIKANI_API_KEY')
    if not api_key:
        raise ValueError("WANIKANI_API_KEY environment variable is required")
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Wanikani-Revision': '20170710'  # API version
    }
    logger.info("Fetching WaniKani summary...")
    response = requests.get(
        'https://api.wanikani.com/v2/summary',
        headers=headers,
        timeout=10
    )
    response.raise_for_status()    
    data = response.json()
   
    reviews_available = 0
    lessons_available = 0
    # the wanikani data uses utc, so let's get the current time in that zone
    now = datetime.now(timezone.utc)

    for lesson_item in data['data']['lessons']:
        lesson_available_date = datetime.fromisoformat(lesson_item['available_at'])
        if lesson_available_date <= now:
            lessons_available += len(lesson_item['subject_ids'])
    
    for review_item in data['data']['reviews']:
        review_available_date = datetime.fromisoformat(review_item['available_at'])
        if review_available_date <= now:
            reviews_available += len(review_item['subject_ids'])

    next_reviews = data['data'].get('next_reviews_at')
    return {
        'reviews': reviews_available,
        'lessons': lessons_available,
        'next_reviews': next_reviews
    }

def format_wanikani_display(summary: dict) -> dict:
    reviews = summary['reviews']
    lessons = summary['lessons']
    
    reviews_t = f'{reviews:03d}'
    lessons_t = f'{lessons:03d}'

    reviews_w = len(reviews_t) * 3 + len(reviews_t) - 1
    lessons_w = len(lessons_t) * 3 + len(lessons_t) - 1

    draw_instructions = [
        {'dt': [
            32 - lessons_w, 
            3, 
            lessons_t, 
            '#6B6BFF' if lessons > 0 else '#6BFF6B'
        ]},
        {'dt': [
            9,
            0,
            reviews_t, 
            '#FF6B6B' if reviews > 0 else '#6BFF6B'
        ]},
    ]

    return build_app_data(
        text='',
        draw = draw_instructions,
        icon='1432',
        duration=15
    )

def main():
    try:
        summary = get_wanikani_reviews()
        logger.info(f"WaniKani summary: {summary['reviews']} reviews, {summary['lessons']} lessons")       
        app_data = format_wanikani_display(summary)
        
        client = AwtrixClient()
        client.update_app("wanikani", app_data)
        
        logger.info("WaniKani reviews updated successfully!")
        
    except Exception as e:
        logger.error(f"Failed to update WaniKani display: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
