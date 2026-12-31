"""
page.py - the browser half of the agent: reads the app's page and carries out one action at a time.

It uses Playwright (https://github.com/microsoft/playwright-python, Apache 2.0) with the Edge or Chrome
that is already installed. The agent works inside this app only:
  - every request outside config.APP_URL is blocked, and pop-ups are closed;
  - it can only do the actions listed in possible_actions(): there is no "go to an address" action;
  - each run gets a fresh browser profile, without cookies or logins.
"""
import re
import time
from urllib.parse import urlsplit

from playwright.sync_api import Error as BrowserError
from playwright.sync_api import sync_playwright

import config

# The tabs the agent may open. The others are left out on purpose: they start long jobs, or another agent.
TABS = ["Overview", "Documents", "RAG", "Agentic RAG"]
LOAD_SECONDS = 180     # the first load after starting the app is the slowest
ANSWER_SECONDS = 300   # the longest wait for an answer
CLICK_SECONDS = 90     # the longest wait for a button or box, in case the computer is busy


def plain(text):
    """A tab or button label without its emoji: '🔎 RAG' -> 'RAG'."""
    return re.sub(r"[^\w\s]", "", text).strip()


def same_app(url):
    """True only for the app's own address: same host and same port."""
    app = urlsplit(config.APP_URL)
    try:
        here = urlsplit(url)
        return here.scheme in ("http", "ws") and (here.hostname, here.port) == (app.hostname, app.port)
    except ValueError:                                # a malformed address is refused too
        return False


class AppPage:
    """One browser window with the app open. Use it as:  with AppPage() as page: ..."""

    def __init__(self, show=False):
        self.show = show          # True opens a visible window, False works in the background
        self.asked = None         # (tab, question) of the last click on Ask, read from the page
        self.blocked = []         # addresses that were refused

    # ------------------------------------------------------------- open and close
    def __enter__(self):
        if urlsplit(config.APP_URL).hostname not in ("localhost", "127.0.0.1"):
            raise RuntimeError("APP_URL in config.py must be an address on this computer.")
        self._playwright = sync_playwright().start()
        try:
            self._browser = self._launch()
            # A visible window keeps its natural size: with a fixed page size it flickers at every screenshot.
            size = {"no_viewport": True} if self.show else {"viewport": {"width": 1300, "height": 870}}
            context = self._browser.new_context(**size, accept_downloads=False, service_workers="block")
            context.route("**/*", self._guard)                                      # pages, images, scripts, ...
            context.route_web_socket(lambda url: not same_app(url), self._refuse_socket)
            self.page = context.new_page()
            self.page.set_default_timeout(CLICK_SECONDS * 1000)
            context.on("page", lambda extra: extra.close())                         # no pop-ups or new tabs
            try:
                self.page.goto(config.APP_URL, timeout=LOAD_SECONDS * 1000)
            except BrowserError as err:
                raise RuntimeError(f"The app is not running at {config.APP_URL}. Start it with start_demo.bat.") from err
            self.page.get_by_role("tab").first.wait_for(timeout=LOAD_SECONDS * 1000)
            self.wait_until_ready(LOAD_SECONDS)
        except Exception:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        if getattr(self, "_browser", None):
            self._browser.close()
        self._playwright.stop()

    def _launch(self):
        """The first browser that starts, in the order set in config.py."""
        for channel in config.AGENT_BROWSERS:
            try:
                return self._playwright.chromium.launch(channel=channel, headless=not self.show,
                                                         args=["--window-size=1320,960"] if self.show else [])
            except BrowserError:
                continue
        raise RuntimeError("No browser found. Install Edge or Chrome, or see AGENT_BROWSERS in config.py.")

    def _guard(self, route):
        """Let a request through only if it stays inside the app."""
        if same_app(route.request.url):
            route.continue_()
        else:
            self.blocked.append(route.request.url)
            route.abort()

    def _refuse_socket(self, socket):
        self.blocked.append(socket.url)
        socket.close()

    # ------------------------------------------------------------- read the page
    def wait_until_ready(self, seconds):
        """Wait until Streamlit has finished running the app's script."""
        app = self.page.locator('[data-testid="stApp"]')
        end, quiet = time.time() + seconds, 0
        while quiet < 3:                              # three quiet checks in a row, so a short pause does not count
            if time.time() > end:
                raise RuntimeError(f"The app was still busy after {seconds} seconds.")
            quiet = quiet + 1 if app.get_attribute("data-test-script-state") == "notRunning" else 0
            self.page.wait_for_timeout(150)

    def _panel(self):
        """Streamlit keeps every tab in the page, so look only at the one that is visible."""
        return self.page.locator('[role="tabpanel"]:visible').first

    def observe(self):
        """What the agent can see now, as a small dictionary."""
        panel = self._panel()
        box = panel.get_by_label("Your question", exact=True)
        answers = panel.locator('[data-testid="stAlertContentSuccess"]')    # a failed run shows in red, never here
        tab = plain(self.page.locator('[role="tab"][aria-selected="true"]').first.inner_text())
        shown = self.asked and self.asked[0] == tab and answers.count()
        return {
            "tab": tab,
            "question": box.input_value() if box.count() else None,                 # None: no question box here
            "answer": answers.first.inner_text().strip() if shown else None,
            "answered": self.asked[1] if shown else None,                           # the question this answer is for
        }

    def screenshot(self, path):
        self.page.screenshot(path=str(path))

    # ------------------------------------------------------------- act
    @staticmethod
    def possible_actions(seen):
        """Every action that makes sense on the page as it is now."""
        actions = [f"open the {tab} tab" for tab in TABS if tab != seen["tab"]]
        if seen["question"] is not None:
            actions += ["type the question", "click Ask"]
        if seen["answer"]:
            actions.append("finish")
        return actions

    def do(self, action, question):
        """Carry out one action. Only the actions above are understood."""
        panel = self._panel()
        if action.startswith("open the "):
            name = action.removeprefix("open the ").removesuffix(" tab")
            for tab in self.page.get_by_role("tab").all():
                if name in TABS and plain(tab.inner_text()) == name:
                    tab.click()
                    break
            else:
                raise ValueError(f"No such tab: {name}")
        elif action == "type the question":
            box = panel.get_by_label("Your question", exact=True)
            box.fill(question)
            box.press("Enter")                        # Streamlit reads the box when Enter is pressed
        elif action == "click Ask":
            seen = self.observe()
            panel.get_by_role("button", name="Ask", exact=True).click()
            self.asked = (seen["tab"], seen["question"])
        else:
            raise ValueError(f"Unknown action: {action}")
        self.page.wait_for_timeout(300)               # give the app a moment to start working
        self.wait_until_ready(ANSWER_SECONDS)
