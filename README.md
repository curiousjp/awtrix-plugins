# Awtrix 3 Plugin Scripts

Collection of Python scripts to display periodic updates on Awtrix 3 pixel clock displays.

## Architecture

Each "plugin" is a standalone Python script that runs periodically via systemd timers:
- `duolingo_reviews.py` - Display Duolingo stream info (runs quarter hour)
- `gcal_events.py` - Display upcoming Google Calendar events (runs every 30 min)
- `wanikani_reviews.py` - Display WaniKani review count (runs hourly)

All scripts use the shared `awtrix_client.py` library for communicating with Awtrix.

## Setup

### 1. Install Dependencies

```bash
# Core dependencies
pip install requests python-dotenv

# For Google Calendar support
pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client
```

You will need to download the relevant icons to your Awtrix unit. At the time of writing, these scripts used: 1432, 10528, 17911, 54542 and 55815.

### 2. Directory Structure

```bash
mkdir -p ~/.config/awtrix-plugins
cd ~/.config/awtrix-plugins
```

Copy these files:
- `awtrix_client.py` (library)
- `duolingo_reviews.py` (Duolingo script)
- `gcal_events.py` (Google Calendar script)
- `wanikani_reviews.py` (WaniKani script)

Make scripts executable:
```bash
chmod +x duolingo_reviews.py gcal_events.py wanikani_reviews.py 
```

### 3. Configuring Google Calendar

I use a service account for this, which has access to various calendars I use. Configuring it is beyond the scope of this document, but at a high level, the steps involved were:

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or use existing)
3. Enable "Google Calendar API"
4. Create Service Account:
   - Go to IAM & Admin → Service Accounts
   - Create service account
   - Download JSON key file
5. Save as `~/.config/awtrix-plugins/google_credentials.json`
6. Share the calendars you want to use with the service account's email:
   - Note the service account email (looks like `something@project-id.iam.gserviceaccount.com`)
   - In Google Calendar, share your calendar with this email address
   - Give it "See all event details" permission
7. Set `GOOGLE_CALENDAR_` variables to the specific calendar IDs you shared to the service account, i.e. go to Calendar Settings → Integrate calendar → Calendar ID

### 4. Configuration

Create `~/.config/awtrix-plugins/.env`:

```bash
cp .env.example ~/.config/awtrix-plugins/.env
nano ~/.config/awtrix-plugins/.env
```

Update the sample env file with the appropriate credentials. GOOGLE_CALENDAR_ tags can be left blank if you're not using them. The P prefixes (personal) show seven days a week, _WORK is skipped on Saturday and Sunday.

### 5. Install Systemd Timers

Copy systemd units from the systemd folder to the user systemd directory:

```bash
mkdir -p ~/.config/systemd/user
cp duolingo-awtrix.service ~/.config/systemd/user/
cp duolingo-awtrix.timer ~/.config/systemd/user/
cp gcal-awtrix.service ~/.config/systemd/user/
cp gcal-awtrix.timer ~/.config/systemd/user/
cp wanikani-awtrix.service ~/.config/systemd/user/
cp wanikani-awtrix.timer ~/.config/systemd/user/
```

You may need to customise these depending on the location of your plugins / .env file.

Enable and start timers:

```bash
# Reload systemd to see new units
systemctl --user daemon-reload

# Enable timers to start on boot
systemctl --user enable duolingo-awtrix.timer
systemctl --user enable gcal-awtrix.timer
systemctl --user enable wanikani-awtrix.timer

# Start timers now
systemctl --user start duolingo-awtrix.timer
systemctl --user start gcal-awtrix.timer
systemctl --user start wanikani-awtrix.timer

# Enable lingering so timers run even when not logged in
sudo loginctl enable-linger $USER
```

### 6. Verify and Monitor

```bash
# Check timer status
systemctl --user list-timers

# Check service logs
journalctl --user -u wanikani-awtrix.service -f

# Trigger a run manually (for testing)
systemctl --user start wanikani-awtrix.service
```

If you need to e.g. adjust update frequency down the road, start by editing the timer files:

```bash
nano ~/.config/systemd/user/wanikani-awtrix.timer
```

Change `OnUnitActiveSec=1h` to your preferred interval (e.g., `30min`, `2h`, `15min`)

Then reload:
```bash
systemctl --user daemon-reload
systemctl --user restart wanikani-awtrix.timer
```

## References

- [Awtrix 3 API Documentation](https://github.com/Blueforcer/awtrix3/blob/main/docs/api.md)
- [LaMetric Icon Gallery](https://developer.lametric.com/icons)
- [WaniKani API Documentation](https://docs.api.wanikani.com/)
- [Google Calendar API Documentation](https://developers.google.com/calendar/api)
