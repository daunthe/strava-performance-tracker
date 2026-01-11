import json
import os
from datetime import datetime, timedelta
import time
from stravalib.client import Client
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from strava_config import (
    STRAVA_CLIENT_ID, 
    STRAVA_CLIENT_SECRET, 
    GOOGLE_CREDENTIALS_FILE, 
    SPREADSHEET_NAME,
    SYNC_MODE,
    MAX_ACTIVITIES,
    ACTIVITY_TYPES,
    START_DATE,
    END_DATE,
    RATE_LIMIT_DELAY
)

# File to store Strava tokens
TOKEN_FILE = 'tokens.json'

def save_tokens(access_token, refresh_token, expires_at):
    """Save Strava tokens to a file"""
    tokens = {
        'access_token': access_token,
        'refresh_token': refresh_token,
        'expires_at': expires_at
    }
    with open(TOKEN_FILE, 'w') as f:
        json.dump(tokens, f)
    print("✓ Tokens saved successfully")

def load_tokens():
    """Load Strava tokens from file"""
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, 'r') as f:
            return json.load(f)
    return None

def is_token_expired(expires_at):
    """Check if token is expired"""
    return datetime.now().timestamp() >= expires_at

def authenticate_strava():
    """Authenticate with Strava API"""
    client = Client()
    
    # Check if we have saved tokens
    tokens = load_tokens()
    
    if tokens:
        print("Found saved tokens...")
        
        # Check if token is expired
        if is_token_expired(tokens['expires_at']):
            print("Token expired. Refreshing...")
            refresh_response = client.refresh_access_token(
                client_id=STRAVA_CLIENT_ID,
                client_secret=STRAVA_CLIENT_SECRET,
                refresh_token=tokens['refresh_token']
            )
            save_tokens(
                refresh_response['access_token'],
                refresh_response['refresh_token'],
                refresh_response['expires_at']
            )
            client.access_token = refresh_response['access_token']
        else:
            print("Token still valid!")
            client.access_token = tokens['access_token']
    else:
        print("No saved tokens found. Starting first-time authentication...")
        print("\n" + "="*60)
        
        # Generate authorization URL
        authorize_url = client.authorization_url(
            client_id=STRAVA_CLIENT_ID,
            redirect_uri='http://localhost',
            scope=['read_all', 'activity:read_all', 'profile:read_all']
        )
        
        print("1. Open this URL in your browser:")
        print(f"\n{authorize_url}\n")
        print("2. Authorize the app")
        print("3. You'll be redirected to a localhost URL that won't load")
        print("4. Copy the ENTIRE URL from your browser's address bar")
        print("="*60 + "\n")
        
        # Get the redirect URL from user
        redirect_url = input("Paste the full redirect URL here: ").strip()
        
        # Extract the code from the URL
        code = redirect_url.split('code=')[1].split('&')[0]
        
        # Exchange code for token
        print("\nExchanging code for access token...")
        token_response = client.exchange_code_for_token(
            client_id=STRAVA_CLIENT_ID,
            client_secret=STRAVA_CLIENT_SECRET,
            code=code
        )
        
        # Save tokens
        save_tokens(
            token_response['access_token'],
            token_response['refresh_token'],
            token_response['expires_at']
        )
        
        client.access_token = token_response['access_token']
        print("✓ Authentication successful!\n")
    
    return client

def get_google_sheets():
    """Connect to Google Sheets and return both activity and splits sheets"""
    print("Connecting to Google Sheets...")
    
    scope = [
        'https://spreadsheets.google.com/feeds',
        'https://www.googleapis.com/auth/drive'
    ]
    
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        GOOGLE_CREDENTIALS_FILE, 
        scope
    )
    gc = gspread.authorize(creds)
    
    # Open the spreadsheet
    spreadsheet = gc.open(SPREADSHEET_NAME)
    
    # Get or create "Activities" sheet
    try:
        activity_sheet = spreadsheet.worksheet('Activities')
    except:
        activity_sheet = spreadsheet.add_worksheet(title='Activities', rows=1000, cols=35)
    
    # Get or create "Run Splits" sheet
    try:
        splits_sheet = spreadsheet.worksheet('Run Splits')
    except:
        splits_sheet = spreadsheet.add_worksheet(title='Run Splits', rows=5000, cols=15)
    
    print(f"✓ Connected to '{SPREADSHEET_NAME}'\n")
    
    return activity_sheet, splits_sheet

def get_last_sync_date(sheet):
    """Get the date of the last synced activity"""
    try:
        # Get all dates from column B (skip header, column A is Activity ID)
        dates = sheet.col_values(2)[1:]
        if dates:
            # Parse the most recent date
            latest_date = max(datetime.strptime(d, '%Y-%m-%d') for d in dates if d)
            print(f"Last sync date: {latest_date.strftime('%Y-%m-%d')}")
            return latest_date
        return None
    except Exception as e:
        print(f"Could not determine last sync date: {e}")
        return None

def setup_sheet_headers(activity_sheet, splits_sheet):
    """Set up column headers if they don't exist"""
    try:
        # Activity sheet headers
        first_row = activity_sheet.row_values(1)
        if not first_row or first_row[0] != 'Activity ID':
            print("Setting up Activities sheet headers...")
            headers = [
                'Activity ID', 'Date', 'Name', 'Type', 'Distance (km)', 
                'Duration (min)', 'Duration (sec)', 'Elevation Gain (m)', 
                'Average Speed (km/h)', 'Max Speed (km/h)',
                'Average HR', 'Max HR', 'Calories',
                'Average Cadence', 'Average Watts', 'Kilojoules',
                'Suffer Score', 'Moving Time (min)', 'Moving Time (sec)', 
                'Elapsed Time (min)', 'Elapsed Time (sec)',
                'Average Pace (min/km)', 'Workout Type', 'Perceived Exertion',
                'Start Lat', 'Start Lng', 'Elev High (m)', 'Elev Low (m)',
                'Device Name', 'Gear ID', 'Average Temp (°C)',
                'Achievement Count', 'Kudos Count', 'PR Count',
                'Description', 'Trainer', 'Commute', 'Private', 'Best Effort Count'
            ]
            activity_sheet.insert_row(headers, index=1)
            print("✓ Activities headers created")
        
        # Splits sheet headers
        splits_first_row = splits_sheet.row_values(1)
        if not splits_first_row or splits_first_row[0] != 'Activity ID':
            print("Setting up Run Splits sheet headers...")
            splits_headers = [
                'Activity ID', 'Activity Name', 'Activity Date', 
                'Split Number', 'Distance (km)', 'Elapsed Time (min:sec)', 'Elapsed Time (sec)',
                'Moving Time (min:sec)', 'Moving Time (sec)', 'Pace (min/km)', 'Average Speed (km/h)',
                'Average HR', 'Elevation Difference (m)'
            ]
            splits_sheet.insert_row(splits_headers, index=1)
            print("✓ Run Splits headers created\n")
    except Exception as e:
        print(f"Error setting up headers: {e}")

def sync_activities(client, activity_sheet, splits_sheet):
    """Fetch activities from Strava and sync to Google Sheets"""
    print("Fetching activities from Strava...")
    print(f"Sync mode: {SYNC_MODE}")
    
    # Determine fetch parameters based on sync mode
    if SYNC_MODE == 'incremental':
        # Get last sync date and fetch only new activities
        last_sync = get_last_sync_date(activity_sheet)
        if last_sync:
            after_date = last_sync + timedelta(days=1)
            activities = client.get_activities(after=after_date, limit=MAX_ACTIVITIES)
            print(f"Fetching activities after {after_date.strftime('%Y-%m-%d')}...")
        else:
            activities = client.get_activities(limit=MAX_ACTIVITIES)
            print(f"First sync - fetching last {MAX_ACTIVITIES} activities...")
    
    elif SYNC_MODE == 'full':
        # Fetch specified number of most recent activities
        activities = client.get_activities(limit=MAX_ACTIVITIES)
        print(f"Fetching last {MAX_ACTIVITIES} activities (full sync)...")
    
    elif SYNC_MODE == 'latest':
        # Fetch only the most recent activities
        activities = client.get_activities(limit=MAX_ACTIVITIES)
        print(f"Fetching {MAX_ACTIVITIES} most recent activities...")
    
    elif SYNC_MODE == 'date_range':
        # Fetch activities within a date range
        if START_DATE and END_DATE:
            start = datetime.strptime(START_DATE, '%Y-%m-%d')
            end = datetime.strptime(END_DATE, '%Y-%m-%d')
            activities = client.get_activities(after=start, before=end)
            print(f"Fetching activities between {START_DATE} and {END_DATE}...")
        elif START_DATE:
            start = datetime.strptime(START_DATE, '%Y-%m-%d')
            activities = client.get_activities(after=start, limit=MAX_ACTIVITIES)
            print(f"Fetching activities after {START_DATE}...")
        else:
            print("Error: date_range mode requires START_DATE")
            return 0
    else:
        print(f"Error: Unknown sync mode '{SYNC_MODE}'")
        return 0
    
    # Convert to list and filter by activity type if specified
    activities_list = list(activities)
    total_fetched = len(activities_list)
    print(f"Fetched {total_fetched} total activities from Strava")
    
    # Show unique activity types found
    unique_types = set(a.type for a in activities_list)
    print(f"Activity types found: {', '.join(sorted(unique_types))}")
    
    if ACTIVITY_TYPES:
        before_filter = len(activities_list)
        activities_list = [a for a in activities_list if a.type in ACTIVITY_TYPES]
        print(f"Filtered from {before_filter} to {len(activities_list)} activities of type(s): {', '.join(ACTIVITY_TYPES)}")
    
    # Sort by date (oldest first)
    activities_list.sort(key=lambda x: x.start_date_local)
    
    if not activities_list:
        print("No new activities to sync!")
        return 0
    
    print(f"Found {len(activities_list)} activities to sync\n")
    
    # Collect all rows to batch write
    all_rows = []
    
    # Process each activity
    synced_count = 0
    for i, activity in enumerate(activities_list, 1):
        print(f"Syncing {i}/{len(activities_list)}: {activity.name} ({activity.type})")
        
        # Fetch detailed activity data to get all fields including calories
        try:
            detailed_activity = client.get_activity(activity.id)
            time.sleep(RATE_LIMIT_DELAY)  # Rate limiting for detail fetch
        except Exception as e:
            print(f"  ✗ Error fetching details: {e}")
            detailed_activity = activity  # Fall back to summary data
        
        # Double-check activity type filter (safety check)
        if ACTIVITY_TYPES and detailed_activity.type not in ACTIVITY_TYPES:
            print(f"  ! Skipping {detailed_activity.type} activity (filtered)")
            continue
        
        # Calculate average pace for running activities (min/km)
        avg_pace = ''
        if detailed_activity.type == 'Run' and detailed_activity.moving_time and detailed_activity.distance:
            pace_seconds_per_km = (detailed_activity.moving_time.total_seconds() / (float(detailed_activity.distance) / 1000))
            pace_min = int(pace_seconds_per_km // 60)
            pace_sec = int(pace_seconds_per_km % 60)
            avg_pace = f"{pace_min}:{pace_sec:02d}"
        
        # Extract GPS coordinates (handle both list and LatLon object)
        start_lat = ''
        start_lng = ''
        if detailed_activity.start_latlng:
            try:
                if hasattr(detailed_activity.start_latlng, '__iter__'):
                    start_lat = detailed_activity.start_latlng[0]
                    start_lng = detailed_activity.start_latlng[1]
                else:
                    start_lat = getattr(detailed_activity.start_latlng, 'lat', '')
                    start_lng = getattr(detailed_activity.start_latlng, 'lon', '')
            except:
                pass
        
        # Collect splits data for separate sheet
        activity_splits = []
        if hasattr(detailed_activity, 'splits_metric') and detailed_activity.splits_metric:
            try:
                for split in detailed_activity.splits_metric:
                    split_num = split.split
                    elapsed_sec = split.elapsed_time.total_seconds() if hasattr(split.elapsed_time, 'total_seconds') else split.elapsed_time
                    moving_sec = split.moving_time.total_seconds() if hasattr(split.moving_time, 'total_seconds') else split.moving_time
                    
                    # Calculate pace
                    distance_km = float(split.distance) / 1000 if split.distance else 1
                    pace_sec_per_km = elapsed_sec / distance_km
                    pace_min = int(pace_sec_per_km // 60)
                    pace_s = int(pace_sec_per_km % 60)
                    
                    activity_splits.append({
                        'split_num': split_num,
                        'distance_km': round(distance_km, 2),
                        'elapsed_time': f"{int(elapsed_sec // 60)}:{int(elapsed_sec % 60):02d}",
                        'elapsed_sec': int(elapsed_sec),
                        'moving_time': f"{int(moving_sec // 60)}:{int(moving_sec % 60):02d}",
                        'moving_sec': int(moving_sec),
                        'pace': f"{pace_min}:{pace_s:02d}",
                        'avg_speed': round(float(split.average_speed) * 3.6, 2) if split.average_speed else '',
                        'avg_hr': int(split.average_heartrate) if hasattr(split, 'average_heartrate') and split.average_heartrate else '',
                        'elev_diff': float(split.elevation_difference) if split.elevation_difference else 0
                    })
            except Exception as e:
                print(f"  ! Could not extract splits: {e}")
        
        # Count best efforts
        best_effort_count = len(detailed_activity.best_efforts) if detailed_activity.best_efforts else 0
        
        # Prepare row data with detailed information
        row_data = [
            int(detailed_activity.id),
            detailed_activity.start_date_local.strftime('%Y-%m-%d %H:%M:%S'),
            detailed_activity.name,
            detailed_activity.type,
            round(float(detailed_activity.distance) / 1000, 2) if detailed_activity.distance else 0,
            round(detailed_activity.moving_time.total_seconds() / 60, 1) if detailed_activity.moving_time else 0,
            int(detailed_activity.moving_time.total_seconds()) if detailed_activity.moving_time else 0,
            float(detailed_activity.total_elevation_gain) if detailed_activity.total_elevation_gain else 0,
            round(float(detailed_activity.average_speed) * 3.6, 2) if detailed_activity.average_speed else 0,
            round(float(detailed_activity.max_speed) * 3.6, 2) if detailed_activity.max_speed else 0,
            float(detailed_activity.average_heartrate) if detailed_activity.average_heartrate else '',
            float(detailed_activity.max_heartrate) if detailed_activity.max_heartrate else '',
            float(detailed_activity.calories) if detailed_activity.calories else '',
            float(detailed_activity.average_cadence) if detailed_activity.average_cadence else '',
            float(detailed_activity.average_watts) if detailed_activity.average_watts else '',
            float(detailed_activity.kilojoules) if detailed_activity.kilojoules else '',
            float(detailed_activity.suffer_score) if detailed_activity.suffer_score else '',
            round(detailed_activity.moving_time.total_seconds() / 60, 1) if detailed_activity.moving_time else 0,
            int(detailed_activity.moving_time.total_seconds()) if detailed_activity.moving_time else 0,
            round(detailed_activity.elapsed_time.total_seconds() / 60, 1) if detailed_activity.elapsed_time else 0,
            int(detailed_activity.elapsed_time.total_seconds()) if detailed_activity.elapsed_time else 0,
            avg_pace,
            getattr(detailed_activity, 'workout_type', ''),
            getattr(detailed_activity, 'perceived_exertion', ''),
            start_lat,
            start_lng,
            float(detailed_activity.elev_high) if detailed_activity.elev_high else '',
            float(detailed_activity.elev_low) if detailed_activity.elev_low else '',
            getattr(detailed_activity, 'device_name', ''),
            getattr(detailed_activity, 'gear_id', ''),
            float(detailed_activity.average_temp) if detailed_activity.average_temp else '',
            int(detailed_activity.achievement_count) if detailed_activity.achievement_count else 0,
            int(detailed_activity.kudos_count) if detailed_activity.kudos_count else 0,
            int(detailed_activity.pr_count) if detailed_activity.pr_count else 0,
            (detailed_activity.description or '').replace('\n', ' ').strip(),
            'Yes' if detailed_activity.trainer else 'No',
            'Yes' if detailed_activity.commute else 'No',
            'Yes' if detailed_activity.private else 'No',
            best_effort_count
        ]
        
        # Add to batch
        all_rows.append(row_data)
        
        # Store splits with activity reference
        for split_data in activity_splits:
            splits_row = [
                int(detailed_activity.id),
                detailed_activity.name,
                detailed_activity.start_date_local.strftime('%Y-%m-%d'),
                split_data['split_num'],
                split_data['distance_km'],
                split_data['elapsed_time'],
                split_data['elapsed_sec'],
                split_data['moving_time'],
                split_data['moving_sec'],
                split_data['pace'],
                split_data['avg_speed'],
                split_data['avg_hr'],
                split_data['elev_diff']
            ]
            all_rows.append(('split', splits_row))
        
        synced_count += 1
    
    # Separate activity rows and split rows
    activity_rows = []
    split_rows = []
    
    for row in all_rows:
        if isinstance(row, tuple) and row[0] == 'split':
            split_rows.append(row[1])
        else:
            activity_rows.append(row)
    
    # Write all rows at once to avoid alignment issues
    if activity_rows or split_rows:
        try:
            if activity_rows:
                print(f"\nWriting {len(activity_rows)} activities to Activities sheet...")
                activity_sheet.append_rows(activity_rows, value_input_option='RAW')
            
            if split_rows:
                print(f"Writing {len(split_rows)} splits to Run Splits sheet...")
                splits_sheet.append_rows(split_rows, value_input_option='RAW')
            
            print(f"✓ Successfully synced {synced_count} activities with {len(split_rows)} total splits!")
        except Exception as e:
            print(f"✗ Error writing to sheet: {e}")
            return 0
    
    return synced_count

def main():
    """Main function to run the sync"""
    print("\n" + "="*60)
    print("STRAVA TO GOOGLE SHEETS SYNC")
    print("="*60 + "\n")
    
    try:
        # Authenticate with Strava
        client = authenticate_strava()
        
        # Connect to Google Sheets
        activity_sheet, splits_sheet = get_google_sheets()
        
        # Setup headers if needed
        setup_sheet_headers(activity_sheet, splits_sheet)
        
        # Sync activities
        sync_activities(client, activity_sheet, splits_sheet)
        
        print("\n" + "="*60)
        print("SYNC COMPLETE!")
        print("="*60 + "\n")
        
    except FileNotFoundError as e:
        print(f"\n✗ Error: Could not find file - {e}")
        print("Make sure 'credentials.json' is in the same folder as this script")
    except gspread.exceptions.SpreadsheetNotFound:
        print(f"\n✗ Error: Could not find spreadsheet '{SPREADSHEET_NAME}'")
        print("Make sure:")
        print("1. The spreadsheet name matches exactly")
        print("2. You've shared it with your service account email")
    except Exception as e:
        print(f"\n✗ An error occurred: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()