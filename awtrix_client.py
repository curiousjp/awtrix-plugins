#!/usr/bin/env python3
"""
Awtrix 3 HTTP Client Library

Simple library for pushing updates to Awtrix 3 displays from single-shot scripts.
Configuration via environment variables.
"""

import os
import requests
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class AwtrixConfig:
    """Configuration for Awtrix connection"""
    host: str
    username: Optional[str] = None
    password: Optional[str] = None
    
    @classmethod
    def from_env(cls) -> 'AwtrixConfig':
        """Load configuration from environment variables"""
        host = os.getenv('AWTRIX_HOST')
        if not host:
            raise ValueError("AWTRIX_HOST environment variable is required")
        
        return cls(
            host=host,
            username=os.getenv('AWTRIX_USERNAME'),
            password=os.getenv('AWTRIX_PASSWORD')
        )
    
    @property
    def base_url(self) -> str:
        """Get base URL for API calls"""
        return f"http://{self.host}/api"


class AwtrixClient:
    """Client for interacting with Awtrix 3 display"""
    
    def __init__(self, config: Optional[AwtrixConfig] = None):
        """
        Initialize client
        
        Args:
            config: AwtrixConfig instance, or None to load from environment
        """
        self.config = config or AwtrixConfig.from_env()
        self.session = requests.Session()
        
        # Set up authentication if provided
        if self.config.username and self.config.password:
            self.session.auth = (self.config.username, self.config.password)
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        """Make HTTP request with error handling"""
        url = f"{self.config.base_url}/{endpoint}"
        
        try:
            response = self.session.request(method, url, timeout=10, **kwargs)
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as e:
            logger.error(f"Request to {url} failed: {e}")
            raise
    
    def update_app(self, app_name: str, data: Dict[str, Any]) -> None:
        """
        Create or update a custom app
        
        Args:
            app_name: Name of the app (used in rotation)
            data: App data (text, icon, color, etc.)
        
        Example:
            client.update_app("wanikani", {
                "text": "42 reviews",
                "icon": "12345",
                "color": "#FF6B6B"
            })
        """
        logger.info(f"Updating app '{app_name}'")
        self._make_request("POST", f"custom?name={app_name}", json=data)
        logger.info(f"App '{app_name}' updated successfully")
    
    def delete_app(self, app_name: str) -> None:
        """
        Delete a custom app from rotation
        
        Args:
            app_name: Name of the app to delete
        """
        logger.info(f"Deleting app '{app_name}'")
        self._make_request("POST", f"custom?name={app_name}", data="")
        logger.info(f"App '{app_name}' deleted successfully")
    
    def send_notification(self, data: Dict[str, Any]) -> None:
        """
        Send a notification (interrupts current display)
        
        Args:
            data: Notification data (text, icon, hold, etc.)
        
        Example:
            client.send_notification({
                "text": "Door opened!",
                "icon": "1234",
                "hold": True
            })
        """
        logger.info("Sending notification")
        self._make_request("POST", "notify", json=data)
        logger.info("Notification sent successfully")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get device statistics"""
        response = self._make_request("GET", "stats")
        return response.json()
    
    def update_settings(self, settings: Dict[str, Any]) -> None:
        """Update device settings"""
        logger.info("Updating device settings")
        self._make_request("POST", "settings", json=settings)
        logger.info("Settings updated successfully")


def build_app_data(
    text: str,
    icon: Optional[str] = None,
    color: Optional[str] = None,
    duration: Optional[int] = None,
    lifetime: Optional[int] = None,
    draw: Optional[List[Dict[str, Any]]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Helper to build app data dictionary
    
    Args:
        text: Text to display
        icon: LaMetric icon ID or filename
        color: Hex color string or [R,G,B] array
        duration: How long to show app when it's active (seconds)
        lifetime: Auto-remove app after this many seconds
        draw: List of drawing commands
        **kwargs: Additional Awtrix parameters
    
    Returns:
        Dictionary ready for update_app()
    """
    data = {"text": text}
    
    if icon:
        data["icon"] = icon
    if color:
        data["color"] = color
    if duration:
        data["duration"] = duration
    if lifetime:
        data["lifetime"] = lifetime
    if draw:
        data["draw"] = draw
    
    # Add any additional parameters
    data.update(kwargs)
    
    return data

# Example usage
if __name__ == "__main__":
    # Make sure AWTRIX_HOST is set in environment
    client = AwtrixClient()
    
    # Update a simple app
    client.update_app("test", build_app_data(
        text="Hello Awtrix!",
        icon="1",
        color="#00FF00",
        duration=10
    ))
    
    print("Test app sent successfully!")
