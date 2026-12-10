# Naurki-Job-application-automation
UI automation

Setup Chrome Profile for Persistent sessions ----------------------------------------------
PROFILE = r"C:\ChromeAutomationProfile_GP"
with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        PROFILE,
        channel="chrome",
        headless=False,
        ignore_default_args=["--no-sandbox"]
    )

--------------------------------------------------------------------------------------------

