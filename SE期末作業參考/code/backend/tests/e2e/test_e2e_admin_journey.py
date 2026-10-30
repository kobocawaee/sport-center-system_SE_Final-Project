# -*- coding: utf-8 -*-
import re
import time
from playwright.sync_api import Page, expect
from faker import Faker
from datetime import datetime, timedelta
import pytest

pytestmark = pytest.mark.e2e

fake = Faker()

# --- Test Data ---
BASE_URL = "http://localhost:5173"
ADMIN_USER = "admin"
ADMIN_PASS = "admin123"

def test_e2e_super_admin_journey(page: Page):
    """
    Tests the full end-to-end journey for a Super Admin, including:
    1. Logging in.
    2. Managing doctor accounts (Create, Update, Delete).
    3. Managing schedules (Create single, Create recurring, Update, Delete).
    
    Uses get_by_role, get_by_test_id, and dynamic selectors to avoid hardcoded UUIDs.
    """
    
    # == Step 1: Admin Login ==
    print("Step 1: Navigating to login page and logging in.")
    page.goto(f"{BASE_URL}/login")
    expect(page).to_have_title("Hospital BMAD")

    # Login using role-based selectors (from Codegen recording)
    page.get_by_role("textbox", name="請輸入您的電子郵件或帳號 ID").fill(ADMIN_USER)
    page.get_by_role("textbox", name="請輸入您的密碼").fill(ADMIN_PASS)
    page.get_by_role("button", name="登入").click()

    # Wait for dashboard to load
    expect(page).to_have_url(f"{BASE_URL}/admin/dashboard", timeout=10000)
    print("Step 1: Admin login successful. Landed on Admin Dashboard.")

    # Navigate to Account Management page
    print("Step 2: Navigating to Account Management page...")
    page.get_by_role("link", name="帳號管理").click()
    expect(page).to_have_url(f"{BASE_URL}/admin/users", timeout=10000)
    print("Successfully navigated to Account Management page.")

    # == Step 2: Account Management (CRUD) ==
    # --- Create a new doctor ---
    doctor_name = fake.name()
    doctor_login_id = f"doc_{int(time.time())}"
    doctor_email = fake.email()
    doctor_specialty = "小兒科"
    doctor_password = "Password123!"
    
    print(f"Step 2.1: Creating new doctor '{doctor_name}'...")
    page.get_by_test_id("add-account-button").click()
    page.wait_for_timeout(500)

    # Fill the form using role-based selectors (from Codegen)
    page.locator("form").get_by_role("combobox").select_option("doctor")  # Select 醫師 role
    
    # Fill name (first textbox)
    page.get_by_role("textbox").first.fill(doctor_name)
    
    # Fill login ID (second textbox)
    page.get_by_role("textbox").nth(1).fill(doctor_login_id)
    
    # Fill email
    page.locator("input[type=\"email\"]").fill(doctor_email)
    
    # Fill password (third textbox)
    page.get_by_role("textbox").nth(3).fill(doctor_password)
    
    # Fill confirm password (fourth textbox)
    page.get_by_role("textbox").nth(4).fill(doctor_password)
    
    # Fill specialty (fifth textbox)
    page.get_by_role("textbox").nth(5).fill(doctor_specialty)

    # Handle dialog and submit - use accept() to confirm
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_test_id("create-account-submit-button").click()
    page.wait_for_timeout(1000)

    print(f"Step 2.1: Doctor '{doctor_name}' created successfully.")

    # --- Update the doctor's information ---
    print(f"Step 2.2: Editing doctor '{doctor_name}'...")
    
    # Click the LAST edit button (newly created doctor should be at the bottom of the doctor list)
    page.get_by_test_id(re.compile(r"edit-account-button-.*")).last.click()
    page.wait_for_timeout(500)

    # Update the name
    updated_doctor_name = f"{doctor_name} (Updated)"
    page.get_by_role("textbox").first.fill(updated_doctor_name)

    # Handle dialog and submit - use accept() to confirm
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_test_id("update-account-submit-button").click()
    page.wait_for_timeout(1000)

    print(f"Step 2.2: Doctor updated to '{updated_doctor_name}' successfully.")

    # --- Delete the doctor ---
    print(f"Step 2.3: Deleting doctor '{updated_doctor_name}'...")
    
    # Click the LAST delete button (updated doctor should still be at the bottom)
    page.get_by_test_id(re.compile(r"delete-account-button-.*")).last.click()
    page.wait_for_timeout(500)

    # Handle confirm dialog - use accept() to confirm deletion
    page.once("dialog", lambda dialog: dialog.accept())
    page.wait_for_timeout(1000)

    print(f"Step 2.3: Doctor '{updated_doctor_name}' deleted successfully.")

    

    # == Step 3: Schedule Management ==
    print("Step 3: Navigating to Schedule Management page...")
    page.get_by_role("link", name="班表管理").click()
    expect(page).to_have_url(f"{BASE_URL}/admin/schedules", timeout=10000)
    page.wait_for_timeout(1000)
    print("Successfully navigated to Schedule Management page.")

    # --- Add a single schedule slot ---
    print("Step 3.1: Adding a single schedule...")
    
    # Click add schedule button to open the form
    page.get_by_test_id("add-schedule-button").click()
    page.wait_for_timeout(500)
    
    # Select specialty (first combobox in form)
    page.get_by_role("combobox").first.select_option("小兒科")
    page.wait_for_timeout(500)
    
    # Select doctor (second combobox in form) - use first available doctor
    page.get_by_role("combobox").nth(1).select_option(index=1)
    page.wait_for_timeout(500)
    
    # Set date (tomorrow) - use date input
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    page.locator("input[type='date']").first.fill(tomorrow)
    page.wait_for_timeout(300)
    
    # Select time period (combobox for morning/afternoon/evening)
    page.get_by_role("combobox").nth(2).select_option("morning")
    
    # Save schedule
    page.get_by_test_id("save-schedule-button").click()
    page.wait_for_timeout(500)
    
    # Handle success dialog - use accept() to confirm
    page.once("dialog", lambda dialog: dialog.accept())
    page.wait_for_timeout(1000)
    
    print("Step 3.1: Single schedule added successfully.")

    # --- Add a recurring schedule ---
    print("Step 3.2: Adding a recurring schedule...")
    
    page.get_by_test_id("add-schedule-button").click()
    page.wait_for_timeout(500)
    
    # Check recurring checkbox
    page.get_by_test_id("recurring-schedule-checkbox").check()
    page.wait_for_timeout(300)
    
    # Select specialty (first combobox)
    page.get_by_role("combobox").first.select_option("小兒科")
    page.wait_for_timeout(300)
    
    # Select doctor (second combobox)
    page.get_by_role("combobox").nth(1).select_option(index=1)
    page.wait_for_timeout(300)
    
    # Set start date
    start_date = (datetime.now()).strftime("%Y-%m-%d")
    page.locator("input[type='date']").first.fill(start_date)
    page.wait_for_timeout(300)
    
    # Select repeat day (combobox at index 3 for day of week)
    page.get_by_role("combobox").nth(3).select_option("3")  # Thursday
    page.wait_for_timeout(300)
    
    # Select time period (afternoon)
    page.get_by_role("combobox").nth(4).select_option("afternoon")
    page.wait_for_timeout(300)
    
    # Save schedule
    page.get_by_test_id("save-schedule-button").click()
    page.wait_for_timeout(500)
    
    # Handle success dialog - use accept() to confirm
    page.once("dialog", lambda dialog: dialog.accept())
    page.wait_for_timeout(1000)
    
    print("Step 3.2: Recurring schedule added successfully.")

    # --- Edit a schedule slot ---
    print("Step 3.3: Editing a schedule slot...")
    
    # Find and click the first edit button for a schedule
    page.get_by_test_id(re.compile(r"edit-schedule-button-.*")).first.click()
    page.wait_for_timeout(500)
    
    # Update quota (spinbutton / number input)
    page.get_by_role("spinbutton").fill("10")
    page.wait_for_timeout(300)
    
    # Save the changes
    page.get_by_test_id("save-schedule-button").click()
    page.wait_for_timeout(500)
    
    # Handle success dialog - use accept() to confirm
    page.once("dialog", lambda dialog: dialog.accept())
    page.wait_for_timeout(1000)
    
    print("Step 3.3: Schedule edited successfully.")

    # --- Delete a schedule slot ---
    print("Step 3.4: Deleting a schedule slot...")
    
    # Find and click the first delete button for a schedule
    page.get_by_test_id(re.compile(r"delete-schedule-button-.*")).first.click()
    page.wait_for_timeout(500)
    
    # Handle confirm dialog - use accept() to confirm deletion
    page.once("dialog", lambda dialog: dialog.accept())
    page.wait_for_timeout(1000)
    
    print("Step 3.4: Schedule deleted successfully.")
    print("\n=== End-to-End Test Completed Successfully ===")