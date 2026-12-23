"""Add every free Quixel Megascans and Megaplants listing to the user's Fab library (Professional licence).

Needs a stored Epic login (epic_login.py login). Enumerates both sellers, skips listings Fab reports
as owned, claims the rest at <= 1 request per second, and records each result so a rerun resumes and
only picks up new or failed listings. Progress: ~/.bc-archviz/fab-claim/<account hash>.json.

Usage (MCP venv python):
    python fab_claim_all.py [--dry-run] [--seller "Quixel Megaplants"] [--limit N]
--dry-run counts the catalog signed out. A full first run takes about 13 hours; fab-claim-loop.ps1
reruns it after errors.
"""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from uuid import UUID

from epic_login import RequestError, RequestPace, WorkflowError, exclusive_run, fab_session, retry_request
from fab_search import PAGE_SIZE, fab_json


SELLERS = ("Quixel Megascans", "Quixel Megaplants")
STATE_DIRECTORY = Path.home() / ".bc-archviz" / "fab-claim"
BULK_OWNERSHIP_SIZE = 24
COMPLETED_RESULTS = ("claimed", "already owned")
SUMMARY_LABELS = (*COMPLETED_RESULTS, "not free", "failed")


def search_page(pace, seller, **params):
    path = "/i/listings/search?" + urlencode({"seller": seller, **params})

    def send():
        try:
            page = fab_json(path)
        except RuntimeError as error:
            match = re.match(r".+: HTTP (\d{3}) ", str(error))
            raise RequestError("Fab catalog search", int(match[1]) if match else None) from None
        except (OSError, ValueError):
            raise RequestError("Fab catalog search") from None
        if page is None:
            raise RequestError("Fab catalog search", 404)
        return page

    return retry_request(pace, send)


def listing_counts(pace, seller):
    aggregation = search_page(pace, seller, count=0, aggregate_on="listing_type")
    facet = aggregation["aggregations"]["listingType"]
    if facet["othersCount"]:
        raise WorkflowError(f"{seller}: listing-type aggregation is incomplete.")
    return {kind: bucket["docCount"] for kind, bucket in facet["buckets"].items()}


def enumerate_listings(pace, sellers):
    catalog = {}
    matches = True
    for seller in sellers:
        expected_counts = listing_counts(pace, seller)
        for listing_type, expected in expected_counts.items():
            seen = set()
            cursors = set()
            params = {"count": PAGE_SIZE, "listing_types": listing_type, "sort_by": "-publishedAt"}
            while True:
                page = search_page(pace, seller, **params)
                for listing in page["results"]:
                    if listing["listingType"] != listing_type or listing["user"]["sellerName"] != seller:
                        raise WorkflowError(f"{seller} / {listing_type}: search returned a listing outside the filter.")
                    uid = str(UUID(listing["uid"]))
                    seen.add(uid)
                    catalog[uid] = None
                cursor = page["cursors"]["next"]
                if not cursor:
                    break
                if cursor in cursors or not page["results"]:
                    raise WorkflowError(f"{seller} / {listing_type}: pagination stalled.")
                cursors.add(cursor)
                params["cursor"] = cursor
                if len(cursors) % 100 == 0:
                    print(f"{seller} / {listing_type}: {len(seen):,} listings read", flush=True)
            print(f"{seller} / {listing_type}: {len(seen):,} enumerated / {expected:,} aggregated", flush=True)
            matches &= len(seen) == expected
    return list(catalog), matches


def load_state(path):
    if not path.exists():
        return {}
    try:
        with path.open(encoding="utf-8") as state_file:
            state = json.load(state_file)
        if not isinstance(state, dict) or any(
            not isinstance(result, dict) or result.get("result") not in SUMMARY_LABELS
            for result in state.values()
        ):
            raise ValueError
        return state
    except (OSError, ValueError):
        raise WorkflowError("Could not read the account's claim state.") from None


def save_state(path, state):
    pending_path = path.with_suffix(".pending")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with pending_path.open("w", encoding="utf-8") as state_file:
            json.dump(state, state_file, separators=(",", ":"))
            state_file.flush()
            os.fsync(state_file.fileno())
        pending_path.replace(path)
    finally:
        pending_path.unlink(missing_ok=True)


def read_ownership(session, listing_ids):
    query = urlencode({"listingIds": listing_ids}, doseq=True)
    states = session.get(f"/i/users/me/listings-states?{query}", "Fab bulk ownership")
    if not isinstance(states, list):
        raise WorkflowError("Fab bulk ownership returned an unexpected response.")
    return {state["uid"]: state["acquired"] for state in states
            if isinstance(state, dict) and isinstance(state.get("acquired"), bool) and "uid" in state}


def claim_listing(session, uid):
    listing = session.get(f"/i/listings/{uid}", "Fab listing detail")
    offers = listing["licenses"]
    professional = next((offer for offer in offers if offer.get("slug") == "professional"), None)
    if professional is None:
        return {"result": "not free"}
    price = professional["priceTier"]["price"]
    if type(price) not in (int, float) or price < 0:
        return {"result": "failed", "status": "invalid professional price"}
    if price != 0:
        return {"result": "not free"}
    offer_id = professional.get("offerId")
    if not isinstance(offer_id, str) or not re.fullmatch(r"[0-9a-fA-F-]{32,36}", offer_id):
        return {"result": "failed", "status": "invalid professional offer ID"}
    status = session.post(f"/i/listings/{uid}/add-to-library", "Fab free claim", "offer_id", offer_id)
    return {"result": "claimed" if status == 204 else "failed", "status": status}


def failed_request(error):
    return {"result": "failed", "status": error.status or "request or response failed"}


def process_batch(session, listing_ids, state, totals):
    try:
        ownership = read_ownership(session, listing_ids)
    except RequestError as error:
        for uid in listing_ids:
            state[uid] = failed_request(error)
            totals["failed"] += 1
        raise
    for uid in listing_ids:
        stop_error = None
        if uid not in ownership:
            result = {"result": "failed", "status": "missing ownership state"}
        elif ownership[uid]:
            result = {"result": "already owned"}
        else:
            try:
                result = claim_listing(session, uid)
            except RequestError as error:
                result = failed_request(error)
                if error.status != 404:
                    stop_error = error
            except (AttributeError, KeyError, TypeError):
                result = {"result": "failed", "status": "unexpected listing response"}
        state[uid] = result
        totals[result["result"]] += 1
        if stop_error:
            raise stop_error


def run_claims(session, catalog, limit):
    totals = Counter()
    try:
        account_key = sha256(session.account_id.encode()).hexdigest()
        path = STATE_DIRECTORY / f"{account_key}.json"
        state = load_state(path)
        pending = []
        for uid in catalog:
            if state.get(uid, {}).get("result") in COMPLETED_RESULTS:
                totals["already owned"] += 1
            else:
                pending.append(uid)
        pending.sort(key=state.__contains__)
        if limit is not None:
            pending = pending[:limit]
        for start in range(0, len(pending), BULK_OWNERSHIP_SIZE):
            batch = pending[start:start + BULK_OWNERSHIP_SIZE]
            try:
                process_batch(session, batch, state, totals)
            finally:
                save_state(path, state)
            if (start // BULK_OWNERSHIP_SIZE + 1) % 10 == 0:
                print(f"Checked {start + len(batch):,} / {len(pending):,} pending listings", flush=True)
    finally:
        print(", ".join(f"{label}: {totals[label]:,}" for label in SUMMARY_LABELS), flush=True)
    return int(bool(totals["failed"]))


def positive_limit(value):
    limit = int(value)
    if limit < 1:
        raise argparse.ArgumentTypeError("limit must be positive")
    return limit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="enumerate and count without signing in")
    parser.add_argument("--seller", choices=SELLERS)
    parser.add_argument("--limit", type=positive_limit, help="process at most this many pending listings when claiming")
    args = parser.parse_args()
    try:
        pace = RequestPace()
        sellers = (args.seller,) if args.seller else SELLERS
        if args.dry_run:
            _, matches = check_catalog(pace, sellers)
            return int(not matches)
        with exclusive_run("claim"):
            session = fab_session(pace)
            catalog, matches = check_catalog(pace, sellers)
            return run_claims(session, catalog, args.limit) if matches else 1
    except RequestError as error:
        print(error, file=sys.stderr)
        if error.status in (401, 403):
            print("Access rejected. Check the Epic login and run epic_login.py login if it expired.", file=sys.stderr)
        return 1
    except WorkflowError as error:
        print(error, file=sys.stderr)
        return 1
    except Exception:
        print("Run stopped before completion.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Run stopped by user.", file=sys.stderr)
        return 130


def check_catalog(pace, sellers):
    catalog, matches = enumerate_listings(pace, sellers)
    print(f"Total: {len(catalog):,} unique listings", flush=True)
    if not matches:
        print("Catalog counts differ from Fab's aggregation. Rerun to check for catalog changes.", file=sys.stderr)
    return catalog, matches


if __name__ == "__main__":
    sys.exit(main())
