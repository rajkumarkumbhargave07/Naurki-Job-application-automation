import re
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

# ============================================================
# CONFIGURATION
# ============================================================

PROFILE = r"C:\ChromeAutomationProfile"

START_URL = (
    "https://www.naukri.com/python-automation-jobs?k=python%20automation&nignbevent_src=jobsearchDeskGNB"
)

MAX_JOBS      = 20
CLICK_WAIT    = 1500
POPUP_TIMEOUT = 6000
SIDEBAR_WAIT  = 8000

YEARS_OF_EXPERIENCE = "3"
DOB                 = "01/01/1998"

# Job cards on the recommended page
JOB_CARD_SELECTOR = "article.jobTuple[data-job-id]"


# ============================================================
# HELPERS
# ============================================================

def click(page, locator):
    locator.click()
    page.wait_for_timeout(CLICK_WAIT)


def safe_close(pg, label=""):
    try:
        pg.close()
        print(f"  → closed {label}")
    except Exception:
        pass


# ============================================================
# FILL APPLY SIDEBAR
# ============================================================

def fill_apply_sidebar(job_page):
    try:
        job_page.wait_for_selector(
            "div.drawer, div[class*='drawer'], div[class*='modal']",
            timeout=SIDEBAR_WAIT,
        )
    except PWTimeout:
        print("  → no sidebar (maybe already applied / one-click apply)")
        return False

    # Experience
    exp_done = False
    for sel in [
        "input[placeholder*='experience' i]",
        "input[name*='experience' i]",
        "input[id*='experience' i]",
    ]:
        loc = job_page.locator(sel)
        if loc.count() > 0:
            try:
                loc.first.fill(YEARS_OF_EXPERIENCE)
                exp_done = True
                break
            except Exception:
                continue
    if not exp_done:
        try:
            opt = job_page.get_by_text(
                re.compile(rf"^{re.escape(YEARS_OF_EXPERIENCE)}\s*years?$", re.I)
            )
            if opt.count() > 0:
                opt.first.click()
                exp_done = True
        except Exception:
            pass
    print(f"  → experience filled: {exp_done}")

    # DOB
    dob_done = False
    for sel in [
        "input[placeholder*='DOB' i]",
        "input[placeholder*='date' i]",
        "input[name*='dob' i]",
        "input[id*='dob' i]",
        "input[type='date']",
    ]:
        loc = job_page.locator(sel)
        if loc.count() > 0:
            try:
                loc.first.fill(DOB)
                dob_done = True
                break
            except Exception:
                continue
    print(f"  → DOB filled: {dob_done}")

    # Submit
    submitted = False
    for name in ["Submit", "Apply", "Save"]:
        btn = job_page.get_by_role("button", name=name, exact=True)
        if btn.count() > 0:
            try:
                click(job_page, btn.first)
                submitted = True
                print(f"  → clicked '{name}'")
                break
            except Exception:
                continue
    if not submitted:
        print("  → no submit button found")
    return submitted


# ============================================================
# APPLY ON THE OPENED JOB PAGE
# ============================================================

def apply_to_job(job_page, job_number):
    try:
        job_page.wait_for_load_state("domcontentloaded")
        print(f"[{job_number}] URL: {job_page.url}")

        # Naukri shows "Apply" / "Apply on company site" / "Already applied"
        apply_btn = job_page.get_by_role("button", name="Apply", exact=True)
        if apply_btn.count() == 0:
            if job_page.get_by_text(re.compile("already applied", re.I)).count() > 0:
                print(f"[{job_number}] already applied — skip")
            else:
                print(f"[{job_number}] Apply button not found")
            return

        click(job_page, apply_btn)
        print(f"[{job_number}] Apply clicked")
        fill_apply_sidebar(job_page)

    except Exception as e:
        print(f"[{job_number}] error: {e}")


# ============================================================
# OPEN A JOB CARD (popup OR same-tab)
# ============================================================

def open_job(main_page, card_locator):
    """
    Click inside the job card (on the title area — safer than the whole card,
    since 'save' button also lives in the card and would intercept the click).
    """
    # Click the title paragraph inside the card — that's the clickable target
    title_el = card_locator.locator("p.title").first
    try:
        with main_page.expect_popup(timeout=POPUP_TIMEOUT) as popup_info:
            click(main_page, title_el)
        pg = popup_info.value
        pg.wait_for_load_state("domcontentloaded")
        return pg, True
    except PWTimeout:
        main_page.wait_for_load_state("domcontentloaded")
        return main_page, False


# ============================================================
# MAIN
# ============================================================

with sync_playwright() as p:

    context = p.chromium.launch_persistent_context(
        PROFILE,
        channel="chrome",
        headless=False,
        ignore_default_args=["--no-sandbox"],
    )

    page = context.pages[0] if context.pages else context.new_page()

    # ---- Open your URL ---------------------------------------
    page.goto(START_URL, wait_until="domcontentloaded")
    page.wait_for_timeout(3000)
    print("Landing URL:", page.url)
    print("Title:", page.title())

    # ---- Wait for recommended cards --------------------------
    try:
        page.wait_for_selector(JOB_CARD_SELECTOR, timeout=15000)
    except PWTimeout:
        print(f"No job cards found ({JOB_CARD_SELECTOR}) — check login / page")
        context.close()
        raise SystemExit(1)

    total = page.locator(JOB_CARD_SELECTOR).count()
    jobs_to_process = min(total, MAX_JOBS)
    print(f"Cards found: {total} | Processing: {jobs_to_process}")

    # ---- Loop through jobs -----------------------------------
    for i in range(jobs_to_process):
        job_page = None
        was_popup = False
        try:
            print("\n" + "=" * 60)
            print(f"JOB {i + 1}/{jobs_to_process}")
            print("=" * 60)

            # Re-fetch list every iteration (DOM may be re-rendered)
            card = page.locator(JOB_CARD_SELECTOR).nth(i)

            # Pull readable info straight from your HTML structure
            job_id = card.get_attribute("data-job-id")
            title  = card.locator("p.title").inner_text().strip()
            company = card.locator(".companyInfo span").first.inner_text().strip()
            print(f"Job ID : {job_id}")
            print(f"Title  : {title}")
            print(f"Company: {company}")

            job_page, was_popup = open_job(page, card)
            print("Opened :", job_page.url)

            apply_to_job(job_page, i + 1)

        except Exception as e:
            print(f"Error on job {i + 1}: {e}")

        finally:
            if job_page:
                if was_popup:
                    safe_close(job_page, "job tab")
                else:
                    try:
                        job_page.go_back()
                        job_page.wait_for_load_state("domcontentloaded")
                        page.wait_for_selector(JOB_CARD_SELECTOR, timeout=10000)
                    except Exception:
                        pass

            page.bring_to_front()
            page.wait_for_timeout(1000)

    print("\n" + "=" * 60)
    print(f"DONE — processed {jobs_to_process} jobs")
    print("=" * 60)
    input("Press Enter to close the browser...")
    context.close()
