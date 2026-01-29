import sys
import threading
import time
import requests
from lxml import etree
import tkinter as tk
from tkinter import scrolledtext, messagebox
import os
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
import csv
from datetime import datetime

# ================= CONFIG =================
TALLY_URL = "http://localhost:9000"
FROM_DATE = "2025-04-01"
TO_DATE = "2025-04-30"

# Performance settings for large datasets
REQUEST_TIMEOUT = 120  # Increased from 20 to 120 seconds
BATCH_SIZE = 500  # Process data in batches of 500 rows
RETRY_ATTEMPTS = 3  # Retry failed requests
RETRY_DELAY = 2  # Seconds between retries

# Find credential files - works both when run as script and as .exe
BASE_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
SERVICE_ACCOUNT_FILE = os.path.join(BASE_DIR, "service_account.json")
SHEET_ID_FILE = os.path.join(BASE_DIR, "sheet_id.txt")
FETCH_INTERVAL = 1800  # 30 min

# ================= GET CURRENT COMPANY =================
def get_current_company():
    """Get currently logged-in company from Tally"""
    log("Detecting current company from Tally...")
    
    # Try Method 1: Standard Company query
    xml_request1 = """
<ENVELOPE>
 <HEADER>
  <TALLYREQUEST>Export</TALLYREQUEST>
 </HEADER>
 <BODY>
  <DESC>
   <TDL>
    <TDLMESSAGE>
     <COLLECTION NAME="AllCompanies">
      <TYPE>Company</TYPE>
      <FETCH>Name</FETCH>
     </COLLECTION>
    </TDLMESSAGE>
   </TDL>
  </DESC>
 </BODY>
</ENVELOPE>
"""
    
    try:
        log("Trying Method 1: AllCompanies query...")
        response = requests.post(TALLY_URL, data=xml_request1, headers={"Content-Type":"application/xml"}, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        root = etree.fromstring(response.content, etree.XMLParser(recover=True))
        
        # Get first company name found
        companies = root.xpath("//COMPANY")
        if not companies:
            companies = root.xpath("//NAME[parent::COMPANY]")
        
        for comp in companies:
            company_name = comp.findtext("NAME", "")
            if not company_name and comp.tag == "NAME":
                company_name = comp.text
            
            if company_name:
                log(f"✓ Current company detected: {company_name}")
                return company_name
        
        log("Method 1: No company found in response")
        
    except Exception as e:
        log(f"Method 1 failed: {e}")
    
    # Try Method 2: Get first available company from ledgers
    log("Trying Method 2: Get company from ledgers...")
    xml_request2 = """
<ENVELOPE>
 <HEADER>
  <TALLYREQUEST>Export</TALLYREQUEST>
 </HEADER>
 <BODY>
  <DESC>
   <TDL>
    <TDLMESSAGE>
     <COLLECTION NAME="LedgerList">
      <TYPE>Ledger</TYPE>
      <FETCH>Name, Company</FETCH>
     </COLLECTION>
    </TDLMESSAGE>
   </TDL>
  </DESC>
 </BODY>
</ENVELOPE>
"""
    
    try:
        response = requests.post(TALLY_URL, data=xml_request2, headers={"Content-Type":"application/xml"}, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        root = etree.fromstring(response.content, etree.XMLParser(recover=True))
        
        # Extract company from first ledger
        ledgers = root.xpath("//LEDGER")
        for ledger in ledgers:
            company_name = ledger.findtext("COMPANY", "")
            if company_name:
                log(f"✓ Company detected from ledger: {company_name}")
                return company_name
        
        log("Method 2: No company found")
        
    except Exception as e:
        log(f"Method 2 failed: {e}")
    
    # Fallback: Try direct voucher fetch without company filter
    log("Trying Method 3: Detect from voucher response...")
    log("WARNING: Using fallback method - company detection incomplete")
    return "ALL"  # Will fetch all companies

# ================= HELPERS =================
def safe_float(val):
    try:
        return float(str(val).split()[0])
    except:
        return 0.0

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")

# ================= FETCH VOUCHERS =================
def fetch_vouchers(voucher_type, company_name):
    """Fetch vouchers for specific company or all if company is 'ALL'"""
    if not company_name:
        log(f"ERROR: Company name not provided for {voucher_type}")
        return []
    
    log(f"Fetching {voucher_type} vouchers from [{company_name}]...")

    # Build XML with or without company filter
    if company_name.upper() == "ALL":
        company_filter = ""
        log(f"  → Fetching from ALL companies")
    else:
        company_filter = f"<COMPANYNAMEINCLUDEDESC>{company_name}</COMPANYNAMEINCLUDEDESC>"
        log(f"  → Filtering by company: {company_name}")

    xml_request = f"""
<ENVELOPE>
 <HEADER>
  <TALLYREQUEST>Export Data</TALLYREQUEST>
 </HEADER>
 <BODY>
  <EXPORTDATA>
   <REQUESTDESC>
    <REPORTNAME>Voucher Register</REPORTNAME>
    <STATICVARIABLES>
     {company_filter}
     <VOUCHERTYPENAME>{voucher_type}</VOUCHERTYPENAME>
     <FROMDATE>{FROM_DATE}</FROMDATE>
     <TODATE>{TO_DATE}</TODATE>
     <EXPORTFORMAT>$$SysName:XML</EXPORTFORMAT>
    </STATICVARIABLES>
   </REQUESTDESC>
  </EXPORTDATA>
 </BODY>
</ENVELOPE>
"""
    
    # Log the request for debugging
    log(f"Request: Type={voucher_type}, Company={company_name}, Dates={FROM_DATE} to {TO_DATE}")
    
    try:
        log(f"Connecting to {TALLY_URL}...")
        response = requests.post(TALLY_URL, data=xml_request, headers={"Content-Type":"application/xml"}, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        if not response.content:
            log(f"WARNING: Empty response from Tally for {voucher_type}")
            return []
        
        log(f"Response received: {len(response.content)} bytes")
        
    except requests.exceptions.Timeout:
        log(f"ERROR: Request timeout after {REQUEST_TIMEOUT}s for {voucher_type}")
        return []
    except requests.exceptions.ConnectionError:
        log(f"ERROR: Cannot connect to Tally at {TALLY_URL}")
        return []
    except Exception as e:
        log(f"ERROR fetching {voucher_type}: {str(e)}")
        return []

    try:
        root = etree.fromstring(response.content, etree.XMLParser(recover=True))
        # Log response structure for debugging
        voucher_count = len(root.xpath("//VOUCHER"))
        log(f"Response contains {voucher_count} vouchers in XML")
        
    except Exception as e:
        log(f"ERROR parsing XML response for {voucher_type}: {e}")
        log(f"Response preview: {response.text[:500]}")
        return []

    rows = []
    invoice_count = 0

    for v in root.xpath("//VOUCHER"):
        invoice_count += 1
        inv_no = v.findtext("VOUCHERNUMBER","")
        inv_date = v.findtext("DATE","")
        party = v.findtext("PARTYLEDGERNAME","")

        cgst = sgst = igst = freight = insurance = tds = 0

        for l in v.xpath(".//LEDGERENTRIES.LIST"):
            lname = l.findtext("LEDGERNAME","").upper()
            amt = abs(safe_float(l.findtext("AMOUNT","0")))
            vat = abs(safe_float(l.findtext("VATEXPAMOUNT","0")))
            if "CGST" in lname: cgst += vat
            elif "SGST" in lname: sgst += vat
            elif "IGST" in lname: igst += vat
            elif "FREIGHT" in lname: freight += amt
            elif "INSURANCE" in lname: insurance += amt
            elif "TDS" in lname: tds += amt

        for item in v.xpath(".//ALLINVENTORYENTRIES.LIST|.//INVENTORYENTRIESOUT.LIST"):
            item_name = item.findtext("STOCKITEMNAME","")
            qty = safe_float(item.findtext("BILLEDQTY","0"))
            rate = safe_float(item.findtext("RATE","0"))
            amount = abs(safe_float(item.findtext("AMOUNT","0")))
            discount = abs(safe_float(item.findtext("DISCOUNT","0")))

            taxable = amount - discount
            invoice_total = taxable + cgst + sgst + igst + freight + insurance
            payable = invoice_total - tds

            row = [
                inv_date, inv_no, party,
                item_name, qty, rate, amount,
                discount, freight, insurance,
                taxable, cgst, sgst, igst,
                invoice_total, tds, payable
            ]
            rows.append(row)
    
    log(f"{voucher_type} Fetch Completed: {invoice_count} invoices")
    return rows

# ================= BANK BALANCES =================
def fetch_bank_balances():
    log("Fetching Bank Balances...")

    xml_request = """
<ENVELOPE>
 <HEADER>
  <TALLYREQUEST>Export</TALLYREQUEST>
 </HEADER>
 <BODY>
  <DESC>
   <TDL>
    <TDLMESSAGE>
     <COLLECTION NAME="BankLedgers">
      <TYPE>Ledger</TYPE>
      <FETCH>Name, Parent, AMOUNT</FETCH>
     </COLLECTION>
    </TDLMESSAGE>
   </TDL>
  </DESC>
 </BODY>
</ENVELOPE>
"""
    try:
        response = requests.post(TALLY_URL, data=xml_request, headers={"Content-Type":"application/xml"}, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        if not response.content:
            log(f"WARNING: Empty response from Tally for Bank Balances")
            return []
    except Exception as e:
        log(f"ERROR fetching Bank Balances: {e}")
        return []

    try:
        root = etree.fromstring(response.content, etree.XMLParser(recover=True))
    except Exception as e:
        log(f"ERROR parsing XML response for Bank Balances: {e}")
        return []
    banks = []
    for l in root.xpath("//LEDGER"):
        if l.findtext("PARENT","") == "Bank Accounts":
            name = l.findtext("NAME","")
            balance = safe_float(l.findtext("AMOUNT","0"))
            banks.append([name, balance])
    log(f"Bank Ledgers Fetched: {len(banks)}")
    return banks

def save_to_csv(filename, headers, data):
    """Save data to CSV file for backup/debugging"""
    try:
        filepath = os.path.join(BASE_DIR, filename)
        with open(filepath, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Only write headers if file is empty
            if os.path.getsize(filepath) == 0:
                writer.writerow(headers)
            writer.writerows(data)
        log(f"Data saved to {filename} ({len(data)} rows)")
        return filepath
    except Exception as e:
        log(f"ERROR saving to CSV: {e}")
        return None

# ================= GOOGLE SHEET =================
scope = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]
client = None
spreadsheet = None
SHEET_ID = None

def init_google_sheets():
    global client, spreadsheet, SHEET_ID
    try:
        if not os.path.exists(SERVICE_ACCOUNT_FILE):
            raise FileNotFoundError(f"Service account file not found: {SERVICE_ACCOUNT_FILE}")
        if not os.path.exists(SHEET_ID_FILE):
            raise FileNotFoundError(f"Sheet ID file not found: {SHEET_ID_FILE}")
        
        creds = ServiceAccountCredentials.from_json_keyfile_name(SERVICE_ACCOUNT_FILE, scope)
        client = gspread.authorize(creds)
        with open(SHEET_ID_FILE) as f:
            SHEET_ID = f.read().strip()
        spreadsheet = client.open_by_key(SHEET_ID)
        log("Google Sheets initialized successfully")
        return True
    except Exception as e:
        log(f"ERROR initializing Google Sheets: {e}")
        return False

def update_sheet(title, headers, data, append_mode=True):
    """Update sheet with data in batches (optimized for large datasets)"""
    global spreadsheet
    if spreadsheet is None:
        log(f"ERROR: Google Sheets not initialized. Cannot update {title}")
        return
    
    if not data:
        log(f"No data to update for {title}")
        return
    
    total_rows = len(data)
    log(f"Updating Sheet: {title} | Mode: {'APPEND' if append_mode else 'REPLACE'} | Total Rows: {total_rows}")
    
    try:
        ws = spreadsheet.worksheet(title)
        is_new_sheet = False
    except:
        try:
            # Create sheet with enough rows for large datasets
            rows_needed = max(2000, total_rows + 100)
            ws = spreadsheet.add_worksheet(title=title, rows=rows_needed, cols=25)
            is_new_sheet = True
            log(f"Created new worksheet: {title}")
        except Exception as e:
            log(f"ERROR creating worksheet {title}: {e}")
            return

    try:
        if is_new_sheet:
            # For new sheet, add headers first
            ws.append_row(headers)
            
            # Batch append data (avoid timeout on large datasets)
            for i in range(0, total_rows, BATCH_SIZE):
                batch = data[i:i+BATCH_SIZE]
                ws.append_rows(batch, value_input_option="USER_ENTERED")
                batch_num = (i // BATCH_SIZE) + 1
                log(f"  Batch {batch_num}: {len(batch)} rows added")
                time.sleep(1)  # Small delay between batches to avoid rate limiting
            
            log(f"Sheet {title} created with headers and {total_rows} data rows")
            
        elif append_mode:
            # Append mode: add data in batches without clearing
            for i in range(0, total_rows, BATCH_SIZE):
                batch = data[i:i+BATCH_SIZE]
                ws.append_rows(batch, value_input_option="USER_ENTERED")
                batch_num = (i // BATCH_SIZE) + 1
                log(f"  Batch {batch_num}: {len(batch)} rows appended")
                time.sleep(1)  # Delay to avoid rate limiting
            
            log(f"Sheet {title} updated - {total_rows} rows appended in {(total_rows // BATCH_SIZE) + 1} batches")
            
        else:
            # Replace mode - clear and add fresh data
            ws.clear()
            ws.append_row(headers)
            
            for i in range(0, total_rows, BATCH_SIZE):
                batch = data[i:i+BATCH_SIZE]
                ws.append_rows(batch, value_input_option="USER_ENTERED")
                batch_num = (i // BATCH_SIZE) + 1
                log(f"  Batch {batch_num}: {len(batch)} rows added")
                time.sleep(1)
            
            log(f"Sheet {title} replaced with {total_rows} rows")
            
    except Exception as e:
        log(f"ERROR updating sheet {title}: {e}")
        log(f"Note: If batch update fails, try reducing BATCH_SIZE in config")

# ================= GUI APP =================
class TallyApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Tally Auto Fetch")
        self.root.geometry("700x500")
        self.root.resizable(False, False)
        
        # Title
        title_frame = tk.Frame(root, bg="#2c3e50", height=50)
        title_frame.pack(fill=tk.X)
        title_label = tk.Label(title_frame, text="Tally Auto Fetch", font=("Arial", 16, "bold"), bg="#2c3e50", fg="white")
        title_label.pack(pady=10)
        
        # Status Label
        self.status_label = tk.Label(root, text="Status: Idle", font=("Arial", 11), fg="#27ae60", bg="white")
        self.status_label.pack(pady=10)
        
        # Button Frame
        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=10)
        
        self.fetch_btn = tk.Button(btn_frame, text="Fetch Now", command=self.manual_fetch, 
                                   font=("Arial", 11, "bold"), bg="#3498db", fg="white", 
                                   padx=20, pady=10, relief=tk.RAISED)
        self.fetch_btn.pack(side=tk.LEFT, padx=5)
        
        self.auto_btn = tk.Button(btn_frame, text="Auto Start", command=self.start_auto, 
                                  font=("Arial", 11, "bold"), bg="#27ae60", fg="white", 
                                  padx=20, pady=10, relief=tk.RAISED)
        self.auto_btn.pack(side=tk.LEFT, padx=5)
        
        # Log Display
        log_label = tk.Label(root, text="Logs:", font=("Arial", 10, "bold"))
        log_label.pack(anchor="w", padx=10, pady=(10, 0))
        
        self.log_display = scrolledtext.ScrolledText(root, height=15, width=85, 
                                                     font=("Courier", 8), bg="#ecf0f1")
        self.log_display.pack(padx=10, pady=5)
        
        self.auto_running = False
        self.auto_lock = threading.Lock()
        self.is_fetching = False
        
        # Initialize Google Sheets on startup
        if not init_google_sheets():
            self.update_log("WARNING: Google Sheets initialization failed. Sheet updates will not work.")
        
        threading.Thread(target=self.auto_loop, daemon=True).start()

    def update_status(self, msg):
        self.status_label.config(text=msg)
        self.root.update()

    def update_log(self, msg):
        self.log_display.insert(tk.END, msg + "\n")
        self.log_display.see(tk.END)
        self.root.update()

    def manual_fetch(self):
        if self.is_fetching:
            self.update_log("Fetch already in progress...")
            return
        self.fetch_btn.config(state=tk.DISABLED)
        threading.Thread(target=self.fetch_all, daemon=True).start()

    def start_auto(self):
        with self.auto_lock:
            self.auto_running = not self.auto_running
        if self.auto_running:
            self.auto_btn.config(bg="#e74c3c", text="Stop Auto")
            self.update_status("Status: Auto mode ON")
        else:
            self.auto_btn.config(bg="#27ae60", text="Auto Start")
            self.update_status("Status: Auto mode OFF")

    def auto_loop(self):
        while True:
            with self.auto_lock:
                should_fetch = self.auto_running
            if should_fetch:
                self.fetch_all()
                time.sleep(FETCH_INTERVAL)
            else:
                time.sleep(5)

    def fetch_all(self):
        try:
            self.is_fetching = True
            self.update_status("Status: Fetching...")

            self.update_log("=========== FETCH STARTED ===========")
            self.update_log(f"Request Timeout: {REQUEST_TIMEOUT}s | Batch Size: {BATCH_SIZE} rows")
            
            # Detect current company
            current_company = get_current_company()
            if not current_company:
                self.update_log("ERROR: Could not detect current company. Make sure you're logged into Tally.")
                self.update_status("Status: Error - No company detected")
                return
            
            self.update_log(f"Current Company: [{current_company}]")

            headers = [
                "Invoice Date","Invoice No","Party Name",
                "Item","Qty","Rate","Amount","Discount",
                "Freight","Insurance","Taxable Value",
                "CGST","SGST","IGST",
                "Invoice Total","TDS","Net Payable"
            ]

            # ---- Fetch Sales Register (APPEND MODE)
            self.update_log(f"\n--- Fetching Sales Register ---")
            start_time = time.time()
            sales_rows = fetch_vouchers("Sales", current_company)
            elapsed = time.time() - start_time
            self.update_log(f"Sales: Fetched {len(sales_rows)} rows in {elapsed:.1f}s")
            
            if sales_rows:
                self.update_log(f"Uploading {len(sales_rows)} sales rows to Google Sheets...")
                update_sheet("Sales Register", headers, sales_rows, append_mode=True)
                # Also save to CSV as backup
                csv_path = save_to_csv("Sales_Register_backup.csv", headers, sales_rows)
                if csv_path:
                    self.update_log(f"Backup saved: {csv_path}")
            else:
                self.update_log("No sales data found for this period")

            # ---- Fetch Purchase Register (APPEND MODE)
            self.update_log(f"\n--- Fetching Purchase Register ---")
            start_time = time.time()
            purchase_rows = fetch_vouchers("Purchase", current_company)
            elapsed = time.time() - start_time
            self.update_log(f"Purchase: Fetched {len(purchase_rows)} rows in {elapsed:.1f}s")
            
            if purchase_rows:
                self.update_log(f"Uploading {len(purchase_rows)} purchase rows to Google Sheets...")
                update_sheet("Purchase Register", headers, purchase_rows, append_mode=True)
                # Also save to CSV as backup
                csv_path = save_to_csv("Purchase_Register_backup.csv", headers, purchase_rows)
                if csv_path:
                    self.update_log(f"Backup saved: {csv_path}")
            else:
                self.update_log("No purchase data found for this period")

            # ---- Bank Balances (REPLACE - always fresh)
            self.update_log(f"\n--- Fetching Bank Balances ---")
            banks = fetch_bank_balances()
            self.update_log(f"Bank Balances: Fetched {len(banks)} accounts")
            if banks:
                update_sheet("Bank Balances", ["Bank Name","Balance"], banks, append_mode=False)
            else:
                self.update_log("No bank data found")

            self.update_log("=========== FETCH COMPLETED ==========\n")
            self.update_status("Status: Last fetch completed ✓")
        except Exception as e:
            self.update_log(f"ERROR: {str(e)}")
            self.update_status(f"Status: Error - {str(e)}")
        finally:
            self.is_fetching = False
            self.fetch_btn.config(state=tk.NORMAL)

# ================= RUN =================
if __name__ == "__main__":
    root = tk.Tk()
    app = TallyApp(root)
    root.mainloop()
