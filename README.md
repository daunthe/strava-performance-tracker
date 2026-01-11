# Strava Performance Tracker

A Python application that syncs your Strava running activities to Google Sheets for detailed analysis and tracking.

## What It Does

- Fetches running activities from Strava API
- Exports comprehensive activity data to Google Sheets
- Tracks detailed metrics: pace, heart rate, splits, elevation, etc.
- Maintains two sheets: Activities (summary) and Run Splits (per-kilometer breakdown)
- Supports multiple sync modes (incremental, full, date range)

## Features

### Activity Metrics
- Basic: Date, name, distance, duration, elevation gain
- Performance: Average/max speed, pace, heart rate, cadence
- Training: Suffer score, workout type, calories, power (watts)
- Environmental: Temperature, location (lat/lng), elevation high/low
- Social: Kudos count, achievement count, PR count
- Equipment: Device name, gear ID (shoes)

### Run Splits (Per Kilometer)
- Split-by-split pace analysis
- Elapsed and moving time per split
- Heart rate per split
- Elevation change per split
- Speed analysis

## Setup

### Prerequisites
1. **Strava API Access**
   - Create an app at https://www.strava.com/settings/api
   - Get your Client ID and Client Secret

2. **Google Sheets API Access**
   - Create a Google Cloud project
   - Enable Google Sheets API
   - Create a service account and download credentials JSON
   - Share your spreadsheet with the service account email

3. **Python Dependencies**
   ```bash
   pip install stravalib gspread oauth2client
   ```

### Configuration

Edit `strava_config.py`:

```python
# Strava credentials
STRAVA_CLIENT_ID = 'your_client_id'
STRAVA_CLIENT_SECRET = 'your_client_secret'

# Google Sheets
GOOGLE_CREDENTIALS_FILE = 'path/to/credentials.json'
SPREADSHEET_NAME = 'Your Spreadsheet Name'

# Sync settings
SYNC_MODE = 'incremental'  # or 'full', 'latest', 'date_range'
MAX_ACTIVITIES = 100  # Total activities to fetch before filtering
ACTIVITY_TYPES = ['Run']  # Filter to specific types
RATE_LIMIT_DELAY = 1.0  # Delay between API calls (seconds)
```

## Usage

### First Run
```bash
python strava_sync.py
```

On first run:
1. Open the authorization URL in your browser
2. Approve the app
3. Copy the redirect URL from your browser
4. Paste it into the terminal
5. Tokens will be saved to `tokens.json`

### Subsequent Runs
```bash
python strava_sync.py
```
Tokens are automatically refreshed when expired.

## Sync Modes

### Incremental (Recommended)
```python
SYNC_MODE = 'incremental'
```
Only syncs activities newer than the last sync date. Most efficient for regular use.

### Full
```python
SYNC_MODE = 'full'
MAX_ACTIVITIES = 100
```
Fetches the specified number of most recent activities.

### Latest
```python
SYNC_MODE = 'latest'
MAX_ACTIVITIES = 50
```
Same as full mode - fetches most recent activities.

### Date Range
```python
SYNC_MODE = 'date_range'
START_DATE = '2025-01-01'
END_DATE = '2025-12-31'
```
Fetches activities within a specific date range.

## Activity Type Filtering

Note: `MAX_ACTIVITIES` fetches total activities before filtering. If you want 20 runs and runs are ~20% of your activities, set `MAX_ACTIVITIES = 100`.

```python
ACTIVITY_TYPES = ['Run']  # Only runs
ACTIVITY_TYPES = ['Run', 'VirtualRun', 'TrailRun']  # All run types
ACTIVITY_TYPES = []  # All activity types
```

## Rate Limits

Strava API limits:
- 100 requests per 15 minutes
- 1,000 requests per day

The app makes 2 requests per activity (list + details). Adjust `RATE_LIMIT_DELAY` to stay under limits:
- `1.0` seconds = ~30 activities/minute (safe)
- `0.5` seconds = ~60 activities/minute (moderate)

## Google Sheets Structure

### Activities Sheet
One row per activity with all summary metrics.

### Run Splits Sheet
One row per kilometer split, referenced by Activity ID for easy joining/analysis.

## Files

- `strava_sync.py` - Main sync script
- `strava_config.py` - Configuration settings
- `tokens.json` - Strava OAuth tokens (auto-generated, keep private)
- `StravaPerfTrack/stravaperftrack-*.json` - Google service account credentials

## Troubleshooting

### "Rate limit exceeded"
- Increase `RATE_LIMIT_DELAY` to 1.0 or higher
- Reduce `MAX_ACTIVITIES`
- Wait 15 minutes for rate limit to reset

### "Spreadsheet not found"
- Verify spreadsheet name matches exactly
- Share spreadsheet with service account email from credentials JSON

### "Token expired"
- Delete `tokens.json` and re-authenticate

### Missing splits data
- Splits are only available for activities with GPS data
- Some activities may not have split data recorded

## Version History

**Current Version: 2026-01-10**
- Initial README creation
- Two-sheet structure (Activities + Run Splits)
- Comprehensive metric tracking
- Multiple sync modes
- Activity type filtering
- Rate limit handling
- Duration tracking in both minutes and seconds

---

Built with ❤️ for runners who love data
