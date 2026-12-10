import re
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

# ============================================================
# CONFIGURATION
# ============================================================

PROFILE = r"C:\ChromeAutomationProfile_GP"
SEARCH_KEYWORD = 'Java AND (Spring OR Spring Boot OR Microservices OR REST API OR Backend OR "Software Development Engineer")'
EXPERIENCE = "2 years"

MAX_JOBS = 100
CLICK_WAIT = 1000

SIDEBAR_WAIT = 2000
MANUAL_GRACE = 120000
AUTO_ANSWER = True

# ============================================================
# SIDEBAR SELECTORS
# ============================================================

CHATBOT_OVERLAY_SELECTOR = "div.chatbot_Overlay.show"
CHATBOT_QUESTION_SELECTOR = "li.botItem.chatbot_ListItem div.botMsg span"
CHATBOT_INPUT_SELECTOR = "div.textArea[contenteditable='true']"

RADIO_CONTAINER_SELECTOR = "div.singleselect-radiobutton-container"
RADIO_YES_SELECTOR = "div.singleselect-radiobutton-container input[type='radio'][value='Yes']"
RADIO_YES_LABEL_SELECTOR = "div.singleselect-radiobutton-container label[for='Yes']"

MULTI_CONTAINER_SELECTOR = "div.multicheckboxes-container"
MULTI_CHECKBOX_SELECTOR = "div.multicheckboxes-container input[type='checkbox']"

SEND_MSG_SELECTOR = "div.sendMsg"

THANK_YOU_RE = re.compile(
    r"thank\s*you\s*for\s*your\s*responses", re.I
)

# ============================================================
# ANSWER RULES
# ============================================================

ANSWER_RULES = [
    (re.compile(r"\b(dob|date\s*of\s*birth|birth\s*date|birthday)\b", re.I),
     "28/08/1998"),

    (re.compile(r"\b(lwd|last\s*working\s*(date|day)|relieving\s*date|notice\s*(period\s*)?end(?:\s*date)?|date\s*of\s*relieving)\b", re.I),
     "31/01/2027"),

    (re.compile(r"\b(relocat(e|ion|ing)|willing\s*to\s*relocate|shift\s*to|move\s*to)\b", re.I),
     "Yes"),

    (re.compile(r"\b(how\s*many\s*years?|years?\s*of\s*experience|total\s*experience|experience\s*in)\b", re.I),
     "2"),

    (re.compile(r"\bnotice\s*period\b", re.I),
     "60 days"),

    (re.compile(r"\b(current|present)\s*(ctc|salary|package)\b", re.I),
     "4 LPA"),

    (re.compile(r"\b(expected|desired)\s*(ctc|salary|package)\b", re.I),
     "8 LPA"),

    (re.compile(r"\b(immediate(ly)?|available\s*to\s*join|joining\s*date|when\s*can\s*you\s*join)\b", re.I),
     "30 days"),

    (re.compile(r"\b(current\s*location|where\s*are\s*you\s*(based|located))\b", re.I),
     "Pune"),

    (re.compile(r"\b(preferred\s*location|preferred\s*city)\b", re.I),
     "Any"),

    (re.compile(r"\b(qualification|highest\s*(degree|education)|education)\b", re.I),
     "B.Tech"),

    (re.compile(r"^\s*(do|does|are|is|have|has|can|will|would|did)\s+you\b", re.I),
     "Yes"),
]

DEFAULT_ANSWER = "Yes"


# ============================================================
# GENERAL HELPERS
# ============================================================

def click(page, locator):
    locator.click()
    page.wait_for_timeout(CLICK_WAIT)


def answer_for(question_text):
    q = (question_text or "").strip()

    for pattern, answer in ANSWER_RULES:
        if pattern.search(q):
            return answer

    return DEFAULT_ANSWER


# ============================================================
# COMPLETION DETECTION
# ============================================================

def flow_completed(job_page) -> bool:
    """
    True if either:
      - document.title matches 'Apply Confirmation', OR
      - the bot's last message contains 'Thank you for your responses.'
    """
    try:
        title = job_page.evaluate("() => document.title")
        if title and re.search(r"apply\s*confirmation", title, re.I):
            print(f"     [flow_completed] title match: {title!r}")
            return True
    except Exception:
        pass

    try:
        spans = job_page.locator(CHATBOT_QUESTION_SELECTOR)
        n = spans.count()
        for i in range(max(0, n - 3), n):
            txt = spans.nth(i).inner_text().strip()
            if THANK_YOU_RE.search(txt):
                print(f"     [flow_completed] thank-you detected: {txt!r}")
                job_page.wait_for_function("() => document.title === 'Apply Confirmation'", timeout=30000)
                return True
    except Exception:
        pass

    return False


def wait_until_confirmed_or(job_page, timeout_ms):

    if timeout_ms <= 0:
        return flow_completed(job_page)

    try:
        job_page.wait_for_function(
            """() => {
                if (/apply\\s*confirmation/i.test(document.title))
                    return true;

                const spans = document.querySelectorAll(
                    "li.botItem.chatbot_ListItem div.botMsg span"
                );

                for (let i = Math.max(0, spans.length - 3);
                     i < spans.length; i++) {

                    if (/thank\\s*you\\s*for\\s*your\\s*responses/i
                        .test(spans[i].innerText)) {
                        return true;
                    }
                }

                return false;
            }""",
            timeout=timeout_ms,
            polling=300
        )

        return True

    except PWTimeout:
        return False


# ============================================================
# CHATBOT SEND HANDLER
# ============================================================

def click_send_msg(job_page):

    try:
        btns = job_page.locator(SEND_MSG_SELECTOR)

        for i in range(btns.count()):
            b = btns.nth(i)

            try:
                if b.is_visible():
                    b.scroll_into_view_if_needed(timeout=1000)
                    b.click()
                    print("     -> clicked Save/Send")
                    return True

            except Exception:
                continue

    except Exception:
        pass

    try:
        b = job_page.get_by_text(
            re.compile(r"^\s*(save|send|submit|continue|done|ok)\s*$", re.I)
        ).first

        if b.count() > 0 and b.is_visible():
            b.click()
            return True

    except Exception:
        pass

    return False


# ============================================================
# MULTIPLE CHECKBOX HANDLER
# ============================================================

def answer_multicheckboxes_all(job_page):

    if job_page.locator(MULTI_CONTAINER_SELECTOR).count() == 0:
        return False

    boxes = job_page.locator(MULTI_CHECKBOX_SELECTOR)
    total = boxes.count()

    if total == 0:
        return False

    selected = 0

    for idx in range(total):

        box = boxes.nth(idx)

        try:
            if not box.is_checked():
                box.click(force=True)
                selected += 1

        except Exception as e:
            print(f"     -> checkbox error: {e}")

    print(f"     -> selected {selected}/{total} options")

    job_page.wait_for_timeout(250)

    return click_send_msg(job_page)


# ============================================================
# RADIO BUTTON HANDLER
# ============================================================

def answer_radio_yes(job_page):

    if job_page.locator(RADIO_CONTAINER_SELECTOR).count() == 0:
        return False

    answered = False

    try:
        yes_input = job_page.locator(RADIO_YES_SELECTOR).first

        if yes_input.count() > 0:
            yes_input.click(force=True)
            answered = True

    except Exception:
        pass

    if not answered:
        try:
            yes_label = job_page.locator(RADIO_YES_LABEL_SELECTOR).first

            if yes_label.count() > 0:
                yes_label.click()
                answered = True

        except Exception:
            pass

    if not answered:
        return False

    job_page.wait_for_timeout(250)

    return click_send_msg(job_page)


# ============================================================
# TEXT ANSWER HANDLER
# ============================================================

def auto_type_answer(job_page, question_text):

    try:
        input_box = job_page.locator(CHATBOT_INPUT_SELECTOR).first

        input_box.click()
        input_box.fill("")

        answer = answer_for(question_text)

        job_page.keyboard.type(answer, delay=40)

        print(f"     -> typed: {answer!r}")

        return click_send_msg(job_page)

    except Exception as e:
        print(f"     -> text answer error: {e}")
        return False


# ============================================================
# CHATBOT SIDEBAR HANDLER
# ============================================================

def handle_chatbot_sidebar(job_page, job_number):

    try:
        job_page.wait_for_selector(
            CHATBOT_OVERLAY_SELECTOR,
            timeout=SIDEBAR_WAIT
        )

    except PWTimeout:
        print(f"[{job_number}] No chatbot sidebar")
        return False

    print(f"[{job_number}] Chatbot sidebar detected")

    last_handled_q = None
    poll_ms = 250

    overall_deadline = (
        job_page.evaluate("() => Date.now()") + MANUAL_GRACE
    )

    while True:

        # Check application completion
        if flow_completed(job_page):
            print(f"[{job_number}] Application completed")
            return True

        # Check whether sidebar disappeared
        try:
            if job_page.locator(CHATBOT_OVERLAY_SELECTOR).count() == 0:

                if wait_until_confirmed_or(job_page, 1000):
                    print(f"[{job_number}] Confirmed after sidebar closed")
                    return True

                print(f"[{job_number}] Sidebar closed without confirmation")
                return False

        except Exception:
            pass

        # Process latest chatbot question
        if AUTO_ANSWER:

            try:
                qs = job_page.locator(CHATBOT_QUESTION_SELECTOR)

                if qs.count() > 0:

                    q_text = qs.nth(
                        qs.count() - 1
                    ).inner_text().strip()

                    if (
                        q_text
                        and q_text != last_handled_q
                        and not THANK_YOU_RE.search(q_text)
                    ):

                        print(f"[{job_number}] Question: {q_text}")

                        if answer_multicheckboxes_all(job_page):
                            pass

                        elif answer_radio_yes(job_page):
                            pass

                        else:
                            auto_type_answer(job_page, q_text)

                        last_handled_q = q_text

            except Exception:
                pass

        # Overall timeout
        if MANUAL_GRACE > 0:

            if job_page.evaluate("() => Date.now()") >= overall_deadline:
                print(f"[{job_number}] Sidebar timeout reached")
                return False

        job_page.wait_for_timeout(poll_ms)


# ============================================================
# APPLY TO JOB
# ============================================================

def apply_to_job(job_page, job_number):

    try:
        job_page.wait_for_load_state("domcontentloaded")

        print(f"[{job_number}] URL: {job_page.url}")

        apply_button = job_page.get_by_role(
            "button",
            name="Apply",
            exact=True
        )

        if apply_button.count() == 0:
            print(f"[{job_number}] Apply button not found")
            return False

        click(job_page, apply_button)

        print(f"[{job_number}] Apply button clicked")

        # Handle chatbot sidebar
        if handle_chatbot_sidebar(job_page, job_number):
            return flow_completed(job_page)

        # Check for non-chatbot application flow
        if wait_until_confirmed_or(job_page, 2000):
            print(f"[{job_number}] Application confirmed")
            return True

        print(f"[{job_number}] Application not confirmed")
        return False

    except Exception as e:
        print(f"[{job_number}] Apply failed: {e}")
        return False


# ============================================================
# MAIN
# ============================================================

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        PROFILE,
        channel="chrome",
        headless=False,
        ignore_default_args=["--no-sandbox"]
    )

    page = context.pages[0] if context.pages else context.new_page()
    page.goto("https://www.naukri.com/mnjuser/homepage")
    page.wait_for_load_state("domcontentloaded")

    print("Title:", page.title())

    # SEARCH JOBS
    click(page, page.get_by_role("button", name="Search jobs here"))
    page.get_by_role(
        "textbox", name="Enter keyword, designation,"
    ).fill(SEARCH_KEYWORD)

    click(page, page.get_by_role("textbox", name="Select experience"))
    click(page, page.get_by_text(EXPERIENCE, exact=True))
    click(page, page.get_by_role("button", name="Search"))

    page.wait_for_load_state("domcontentloaded")
    print(f"Search completed: {SEARCH_KEYWORD}")

    # SORT BY DATE
    try:
        click(page, page.get_by_role("button", name=re.compile("Recommended")))
        click(page, page.locator("a").filter(has_text=re.compile(r"^Date$")))
        print("Jobs sorted by date")
    except Exception as e:
        print(f"Could not sort by date: {e}")

    # PROCESS JOBS ACROSS PAGINATION
    processed_jobs = 0
    page_number = 1

    while processed_jobs < MAX_JOBS:
        print(f"\n{'=' * 60}")
        print(f"PAGE {page_number} | PROCESSED {processed_jobs}/{MAX_JOBS}")
        print(f"{'=' * 60}")

        job_links = page.locator("a.title")
        total_jobs = job_links.count()

        if total_jobs == 0:
            print("No jobs found on this page.")
            break

        print(f"Jobs found on page: {total_jobs}")

        for i in range(total_jobs):
            if processed_jobs >= MAX_JOBS:
                break

            job_page = None

            try:
                print(f"\n{'-' * 50}")
                print(f"JOB {processed_jobs + 1}/{MAX_JOBS}")
                print(f"{'-' * 50}")

                # Re-fetch locator to avoid stale element references
                job = page.locator("a.title").nth(i)
                title = job.inner_text().strip()

                print("Job:", title)

                # TITLE FILTER
                t = title.lower()
                if not any(keyword in t for keyword in (
                    "java",
                    "software engineer",
                    "software developer",
                    "backend",
                    "full stack",
                    "development"
                )):
                    print("Skipped: Title does not match.")
                    continue

                # POSTING DATE FILTER
                page_text = page.inner_text("body")
                if "1 day ago" not in page_text and "Just now" not in page_text:
                    print("Skipped: Posting date does not match.")
                    continue

                # OPEN JOB POPUP
                with page.expect_popup() as popup_info:
                    click(page, job)

                job_page = popup_info.value
                job_page.wait_for_load_state("domcontentloaded")

                print("Opened:", job_page.url)

                # APPLY TO JOB
                applied = apply_to_job(job_page, processed_jobs + 1)

                if applied:
                    print("Application successfully confirmed.")
                else:
                    print("Application status unconfirmed.")

            except Exception as e:
                print(f"Error processing job: {e}")

            finally:
                if job_page:
                    try:
                        job_page.close()
                        print("Job tab closed.")
                    except Exception:
                        pass

                    processed_jobs += 1

                page.bring_to_front()
                page.wait_for_timeout(1000)

        if processed_jobs >= MAX_JOBS:
            break

        # GO TO NEXT PAGE
        next_button = page.get_by_role("link", name="Next", exact=True)

        if next_button.count() == 0:
            print("Next page button not found. Pagination completed.")
            break

        if next_button.get_attribute("aria-disabled") == "true":
            print("Next page is disabled. Pagination completed.")
            break

        old_url = page.url

        print("Navigating to next page...")
        click(page, next_button)

        page.wait_for_function(
            "oldUrl => location.href !== oldUrl",
            arg=old_url,
            timeout=15000
        )

        page.wait_for_load_state("domcontentloaded")
        page.wait_for_selector("a.title", timeout=15000)

        page_number += 1

    print(f"\n{'=' * 60}")
    print("JOB PROCESSING COMPLETED")
    print(f"Total jobs processed: {processed_jobs}")
    print(f"Pages visited: {page_number}")
    print(f"{'=' * 60}")

    input("Press Enter to close the browser...")
    context.close()
