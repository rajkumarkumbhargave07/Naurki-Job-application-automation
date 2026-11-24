import re
from playwright.sync_api import sync_playwright

# ============================================================
# CONFIGURATION
# ============================================================

PROFILE = r"C:\ChromeAutomationProfile"
SEARCH_KEYWORD = "Software Developer, Java, SDE"
EXPERIENCE = "3 years"
MAX_JOBS = 10
CLICK_WAIT = 1000


# ============================================================
# CLICK HELPER
# ============================================================

def click(page, locator):
    locator.click()
    page.wait_for_timeout(CLICK_WAIT)


# ============================================================
# APPLY TO JOB
# ============================================================

def apply_to_job(job_page, job_number):
    try:
        job_page.wait_for_load_state("domcontentloaded")
        print(f"[{job_number}] URL: {job_page.url}")
        apply_button = job_page.get_by_role("button", name="Apply", exact=True)

        if apply_button.count() == 0:
            print(f"[{job_number}] Apply button not found")
            return
        
        click(job_page, apply_button)
        print(f"[{job_number}] Apply button clicked")

    except Exception as e:
        print(f"[{job_number}] Apply failed: {e}")




# ============================================================
# MAIN
# ============================================================

with sync_playwright() as p:

    # --------------------------------------------------------
    # OPEN EXISTING CHROME PROFILE
    # --------------------------------------------------------
    context = p.chromium.launch_persistent_context(
        PROFILE,
        channel="chrome",
        headless=False,
        ignore_default_args=["--no-sandbox"]
    )

    if context.pages:
        page = context.pages[0]
    else:
        page = context.new_page()

    # --------------------------------------------------------
    # OPEN NAUKRI
    # --------------------------------------------------------
    page.goto("https://www.naukri.com/mnjuser/homepage")
    page.wait_for_load_state("domcontentloaded")
    print("Title:", page.title())

    # --------------------------------------------------------
    # SEARCH JOBS
    # --------------------------------------------------------
    click(page, page.get_by_role("button", name="Search jobs here"))
    page.get_by_role("textbox", name="Enter keyword, designation,").fill(SEARCH_KEYWORD)
    click(page, page.get_by_role("textbox", name="Select experience"))
    click(page, page.get_by_text(EXPERIENCE, exact=True))
    click(page, page.get_by_role("button", name="Search"))
    page.wait_for_load_state("domcontentloaded")
    print(f"Search completed: {SEARCH_KEYWORD}")

    # --------------------------------------------------------
    # SORT BY DATE
    # --------------------------------------------------------
    try:
        click(page, page.get_by_role("button", name=re.compile("Recommended")))
        click(page, page.locator("a").filter(has_text=re.compile(r"^Date$")))
        print("Jobs sorted by date")
    except Exception as e:
        print(f"Could not sort by date: {e}")

    # --------------------------------------------------------
    # FIND JOBS
    # --------------------------------------------------------
    job_links = page.locator("a.title")
    total_jobs = job_links.count()
    print(f"Jobs found: {total_jobs}")
    jobs_to_process = min(total_jobs, MAX_JOBS)
    print(f"Processing: {jobs_to_process}")

    # --------------------------------------------------------
    # PROCESS JOBS
    # --------------------------------------------------------
    for i in range(jobs_to_process):
        job_page = None
        try:
            print("\n" + "=" * 60)
            print(f"JOB {i + 1}/{jobs_to_process}")
            print("=" * 60)

            # Re-fetch locator
            job_links = page.locator("a.title")
            job = job_links.nth(i)
            title = job.inner_text()
            print("Job:", title)

            # ------------------------------------------------
            # OPEN JOB
            # ------------------------------------------------
            with page.expect_popup() as popup_info:
                click(page, job)

            job_page = popup_info.value
            job_page.wait_for_load_state("domcontentloaded")
            print("Opened:", job_page.url)
            apply_to_job(job_page, i + 1)

        except Exception as e:
            print(f"Error processing Job {i + 1}: {e}")

        finally:

            # ------------------------------------------------
            # CLOSE JOB TAB
            # ------------------------------------------------
            if job_page:
                try:
                    job_page.close()
                    print("Job tab closed")

                except Exception:
                    pass

            page.bring_to_front()
            page.wait_for_timeout(1000)

    # --------------------------------------------------------
    # FINISHED
    # --------------------------------------------------------
    print("\n" + "=" * 60)
    print("JOB PROCESSING COMPLETED")
    print("=" * 60)

    #input("Press Enter to close the browser...")
    context.close()
