#!/usr/bin/env python3

from __future__ import annotations

import getpass
import json
import os
import random
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from instagrapi import Client
from instagrapi.exceptions import (
    BadPassword,
    ChallengeRequired,
    ClientError,
    LoginRequired,
    PleaseWaitFewMinutes,
    TwoFactorRequired,
)


SESSION_DIR = Path("./sessions")
SESSION_DIR.mkdir(exist_ok=True)

LOG_DIR = Path("./mass_logs")
LOG_DIR.mkdir(exist_ok=True)

MIN_DELAY_SECONDS = 0.0
DRIFT_PERCENT = 0.30
MAX_MESSAGE_COUNT = 50
MAX_TITLE_COUNT = 20


class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"


def clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def wait() -> None:
    input(f"\n{C.DIM}Press Enter to continue...{C.RESET}")


def ok(text: str) -> None:
    print(f"{C.GREEN}[+] {text}{C.RESET}")


def info(text: str) -> None:
    print(f"{C.CYAN}[*] {text}{C.RESET}")


def warn(text: str) -> None:
    print(f"{C.YELLOW}[!] {text}{C.RESET}")


def err(text: str) -> None:
    print(f"{C.RED}[x] {text}{C.RESET}")


def title(text: str) -> None:
    print(f"\n{C.BOLD}{C.BLUE}=== {text} ==={C.RESET}\n")


def ask(prompt: str, required: bool = False) -> str:
    marker = f"{C.YELLOW}*{C.RESET} " if required else ""
    while True:
        value = input(f"{marker}{prompt}").strip()
        if value or not required:
            return value
        err("This field is required.")


def safe_filename(username: str) -> str:
    allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-"
    return "".join(ch for ch in username if ch in allowed) or "ig_session"


def shorten(text: str, max_len: int = 32) -> str:
    text = str(text or "")
    return text if len(text) <= max_len else text[: max_len - 1] + "…"


def format_users(users: list[str], max_users: int = 4) -> str:
    clean = [u for u in users if u]
    if not clean:
        return "unknown"

    shown = clean[:max_users]
    remaining = len(clean) - len(shown)

    result = ", ".join(shown)
    if remaining > 0:
        result += f" +{remaining} more"

    return result


def ask_int(prompt: str, default: Optional[int] = None, min_value: Optional[int] = None, max_value: Optional[int] = None) -> int:
    while True:
        suffix = f" [{default}]" if default is not None else ""
        raw = ask(f"{prompt}{suffix}: ")
        if not raw and default is not None:
            value = default
        else:
            try:
                value = int(raw)
            except ValueError:
                err("Enter a valid whole number.")
                continue

        if min_value is not None and value < min_value:
            err(f"Minimum allowed value is {min_value}.")
            continue
        if max_value is not None and value > max_value:
            warn(f"High value entered. Maximum allowed in this tool is {max_value}.")
            continue
        return value


def ask_float(prompt: str, default: Optional[float] = None, min_value: Optional[float] = None) -> float:
    while True:
        suffix = f" [{default}]" if default is not None else ""
        raw = ask(f"{prompt}{suffix}: ")
        if not raw and default is not None:
            value = default
        else:
            try:
                value = float(raw)
            except ValueError:
                err("Enter a valid number.")
                continue

        if min_value is not None and value < min_value:
            err(f"Minimum allowed value is {min_value} seconds.")
            continue
        return value


def drift_delay(base_delay: float) -> float:
    base_delay = max(float(base_delay), MIN_DELAY_SECONDS)
    if base_delay <= 0:
        return 0.0
    low = max(MIN_DELAY_SECONDS, base_delay * (1.0 - DRIFT_PERCENT))
    high = base_delay * (1.0 + DRIFT_PERCENT)
    return random.uniform(low, high)


def sleep_with_drift(base_delay: float) -> float:
    actual = drift_delay(base_delay)
    info(f"Waiting {actual:.3f}s before next action...")
    if actual > 0:
        time.sleep(actual)
    return actual


def now_iso() -> str:
    return datetime.now().isoformat(timespec="milliseconds")


def write_log(log_name: str, payload: dict[str, Any]) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = LOG_DIR / f"{timestamp}_{safe_filename(log_name)}.json"
    payload.setdefault("log_created_at", now_iso())
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def summarize_timings(results: list[dict[str, Any]]) -> dict[str, Any]:
    req = [r.get("request_duration_seconds") for r in results if isinstance(r.get("request_duration_seconds"), (int, float))]
    cyc = [r.get("cycle_duration_seconds") for r in results if isinstance(r.get("cycle_duration_seconds"), (int, float))]
    slp = [r.get("next_delay_seconds") for r in results if isinstance(r.get("next_delay_seconds"), (int, float))]

    def stats(values: list[float]) -> dict[str, Any]:
        if not values:
            return {"count": 0, "min": None, "max": None, "avg": None}
        return {
            "count": len(values),
            "min": round(min(values), 4),
            "max": round(max(values), 4),
            "avg": round(sum(values) / len(values), 4),
        }

    return {
        "request_duration_seconds": stats(req),
        "cycle_duration_seconds": stats(cyc),
        "sleep_delay_seconds": stats(slp),
    }


def list_session_files() -> list[Path]:
    return sorted(SESSION_DIR.glob("*.json"))


def username_from_session_file(path: Path) -> str:
    return path.stem


def verify_loaded_session(cl: Client) -> bool:
    try:
        acc = cl.account_info()
        ok(f"Session active as {acc.username}")
        return True
    except LoginRequired:
        err("Saved session is expired or login is required again.")
        return False
    except ChallengeRequired:
        err("Saved session triggered a challenge. Complete it in Instagram first.")
        return False
    except PleaseWaitFewMinutes:
        err("Instagram said: please wait a few minutes. Stop testing for now.")
        return False
    except Exception as exc:
        err(f"Saved session verification failed: {exc}")
        return False


def use_saved_session() -> Optional[tuple[Client, str, Path]]:
    while True:
        clear()
        title("Use Saved Session")

        sessions = list_session_files()
        if not sessions:
            warn("No saved sessions found.")
            wait()
            return None

        for idx, session_file in enumerate(sessions, start=1):
            print(f"{C.GREEN}{idx}.{C.RESET} {session_file.name}")
        print("0. Back")

        choice = ask("\nSelect session: ", required=True)
        if choice == "0":
            return None

        try:
            session_file = sessions[int(choice) - 1]
        except (ValueError, IndexError):
            warn("Invalid session selection.")
            time.sleep(1)
            continue

        cl = Client()
        try:
            info(f"Loading session: {session_file.name}")
            cl.load_settings(session_file)
            info("Verifying saved session...")

            if verify_loaded_session(cl):
                username = username_from_session_file(session_file)
                cl.dump_settings(session_file)
                ok(f"Using saved session: {session_file.name}")
                time.sleep(1.2)
                return cl, username, session_file

            warn("Falling back to login page.")
            wait()
            return None

        except Exception as exc:
            err(f"Could not load session file: {exc}")
            warn("Falling back to login page.")
            wait()
            return None


def fresh_login() -> tuple[Client, str, Path]:
    clear()
    title("Fresh Instagram Login")

    username = ask("Username: ", required=True)
    password = getpass.getpass(f"{C.YELLOW}*{C.RESET} Password: ")

    session_file = SESSION_DIR / f"{safe_filename(username)}.json"
    cl = Client()

    try:
        info("Logging in...")
        cl.login(username, password)
        cl.dump_settings(session_file)
        ok(f"Logged in as {username}")
        ok(f"Session saved to {session_file}")
        time.sleep(1.2)
        return cl, username, session_file

    except TwoFactorRequired:
        warn("Two-factor authentication required.")
        code = ask("Enter 2FA code: ", required=True)
        cl.two_factor_login(code)
        cl.dump_settings(session_file)
        ok("2FA login successful.")
        ok(f"Session saved to {session_file}")
        time.sleep(1.2)
        return cl, username, session_file

    except ChallengeRequired:
        err("Instagram triggered a challenge. Complete it in the app/browser first.")
        raise
    except BadPassword:
        err("Bad username or password.")
        raise
    except PleaseWaitFewMinutes:
        err("Instagram said: please wait a few minutes.")
        raise


def login_client() -> tuple[Client, str, Path]:
    while True:
        clear()
        title("Mass CLI Login")

        sessions = list_session_files()
        if sessions:
            print("1. Use saved session")
            print("2. Fresh login")
            print("0. Exit")
        else:
            warn("No saved sessions found.")
            print("1. Fresh login")
            print("0. Exit")

        choice = ask("\nChoose login method: ", required=True)

        if sessions:
            if choice == "1":
                result = use_saved_session()
                if result is not None:
                    return result
                continue
            if choice == "2":
                return fresh_login()
            if choice == "0":
                raise KeyboardInterrupt
        else:
            if choice == "1":
                return fresh_login()
            if choice == "0":
                raise KeyboardInterrupt

        warn("Unknown option.")
        time.sleep(1)


def is_group_thread(thread: dict[str, Any]) -> bool:
    if thread.get("is_group") is True:
        return True
    thread_type = str(thread.get("thread_type", "")).lower()
    if "group" in thread_type:
        return True
    users = thread.get("users", [])
    return len(users) > 1 and bool(thread.get("thread_title"))


def parse_raw_thread(raw: dict[str, Any], index: int) -> dict[str, Any]:
    thread_id = raw.get("thread_id") or raw.get("thread_v2_id")
    if not thread_id:
        raise ValueError("Missing thread_id")

    users = [
        {
            "pk": user.get("pk"),
            "username": user.get("username"),
            "full_name": user.get("full_name"),
        }
        for user in raw.get("users", [])
        if user.get("username")
    ]

    usernames = [user["username"] for user in users if user.get("username")]
    group = is_group_thread(raw)
    fallback_title = format_users(usernames, max_users=2)
    thread_title = raw.get("thread_title") or fallback_title or "(no title)"

    return {
        "index": index,
        "id": str(thread_id),
        "title": thread_title,
        "users": users,
        "usernames": usernames,
        "is_group": group,
        "raw": raw,
    }


def fetch_threads_raw(cl: Client, amount: int) -> list[dict[str, Any]]:
    result = cl.private_request(
        "direct_v2/inbox/",
        params={
            "visual_message_return_type": "unseen",
            "thread_message_limit": "1",
            "limit": str(amount),
            "is_prefetching": "false",
            "fetch_reason": "initial_snapshot",
        },
    )

    raw_threads = result.get("inbox", {}).get("threads", [])
    parsed = []
    for raw_idx, raw in enumerate(raw_threads, start=1):
        try:
            parsed.append(parse_raw_thread(raw, len(parsed) + 1))
        except Exception as exc:
            err(f"Thread #{raw_idx} threw an error and was skipped: {exc}")
            continue
    return parsed


def show_thread_table(threads: list[dict[str, Any]]) -> None:
    print()
    print(f"{C.BOLD}{C.WHITE}{'No.':<4} {'Type':<8} {'Title':<28} {'Users'}{C.RESET}")
    print(f"{C.DIM}{'-' * 72}{C.RESET}")

    for thread in threads:
        thread_type = "GROUP" if thread["is_group"] else "DM"
        print(
            f"{C.GREEN}{str(thread['index']) + '.':<4}{C.RESET} "
            f"{C.YELLOW}{thread_type:<8}{C.RESET} "
            f"{C.BOLD}{shorten(thread['title'], 28):<28}{C.RESET} "
            f"{C.DIM}{shorten(format_users(thread['usernames']), 30)}{C.RESET}"
        )


def show_thread_details(thread: dict[str, Any]) -> None:
    thread_type = "Group Chat" if thread["is_group"] else "Direct Message"

    print(f"{C.BOLD}{C.WHITE}Selected Thread{C.RESET}")
    print(f"{C.DIM}{'-' * 60}{C.RESET}")
    print(f"Type: {C.YELLOW}{thread_type}{C.RESET}")
    print(f"Name: {C.GREEN}{thread['title']}{C.RESET}")
    print(f"Thread ID: {C.YELLOW}{thread['id']}{C.RESET}")

    if thread["is_group"]:
        print(f"\n{C.BOLD}Members{C.RESET}")
        if not thread["users"]:
            print("unknown")
        else:
            for user in thread["users"]:
                username = user.get("username") or "unknown"
                full_name = user.get("full_name") or ""
                print(f"- {username} {C.DIM}{full_name}{C.RESET}")
    else:
        print(f"\n{C.BOLD}Chat With{C.RESET}")
        print(format_users(thread["usernames"], max_users=5))


def confirm_execution(summary_lines: list[str]) -> bool:
    clear()
    title("Execution Preview")
    for line in summary_lines:
        print(line)
    print()
    warn("This will perform repeated actions on the selected thread.")
    first = ask("Confirm? [y/N]: ").lower()
    if first != "y":
        warn("Cancelled.")
        wait()
        return False
    second = ask("Final confirmation, execute now? [y/N]: ").lower()
    if second != "y":
        warn("Cancelled.")
        wait()
        return False
    return True


def mass_send_messages(cl: Client, thread: dict[str, Any]) -> None:
    clear()
    title("Mass Message Send")
    show_thread_details(thread)

    text = ask("\nMessage text: ", required=True)
    count = ask_int("How many times to send", default=1, min_value=1, max_value=MAX_MESSAGE_COUNT)
    base_delay = ask_float("Base delay in seconds, debug allows 0", default=0.2, min_value=MIN_DELAY_SECONDS)

    if count > 10:
        warn("That is a high message count. Keep this for controlled test accounts only.")

    summary = [
        f"Thread: {C.GREEN}{thread['title']}{C.RESET}",
        f"Type: {'Group Chat' if thread['is_group'] else 'Direct Message'}",
        f"Action: {C.YELLOW}Send message repeatedly{C.RESET}",
        f"Count: {count}",
        f"Base delay: {base_delay:.2f}s",
        f"Drift: ±{int(DRIFT_PERCENT * 100)}%; debug minimum {MIN_DELAY_SECONDS:.1f}s",
        f"Message: {shorten(text, 80)}",
    ]
    if not confirm_execution(summary):
        return

    results = []
    success = 0
    failed = 0

    clear()
    title("Running Mass Message Send")

    for i in range(1, count + 1):
        try:
            cycle_start = time.perf_counter()
            request_start = time.perf_counter()
            request_started_at = now_iso()
            info(f"Sending {i}/{count}...")
            msg = cl.direct_send(text=text, thread_ids=[int(thread["id"])])
            request_finished_at = now_iso()
            request_duration = time.perf_counter() - request_start
            success += 1
            ok(f"Sent {i}/{count}. Message ID: {getattr(msg, 'id', 'unknown')} | request {request_duration:.3f}s")
            results.append({
                "index": i,
                "status": "success",
                "message_id": getattr(msg, "id", None),
                "request_started_at": request_started_at,
                "request_finished_at": request_finished_at,
                "request_duration_seconds": round(request_duration, 4),
            })
        except (LoginRequired, ChallengeRequired, PleaseWaitFewMinutes) as exc:
            failed += 1
            err(f"Stopping immediately due to Instagram/login warning: {exc}")
            results.append({"index": i, "status": "stopped", "error": str(exc)})
            break
        except Exception as exc:
            failed += 1
            err(f"Failed {i}/{count}: {exc}")
            results.append({"index": i, "status": "failed", "error": str(exc)})

        if i < count:
            actual = sleep_with_drift(base_delay)
            results[-1]["next_delay_seconds"] = round(actual, 4)
            results[-1]["cycle_duration_seconds"] = round(time.perf_counter() - cycle_start, 4)

    log_path = write_log(
        "mass_message_send",
        {
            "action": "mass_message_send",
            "thread": {"id": thread["id"], "title": thread["title"], "is_group": thread["is_group"]},
            "count_requested": count,
            "success": success,
            "failed": failed,
            "base_delay": base_delay,
            "drift_percent": DRIFT_PERCENT,
            "timing_summary": summarize_timings(results),
            "timing_summary": summarize_timings(results),
            "results": results,
        },
    )

    print()
    ok(f"Done. Success: {success}, Failed/Stopped: {failed}")
    ok(f"Log saved: {log_path}")
    wait()


def collect_titles() -> list[str]:
    count = ask_int("How many titles? Recommended 5-10", default=5, min_value=1, max_value=MAX_TITLE_COUNT)
    if count > 10:
        warn("More than 10 title changes is spicy. Keep it slow and controlled.")

    titles = []
    for i in range(1, count + 1):
        title_value = ask(f"Title {i}: ", required=True)
        titles.append(title_value)
    return titles


def ask_title_change_limit() -> Optional[int]:
    raw = ask("How many times should the title be changed? [Enter = infinite]: ")
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        err("Count must be a number, or empty for infinite.")
        return ask_title_change_limit()
    if value < 1:
        err("Count must be at least 1, or empty for infinite.")
        return ask_title_change_limit()
    return value


def mass_change_titles(cl: Client, thread: dict[str, Any]) -> None:
    clear()
    title("Mass Group Title Change")
    show_thread_details(thread)

    if not thread["is_group"]:
        err("Title changing is available only for group chats.")
        wait()
        return

    if not hasattr(cl, "direct_thread_update_title"):
        err("direct_thread_update_title() is not available in this instagrapi build.")
        wait()
        return

    print()
    titles = collect_titles()
    change_limit = ask_title_change_limit()
    base_delay = ask_float("Base delay in seconds, debug allows 0", default=0.2, min_value=MIN_DELAY_SECONDS)

    limit_text = "Infinite, stop only on warning/error or Ctrl+C" if change_limit is None else str(change_limit)
    summary = [
        f"Thread: {C.GREEN}{thread['title']}{C.RESET}",
        f"Action: {C.YELLOW}Randomly rotate group title{C.RESET}",
        f"Title pool size: {len(titles)}",
        f"Change count: {limit_text}",
        f"Base delay: {base_delay:.2f}s",
        f"Drift: ±{int(DRIFT_PERCENT * 100)}%; debug minimum {MIN_DELAY_SECONDS:.1f}s",
        "",
        f"{C.BOLD}Title pool:{C.RESET}",
        *[f"{idx}. {value}" for idx, value in enumerate(titles, start=1)],
    ]
    if not confirm_execution(summary):
        return

    results = []
    success = 0
    failed = 0
    iteration = 0
    last_title = None

    clear()
    title("Running Mass Group Title Change")

    while change_limit is None or iteration < change_limit:
        iteration += 1
        if len(titles) > 1:
            candidates = [item for item in titles if item != last_title]
            new_title = random.choice(candidates or titles)
        else:
            new_title = titles[0]

        total_text = "∞" if change_limit is None else str(change_limit)
        try:
            cycle_start = time.perf_counter()
            request_start = time.perf_counter()
            request_started_at = now_iso()
            info(f"Changing title {iteration}/{total_text} -> {new_title}")
            result = cl.direct_thread_update_title(int(thread["id"]), new_title)
            request_finished_at = now_iso()
            request_duration = time.perf_counter() - request_start
            success += 1
            last_title = new_title
            thread["title"] = new_title
            ok(f"Changed {iteration}/{total_text}. Result: {result} | request {request_duration:.3f}s")
            results.append({
                "index": iteration,
                "title": new_title,
                "status": "success",
                "result": str(result),
                "request_started_at": request_started_at,
                "request_finished_at": request_finished_at,
                "request_duration_seconds": round(request_duration, 4),
            })
        except (LoginRequired, ChallengeRequired, PleaseWaitFewMinutes) as exc:
            failed += 1
            err(f"Stopping immediately due to Instagram/login warning: {exc}")
            results.append({"index": iteration, "title": new_title, "status": "stopped", "error": str(exc)})
            break
        except KeyboardInterrupt:
            warn("Stopped by user with Ctrl+C.")
            results.append({"index": iteration, "title": new_title, "status": "stopped_by_user"})
            break
        except Exception as exc:
            failed += 1
            err(f"Failed {iteration}/{total_text}: {exc}")
            results.append({"index": iteration, "title": new_title, "status": "failed", "error": str(exc)})

        if change_limit is None or iteration < change_limit:
            actual = sleep_with_drift(base_delay)
            results[-1]["next_delay_seconds"] = round(actual, 4)
            results[-1]["cycle_duration_seconds"] = round(time.perf_counter() - cycle_start, 4)

    log_path = write_log(
        "mass_title_change_random",
        {
            "action": "mass_title_change_random",
            "thread": {"id": thread["id"], "title": thread["title"], "is_group": thread["is_group"]},
            "title_pool_size": len(titles),
            "change_limit": change_limit,
            "success": success,
            "failed": failed,
            "base_delay": base_delay,
            "drift_percent": DRIFT_PERCENT,
            "results": results,
        },
    )

    print()
    ok(f"Done. Success: {success}, Failed/Stopped: {failed}")
    ok(f"Log saved: {log_path}")
    wait()


def thread_operations_menu(cl: Client, thread: dict[str, Any]) -> None:
    while True:
        clear()
        title("Mass Thread Operations")
        show_thread_details(thread)

        print(f"\n{C.BOLD}{C.CYAN}Available Operations{C.RESET}")
        print("1. Mass send message")

        if thread["is_group"] and hasattr(cl, "direct_thread_update_title"):
            print("2. Mass change group title")
            title_option_enabled = True
        else:
            title_option_enabled = False

        print("0. Back to main menu")

        choice = ask("\nChoose operation: ", required=True)

        if choice == "1":
            mass_send_messages(cl, thread)
        elif choice == "2" and title_option_enabled:
            mass_change_titles(cl, thread)
        elif choice == "0":
            return
        else:
            warn("Unknown or unavailable operation.")
            time.sleep(1)


def list_threads_flow(cl: Client) -> None:
    clear()
    title("Select Thread")

    amount = ask_int("Amount", default=10, min_value=1, max_value=50)
    info("Fetching raw inbox preview...")

    try:
        threads = fetch_threads_raw(cl, amount)
        if not threads:
            warn("No usable threads found.")
            wait()
            return

        show_thread_table(threads)
        ok(f"Parsed {len(threads)} thread(s) successfully.")

        print("\n0. Back to main menu")
        selection = ask("\nSelect thread number: ", required=True)

        if selection == "0":
            return

        selected = next((thread for thread in threads if str(thread["index"]) == selection), None)
        if not selected:
            warn("Invalid thread number.")
            time.sleep(1)
            return

        thread_operations_menu(cl, selected)
        return

    except Exception as exc:
        err(f"Thread fetch failed: {exc}")
        wait()
        return


def main_menu() -> None:
    clear()
    print(f"{C.BOLD}{C.CYAN}Instagram Mass CLI{C.RESET}")
    print(f"{C.DIM}Single-thread controlled repeated operations{C.RESET}\n")
    print(f"{C.YELLOW}* Mandatory inputs are marked with yellow stars.{C.RESET}")
    print(f"{C.RED}{C.BOLD}DEBUG MODE: no forced 1s delay floor{C.RESET}")
    print(f"{C.DIM}Delay drift: ±{int(DRIFT_PERCENT * 100)}%, debug minimum {MIN_DELAY_SECONDS:.1f}s{C.RESET}\n")

    print("1. Select thread")
    print("0. Exit")


def main() -> int:
    try:
        cl, username, session_file = login_client()
    except KeyboardInterrupt:
        print("\nCancelled.")
        return 130
    except Exception as exc:
        err(f"Startup failed: {exc}")
        return 1

    while True:
        try:
            main_menu()
            choice = ask("\nChoose option: ", required=True)

            if choice == "1":
                list_threads_flow(cl)
            elif choice == "0":
                clear()
                ok("Session saved. Exiting safely.")
                cl.dump_settings(session_file)
                return 0
            else:
                warn("Unknown option.")
                time.sleep(1)

        except LoginRequired:
            err("Login required again. Session may have expired.")
            wait()
        except PleaseWaitFewMinutes:
            err("Instagram said wait a few minutes. Stop testing for now.")
            wait()
        except ChallengeRequired:
            err("Instagram triggered a challenge. Complete it in Instagram first.")
            wait()
        except ClientError as exc:
            err(f"Client error: {exc}")
            wait()
        except KeyboardInterrupt:
            clear()
            warn("Interrupted. Exiting.")
            return 130
        except Exception as exc:
            err(f"Unexpected error: {exc}")
            wait()


if __name__ == "__main__":
    raise SystemExit(main())
