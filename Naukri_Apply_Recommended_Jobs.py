
import re
import random
import sys
from getpass import getpass
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

###### --- Fill Username, Password & Chome.exe path

USERNAME = ""
PASSWORD = ""
CHROME_CHANNEL = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"




# ============================================================
# CONFIGURATION
# ============================================================

START_URL = (
    sys.argv[1]
    if len(sys.argv) > 1
    else "https://www.naukri.com/mnjuser/recommendedjobs"
)

MAX_JOBS      = 200
CLICK_WAIT    = 1500
POPUP_TIMEOUT = 6000
TITLE_WAIT    = 8000
SIDEBAR_WAIT  = 2000
MANUAL_GRACE  = 120000

AUTO_ANSWER = True

JOB_CARD_SELECTOR = "article.jobTuple[data-job-id]"

# Chatbot selectors
CHATBOT_OVERLAY_SELECTOR  = "div.chatbot_Overlay.show"
CHATBOT_QUESTION_SELECTOR = "li.botItem.chatbot_ListItem div.botMsg span"
CHATBOT_INPUT_SELECTOR    = "div.textArea[contenteditable='true']"

RADIO_CONTAINER_SELECTOR = "div.singleselect-radiobutton-container"
RADIO_YES_SELECTOR = (
    "div.singleselect-radiobutton-container "
    "input[type='radio'][value='Yes']"
)
RADIO_YES_LABEL_SELECTOR = (
    "div.singleselect-radiobutton-container label[for='Yes']"
)

MULTI_CONTAINER_SELECTOR = "div.multicheckboxes-container"
MULTI_CHECKBOX_SELECTOR = (
    "div.multicheckboxes-container input[type='checkbox']"
)

SEND_MSG_SELECTOR = "div.sendMsg"

THANK_YOU_RE = re.compile(
    r"thank\s*you\s*for\s*your\s*responses",
    re.I
)


# ============================================================
# ANSWER RULES
# ============================================================

ANSWER_RULES = [

    # DOB
    (
        re.compile(
            r"\b(dob|date\s*of\s*birth|birth\s*date|birthday)\b",
            re.I
        ),
        "06/04/2001"
    ),

    # LWD
    (
        re.compile(
            r"\b(lwd|last\s*working\s*(date|day)|relieving\s*date|"
            r"notice\s*(period\s*)?end(?:\s*date)?|"
            r"date\s*of\s*relieving)\b",
            re.I
        ),
        "31/01/2027"
    ),

    # Relocation
    (
        re.compile(
            r"\b(relocat(e|ion|ing)|willing\s*to\s*relocate|"
            r"shift\s*to|move\s*to)\b",
            re.I
        ),
        "Yes"
    ),

    # Experience
    (
        re.compile(
            r"\b(how\s*many\s*years?|years?\s*of\s*experience|"
            r"total\s*experience|experience\s*in)\b",
            re.I
        ),
        "3"
    ),

    # Notice period
    (
        re.compile(r"\bnotice\s*period\b", re.I),
        "60 days"
    ),

    # Current CTC
    (
        re.compile(
            r"\b(current|present)\s*(ctc|salary|package)\b",
            re.I
        ),
        "8 LPA"
    ),

    # Expected CTC
    (
        re.compile(
            r"\b(expected|desired)\s*(ctc|salary|package)\b",
            re.I
        ),
        "14 LPA"
    ),

    # Joining availability
    (
        re.compile(
            r"\b(immediate(ly)?|available\s*to\s*join|joining\s*date|"
            r"when\s*can\s*you\s*join)\b",
            re.I
        ),
        "30 days"
    ),

    # Current location
    (
        re.compile(
            r"\b(current\s*location|where\s*are\s*you\s*(based|located))\b",
            re.I
        ),
        "Pune"
    ),

    # Preferred location
    (
        re.compile(
            r"\b(preferred\s*location|preferred\s*city)\b",
            re.I
        ),
        "Any"
    ),

    # Qualification
    (
        re.compile(
            r"\b(qualification|highest\s*(degree|education)|education)\b",
            re.I
        ),
        "B.Tech"
    ),

    # Yes/No questions
    (
        re.compile(
            r"^\s*(do|does|are|is|have|has|can|will|would|did)\s+you\b",
            re.I
        ),
        "Yes"
    ),
]

DEFAULT_ANSWER = "Yes"


# ============================================================
# AUTHENTICATION
# ============================================================

def login_to_naukri(page):

    username = USERNAME
    password = PASSWORD

    page.goto(
        "https://www.naukri.com/nlogin/login",
        wait_until="domcontentloaded"
    )

    page.wait_for_timeout(2000)

    # Username
    username_input = page.locator(
        "input[placeholder*='Email'], "
        "input[placeholder*='Username']"
    ).first

    username_input.wait_for(state="visible", timeout=15000)
    username_input.fill(username)

    # Password
    password_input = page.locator(
        "input[placeholder*='password' i]"
    ).first

    password_input.fill(password)

    # Login
    login_button = page.get_by_role(
        "button",
        name=re.compile(r"^\s*login\s*$", re.I)
    ).first

    login_button.click()

    print("Login submitted. Waiting for authentication...")

    page.wait_for_timeout(5000)

    # CAPTCHA / OTP may require manual interaction
    if "nlogin/login" in page.url.lower():
        print("Login page is still open.")
        input(
            "Complete CAPTCHA/OTP or any required verification "
            "in Chrome, then press Enter..."
        )

    print("Authentication step completed.")
    print("Current URL:", page.url)


# ============================================================
# ANSWER HELPERS
# ============================================================

def answer_for(question_text: str) -> str:

    q = (question_text or "").strip()

    for pattern, answer in ANSWER_RULES:
        if pattern.search(q):
            return answer

    return DEFAULT_ANSWER


def pick_answer(question_text: str) -> str:
    return answer_for(question_text)


# ============================================================
# GENERAL HELPERS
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
# APPLICATION COMPLETION
# ============================================================

def flow_completed(job_page) -> bool:

    try:
        title = job_page.evaluate("() => document.title")

        if title and re.search(
            r"apply\s*confirmation",
            title,
            re.I
        ):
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
                print(
                    f"     [flow_completed] thank-you detected: {txt!r}"
                )

                job_page.wait_for_function(
                    "() => document.title === 'Apply Confirmation'",
                    timeout=30000
                )

                return True

    except Exception:
        pass

    return False


def wait_until_confirmed_or(job_page, timeout_ms: int) -> bool:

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

                for (
                    let i = Math.max(0, spans.length - 3);
                    i < spans.length;
                    i++
                ) {
                    if (
                        /thank\\s*you\\s*for\\s*your\\s*responses/i
                        .test(spans[i].innerText)
                    ) {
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


def wait_for_title_change(
    job_page,
    old_title,
    timeout=TITLE_WAIT
):

    try:
        job_page.wait_for_function(
            "old => document.title !== old",
            arg=old_title,
            timeout=timeout
        )

        return True

    except PWTimeout:
        return False


# ============================================================
# CHATBOT WIDGET HANDLERS
# ============================================================

def click_send_msg(job_page) -> bool:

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
            re.compile(
                r"^\s*(save|send|submit|continue|done|ok)\s*$",
                re.I
            )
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
                            f"div.multicheckboxes-container "
                            f"label[for='{box_id}']"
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
            yes_label = job_page.locator(
                RADIO_YES_LABEL_SELECTOR
            ).first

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
        input_box = job_page.locator(
            CHATBOT_INPUT_SELECTOR
        ).first

        input_box.click()
        input_box.fill("")

    except Exception:

        try:
            input_box = job_page.locator(
                CHATBOT_INPUT_SELECTOR
            ).first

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
# ============================================================

def handle_chatbot_sidebar(job_page, job_number) -> bool:

    try:
        job_page.wait_for_selector(
            CHATBOT_OVERLAY_SELECTOR,
            timeout=SIDEBAR_WAIT
        )

    except PWTimeout:
        print(f"[{job_number}] no chatbot sidebar")
        return False

    print(
        f"[{job_number}] chatbot sidebar detected "
        "— watching title + bot text"
    )

    last_handled_q = None
    poll_ms = 400

    overall_deadline = (
        job_page.evaluate("() => Date.now()") + MANUAL_GRACE
    )

    while True:

        if flow_completed(job_page):

            t = None

            try:
                t = job_page.evaluate("() => document.title")
            except Exception:
                pass

            print(
                f"[{job_number}] ✅ flow completed — title={t!r}"
            )

            return True

        try:
            if job_page.locator(
                CHATBOT_OVERLAY_SELECTOR
            ).count() == 0:

                if wait_until_confirmed_or(job_page, 1500):
                    print(
                        f"[{job_number}] ✅ confirmed after overlay closed"
                    )
                    return True

                print(
                    f"[{job_number}] overlay closed, "
                    "no confirmation — stop"
                )

                return True

        except Exception:
            pass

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

                        print(
                            f"[{job_number}] auto-answering: {q_text!r}"
                        )

                        if answer_multicheckboxes_all(job_page):
                            pass

                        elif answer_radio_yes(job_page):
                            pass

                        else:
                            auto_type_answer(job_page, q_text)

                        last_handled_q = q_text

            except Exception:
                pass

        if MANUAL_GRACE > 0:

            try:
                if (
                    job_page.evaluate("() => Date.now()")
                    >= overall_deadline
                ):

                    print(
                        f"[{job_number}] grace deadline reached — closing"
                    )

                    return True

            except Exception:
                pass

        job_page.wait_for_timeout(poll_ms)


# ============================================================
# APPLY ON THE OPENED JOB PAGE
# ============================================================

def apply_to_job(job_page, job_number) -> bool:

    try:
        job_page.wait_for_load_state("domcontentloaded")

        old_title = job_page.title()

        print(f"[{job_number}] URL   : {job_page.url}")
        print(f"[{job_number}] Title : {old_title}")

        apply_btn = job_page.get_by_role(
            "button",
            name="Apply",
            exact=True
        )

        if apply_btn.count() == 0:
            print(
                f"[{job_number}] Apply button not found — skip"
            )
            return False

        click(job_page, apply_btn)

        print(f"[{job_number}] Apply clicked")

        if handle_chatbot_sidebar(job_page, job_number):
            return flow_completed(job_page)

        if wait_until_confirmed_or(job_page, TITLE_WAIT):

            print(
                f"[{job_number}] completed → {job_page.title()!r}"
            )

            return True

        if wait_for_title_change(job_page, old_title):
            print(
                f"[{job_number}] title changed → {job_page.title()!r}"
            )

        return False

    except Exception as e:
        print(f"[{job_number}] error: {e}")
        return False


# ============================================================
# OPEN A JOB CARD (POPUP OR SAME-TAB)
# ============================================================

def open_job(main_page, card_locator):

    title_el = card_locator.locator("p.title").first

    try:
        with main_page.expect_popup(
            timeout=POPUP_TIMEOUT
        ) as popup_info:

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

    # Launch normal Chrome (non-persistent session)
    # browser = p.chromium.launch(
    #     channel= "chrome",
    #     headless=False
    # )

    browser = p.chromium.launch(
    executable_path= CHROME_CHANNEL,
    headless=False
)

    context = browser.new_context()

    page = context.new_page()

    # --------------------------------------------------------
    # LOGIN
    # --------------------------------------------------------

    login_to_naukri(page)

    # --------------------------------------------------------
    # OPEN RECOMMENDED JOBS
    # --------------------------------------------------------

    page.goto(
        START_URL,
        wait_until="domcontentloaded"
    )

    page.wait_for_timeout(3000)

    print("Landing URL:", page.url)
    print("Title      :", page.title())

    # --------------------------------------------------------
    # WAIT FOR TAB BAR
    # --------------------------------------------------------

    TAB_SELECTOR = (
        "div.tab-list[role='tablist'] button[role='tab']"
    )

    try:
        page.wait_for_selector(
            TAB_SELECTOR,
            timeout=15000
        )

    except PWTimeout:
        print("Job category tabs not found.")

        context.close()
        browser.close()

        raise SystemExit(1)

    tabs = page.locator(TAB_SELECTOR)

    total_tabs = tabs.count()

    print(f"Sections found: {total_tabs}")

    processed_jobs = 0

    # --------------------------------------------------------
    # VISIT EACH SECTION
    # --------------------------------------------------------

    for tab_index in range(total_tabs):

        if processed_jobs >= MAX_JOBS:
            break

        tab = page.locator(
            TAB_SELECTOR
        ).nth(tab_index)

        tab_name = tab.inner_text().strip()

        print("\n" + "=" * 60)
        print(
            f"SECTION {tab_index + 1}/{total_tabs}: {tab_name}"
        )
        print("=" * 60)

        # CLICK SECTION TAB
        if tab.get_attribute("aria-selected") != "true":
            click(page, tab)

        # WAIT FOR JOB CARDS
        try:
            page.wait_for_selector(
                JOB_CARD_SELECTOR,
                timeout=15000
            )

        except PWTimeout:
            print(
                f"No job cards found in section: {tab_name}"
            )
            continue

        page.wait_for_timeout(1500)

        total = page.locator(
            JOB_CARD_SELECTOR
        ).count()

        print(f"Cards found: {total}")

        # ----------------------------------------------------
        # PROCESS JOBS IN CURRENT SECTION
        # ----------------------------------------------------

        for i in range(total):

            if processed_jobs >= MAX_JOBS:
                break

            job_page = None
            was_popup = False

            job_number = processed_jobs + 1

            try:
                print("\n" + "=" * 60)
                print(
                    f"JOB {job_number}/{MAX_JOBS}"
                )
                print(
                    f"SECTION: {tab_name}"
                )
                print("=" * 60)

                card = page.locator(
                    JOB_CARD_SELECTOR
                ).nth(i)

                job_id = card.get_attribute("data-job-id")

                title = card.locator(
                    "p.title"
                ).inner_text().strip()

                company = card.locator(
                    ".companyInfo span"
                ).first.inner_text().strip()

                print(f"Job ID : {job_id}")
                print(f"Title  : {title}")
                print(f"Company: {company}")

                
                # OPEN JOB
                job_page, was_popup = open_job(
                    page,
                    card
                )

                # APPLY TO JOB
                applied = apply_to_job(
                    job_page,
                    job_number
                )

                if applied and was_popup and job_page:

                    print(
                        "  → applied; closing tab now"
                    )

                    safe_close(
                        job_page,
                        "job tab (applied)"
                    )

                    job_page = None

            except Exception as e:
                print(
                    f"Error on job {job_number}: {e}"
                )

            finally:

                if job_page:

                    if was_popup:

                        safe_close(
                            job_page,
                            "job tab"
                        )

                    else:

                        try:
                            job_page.go_back()

                            job_page.wait_for_load_state(
                                "domcontentloaded"
                            )

                            page.wait_for_selector(
                                JOB_CARD_SELECTOR,
                                timeout=10000
                            )

                        except Exception:
                            pass

                page.bring_to_front()

                page.wait_for_timeout(1000)

                processed_jobs += 1

    # --------------------------------------------------------
    # COMPLETION
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("JOB PROCESSING COMPLETED")
    print(f"Total jobs processed: {processed_jobs}")
    print("=" * 60)

    input("Press Enter to close the browser...")

    context.close()
    browser.close()
