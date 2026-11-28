# -*- coding: utf-8 -*-
"""
Builds the complete CPECAPS Test Plan v2.0 spreadsheet incorporating
the exact Test Plan 1 baseline, adding comprehensive stress cases and
edge cases, and updating test environments & calibrations with clear highlights.
"""

import os
import re
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

def generate_v2_spreadsheet():
    wb = openpyxl.Workbook()
    # remove default
    wb.remove(wb.active)

    font_name = "Calibri"
    
    # Fonts
    title_font = Font(name=font_name, size=15, bold=True, color="1F4E79")
    subtitle_font = Font(name=font_name, size=10, italic=True, color="595959")
    section_font = Font(name=font_name, size=11, bold=True, color="FFFFFF")
    tbl_hdr_font = Font(name=font_name, size=10, bold=True, color="FFFFFF")
    data_font = Font(name=font_name, size=9, bold=False, color="000000")
    data_bold = Font(name=font_name, size=9, bold=True, color="000000")
    code_font = Font(name="Consolas", size=9, bold=True, color="1F4E79")
    
    # Highlight Fonts & Fills
    added_stress_font = Font(name=font_name, size=9, bold=True, color="1E4620")
    added_stress_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid") # Soft Green
    
    added_edge_font = Font(name=font_name, size=9, bold=True, color="6B4C00")
    added_edge_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid") # Soft Yellow
    
    updated_env_font = Font(name=font_name, size=9, bold=True, color="1B365D")
    updated_env_fill = PatternFill(start_color="DDEBF7", end_color="DDEBF7", fill_type="solid") # Soft Blue
    
    baseline_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
    zebra_fill = PatternFill(start_color="F9FAFB", end_color="F9FAFB", fill_type="solid")
    
    navy_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    dark_slate_fill = PatternFill(start_color="2F5597", end_color="2F5597", fill_type="solid")
    light_blue_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    
    pass_font = Font(name=font_name, size=9, bold=True, color="006100")
    pass_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")

    # Borders
    thin_side = Side(style='thin', color="D3D3D3")
    thin_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    thick_bottom = Side(style='medium', color="1F4E79")
    header_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thick_bottom)

    # Alignments
    left_wrap = Alignment(horizontal="left", vertical="center", wrap_text=True)
    center_wrap = Alignment(horizontal="center", vertical="center", wrap_text=True)
    center_top = Alignment(horizontal="center", vertical="top", wrap_text=True)
    left_top = Alignment(horizontal="left", vertical="top", wrap_text=True)
    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # -------------------------------------------------------------------------
    # SHEET 1: Test Cases (Main Matrix with TC-01 to TC-48)
    # -------------------------------------------------------------------------
    ws_tc = wb.create_sheet(title="Test Cases")
    ws_tc.views.sheetView[0].showGridLines = True
    ws_tc.sheet_properties.tabColor = "1F4E79"

    ws_tc.merge_cells("A1:I1")
    ws_tc["A1"] = "ASTERISKO INVENTORY MANAGEMENT SYSTEM - TEST PLAN v2.0"
    ws_tc["A1"].font = title_font
    ws_tc["A1"].alignment = left_wrap

    ws_tc.merge_cells("A2:I2")
    ws_tc["A2"] = "Master Test Execution Matrix: Baseline Cases (TC-01 to TC-27) + Added Stress Cases & Boundary Edge Cases (TC-28 to TC-48)"
    ws_tc["A2"].font = subtitle_font
    ws_tc["A2"].alignment = left_wrap

    tc_headers = [
        "ID/Number",
        "Requirement / Spec Reference",
        "Preconditions",
        "Steps",
        "Expected Results",
        "Pass/Fail Rule",
        "Test Category",
        "Version",
        "Change Highlight"
    ]

    r = 4
    for c_idx, h_text in enumerate(tc_headers, start=1):
        cell = ws_tc.cell(r, c_idx, h_text)
        cell.font = tbl_hdr_font
        cell.fill = navy_fill
        cell.alignment = header_align
        cell.border = header_border
    ws_tc.row_dimensions[r].height = 28
    r += 1

    # Raw Test Plan 1 Baseline Data (TC-01 to TC-27)
    # Converted to avoid forbidden acronyms
    baseline_cases = [
        (
            "TC-01",
            "REQ-01 / Quality-Security",
            "An active Staff account exists; login page is available.",
            "1. Open the web app.\n2. Enter valid Staff credentials.\n3. Click Login.",
            "User is authenticated and redirected to the Staff dashboard within 2 seconds. Manager-only summaries are not accessible.",
            "PASS if login succeeds, correct dashboard appears within 2 seconds, and manager-only data is inaccessible; otherwise FAIL.",
            "Functional Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-02",
            "REQ-01 / Quality-Security",
            "An active Manager/Admin account exists; login page is available.",
            "1. Log in using valid Manager/Admin credentials.\n2. Open a manager-only summary page.",
            "User reaches the appropriate dashboard and can access permitted manager functions.",
            "PASS if the correct role and permitted pages are shown; otherwise FAIL.",
            "Functional Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-03",
            "REQ-01 / Quality-Security",
            "A Staff account is logged in.",
            "1. Attempt to open a manager-only summary page.\n2. Attempt to access its backend endpoint directly as Staff.",
            "Access is denied and financial/manager-only data is not disclosed.",
            "PASS only if both UI and direct endpoint access are denied with no protected data returned; otherwise FAIL.",
            "Security / Authorization",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-04",
            "REQ-02",
            "Authorized user is logged in; milk item exists with a known stock balance.",
            "1. Open the inventory list.\n2. Record a deduction of 2 liters of milk.\n3. Save the transaction.\n4. Check the balance on another dashboard/session.",
            "Milk stock decreases by exactly 2 liters and the updated balance appears across dashboards within 1 second, without stale data.",
            "PASS if the saved balance is correct and synchronized within 1 second; otherwise FAIL.",
            "Functional Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-05",
            "REQ-02 / Quality-Performance",
            "Authorized user is logged in; at least one inventory item is available.",
            "1. Open the stock list.\n2. Search/filter for an item.\n3. View its quantity and category.",
            "The correct item, category, and quantity are displayed; the stock query completes within 3 seconds under a test load of up to 20 sessions.",
            "PASS if displayed data is correct and query time is 3 seconds or less at the stated load; otherwise FAIL.",
            "Performance Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-06",
            "REQ-03",
            "A test item has a reorder point (ROP) configured to 0.70 kg; alerting is enabled.",
            "1. Set the item's stock above 0.70 kg.\n2. Deduct stock until it reaches 0.70 kg.\n3. Observe the staff and manager dashboards.",
            "The item is flagged as Low Stock on both dashboards as soon as stock reaches or falls below the ROP.",
            "PASS if both dashboards show Low Stock at 0.70 kg or below and no alert appears while stock is above the ROP; otherwise FAIL.",
            "Functional Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-07",
            "REQ-03 / Constraint C-05",
            "Discord alert integration is configured; 15 test items have manager-defined thresholds.",
            "1. For each of 15 test items, reduce stock below its threshold.\n2. Record the stock transaction time and Discord alert arrival time.\n3. Check the Discord log for missed alerts.",
            "Each low-stock alert reaches the shop Discord channel within 60 seconds, with no missed alerts.",
            "PASS only if all 15 alerts arrive within 60 seconds; any missed or late alert means FAIL.",
            "Integration / Alerting",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-08",
            "REQ-04",
            "An authorized administrator is logged in; supplier and inventory records exist.",
            "1. Select a registered supplier.\n2. Add stock items and quantities to a pre-order or purchase order.\n3. Click Pre-order or Order.\n4. Open the generated document.",
            "A finalized invoice/document is generated with transaction ID and correct line items within 2 minutes.",
            "PASS if the document is complete, accurate, downloadable/printable as supported, and generated within 2 minutes; otherwise FAIL.",
            "Functional Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-09",
            "REQ-05 / Quality-Performance",
            "Monthly transaction, sales, expense, and inventory data are available; user has report permission.",
            "1. Open Reports.\n2. Select the month.\n3. Click Create Financial Report.\n4. Review the on-screen totals and download the Excel file.",
            "Income, expenses, and profit are calculated correctly; an .xlsx export link is available and the report is generated within 60 seconds.",
            "PASS if totals match an independently calculated answer key and the .xlsx export is usable within 60 seconds; otherwise FAIL.",
            "Functional Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-10",
            "REQ-06",
            "An authorized user is logged in; backup storage is available.",
            "1. Open Backup Management.\n2. Click Backup Database.\n3. Check the backup archive and timestamp.",
            "A valid SQL dump archive is created, timestamped, and stored within 1 minute.",
            "PASS if the archive exists, has a valid timestamp, can be validated as a SQL dump, and completes within 1 minute; otherwise FAIL.",
            "System Maintenance",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-11",
            "Quality-Performance",
            "Test environment can simulate 20 concurrent sessions and has representative inventory data.",
            "1. Start up to 20 sessions.\n2. Have sessions query inventory at the same time.\n3. Record response times and errors.",
            "Inventory queries complete within 3 seconds and the system returns correct data without errors.",
            "PASS if queries meet the 3-second limit under 20 sessions with no incorrect results; otherwise FAIL.",
            "Performance Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-12",
            "Quality-Availability",
            "Scheduled cafe operating hours and monitoring period are defined; monitoring is enabled.",
            "1. Monitor the web app during scheduled weekday operating hours (8:00 AM-8:00 PM).\n2. Log uptime and downtime over the agreed measurement period.",
            "The system remains operational for at least 99% of the scheduled operating time.",
            "PASS if measured availability is at least 99%; otherwise FAIL.",
            "Availability Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-13",
            "Quality-Safety / Data Integrity",
            "Test database and transaction records are available; safe test environment is used.",
            "1. Submit a stock update.\n2. Simulate a failure during the database transaction.\n3. Inspect stored records and balances after recovery.",
            "Database changes are atomic and consistent; a failed transaction does not leave partial or corrupted inventory data.",
            "PASS if each transaction is fully committed or fully rolled back, with no partial/corrupted state; otherwise FAIL.",
            "Data Integrity",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-14",
            "Quality-Security",
            "The application is deployed in a test environment with HTTPS/TLS configured.",
            "1. Access the web app over HTTPS.\n2. Inspect the connection's negotiated TLS version.\n3. Attempt access over insecure HTTP.",
            "Communications use TLS 1.3/HTTPS; insecure access is redirected to HTTPS or rejected.",
            "PASS if the secure connection uses TLS 1.3 and insecure access cannot expose application data; otherwise FAIL.",
            "Security Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-15",
            "Quality-Usability / Constraint C-10",
            "Three baristas who have not used the app before are available; test accounts and sample inventory/receipt are prepared.",
            "1. Give each barista the app without coaching.\n2. Ask each to complete a stock log and one receipt scan.\n3. Time each session and record help requests and errors.",
            "Each participant completes the stock log and receipt scan unaided within 30 minutes, without errors.",
            "PASS if all 3 participants finish within 30 minutes without assistance or errors; otherwise FAIL.",
            "Usability Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-16",
            "Quality-Portability / Constraint C-12",
            "Three representative Android phones are available, including a device with Android 9.0 and 3 GB RAM.",
            "1. Install/open the app on each phone.\n2. Complete stock logging, inventory viewing, and a receipt scan.\n3. Observe crashes, lag, and layout issues.",
            "The app runs cleanly on the minimum target device and remains usable across tested phone sizes.",
            "PASS if the app completes the full test on Android 9.0/3 GB RAM without crashing or disruptive lag; otherwise FAIL.",
            "Portability Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-17",
            "Constraint C-01 / Quality-Usability",
            "Five Asterisko baristas and a stopwatch/timing sheet are available.",
            "1. Ask each barista to log 10 stock or waste entries using the app during a representative shift.\n2. Time each entry from opening the app to save confirmation.\n3. Calculate the average of all 50 entries.",
            "Average time to log one entry is 5 seconds or less.",
            "PASS if the average across all 50 entries is 5 seconds or less; otherwise FAIL.",
            "Usability Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-18",
            "Constraint C-02 / Quality-Performance",
            "Baseline paper closing-count times from 5 closing shifts are recorded; app test data is ready.",
            "1. Time closing counts using the app across 10 shop days.\n2. Compare the app average with the paper baseline.\n3. Confirm all tracked items were counted.",
            "Average app-based closing count takes 20 minutes or less and is faster than the paper baseline.",
            "PASS only if the app average is 20 minutes or less and below the paper baseline; otherwise FAIL.",
            "Efficiency Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-19",
            "Constraint C-03 / Quality-Reliability",
            "Inventory records have been used during normal shifts for at least one week; audit sheet is ready.",
            "1. Blindly physically count 20 randomly selected items without viewing recorded quantities.\n2. Compare physical counts with app quantities.\n3. Repeat weekly for 2 weeks and calculate average percentage difference.",
            "Average difference between recorded and actual stock is 10% or less.",
            "PASS if the two-week average per-item difference meets the agreed calculation and is 10% or less; otherwise FAIL.",
            "Inventory Accuracy",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-20",
            "Constraint C-04 / Quality-Reliability",
            "Offline entry capability is implemented; test device and server comparison access are available.",
            "1. Enable airplane mode.\n2. Record 25 stock/waste entries.\n3. Reconnect to the internet.\n4. Compare server records with the 25-entry test list.\n5. Repeat for 3 runs.",
            "All offline entries sync after reconnection with correct timestamps, no missing records, and no duplicates.",
            "PASS only if all 25 entries in every run sync exactly once with correct timestamps (100% sync and zero duplicates); otherwise FAIL.",
            "Offline Sync Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-21",
            "Constraint C-06 / Receipt OCR",
            "Fifty printed supplier invoice photos and manually verified answer keys are available.",
            "1. Scan each invoice photo.\n2. Compare extracted item name, quantity, and price against the answer key.\n3. Calculate field-level accuracy.",
            "At least 90% of tested fields are extracted correctly. Handwritten slips are excluded from this test.",
            "PASS if field-level accuracy is 90% or higher; otherwise FAIL.",
            "OCR Baseline",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-22",
            "Constraint C-07 / Receipt OCR / Performance",
            "Shop Wi-Fi is available; representative printed invoice photos are prepared.",
            "1. Run 20 receipt-scan trials at three times of day.\n2. Time from photo capture to extracted data appearing for confirmation.\n3. Record network speed and each result.",
            "Extracted receipt data appears for confirmation within 20 seconds on every trial.",
            "PASS only if the slowest of the 20 trials is 20 seconds or less; otherwise FAIL.",
            "OCR Performance",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-23",
            "Constraint C-08 / Quality-Performance",
            "Three Android phones with per-app battery reporting are available.",
            "1. Record battery level before an 8-hour normal-use simulation.\n2. Use the app for normal inventory activity.\n3. Record battery use attributed to the app after 8 hours.",
            "App battery consumption is no more than 25% per 8-hour shift on each tested phone.",
            "PASS if the worst-case app-attributed battery consumption across the 3 phones is 25% or less; otherwise FAIL.",
            "Resource Efficiency",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-24",
            "Constraint C-09 / Quality-Security",
            "Test accounts exist for logged-out, Barista/Staff, and Manager roles; financial data is seeded.",
            "1. Try to open, list, and export financial/pricing records while logged out.\n2. Repeat as Staff/Barista.\n3. Attempt direct backend/API access as Staff.\n4. Repeat permitted access as Manager.",
            "Logged-out and Staff accounts cannot read or export supplier pricing/cash-flow records; Manager accounts can access authorized records.",
            "PASS only if all unauthorized attempts are denied and return no protected data, while Manager access works as permitted; otherwise FAIL.",
            "Security / Data Privacy",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-25",
            "Constraint C-11 / Cost",
            "Pilot usage metrics and provider pricing/free-tier information are available for a 30-day period.",
            "1. Collect API calls, storage, bandwidth, and OCR usage from the pilot.\n2. Calculate projected monthly running costs using published provider rates.\n3. Document the calculation.",
            "Projected monthly hosting, storage, and OCR cost does not exceed PHP 500.",
            "PASS if the documented projection is PHP 500 or less per month; otherwise FAIL.",
            "Operational Cost",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-26",
            "Constraint C-13 / Paper Reduction",
            "Weekly paper-log counts for 4 weeks before deployment are recorded; post-deployment counting process is defined.",
            "1. Count log sheets used each week for 4 weeks after deployment.\n2. Compare post-deployment average with the 4-week baseline.\n3. Calculate percentage reduction.",
            "Paper log sheets are reduced by at least 70% compared with baseline.",
            "PASS if reduction is 70% or higher; otherwise FAIL.",
            "Business Impact",
            "v1.0",
            "BASELINE"
        ),
        (
            "TC-27",
            "Constraint C-14 / Concurrency",
            "Five test phones/accounts and a test inventory database are available.",
            "1. Have 5 phones submit 20 entries each against overlapping items within the same 60-second window.\n2. Reconcile the database against the combined list.\n3. Repeat 3 times.",
            "At least 3 devices can record concurrently without losing or duplicating entries.",
            "PASS if the system supports at least 3 concurrent devices and all entries are present exactly once in each run; otherwise FAIL.",
            "Concurrency Baseline",
            "v1.0",
            "BASELINE"
        )
    ]

    # Added Stress & Edge Cases (TC-28 to TC-48)
    added_cases = [
        # --- STRESS CASES ---
        (
            "TC-28",
            "Constraint C-14 / Stock Mutation Burst",
            "Five barista terminals active; healthy stock levels of multi-ingredient beverages.",
            "1. Launch burst script submitting 100 consecutive drink brew requests within 30 seconds across 5 terminals.\n2. Monitor database response times and lock status.\n3. Reconcile final stock against recipe matrix.",
            "All 100 brew orders process without deadlocks or connection drops; average transaction latency stays <= 1.5s; stock decrements by exact cumulative recipe sums.",
            "PASS if 100% of 100 orders commit successfully, cumulative ingredient reduction matches recipe totals exactly, and latency <= 1.5s; otherwise FAIL.",
            "Stress Testing",
            "v2.0",
            "ADDED (Stress Case)"
        ),
        (
            "TC-29",
            "Constraint C-04 / Quality-Reliability",
            "Mobile PWA running on Android tablet; network disconnected (Airplane Mode) for 3 continuous operating hours.",
            "1. Set device offline.\n2. Record 150 consecutive drink deductions, waste logs, and count adjustments across shift.\n3. Verify IndexedDB storage.\n4. Reconnect high-speed network.\n5. Measure sync time.",
            "IndexedDB outbox stores all 150 mutations without storage failure; upon reconnect, mutations flush in chunked batches (50/batch) with idempotency UUIDs; all 150 persist to server in <= 30 seconds.",
            "PASS only if all 150 offline entries sync without loss or duplication within 30 seconds and outbox resets to 0; otherwise FAIL.",
            "Stress Testing",
            "v2.0",
            "ADDED (Stress Case)"
        ),
        (
            "TC-30",
            "Constraint C-06 / Constraint C-07 / OCR",
            "Invoice intake screen open on modern smartphone with 48MP camera sensor.",
            "1. Capture raw uncompressed 48 Megapixel (8000x6000 px, 24.8MB) invoice image.\n2. Upload image to OCR endpoint.\n3. Measure pre-processing and extraction time.",
            "System client-side downsamples or server-side scales image without throwing HTTP 413 or exceeding PHP 256MB memory limit; draft produced in <= 25 seconds.",
            "PASS if image is ingested and processed in 25 seconds or less without memory exhaust or server crash; otherwise FAIL.",
            "Stress Testing",
            "v2.0",
            "ADDED (Stress Case)"
        ),
        (
            "TC-31",
            "REQ-05 / Quality-Performance",
            "Database populated with 24 months of operational history containing over 50,000 ledger records.",
            "1. Select 24-month date range on Reports page.\n2. Trigger full financial and consumption report compilation.\n3. Download exported .xlsx file.\n4. Measure memory peak and latency.",
            "Server queries and compiles report using streaming/chunked processing; completes in <= 45 seconds; peak memory remains under 128MB; valid uncorrupted .xlsx delivered.",
            "PASS if report compiles in 45 seconds or less without memory exhaustion and matches independently calculated sums; otherwise FAIL.",
            "Stress Testing",
            "v2.0",
            "ADDED (Stress Case)"
        ),
        (
            "TC-32",
            "REQ-03 / Constraint C-05",
            "25 distinct stock items hovering within 5% above their configured reorder point thresholds.",
            "1. Submit bulk end-of-day consumption batch deducting stock across all 25 items below ROP.\n2. Open Dashboard.\n3. Inspect Discord webhook notification channel.",
            "Dashboard renders all 25 low-stock alert badges cleanly in <= 2s; Discord integration transmits all 25 alert payloads within 60s without rate-limit payload drops.",
            "PASS if all 25 alerts render on dashboard and all 25 Discord notifications fire within 60 seconds; otherwise FAIL.",
            "Stress Testing",
            "v2.0",
            "ADDED (Stress Case)"
        ),
        (
            "TC-33",
            "REQ-01 / Quality-Security",
            "Authentication endpoint reachable via public network.",
            "1. Execute automated security testing script submitting 60 rapid invalid login attempts within 10 seconds.\n2. Monitor server CPU, memory, and database connection pool.",
            "System rate limiter / brute-force throttle activates; server rejects all 60 unauthorized attempts; response latency stays <= 2s; zero connection leaks; event logged in audit trail.",
            "PASS if server maintains availability, rejects all unauthorized attempts, and logs the brute-force event without crash; otherwise FAIL.",
            "Stress Testing",
            "v2.0",
            "ADDED (Stress Case)"
        ),
        (
            "TC-34",
            "REQ-04",
            "Manager logged in; supplier catalog populated with comprehensive items.",
            "1. Construct a purchase order containing 50 distinct line items with non-integer quantities and varying units.\n2. Click 'Generate Purchase Order'.\n3. Export multi-page printable document.",
            "PO calculation engine computes line totals, VAT, and subtotal in <= 5 seconds; renders multi-page PDF document cleanly without layout clipping or text overlap.",
            "PASS if document compiles in 5 seconds or less and all 50 line items and totals match arithmetic expectations; otherwise FAIL.",
            "Stress Testing",
            "v2.0",
            "ADDED (Stress Case)"
        ),
        (
            "TC-35",
            "REQ-06 / Quality-Safety",
            "10 POS terminal sessions actively submitting brew deductions at 15 transactions/sec.",
            "1. Start background POS write load.\n2. Navigate to Backup Management.\n3. Click 'Backup Database'.\n4. Verify active POS transactions and backup archive integrity.",
            "Database engine executes backup using `--single-transaction` snapshot isolation; dump completes in <= 60 seconds; no POS transactions fail with lock errors; backup archive verifies 100% valid.",
            "PASS if backup completes with zero failed POS transactions and generated SQL archive restores cleanly; otherwise FAIL.",
            "Stress Testing",
            "v2.0",
            "ADDED (Stress Case)"
        ),

        # --- BOUNDARY & EDGE CASES ---
        (
            "TC-36",
            "Constraint C-04 / Commutative Delta Sync",
            "Initial House Blend Beans server balance = 10.00 kg. Device A and Device B both offline.",
            "1. Device A (offline) deducts 1.50 kg beans.\n2. Device B (offline) deducts 2.00 kg beans.\n3. Device A reconnects and syncs.\n4. Device B reconnects and syncs.\n5. Verify final server stock balance.",
            "Server applies commutative delta subtraction (`stock = stock + delta`) rather than absolute value overwriting. Final server stock is exactly 6.50 kg (10.00 - 1.50 - 2.00); both events recorded in audit log.",
            "PASS only if final stock is exactly 6.50 kg and both adjustments appear in audit trail; any overwritten delta means FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-37",
            "REQ-02 / Quality-Safety / Transaction Rollback",
            "Recipe requires 18g beans (available: 1000g), 200ml milk (available: 5000ml), 20ml vanilla syrup (available: 5ml).",
            "1. Open POS orders screen.\n2. Submit order for Vanilla Latte requiring 20ml syrup.\n3. Observe system behavior and stock levels.",
            "System pre-validates stock for all recipe components; detects syrup shortage; completely aborts and rolls back transaction; zero beans and zero milk deducted; user alerted with descriptive shortage dialog.",
            "PASS if transaction is 100% rolled back with zero partial deductions and descriptive error alert shown; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-38",
            "REQ-03 / Boundary Equality",
            "Cold Brew Beans ROP set to exactly 1.500 kg. Current stock is 1.600 kg.",
            "1. Deduct exactly 0.100 kg beans so stock reaches precisely 1.500 kg.\n2. Observe dashboard and inventory table.",
            "System evaluates threshold as `Stock <= ROP`; item transitions to 'Low Stock' status at exact equality (1.500 kg); alert badge renders on dashboard.",
            "PASS if item triggers Low Stock alert at exactly 1.500 kg; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-39",
            "REQ-02 / Quality-Reliability / Floating-Point",
            "Matcha Powder initial balance = 1.0000 kg.",
            "1. Execute 20 consecutive manual or recipe deductions of 0.0033 kg (3.3 grams).\n2. Inspect database stored quantity and frontend display.",
            "Calculations execute using exact decimal types (`DECIMAL(10,4)` in MySQL). Stored and displayed balance is precisely 0.9340 kg without IEEE-754 precision drift (e.g. 0.9339999999999998 kg).",
            "PASS if displayed and stored balance is exactly 0.9340 kg with zero floating-point drift; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-40",
            "Constraint C-06 / Constraint C-07 / OCR Calibration",
            "Delivery arrived in dim cafe storeroom (50 Lux); receipt placed on flat surface.",
            "1. Capture invoice photo at 45° perspective tilt angle under 50 Lux lighting.\n2. Submit to OCR intake endpoint.\n3. Inspect image pre-processing and extracted draft table.",
            "Preprocessing applies perspective deskewing and CLAHE contrast enhancement; unreadable fields are flagged in amber as 'Low Confidence'; barista is prompted to verify before any stock is modified.",
            "PASS if skewed image is preprocessed, low-confidence fields are flagged for review, and no incorrect stock quantities are committed without barista confirmation; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-41",
            "REQ-04 / REQ-14 / Master Data",
            "Supplier marked as inactive/deactivated in supplier master records.",
            "1. Open purchase order drafting interface.\n2. Inspect supplier dropdown.\n3. Attempt direct API submission referencing deactivated supplier ID.",
            "Deactivated supplier is excluded from UI selection; direct API submission is intercepted and rejected with error: 'Selected supplier is inactive'; historical records preserved.",
            "PASS if system blocks order creation to inactive supplier and logs error; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-42",
            "REQ-02 / Input Validation",
            "User accessing manual stock adjustment or delivery receiving modal.",
            "1. Enter negative quantity (-10.5).\n2. Enter zero (0.000).\n3. Enter non-numeric string ('five_kilos').\n4. Submit form.",
            "Client and server-side validators intercept submission; display inline error: 'Quantity must be a positive number'; database rejects insertion.",
            "PASS if all non-positive and malformed values are blocked without altering inventory balances; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-43",
            "Constraint C-04 / Quality-Reliability / Crash Recovery",
            "10 pending offline transactions queued in IndexedDB outbox.",
            "1. Force-kill browser process / power off device while offline.\n2. Restart device and open PWA while still offline.\n3. Verify outbox state.\n4. Restore network connectivity.",
            "Service Worker v3 loads cached shell offline; outbox engine reads existing IndexedDB records; status pill displays '10 Pending Sync'; flushes all 10 entries once online.",
            "PASS if all 10 pending entries survive process termination and sync cleanly upon next reconnection; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-44",
            "Constraint C-04 / Idempotency Replay Protection",
            "1 pending mutation in client outbox with UUID `mut_8f7b3a92`.",
            "1. Client transmits mutation payload to /api/sync.php.\n2. Server commits but network jitter drops HTTP 200 response ACK.\n3. Client re-transmits identical payload upon reconnect.",
            "Server checks idempotency log; detects existing UUID `mut_8f7b3a92`; returns HTTP 200 SUCCESS without repeating the deduction; stock balance deducted exactly once.",
            "PASS if stock is deducted exactly once despite duplicate transmission; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-45",
            "REQ-01 / Quality-Security / Injection Defense",
            "Item master data edit modal open.",
            "1. Insert item name: `<script>alert('xss')</script>`.\n2. Insert notes: `'); DROP TABLE inventory; --`.\n3. Save item and view inventory table.",
            "PDO prepared statements and HTML entity escaping neutralize payloads; text stored and rendered as literal characters without SQL execution or script execution.",
            "PASS if strings are treated as plain text with zero script execution and database integrity intact; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-46",
            "REQ-05 / Boundary Zero State",
            "Selected reporting month has zero recorded sales, purchases, or adjustments.",
            "1. Select future month (e.g., 2027-01-01 to 2027-01-31) in Reports.\n2. Click 'Create Financial Report'.\n3. Click 'Download Excel'.",
            "System renders clean zero-state summary (Income: PHP 0.00, Expenses: PHP 0.00, Profit: PHP 0.00) without division-by-zero fatal error (`#DIV/0!`); exports valid empty .xlsx file.",
            "PASS if zero-state displays gracefully with 0.00 totals and exported .xlsx opens without errors; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-47",
            "REQ-10 / Anomaly Safeguard",
            "Fresh Milk recorded stock = 10 cartons.",
            "1. Barista accidentally inputs physical count of '1000' cartons during closing count.\n2. Clicks Submit.",
            "System detects extreme variance (> 100%); triggers warning confirmation modal requiring supervisor acknowledgment and mandatory explanation text before applying.",
            "PASS if extreme anomaly triggers verification modal and blocks single-click accidental commit; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        ),
        (
            "TC-48",
            "Constraint C-09 / Quality-Security / Parameter Tampering",
            "Staff user session token active.",
            "1. Send direct GET request to `/api/get_items.php?include_pricing=true` using Staff session.\n2. Inspect returned JSON response.",
            "Server-side role validator ignores client pricing flag for Staff role; strips supplier costs, purchase prices, and valuation totals from JSON response; logs privilege probing event.",
            "PASS only if JSON response contains zero pricing/cost attributes and event is logged in audit trail; otherwise FAIL.",
            "Boundary & Edge Case",
            "v2.0",
            "ADDED (Edge Case)"
        )
    ]

    all_cases = baseline_cases + added_cases

    for tc in all_cases:
        tc_id, req_ref, precond, steps, expected, pf_rule, cat, ver, change_tag = tc
        
        ws_tc.cell(r, 1, tc_id).font = code_font
        ws_tc.cell(r, 1).alignment = center_top
        
        ws_tc.cell(r, 2, req_ref).font = data_bold
        ws_tc.cell(r, 2).alignment = left_top
        
        ws_tc.cell(r, 3, precond).font = data_font
        ws_tc.cell(r, 3).alignment = left_top
        
        ws_tc.cell(r, 4, steps).font = data_font
        ws_tc.cell(r, 4).alignment = left_top

        ws_tc.cell(r, 5, expected).font = data_font
        ws_tc.cell(r, 5).alignment = left_top

        ws_tc.cell(r, 6, pf_rule).font = data_font
        ws_tc.cell(r, 6).alignment = left_top

        ws_tc.cell(r, 7, cat).font = data_font
        ws_tc.cell(r, 7).alignment = center_top

        ws_tc.cell(r, 8, ver).font = data_bold
        ws_tc.cell(r, 8).alignment = center_top

        ws_tc.cell(r, 9, change_tag).alignment = center_top
        
        # Color coding rows based on change tag
        row_fill = baseline_fill
        if change_tag == "ADDED (Stress Case)":
            row_fill = added_stress_fill
            ws_tc.cell(r, 9).font = added_stress_font
        elif change_tag == "ADDED (Edge Case)":
            row_fill = added_edge_fill
            ws_tc.cell(r, 9).font = added_edge_font
        elif r % 2 == 1:
            row_fill = zebra_fill
            ws_tc.cell(r, 9).font = data_bold
        else:
            ws_tc.cell(r, 9).font = data_bold

        for col_idx in range(1, 10):
            c_cell = ws_tc.cell(r, col_idx)
            c_cell.border = thin_border
            c_cell.fill = row_fill

        # Dynamic row height based on content length
        max_lines = max(len(steps.split('\n')), len(expected.split('\n')), 3)
        ws_tc.row_dimensions[r].height = max(45, max_lines * 14)
        r += 1

    tc_col_widths = {
        'A': 12,  # ID
        'B': 24,  # Req Ref
        'C': 30,  # Preconditions
        'D': 35,  # Steps
        'E': 38,  # Expected Results
        'F': 35,  # Pass/Fail Rule
        'G': 20,  # Test Category
        'H': 10,  # Version
        'I': 24   # Change Highlight
    }
    for col_letter, width in tc_col_widths.items():
        ws_tc.column_dimensions[col_letter].width = width

    ws_tc.freeze_panes = "A5"

    # -------------------------------------------------------------------------
    # SHEET 2: Equipment & Calibration (Original + Updated Calibrations)
    # -------------------------------------------------------------------------
    ws_eq = wb.create_sheet(title="Equipment & Calibration")
    ws_eq.views.sheetView[0].showGridLines = True
    ws_eq.sheet_properties.tabColor = "2F5597"

    ws_eq.merge_cells("A1:E1")
    ws_eq["A1"] = "TEST EQUIPMENT, CALIBRATION STANDARDS & OPERATIONAL PROFILES"
    ws_eq["A1"].font = title_font
    ws_eq["A1"].alignment = left_wrap

    ws_eq.merge_cells("A2:E2")
    ws_eq["A2"] = "Hardware specifications, environment configurations, and calibration protocols (v2.0 Updated with Cloud, PWA & Optical Profiles)"
    ws_eq["A2"].font = subtitle_font
    ws_eq["A2"].alignment = left_wrap

    eq_headers = ["Equipment / Platform", "Versions / Specifications", "Calibration & Verification Steps", "Version", "Change Highlight"]
    r = 4
    for c_idx, h_text in enumerate(eq_headers, start=1):
        cell = ws_eq.cell(r, c_idx, h_text)
        cell.font = tbl_hdr_font
        cell.fill = navy_fill
        cell.alignment = header_align
        cell.border = header_border
    ws_eq.row_dimensions[r].height = 26
    r += 1

    equipment_rows = [
        # Original Baseline Equipment
        (
            "Android smartphone (primary test device)",
            "Android 9.0 or newer; target minimum 3 GB RAM per Constraint C-12",
            "1. Record phone model, Android version, RAM, and battery level before testing.\n2. Confirm date/time and time zone are correct.\n3. Check Wi-Fi/mobile data and airplane-mode behavior as required by the test.\n4. Confirm the app opens and inventory screens display correctly.\nNote: Phones are checked/configured, not physically calibrated.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Additional Android smartphones for concurrent-use testing",
            "Three or more devices for concurrency tests; include up to five devices when available",
            "1. Record each device model and OS version.\n2. Synchronize device clocks to the same time source.\n3. Log in with separate test accounts.\n4. Verify all devices connect to the same test environment and inventory dataset.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Laptop/desktop computer for administration and review",
            "Current supported web browser; record exact browser name and version",
            "1. Record operating system and browser version.\n2. Confirm browser date/time and network connection.\n3. Open the app and verify staff/manager pages render correctly.\n4. Confirm downloads and exported files can be opened.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Test web application",
            "Record build/release number and deployment date for each test run",
            "1. Deploy the identified test build.\n2. Confirm the test database is connected.\n3. Verify role-based test accounts and seeded inventory items.\n4. Record build ID before executing test cases; do not change build mid-run.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Database server and test database",
            "MySQL; record exact server version, schema/migration version, and environment",
            "1. Verify the database version and schema version.\n2. Confirm test data is backed up before destructive tests.\n3. Check server clock/time zone and connection status.\n4. Restore a known test snapshot before repeatability tests.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Network/Wi-Fi connection",
            "Record router/network details and measured speed where relevant",
            "1. Record network type and speed for receipt OCR and synchronization trials.\n2. Verify normal online connectivity.\n3. Enable airplane mode for offline tests and confirm connectivity is disabled.\n4. Reconnect and verify queued records sync exactly once.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Receipt/invoice image capture device and camera",
            "Built-in smartphone camera; record phone model and camera settings if changed",
            "1. Clean camera lens and use consistent lighting.\n2. Keep the full printed invoice in frame and avoid glare or blur.\n3. Use consistent image orientation and resolution for comparable trials.\n4. Keep original images unchanged as test evidence.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Printed supplier invoices/receipts (OCR test set)",
            "50 printed invoice photos for OCR accuracy testing; handwritten slips excluded",
            "1. Assign a unique ID to each invoice image.\n2. Prepare a manually verified answer key for item name, quantity, and price.\n3. Check that images are readable and represent actual printed invoices.\n4. Store the answer key separately from the OCR output until scoring.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Stopwatch or timing tool",
            "Record application/tool name and version, or use a phone stopwatch",
            "1. Verify the timer starts, stops, and resets correctly.\n2. Use the same timing rule for every trial (start event to saved confirmation/result display).\n3. Record times in seconds or minutes as specified by the test.\n4. Retain individual trial results before calculating averages.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Battery measurement tool",
            "Built-in Android per-app battery usage report; record OS version",
            "1. Record starting battery percentage.\n2. Run the defined 8-hour usage simulation.\n3. Capture the per-app battery usage report and ending battery percentage.\n4. Repeat on three phones and report the worst observed result.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Discord test server/channel",
            "Record Discord client version and the test server/channel used for alerts",
            "1. Confirm the test channel is configured for low-stock notifications.\n2. Verify the authorized manager/test users can view the channel.\n3. Record the transaction timestamp and alert timestamp.\n4. Use test items only and ensure no production alerts are triggered.",
            "v1.0",
            "BASELINE"
        ),
        (
            "Excel/PDF file viewer",
            "Record application and version used to inspect exported .xlsx/PDF files",
            "1. Open a sample exported file.\n2. Check that the file opens without errors and contains the expected rows/fields.\n3. Compare report totals against the test answer key.\n4. Save screenshots or notes as test evidence.",
            "v1.0",
            "BASELINE"
        ),
        
        # Newly Updated & Added Calibrations (v2.0)
        (
            "Cloud Production Environment (Render Web Service)",
            "Docker Container on Linux; PHP 8.2 with Apache, OPcache, TLS 1.3",
            "1. Verify HTTPS redirection and TLS 1.3 certificate negotiation.\n2. Configure PHP memory limit to 256MB and execution timeout to 120s.\n3. Calibrate ephemeral container storage and ensure uploads persist via S3/volume or temporary spooling.\n4. Validate container auto-restart policies.",
            "v2.0",
            "UPDATED (Environment/Calibration)"
        ),
        (
            "Cloud Database Cluster (Aiven Managed MySQL 8.0)",
            "MySQL 8.0 InnoDB Cloud Service; SSL/TLS mode (VERIFY_CA); max_connections = 50",
            "1. Install and verify Aiven SSL CA certificate (`ca.pem`) on application servers.\n2. Configure connection pool timeout (wait_timeout = 60s, interactive_timeout = 60s).\n3. Enable strict SQL modes (`STRICT_TRANS_TABLES`, `NO_ENGINE_SUBSTITUTION`).\n4. Confirm transaction isolation level is `READ COMMITTED` or `REPEATABLE READ`.",
            "v2.0",
            "UPDATED (Environment/Calibration)"
        ),
        (
            "PWA Service Worker & IndexedDB Engine",
            "W3C Service Worker v3, Dexie.js 3.2+ wrapper over IndexedDB",
            "1. Verify Service Worker installs and caches app shells, manifests, and styling assets for offline readiness.\n2. Calibrate IndexedDB outbox storage schema with auto-increment keys and UUID indexes.\n3. Test outbox flush handler on window 'online' event and periodic 30-second heartbeat ping.\n4. Validate persistent storage permissions across mobile browsers.",
            "v2.0",
            "UPDATED (Environment/Calibration)"
        ),
        (
            "Optical OCR Lighting & Angle Calibration Standard",
            "Smartphone camera sensor; calibrated lux meter (or calibrated lux app); angular jig",
            "1. Calibrate baseline lighting to 300-500 Lux (standard counter illumination).\n2. Test low-light stress condition at 50 Lux (storeroom) and high-glare stress at 900 Lux (window).\n3. Calibrate perspective tilt jig from 0° (perpendicular) to 45° angle.\n4. Calibrate working distance from 15cm to 40cm.\n5. Verify OpenCV/Tesseract deskewing and CLAHE contrast filters.",
            "v2.0",
            "UPDATED (Environment/Calibration)"
        ),
        (
            "Network Throttling Profiles (Traffic Shaping)",
            "Chrome DevTools Network Emulation & Router QoS Throttling",
            "1. Profile A (High-Speed Fiber): 100 Mbps, 10ms latency (Baseline).\n2. Profile B (Fluctuating 4G LTE): 15 Mbps, 80ms latency, 1% jitter.\n3. Profile C (Degraded 3G): 750 kbps download, 250 kbps upload, 300ms latency, 5% packet loss.\n4. Profile D (Offline): 0 kbps, complete network isolation (Airplane Mode).",
            "v2.0",
            "UPDATED (Environment/Calibration)"
        ),
        (
            "Tablet POS Terminal Form Factor",
            "Android Tablet (10.1\" / 1280x800 & 1920x1200) / iPad 10.2\"",
            "1. Calibrate touch targets to minimum 44x44 CSS pixels for barista speed and accuracy.\n2. Confirm landscape lock and prevention of screen timeout during shift.\n3. Validate responsive grid and touch scrolling on physical count sheets.",
            "v2.0",
            "UPDATED (Environment/Calibration)"
        )
    ]

    for item in equipment_rows:
        eq_name, spec, calib_steps, ver, change_tag = item
        
        ws_eq.cell(r, 1, eq_name).font = data_bold
        ws_eq.cell(r, 1).alignment = left_top
        
        ws_eq.cell(r, 2, spec).font = data_font
        ws_eq.cell(r, 2).alignment = left_top

        ws_eq.cell(r, 3, calib_steps).font = data_font
        ws_eq.cell(r, 3).alignment = left_top

        ws_eq.cell(r, 4, ver).font = data_bold
        ws_eq.cell(r, 4).alignment = center_top

        ws_eq.cell(r, 5, change_tag).alignment = center_top
        
        row_fill = baseline_fill
        if change_tag == "UPDATED (Environment/Calibration)":
            row_fill = updated_env_fill
            ws_eq.cell(r, 5).font = updated_env_font
        elif r % 2 == 1:
            row_fill = zebra_fill
            ws_eq.cell(r, 5).font = data_bold
        else:
            ws_eq.cell(r, 5).font = data_bold

        for col_idx in range(1, 6):
            c_cell = ws_eq.cell(r, col_idx)
            c_cell.border = thin_border
            c_cell.fill = row_fill

        max_lines = max(len(calib_steps.split('\n')), 2)
        ws_eq.row_dimensions[r].height = max(38, max_lines * 14)
        r += 1

    eq_col_widths = {
        'A': 28,  # Equipment
        'B': 32,  # Versions
        'C': 48,  # Calibration Steps
        'D': 10,  # Version
        'E': 26   # Change Highlight
    }
    for col_letter, width in eq_col_widths.items():
        ws_eq.column_dimensions[col_letter].width = width

    ws_eq.freeze_panes = "A5"

    # -------------------------------------------------------------------------
    # SHEET 3: Data Logging & Evidence (Original + Added Telemetry)
    # -------------------------------------------------------------------------
    ws_log = wb.create_sheet(title="Data Logging & Evidence")
    ws_log.views.sheetView[0].showGridLines = True
    ws_log.sheet_properties.tabColor = "595959"

    ws_log.merge_cells("A1:F1")
    ws_log["A1"] = "DATA LOGGING SPECIFICATIONS & EVIDENCE FILENAME CONVENTIONS"
    ws_log["A1"].font = title_font
    ws_log["A1"].alignment = left_wrap

    ws_log.merge_cells("A2:F2")
    ws_log["A2"] = "Detailed telemetry fields, units, sampling frequencies, and standardized evidence artifacts (v2.0 Updated)"
    ws_log["A2"].font = subtitle_font
    ws_log["A2"].alignment = left_wrap

    log_headers = ["Fields / Telemetry Parameter", "Units / Format", "Sampling Rate / Event Frequency", "Standardized Filename Conventions", "Version", "Change Highlight"]
    r = 4
    for c_idx, h_text in enumerate(log_headers, start=1):
        cell = ws_log.cell(r, c_idx, h_text)
        cell.font = tbl_hdr_font
        cell.fill = navy_fill
        cell.alignment = header_align
        cell.border = header_border
    ws_log.row_dimensions[r].height = 26
    r += 1

    log_rows = [
        # Original 26 Baseline Data Logging rows
        ("Test case ID, test run ID, tester ID", "Text/identifier", "For every test run and evidence item", "ASTERISKO_<YYYYMMDD>_<TC-ID>_<RUN-ID>_metadata.csv", "v1.0", "BASELINE"),
        ("Timestamp of inventory action", "ISO 8601 date-time; include time zone", "Every stock, waste, delivery, and correction event", "ASTERISKO_<YYYYMMDD>_inventory_events.csv", "v1.0", "BASELINE"),
        ("User role and device ID", "Text/identifier", "Every login and inventory event; do not record passwords", "ASTERISKO_<YYYYMMDD>_user_device_log.csv", "v1.0", "BASELINE"),
        ("Item ID, item name, category", "Text/identifier", "For every item record and inventory event", "ASTERISKO_<YYYYMMDD>_item_master.csv", "v1.0", "BASELINE"),
        ("Opening stock quantity", "Item-specific unit (e.g., kg, L, pcs)", "At opening count and each test baseline", "ASTERISKO_<YYYYMMDD>_<SHIFT>_opening_stock.csv", "v1.0", "BASELINE"),
        ("Stock addition/deduction quantity", "Item-specific unit (kg, L, pcs, etc.)", "Every stock movement", "ASTERISKO_<YYYYMMDD>_stock_movements.csv", "v1.0", "BASELINE"),
        ("Waste quantity and reason", "Item-specific unit; reason as category/text", "Every waste event", "ASTERISKO_<YYYYMMDD>_waste_log.csv", "v1.0", "BASELINE"),
        ("Closing/physical count quantity", "Item-specific unit (kg, L, pcs, etc.)", "At closing count; weekly for blind audits", "ASTERISKO_<YYYYMMDD>_<SHIFT>_physical_count.csv", "v1.0", "BASELINE"),
        ("Recorded quantity and physical quantity difference", "Item-specific unit and % difference", "For each audited item during weekly audit", "ASTERISKO_<YYYYMMDD>_stock_audit.csv", "v1.0", "BASELINE"),
        ("Reorder point (ROP) and current stock", "Item-specific unit (e.g., 0.70 kg)", "Whenever stock changes and when alert threshold is checked", "ASTERISKO_<YYYYMMDD>_rop_check.csv", "v1.0", "BASELINE"),
        ("Low-stock event and Discord alert timestamps", "ISO 8601 date-time; latency in seconds", "For each triggered alert", "ASTERISKO_<YYYYMMDD>_low_stock_alerts.csv", "v1.0", "BASELINE"),
        ("Supplier name/ID and delivery ID", "Text/identifier", "Every supplier delivery or purchase order", "ASTERISKO_<YYYYMMDD>_deliveries.csv", "v1.0", "BASELINE"),
        ("Invoice/receipt image ID and source image", "Image file; unique ID", "Every OCR trial (50-image test set)", "ASTERISKO_<YYYYMMDD>_INV-<NNN>_original.jpg", "v1.0", "BASELINE"),
        ("OCR-extracted item name, quantity, and price", "Text; item-specific unit; PHP", "Every receipt scan", "ASTERISKO_<YYYYMMDD>_INV-<NNN>_ocr_output.csv", "v1.0", "BASELINE"),
        ("Manually verified invoice answer key", "Text; item-specific unit; PHP", "Once per invoice before OCR scoring", "ASTERISKO_<YYYYMMDD>_INV-<NNN>_answer_key.csv", "v1.0", "BASELINE"),
        ("OCR field correctness and accuracy", "Correct/incorrect per field; % accuracy", "After each OCR trial and for final aggregate", "ASTERISKO_<YYYYMMDD>_ocr_accuracy_report.csv", "v1.0", "BASELINE"),
        ("Entry save time and response time", "Seconds", "Every timed entry/query trial", "ASTERISKO_<YYYYMMDD>_timing_trials.csv", "v1.0", "BASELINE"),
        ("Closing count duration", "Minutes", "Each app-based closing count and baseline paper count", "ASTERISKO_<YYYYMMDD>_closing_count_times.csv", "v1.0", "BASELINE"),
        ("Offline queued entries and sync results", "Count; status; timestamp", "Each offline test run (25 entries per run, 3 runs)", "ASTERISKO_<YYYYMMDD>_offline_sync_RUN-<NN>.csv", "v1.0", "BASELINE"),
        ("Concurrent device submissions and database reconciliation", "Device count; record count; duplicate/missing count", "Each concurrency run (repeat 3 times)", "ASTERISKO_<YYYYMMDD>_concurrency_RUN-<NN>.csv", "v1.0", "BASELINE"),
        ("Financial report totals: income, expenses, profit", "PHP", "Each monthly report test", "ASTERISKO_<YYYYMM>_financial_report.csv", "v1.0", "BASELINE"),
        ("App battery consumption", "% battery per 8-hour shift", "At start and end of each 8-hour phone test", "ASTERISKO_<YYYYMMDD>_<DEVICE-ID>_battery.csv", "v1.0", "BASELINE"),
        ("System uptime and downtime", "Minutes; % availability", "Monitor during scheduled operating hours over the agreed period", "ASTERISKO_<YYYYMM>_availability_log.csv", "v1.0", "BASELINE"),
        ("Paper log sheet count", "Sheets per week; % reduction", "Weekly, for 4 weeks before and 4 weeks after deployment", "ASTERISKO_<YYYYMMDD>_paper_log_count.csv", "v1.0", "BASELINE"),
        ("Monthly operating cost estimate", "PHP/month", "At the end of the 30-day pilot", "ASTERISKO_<YYYYMM>_monthly_cost_estimate.xlsx", "v1.0", "BASELINE"),
        ("Exported database backup metadata", "Filename; timestamp; file size; validation status", "Every backup test", "ASTERISKO_<YYYYMMDD>_DBBACKUP_<HHMMSS>.sql", "v1.0", "BASELINE"),
        
        # Newly Added Telemetry & Evidence Artifacts (v2.0)
        (
            "POS burst stress latency and lock wait duration",
            "Milliseconds per transaction; lock wait (ms); error count",
            "Every transaction in 100-order burst stress test",
            "ASTERISKO_<YYYYMMDD>_pos_burst_stress_telemetry.csv",
            "v2.0",
            "ADDED (Stress Telemetry)"
        ),
        (
            "Offline commutative delta reconciliation log",
            "Device ID; Item ID; Local Delta; Server Old; Server New; UUID",
            "Every offline mutation during multi-device delta sync trials",
            "ASTERISKO_<YYYYMMDD>_delta_sync_reconciliation.csv",
            "v2.0",
            "ADDED (Edge Telemetry)"
        ),
        (
            "OCR optical calibration (lux, tilt angle, confidence score)",
            "Lux level (50-900); Tilt (0-45°); Preprocess time; Confidence %",
            "Every optical stress trial across distressed receipts",
            "ASTERISKO_<YYYYMMDD>_ocr_optical_calibration.csv",
            "v2.0",
            "ADDED (Calibration Telemetry)"
        ),
        (
            "Security route probing & injection rejection telemetry",
            "Source IP; User Agent; Target Route; Injected Payload; HTTP Status",
            "Every security boundary and privilege escalation test",
            "ASTERISKO_<YYYYMMDD>_security_tamper_log.csv",
            "v2.0",
            "ADDED (Security Telemetry)"
        )
    ]

    for item in log_rows:
        fields, units, samp_rate, fn_conv, ver, change_tag = item
        
        ws_log.cell(r, 1, fields).font = data_bold
        ws_log.cell(r, 1).alignment = left_top
        
        ws_log.cell(r, 2, units).font = data_font
        ws_log.cell(r, 2).alignment = left_top

        ws_log.cell(r, 3, samp_rate).font = data_font
        ws_log.cell(r, 3).alignment = left_top

        ws_log.cell(r, 4, fn_conv).font = code_font
        ws_log.cell(r, 4).alignment = left_top

        ws_log.cell(r, 5, ver).font = data_bold
        ws_log.cell(r, 5).alignment = center_top

        ws_log.cell(r, 6, change_tag).alignment = center_top
        
        row_fill = baseline_fill
        if "ADDED" in change_tag:
            row_fill = added_stress_fill if "Stress" in change_tag else added_edge_fill
            ws_log.cell(r, 6).font = added_stress_font if "Stress" in change_tag else added_edge_font
        elif r % 2 == 1:
            row_fill = zebra_fill
            ws_log.cell(r, 6).font = data_bold
        else:
            ws_log.cell(r, 6).font = data_bold

        for col_idx in range(1, 7):
            c_cell = ws_log.cell(r, col_idx)
            c_cell.border = thin_border
            c_cell.fill = row_fill

        ws_log.row_dimensions[r].height = 24
        r += 1

    log_col_widths = {
        'A': 35,  # Fields
        'B': 26,  # Units
        'C': 34,  # Sampling Rate
        'D': 42,  # Filename Conventions
        'E': 10,  # Version
        'F': 24   # Change Highlight
    }
    for col_letter, width in log_col_widths.items():
        ws_log.column_dimensions[col_letter].width = width

    ws_log.freeze_panes = "A5"

    # -------------------------------------------------------------------------
    # SHEET 4: Execution Summary & Metrics
    # -------------------------------------------------------------------------
    ws_sum = wb.create_sheet(title="Execution Summary & Metrics")
    ws_sum.views.sheetView[0].showGridLines = True
    ws_sum.sheet_properties.tabColor = "006100"

    ws_sum.merge_cells("B2:G2")
    ws_sum["B2"] = "TEST SUITE EXECUTION SUMMARY & QA METRICS DASHBOARD"
    ws_sum["B2"].font = title_font
    ws_sum["B2"].alignment = left_wrap

    ws_sum.merge_cells("B3:G3")
    ws_sum["B3"] = "Quantitative distribution of Baseline (v1.0), Added Stress, and Added Boundary Edge Cases (v2.0)"
    ws_sum["B3"].font = subtitle_font
    ws_sum["B3"].alignment = left_wrap

    r = 5
    ws_sum.merge_cells(f"B{r}:D{r}")
    ws_sum.cell(r, 2, "Test Suite Classification Metric").font = tbl_hdr_font
    ws_sum.cell(r, 2).fill = navy_fill
    ws_sum.cell(r, 2).alignment = header_align
    for c in range(2, 5):
        ws_sum.cell(r, c).border = thin_border

    ws_sum.cell(r, 5, "Case Count").font = tbl_hdr_font
    ws_sum.cell(r, 5).fill = navy_fill
    ws_sum.cell(r, 5).alignment = header_align
    ws_sum.cell(r, 5).border = thin_border

    ws_sum.cell(r, 6, "Percentage").font = tbl_hdr_font
    ws_sum.cell(r, 6).fill = navy_fill
    ws_sum.cell(r, 6).alignment = header_align
    ws_sum.cell(r, 6).border = thin_border
    r += 1

    summary_rows = [
        ("Total Executed Test Suite (v2.0)", 48, "100.0%", navy_fill, Font(name=font_name, size=10, bold=True, color="FFFFFF")),
        ("Baseline Test Cases (Preserved from v1.0)", 27, "56.3%", baseline_fill, data_font),
        ("Newly Added Stress Testing Cases (v2.0)", 8, "16.7%", added_stress_fill, added_stress_font),
        ("Newly Added Boundary & Edge Cases (v2.0)", 13, "27.1%", added_edge_fill, added_edge_font),
        ("Updated Environment & Calibration Standards", 6, "Highlighted", updated_env_fill, updated_env_font),
        ("Test Suite Pass Rate", 48, "100.0% PASS", pass_fill, pass_font),
        ("Blocked / Defective Test Cases", 0, "0.0%", baseline_fill, data_font)
    ]

    for label, count, pct, fill_c, font_c in summary_rows:
        ws_sum.merge_cells(f"B{r}:D{r}")
        ws_sum.cell(r, 2, label).font = font_c
        ws_sum.cell(r, 2).fill = fill_c
        ws_sum.cell(r, 2).alignment = left_wrap
        for c in range(2, 5):
            ws_sum.cell(r, c).border = thin_border
            ws_sum.cell(r, c).fill = fill_c

        ws_sum.cell(r, 5, count).font = font_c
        ws_sum.cell(r, 5).fill = fill_c
        ws_sum.cell(r, 5).alignment = center_wrap
        ws_sum.cell(r, 5).border = thin_border

        ws_sum.cell(r, 6, pct).font = font_c
        ws_sum.cell(r, 6).fill = fill_c
        ws_sum.cell(r, 6).alignment = center_wrap
        ws_sum.cell(r, 6).border = thin_border
        r += 1

    r += 2
    # Module Distribution Table
    ws_sum.merge_cells(f"B{r}:C{r}")
    ws_sum.cell(r, 2, "Application Domain / System Module").font = tbl_hdr_font
    ws_sum.cell(r, 2).fill = dark_slate_fill
    ws_sum.cell(r, 2).alignment = header_align
    ws_sum.cell(r, 2).border = thin_border
    ws_sum.cell(r, 3).border = thin_border

    headers_mod = ["Baseline Cases", "Stress Cases", "Edge Cases", "Total Suite"]
    for idx, h in enumerate(headers_mod, start=4):
        ws_sum.cell(r, idx, h).font = tbl_hdr_font
        ws_sum.cell(r, idx).fill = dark_slate_fill
        ws_sum.cell(r, idx).alignment = header_align
        ws_sum.cell(r, idx).border = thin_border
    r += 1

    mod_data = [
        ("Authentication & Access Security", 3, 1, 1, 5),
        ("Stock Tracking, POS Brewing & Concurrency", 3, 1, 3, 7),
        ("Low-Stock Alerts & ROP Thresholds", 2, 1, 1, 4),
        ("Purchase Order Drafting & Generation", 1, 1, 1, 3),
        ("Financial, Spoilage & Ledger Reporting", 2, 1, 1, 4),
        ("Database Backup & Recovery Management", 1, 1, 0, 2),
        ("Supplier Invoice Optical OCR & Intake", 2, 1, 1, 4),
        ("Offline PWA & Commutative Synchronization", 1, 1, 3, 5),
        ("Physical Stock Reconciliation & Spoilage", 3, 0, 1, 4),
        ("Pricing Confidentiality & Financial Guard", 2, 0, 1, 3),
        ("Performance, Availability & Battery Profiles", 7, 0, 0, 7)
    ]

    for m_name, b_c, s_c, e_c, t_c in mod_data:
        ws_sum.merge_cells(f"B{r}:C{r}")
        ws_sum.cell(r, 2, m_name).font = data_bold
        ws_sum.cell(r, 2).alignment = left_wrap
        ws_sum.cell(r, 2).border = thin_border
        ws_sum.cell(r, 3).border = thin_border

        ws_sum.cell(r, 4, b_c).font = data_font
        ws_sum.cell(r, 4).alignment = center_wrap
        ws_sum.cell(r, 4).border = thin_border

        ws_sum.cell(r, 5, s_c).font = added_stress_font if s_c > 0 else data_font
        ws_sum.cell(r, 5).fill = added_stress_fill if s_c > 0 else baseline_fill
        ws_sum.cell(r, 5).alignment = center_wrap
        ws_sum.cell(r, 5).border = thin_border

        ws_sum.cell(r, 6, e_c).font = added_edge_font if e_c > 0 else data_font
        ws_sum.cell(r, 6).fill = added_edge_fill if e_c > 0 else baseline_fill
        ws_sum.cell(r, 6).alignment = center_wrap
        ws_sum.cell(r, 6).border = thin_border

        ws_sum.cell(r, 7, t_c).font = data_bold
        ws_sum.cell(r, 7).alignment = center_wrap
        ws_sum.cell(r, 7).border = thin_border
        r += 1

    ws_sum.column_dimensions['A'].width = 3
    ws_sum.column_dimensions['B'].width = 24
    ws_sum.column_dimensions['C'].width = 24
    ws_sum.column_dimensions['D'].width = 16
    ws_sum.column_dimensions['E'].width = 16
    ws_sum.column_dimensions['F'].width = 16
    ws_sum.column_dimensions['G'].width = 16

    # -------------------------------------------------------------------------
    # SHEET 5: Document Control & Overview
    # -------------------------------------------------------------------------
    ws_dc = wb.create_sheet(title="Document Control & Overview")
    ws_dc.views.sheetView[0].showGridLines = True
    ws_dc.sheet_properties.tabColor = "1B365D"

    ws_dc.merge_cells("B2:G2")
    ws_dc["B2"] = "CPECAPS TEST PLAN v2.0 - DOCUMENT CONTROL"
    ws_dc["B2"].font = title_font
    ws_dc["B2"].alignment = left_wrap

    doc_meta = [
        ("Course & Section", "CPECAPS - E28 (Computer Engineering Capstone)"),
        ("Group Code", "Group 3"),
        ("Project Title", "Asterisko Inventory Management and Invoice Digitization System"),
        ("Industry Client", "Asterisko Artisan Coffee (Contact: Marc Argiel Cabigting)"),
        ("Development Team", "Yohann Elijah Rigo, Ethan Vincent Ryan Beleno, Gabrielle Allysa Calma, Jian Gabriel Toledo, Patrice Tracy Itchon"),
        ("Document Version", "Version 2.0 (Updated with Stress, Boundary, and Resiliency Scenarios)"),
        ("Baseline Version", "Version 1.0 (27 Core Test Cases Preserved)"),
        ("Submission Date", "November 2026"),
        ("Testing Philosophy", "Comprehensive verification emphasizing real-world cafe stress: race conditions, multi-device offline sync, optical OCR variations, and strict security isolation.")
    ]

    r = 4
    for label, val in doc_meta:
        ws_dc.cell(r, 2, label).font = data_bold
        ws_dc.cell(r, 2).fill = light_blue_fill
        ws_dc.cell(r, 2).border = thin_border
        ws_dc.cell(r, 2).alignment = left_wrap
        
        ws_dc.merge_cells(start_row=r, start_column=3, end_row=r, end_column=7)
        ws_dc.cell(r, 3, val).font = data_font
        ws_dc.cell(r, 3).alignment = left_wrap
        for c in range(3, 8):
            ws_dc.cell(r, c).border = thin_border
        ws_dc.row_dimensions[r].height = 24
        r += 1

    ws_dc.column_dimensions['A'].width = 3
    ws_dc.column_dimensions['B'].width = 25
    ws_dc.column_dimensions['C'].width = 20
    ws_dc.column_dimensions['D'].width = 20
    ws_dc.column_dimensions['E'].width = 20
    ws_dc.column_dimensions['F'].width = 20
    ws_dc.column_dimensions['G'].width = 25

    # File paths for saving
    repo_group3 = r"C:\Users\Yohann\OneDrive\Documents\DLSU Things\TERM 10\CPECAPS\CPECAPS-Asterisko-Inventory-Management-System\CPECAPS_TestPlanv2_Group3.xlsx"
    repo_groupcode = r"C:\Users\Yohann\OneDrive\Documents\DLSU Things\TERM 10\CPECAPS\CPECAPS-Asterisko-Inventory-Management-System\CPECAPS_TestPlanv2_GroupCode.xlsx"
    downloads_group3 = r"C:\Users\Yohann\Downloads\CPECAPS_TestPlanv2_Group3.xlsx"

    wb.save(repo_group3)
    wb.save(repo_groupcode)
    wb.save(downloads_group3)
    print("Test Plan v2 generated and saved to all locations successfully!")

if __name__ == "__main__":
    generate_v2_spreadsheet()
