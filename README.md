# Tally Auto Fetch - Desktop Application

## Overview
Tally Auto Fetch is a standalone Windows desktop application that automatically fetches invoices and financial data from Tally ERP and exports them to Google Sheets.

## Features
✅ Fetch Sales & Purchase invoices from Tally  
✅ Fetch Bank Balances  
✅ Auto-export to Google Sheets  
✅ Manual and automatic fetch modes  
✅ No console window (clean GUI only)  
✅ Works on ALL Windows computers  

## Installation

### Option 1: Run the Executable (EASIEST)
1. Navigate to the `dist` folder
2. Double-click **`TallyAutoFetch.exe`**
3. The application will start immediately
4. No installation required, works on any Windows machine

### Option 2: Run from Python
1. Make sure Python 3.8+ is installed
2. Double-click **`run_tally.bat`**
3. Application will start

## Setup

### 1. Google Sheets Configuration
Before first use, you need to set up Google Sheets authentication:

**Get Service Account Credentials:**
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project
3. Enable Google Sheets API
4. Create a Service Account
5. Download the JSON key file
6. Rename it to **`service_account.json`** and place in the application folder

**Get Your Sheet ID:**
1. Create a new Google Sheet
2. Copy the Sheet ID from the URL (the long alphanumeric string)
3. Create a file named **`sheet_id.txt`** 
4. Paste the Sheet ID in this file
5. Share the Google Sheet with the service account email

**Files needed in the application folder:**
- `service_account.json` - Service account credentials
- `sheet_id.txt` - Your Google Sheet ID

### 2. Tally Configuration
- Ensure Tally ERP is running on the same network
- Default Tally URL: `http://localhost:9000`
- Port 9000 must be accessible

## How to Use

### Launch Application
**Double-click `TallyAutoFetch.exe`** in the dist folder

### Manual Fetch
1. Click **"Fetch Now"** button
2. Data will be fetched from Tally
3. Results will be uploaded to Google Sheets
4. Status updates appear in the log window

### Automatic Fetch
1. Click **"Auto Start"** button (turns red)
2. Application will fetch data every 30 minutes
3. Click **"Stop Auto"** to stop automatic mode

## File Structure
```
tally2/
├── dist/
│   └── TallyAutoFetch.exe  ← Run this file
├── tally_fetch_all.py
├── service_account.json     ← Required (Google Sheets auth)
├── sheet_id.txt             ← Required (Google Sheet ID)
├── run_tally.bat            ← Alternative: Run with this
└── README.md
```

## Troubleshooting

### Application won't start
- Right-click `TallyAutoFetch.exe` → Run as Administrator
- Check if Windows Firewall is blocking it

### Google Sheets Error
- Verify `service_account.json` exists in the application folder
- Verify `sheet_id.txt` exists with correct Sheet ID
- Check that service account email has access to the Google Sheet
- Ensure internet connection is active

### No data fetched from Tally
- Check if Tally is running on your system
- Verify Tally port 9000 is accessible
- Check firewall settings

### Excel/Sheets not updating
- Verify internet connection
- Check Google Sheets API quota limits
- Refresh the Google Sheet in browser

## Distribution

To share this application with others:

1. **Give them the executable:** Copy `dist/TallyAutoFetch.exe` to them
2. **Include credentials:** Also provide `service_account.json` and `sheet_id.txt`
3. **No installation needed:** They can run it directly on any Windows PC

## Technical Details

- **Language:** Python 3.12
- **GUI Framework:** Tkinter
- **Packaging:** PyInstaller
- **Size:** ~100 MB (includes all dependencies)
- **Dependencies:** requests, lxml, gspread, oauth2client

## Support

If issues occur:
1. Check the log messages in the application window
2. Verify all configuration files are in the correct location
3. Ensure Tally and Internet are working properly

---
**Version 1.0** - January 2026
