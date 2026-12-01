import re
import random
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

# ============================================================
# CONFIGURATION
# ============================================================

PROFILE = r"C:\ChromeAutomationProfile"

START_URL = (
"https://www.naukri.com/myapply/saveApply?strJobsarr=[301126034251]&applytype=single&resId=205099044&ApplyMode=1&id=218603622&src=h&logstr=--drecomm_apply-1-F-0-1--17961043658402545--drecomm_apply&applySrc=drecomm_apply&multiApplyResp=%7B%22301126034251%22%3A200%7D&jobTitle=Job%20Opportunity%20For%20Java%20Developer%20With%20Maplelabs%20%28A%20Unit%20Of%20Xoriant%29"
)

MAX_JOBS      = 200
CLICK_WAIT    = 1500
POPUP_TIMEOUT = 6000
TITLE_WAIT    = 8000
SIDEBAR_WAIT  = 5000
MANUAL_GRACE  = 120000   # total time to wait on a chatbot job (ms). 0 = immediate

AUTO_ANSWER   = True     # set False for watch-only mode

JOB_CARD_SELECTOR = "article.jobTuple[data-job-id]"

# Chatbot selectors
CHATBOT_OVERLAY_SELECTOR  = "div.chatbot_Overlay.show"
CHATBOT_QUESTION_SELECTOR = "li.botItem.chatbot_ListItem div.botMsg span"
CHATBOT_INPUT_SELECTOR    = "div.textArea[contenteditable='true']"

RADIO_CONTAINER_SELECTOR  = "div.singleselect-radiobutton-container"
RADIO_YES_SELECTOR        = "div.singleselect-radiobutton-container input[type='radio'][value='Yes']"
RADIO_YES_LABEL_SELECTOR  = "div.singleselect-radiobutton-container label[for='Yes']"

MULTI_CONTAINER_SELECTOR  = "div.multicheckboxes-container"
MULTI_CHECKBOX_SELECTOR   = "div.multicheckboxes-container input[type='checkbox']"

SEND_MSG_SELECTOR = "div.sendMsg"

ANSWER_POOL = ["3"]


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


def title_is_confirmation(job_page) -> bool:
    """Read document.title via evaluate — immune to navigation races."""
    try:
        return bool(job_page.evaluate(
            "() => /apply\\s*confirmation/i.test(document.title)"
        ))
    except Exception:
        return False


def wait_until_confirmed_or(job_page, timeout_ms: int) -> bool:
    """Poll document.title every ~300ms for up to timeout_ms."""
    if timeout_ms <= 0:
        return title_is_confirmation(job_page)
    try:
        job_page.wait_for_function(
            """() => /apply\\s*confirmation/i.test(document.title)""",
            timeout=timeout_ms,
            polling=300,
        )
        return True
    except PWTimeout:
        return False


def wait_for_title_change(job_page, old_title, timeout=TITLE_WAIT):
    try:
        job_page.wait_for_function(
            "old => document.title !== old",
            arg=old_title,
            timeout=timeout,
        )
        return True
    except PWTimeout:
        return False


def pick_answer(question_text: str) -> str:
    q = question_text.lower()
    if "year" in q or "experience" in q:
        return random.choice(["3", "4", "5"])
    return random.choice(ANSWER_POOL)


# ============================================================
# CHATBOT WIDGET HANDLERS
# ============================================================

def click_send_msg(job_page) -> bool:
    """Click the chatbot's submit: <div class="sendMsg">Save</div>."""
    try:
        btns = job_page.locator(SEND_MSG_SELECTOR)
        n = btns.count()
        for i in range(n):
            b = btns.nth(i)
            try:
                if b.is_visible():
                    b.scroll_into_view_if_needed(timeout=1000)
                    b.click()
                    print("     → clicked div.sendMsg")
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
            print("     → clicked sendMsg by text")
            return True
    except Exception:
        pass

    try:
        job_page.locator(CHATBOT_INPUT_SELECTOR).first.click()
        job_page.keyboard.press("Enter")
        print("     → pressed Enter as submit fallback")
        return True
    except Exception:
        return False


def answer_multicheckboxes_all(job_page) -> bool:
    try:
        if job_page.locator(MULTI_CONTAINER_SELECTOR).count() == 0:
            return False
    except Exception:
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
                try:
                    box.click(force=True)
                except Exception:
                    box_id = box.get_attribute("id")
                    if box_id:
                        job_page.locator(
                            f"div.multicheckboxes-container label[for='{box_id}']"
                        ).first.click()
                selected += 1
        except Exception as e:
            print(f"     → could not tick checkbox #{idx}: {e}")

    print(f"     → checked {selected}/{total} option(s)")
    job_page.wait_for_timeout(250)
    return click_send_msg(job_page)


def answer_radio_yes(job_page) -> bool:
    try:
        if job_page.locator(RADIO_CONTAINER_SELECTOR).count() == 0:
            return False
    except Exception:
        return False

    answered = False
    try:
        yes_input = job_page.locator(RADIO_YES_SELECTOR).first
        if yes_input.count() > 0:
            yes_input.click(force=True)
            answered = True
            print("     → selected 'Yes' (input)")
    except Exception:
        pass

    if not answered:
        try:
            yes_label = job_page.locator(RADIO_YES_LABEL_SELECTOR).first
            if yes_label.count() > 0:
                yes_label.click()
                answered = True
                print("     → selected 'Yes' (label)")
        except Exception:
            pass

    if not answered:
        return False

    job_page.wait_for_timeout(250)
    return click_send_msg(job_page)


def auto_type_answer(job_page, question_text: str) -> bool:
    try:
        input_box = job_page.locator(CHATBOT_INPUT_SELECTOR).first
        input_box.click()
        input_box.fill("")
    except Exception:
        try:
            input_box = job_page.locator(CHATBOT_INPUT_SELECTOR).first
            input_box.click()
            job_page.keyboard.press("Control+A")
            job_page.keyboard.press("Delete")
        except Exception:
            return False

    answer = pick_answer(question_text)
    try:
        job_page.keyboard.type(answer, delay=40)
    except Exception:
        return False
    print(f"     → typed: {answer!r}")
    return click_send_msg(job_page)


# ============================================================
# CHATBOT SIDEBAR HANDLER
# Returns True if the sidebar was present (chatbot flow).
# The decisive signal is 'Apply Confirmation' in document.title.
# ============================================================

def handle_chatbot_sidebar(job_page, job_number) -> bool:
    try:
        job_page.wait_for_selector(CHATBOT_OVERLAY_SELECTOR, timeout=SIDEBAR_WAIT)
    except PWTimeout:
        print(f"[{job_number}] no chatbot sidebar")
        return False

    print(f"[{job_number}] chatbot sidebar detected — watching title")

    last_handled_q = None
    poll_ms = 400
    overall_deadline = job_page.evaluate("() => Date.now()") + MANUAL_GRACE

    while True:
        if title_is_confirmation(job_page):
            t = job_page.evaluate("() => document.title")
            print(f"[{job_number}] ✅ CONFIRMED — title now {t!r}")
            return True

        # Overlay gone? Give one last title window, then exit.
        try:
            if job_page.locator(CHATBOT_OVERLAY_SELECTOR).count() == 0:
                if wait_until_confirmed_or(job_page, 1500):
                    print(f"[{job_number}] ✅ confirmed after overlay closed")
                    return True
                print(f"[{job_number}] overlay closed, no confirmation — stop")
                return True
        except Exception:
            pass

        # Best-effort auto-answer of each *new* question exactly once
        if AUTO_ANSWER:
            try:
                qs = job_page.locator(CHATBOT_QUESTION_SELECTOR)
                if qs.count() > 0:
                    q_text = qs.nth(qs.count() - 1).inner_text().strip()
                    if q_text and q_text != last_handled_q:
                        print(f"[{job_number}] auto-answering: {q_text!r}")
                        if answer_multicheckboxes_all(job_page):
                            pass
                        elif answer_radio_yes(job_page):
                            pass
                        else:
                            auto_type_answer(job_page, q_text)
                        last_handled_q = q_text
            except Exception:
                pass

        # Deadline guard
        if MANUAL_GRACE > 0:
            try:
                now = job_page.evaluate("() => Date.now()")
                if now >= overall_deadline:
                    print(f"[{job_number}] grace deadline reached — closing")
                    return True
            except Exception:
                pass

        job_page.wait_for_timeout(poll_ms)


# ============================================================
# APPLY ON THE OPENED JOB PAGE
# Returns True when 'Apply Confirmation' was detected.
# ============================================================

def apply_to_job(job_page, job_number) -> bool:
    try:
        job_page.wait_for_load_state("domcontentloaded")
        old_title = job_page.title()
        print(f"[{job_number}] URL   : {job_page.url}")
        print(f"[{job_number}] Title : {old_title}")

        apply_btn = job_page.get_by_role("button", name="Apply", exact=True)
        if apply_btn.count() == 0:
            print(f"[{job_number}] Apply button not found — skip")
            return False

        click(job_page, apply_btn)
        print(f"[{job_number}] Apply clicked")

        # Chatbot path
        if handle_chatbot_sidebar(job_page, job_number):
            return title_is_confirmation(job_page)

        # One-click path
        if wait_until_confirmed_or(job_page, TITLE_WAIT):
            print(f"[{job_number}] title → {job_page.title()!r}")
            return True
        if wait_for_title_change(job_page, old_title):
            print(f"[{job_number}] title changed → {job_page.title()!r}")
        return False

    except Exception as e:
        print(f"[{job_number}] error: {e}")
        return False


# ============================================================
# OPEN A JOB CARD (popup OR same-tab)
# ============================================================

def open_job(main_page, card_locator):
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

    page.goto(START_URL, wait_until="domcontentloaded")
    page.wait_for_timeout(3000)
    print("Landing URL:", page.url)
    print("Title      :", page.title())

    try:
        page.wait_for_selector(JOB_CARD_SELECTOR, timeout=15000)
    except PWTimeout:
        print(f"No job cards found ({JOB_CARD_SELECTOR}) — check login / page")
        context.close()
        raise SystemExit(1)

    total = page.locator(JOB_CARD_SELECTOR).count()
    jobs_to_process = min(total, MAX_JOBS)
    print(f"Cards found: {total} | Processing: {jobs_to_process}")

    for i in range(jobs_to_process):
        job_page = None
        was_popup = False
        try:
            print("\n" + "=" * 60)
            print(f"JOB {i + 1}/{jobs_to_process}")
            print("=" * 60)

            card = page.locator(JOB_CARD_SELECTOR).nth(i)
            job_id  = card.get_attribute("data-job-id")
            title   = card.locator("p.title").inner_text().strip()
            company = card.locator(".companyInfo span").first.inner_text().strip()
            print(f"Job ID : {job_id}")
            print(f"Title  : {title}")
            print(f"Company: {company}")

            job_page, was_popup = open_job(page, card)
            applied = apply_to_job(job_page, i + 1)

            # 🔑 Close the tab immediately when confirmed (popup case)
            if applied and was_popup and job_page:
                print("  → applied; closing tab now")
                safe_close(job_page, "job tab (applied)")
                job_page = None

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
