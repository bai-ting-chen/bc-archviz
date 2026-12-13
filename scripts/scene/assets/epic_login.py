"""Keep a renewable Epic login in Windows Credential Manager and open a Fab session from it.

Used by fab_claim_all.py to add listings to the user's Fab library. Unofficial: it signs in as the
Epic Games Launcher (public client id, as legendary does) and uses Fab's private /p/authenticate.
The user runs `login` in their own terminal once: Epic's page shows an authorizationCode, which they
paste into the hidden prompt. Only the rotating refresh token is stored (Credential Manager entry
"bc-archviz-epic"); access tokens and Fab cookies stay in memory.

Usage (MCP venv python, needs keyring):
    python epic_login.py login | status | logout
"""

import argparse
import base64
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import getpass
from http.cookiejar import CookieJar
import json
import sys
import time
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener
from uuid import uuid4
import warnings
import webbrowser

from fab_search import FAB_BASE_URL, REQUEST_HEADERS


SERVICE = "bc-archviz-epic"
KEYRING_ENTRY = "launcher"
# Public Launcher OAuth client configuration documented in Legendary.
LAUNCHER_CLIENT_ID = "34a02cf8f4414e29b15921876da36f9a"
LAUNCHER_CLIENT_SECRET = "daafbccc737745039dffe53d94fc76cf"
EPIC_TOKEN_URL = "https://account-public-service-prod03.ol.epicgames.com/account/api/oauth/token"


class WorkflowError(RuntimeError):
    """An error message safe to display without request or response data."""


class RequestError(WorkflowError):
    def __init__(self, operation, status=None, retry_after_s=None):
        self.status = status
        self.retry_after_s = retry_after_s
        detail = f"HTTP {status}" if status else "request or response failed"
        super().__init__(f"{operation}: {detail}")


class RequestPace:
    def __init__(self):
        self.next_request_s = 0.0

    def wait(self):
        time.sleep(max(0, self.next_request_s - time.monotonic()))
        self.next_request_s = time.monotonic() + 1.0


def retry_request(pace, send):
    for attempt in range(5):
        pace.wait()
        try:
            return send()
        except RequestError as error:
            retryable = error.status is None or error.status == 429 or 500 <= error.status <= 599
            if not retryable or attempt == 4:
                raise
            time.sleep(max(2 ** (attempt + 1), error.retry_after_s or 0))


def retry_after_seconds(value):
    if value:
        try:
            if value.isdecimal():
                return int(value)
            return (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            pass
    return None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def send_request(opener, request, operation, expect_json):
    try:
        with opener.open(request, timeout=60) as response:
            return json.load(response) if expect_json else response.status
    except HTTPError as error:
        with error:
            raise RequestError(operation, error.code, retry_after_seconds(error.headers.get("Retry-After"))) from None
    except (OSError, ValueError):
        raise RequestError(operation) from None


@contextmanager
def exclusive_run(job):
    """Use a Windows named mutex without creating a lock file."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    ctypes.set_last_error(0)
    handle = kernel.CreateMutexW(None, False, f"Local\\{SERVICE}-{job}")
    last_error = ctypes.get_last_error()
    if not handle:
        raise WorkflowError("Could not open the Windows run lock.")
    try:
        if last_error == 183:  # ERROR_ALREADY_EXISTS
            raise WorkflowError(f"An Epic/Fab {job} operation is already running.")
        yield
    finally:
        kernel.CloseHandle(handle)


def credential_store():
    try:
        from keyring.backends.Windows import WinVaultKeyring
    except ImportError:
        raise WorkflowError("Install keyring in the host Python environment first.") from None
    return WinVaultKeyring()


def read_login(store):
    try:
        saved = store.get_password(SERVICE, KEYRING_ENTRY)
        return json.loads(saved) if saved is not None else None
    except Exception:
        raise WorkflowError("Could not read the Epic entry in Windows Credential Manager.") from None


def save_login(store, grant):
    try:
        expiry = grant.get("refresh_expires_at")
        if not expiry and grant.get("refresh_expires") is not None:
            expiry = (datetime.now(timezone.utc) + timedelta(seconds=grant["refresh_expires"])).isoformat()
        login = {
            "account_id": grant["account_id"],
            "refresh_token": grant["refresh_token"],
            "refresh_expires_at": expiry,
        }
        store.set_password(SERVICE, KEYRING_ENTRY, json.dumps(login, separators=(",", ":")))
    except Exception:
        raise WorkflowError("Could not save the Epic refresh credential in Windows Credential Manager.") from None


def epic_grant(pace, grant_type, **fields):
    client = base64.b64encode(f"{LAUNCHER_CLIENT_ID}:{LAUNCHER_CLIENT_SECRET}".encode()).decode()
    request = Request(
        EPIC_TOKEN_URL,
        data=urlencode({"grant_type": grant_type, "token_type": "eg1", **fields}).encode(),
        headers={**REQUEST_HEADERS, "Authorization": f"Basic {client}",
                 "Content-Type": "application/x-www-form-urlencoded"},
    )
    opener = build_opener(NoRedirect())
    return retry_request(pace, lambda: send_request(opener, request, "Epic OAuth", expect_json=True))


def login_interactively(store):
    if not sys.stdin.isatty():
        raise WorkflowError("Run login in an interactive Windows terminal.")
    redirect = f"https://www.epicgames.com/id/api/redirect?clientId={LAUNCHER_CLIENT_ID}&responseType=code"
    url = "https://www.epicgames.com/id/login?redirectUrl=" + quote(redirect, safe="")
    print(url)
    webbrowser.open(url)
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            code = getpass.getpass("Paste the authorizationCode from Epic (hidden), then press Enter: ").strip()
        except getpass.GetPassWarning:
            raise WorkflowError("The terminal could not hide input. Use an interactive Windows terminal.") from None
    if not code:
        raise WorkflowError("Epic sign-in cancelled.")
    grant = epic_grant(RequestPace(), "authorization_code", code=code)
    save_login(store, grant)
    print("Epic login stored in Windows Credential Manager.")


class FabSession:
    def __init__(self, pace, account_id):
        self.account_id = account_id
        self._pace = pace
        self._cookies = CookieJar()
        self._opener = build_opener(NoRedirect(), HTTPCookieProcessor(self._cookies))

    def _cookie_value(self, name):
        return next((cookie.value for cookie in self._cookies if cookie.name == name and not cookie.is_expired()), None)

    def _send(self, path, operation, form=None, bearer=None):
        if not path.startswith(("/i/", "/p/")):
            raise WorkflowError("Fab request path is outside the expected endpoints.")

        def send():
            headers = dict(REQUEST_HEADERS)
            body = None
            if form is not None:
                csrf = self._cookie_value("fab_csrftoken")
                if not csrf:
                    raise WorkflowError("Fab did not provide a current CSRF cookie.")
                boundary = uuid4().hex
                name, value = form
                body = (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
                        f'{value}\r\n--{boundary}--\r\n').encode()
                headers.update({"Origin": FAB_BASE_URL, "Referer": f"{FAB_BASE_URL}/", "X-CsrfToken": csrf,
                                "Content-Type": f"multipart/form-data; boundary={boundary}"})
            if bearer:
                headers["Authorization"] = f"Bearer {bearer}"
            request = Request(FAB_BASE_URL + path, data=body, headers=headers)
            return send_request(self._opener, request, operation, expect_json=form is None and path != "/i/csrf")

        return retry_request(self._pace, send)

    def authenticate(self, access_token):
        self._send("/i/csrf", "Fab CSRF")
        self._send("/p/authenticate", "Fab session exchange", ("refresh_token", ""), access_token)
        if not self._cookie_value("fab_sessionid"):
            raise WorkflowError("Fab session exchange did not issue a session cookie.")

    def get(self, path, operation):
        return self._send(path, operation)

    def post(self, path, operation, field, value):
        return self._send(path, operation, (field, value))


def fab_session(pace=None):
    pace = RequestPace() if pace is None else pace
    with exclusive_run("login"):
        store = credential_store()
        login = read_login(store)
        if login is None:
            raise WorkflowError("No Epic login stored. Run epic_login.py login in your terminal.")
        try:
            grant = epic_grant(pace, "refresh_token", refresh_token=login["refresh_token"])
        except RequestError as error:
            if error.status in (400, 401, 403):
                raise WorkflowError(f"{error}. Epic declined the stored login. Run epic_login.py login.") from None
            raise
        save_login(store, grant)
    session = FabSession(pace, grant["account_id"])
    session.authenticate(grant["access_token"])
    return session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("login", "status", "logout"))
    args = parser.parse_args()
    try:
        with exclusive_run("login"):
            store = credential_store()
            if args.command == "login":
                login_interactively(store)
            else:
                login = read_login(store)
                if login is None:
                    print("No Epic login stored.")
                elif args.command == "logout":
                    store.delete_password(SERVICE, KEYRING_ENTRY)
                    print("Stored Epic login removed.")
                else:
                    expiry = login["refresh_expires_at"]
                    if expiry:
                        timestamp = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
                        print(f"Epic login stored. Refresh expiry: {timestamp.isoformat()}.")
                    else:
                        print("Epic login stored. Refresh expiry unavailable.")
        return 0
    except WorkflowError as error:
        print(error, file=sys.stderr)
    except (KeyboardInterrupt, EOFError):
        print("Epic login command cancelled.", file=sys.stderr)
    except Exception:
        print("Epic login command failed.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
