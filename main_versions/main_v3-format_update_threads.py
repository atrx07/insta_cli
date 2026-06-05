#!/usr/bin/env python3

from __future__ import annotations

import getpass
import os
import sys
import time
from pathlib import Path
from typing import Any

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
    input(f"\n{C.DIM}Press Enter to return to main menu...{C.RESET}")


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


def login_client() -> tuple[Client, str, Path]:
    clear()
    title("Instagram CLI Lab Login")

    username = ask("Username: ", required=True)
    password = getpass.getpass(f"{C.YELLOW}*{C.RESET} Password: ")

    session_file = SESSION_DIR / f"{safe_filename(username)}.json"
    cl = Client()

    if session_file.exists():
        info(f"Loading saved session: {session_file}")
        try:
            cl.load_settings(session_file)
        except Exception as exc:
            warn(f"Could not load session: {exc}")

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


def get_thread_id(thread: Any) -> Any:
    return (
        getattr(thread, "id", None)
        or getattr(thread, "thread_id", None)
        or getattr(thread, "thread_v2_id", None)
        or getattr(thread, "pk", None)
    )


def get_thread_title(thread: Any) -> str:
    return (
        getattr(thread, "thread_title", None)
        or getattr(thread, "title", None)
        or "(no title)"
    )


def show_account_info(cl: Client) -> None:
    clear()
    title("Account Info")

    print(f"{C.YELLOW}Mandatory login user_id:{C.RESET} {cl.user_id}")

    try:
        acc = cl.account_info()
        ok("Account info fetched successfully.")
        print(f"\nUsername: {acc.username}")
        print(f"Full name: {acc.full_name}")
        print(f"Private: {acc.is_private}")

    except Exception as exc:
        err(f"Account info failed: {exc}")

    wait()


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


def list_dm_threads_safe(cl: Client) -> None:
    clear()
    title("Recent DM Threads")

    amount_raw = ask("Amount [5]: ") or "5"

    try:
        amount = int(amount_raw)
    except ValueError:
        err("Amount must be a number.")
        wait()
        return

    info("Fetching raw inbox preview...")

    try:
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

        if not raw_threads:
            warn("No threads found.")
            wait()
            return

        rows = []
        skipped = 0

        for idx, raw in enumerate(raw_threads, start=1):
            try:
                thread_id = raw.get("thread_id") or raw.get("thread_v2_id")
                thread_title = raw.get("thread_title") or "(no title)"
                users = [
                    user.get("username")
                    for user in raw.get("users", [])
                    if user.get("username")
                ]

                if not thread_id:
                    raise ValueError("Missing thread_id")

                rows.append(
                    {
                        "index": len(rows) + 1,
                        "title": thread_title,
                        "thread_id": str(thread_id),
                        "users": users,
                    }
                )

            except Exception as thread_exc:
                skipped += 1
                err(f"Thread #{idx} threw an error and was skipped: {thread_exc}")
                continue

        if not rows:
            warn("No usable threads parsed.")
            wait()
            return

        print()
        print(f"{C.BOLD}{C.WHITE}{'No.':<4} {'Title':<28} {'Users'}{C.RESET}")
        print(f"{C.DIM}{'-' * 64}{C.RESET}")

        for row in rows:
            print(
                f"{C.GREEN}{str(row['index']) + '.':<4}{C.RESET} "
                f"{C.BOLD}{shorten(row['title'], 28):<28}{C.RESET} "
                f"{C.DIM}{shorten(format_users(row['users']), 34)}{C.RESET}"
            )

        print(f"\n{C.BOLD}{C.CYAN}Thread IDs{C.RESET}")
        print(f"{C.DIM}{'-' * 64}{C.RESET}")

        for row in rows:
            print(
                f"{C.GREEN}{row['index']}.{C.RESET} "
                f"{C.YELLOW}{row['thread_id']}{C.RESET}"
            )

        ok(f"Parsed {len(rows)}/{len(raw_threads)} threads successfully.")

        if skipped:
            warn(f"Skipped {skipped} cursed thread(s).")

    except Exception as exc:
        err(f"Raw inbox fetch failed: {exc}")

    wait()


def read_messages(cl: Client) -> None:
    clear()
    title("Read Thread Messages")

    thread_id = ask("Thread ID: ", required=True)
    amount = ask("Amount [10]: ") or "10"

    try:
        messages = cl.direct_messages(int(thread_id), amount=int(amount))
        ok(f"Fetched {len(messages)} messages.")

        for msg in messages:
            print(f"\n{C.BLUE}Message ID:{C.RESET} {msg.id}")
            print(f"User ID: {msg.user_id}")
            print(f"Type: {msg.item_type}")
            print(f"Text: {msg.text}")

    except Exception as exc:
        err(f"Message read failed: {exc}")

    wait()


def send_message(cl: Client) -> None:
    clear()
    title("Send Text Message")

    thread_id = ask("Thread ID: ", required=True)
    text = ask("Message: ", required=True)

    confirm = ask("Confirm send? [y/N]: ").lower()
    if confirm != "y":
        warn("Cancelled.")
        wait()
        return

    try:
        msg = cl.direct_send(text=text, thread_ids=[int(thread_id)])
        ok(f"Message sent. ID: {msg.id}")

    except Exception as exc:
        err(f"Send failed: {exc}")

    wait()


def mark_seen(cl: Client) -> None:
    clear()
    title("Mark Thread Seen")

    thread_id = ask("Thread ID: ", required=True)

    try:
        success = cl.direct_send_seen(int(thread_id))
        ok("Marked as seen.") if success else warn("Operation returned false.")

    except Exception as exc:
        err(f"Mark seen failed: {exc}")

    wait()


def react_latest(cl: Client) -> None:
    clear()
    title("React To Latest Message")

    thread_id = ask("Thread ID: ", required=True)
    emoji = ask("Emoji [❤]: ") or "❤"

    try:
        messages = cl.direct_messages(int(thread_id), amount=1)

        if not messages:
            warn("No messages found.")
            wait()
            return

        latest = messages[0]

        success = cl.direct_send_reaction(
            thread_id=int(thread_id),
            message_id=int(latest.id),
            emoji=emoji,
            client_context=getattr(latest, "client_context", None),
            target_item_type=getattr(latest, "item_type", None),
        )

        ok("Reaction sent.") if success else warn("Reaction returned false.")

    except Exception as exc:
        err(f"Reaction failed: {exc}")

    wait()


def check_methods(cl: Client) -> None:
    clear()
    title("Capability Check")

    methods = [
        "direct_thread_update_title",
        "direct_thread_mute",
        "direct_thread_unmute",
        "direct_thread_by_participants",
        "direct_send_reaction",
        "direct_delete_reaction",
        "direct_send_photo",
        "direct_send_video",
        "direct_send_seen",
        "direct_message_search",
    ]

    for method in methods:
        if hasattr(cl, method):
            print(f"{method}: {C.GREEN}YES{C.RESET}")
        else:
            print(f"{method}: {C.RED}NO{C.RESET}")

    wait()


def rename_thread(cl: Client) -> None:
    clear()
    title("Rename Thread Title")

    if not hasattr(cl, "direct_thread_update_title"):
        err("direct_thread_update_title() is not available in this instagrapi build.")
        wait()
        return

    thread_id = ask("Thread ID: ", required=True)
    new_title = ask("New title: ", required=True)

    confirm = ask(f"Rename thread to '{new_title}'? [y/N]: ").lower()
    if confirm != "y":
        warn("Cancelled.")
        wait()
        return

    try:
        result = cl.direct_thread_update_title(int(thread_id), new_title)
        ok(f"Rename request completed: {result}")

    except Exception as exc:
        err(f"Rename failed: {exc}")

    wait()


def main_menu() -> None:
    clear()
    print(f"{C.BOLD}{C.CYAN}Instagram CLI Lab{C.RESET}")
    print(f"{C.DIM}Controlled test-account automation tool{C.RESET}\n")

    print(f"{C.YELLOW}* Mandatory inputs are marked with yellow stars.{C.RESET}\n")

    print("1. Show account info")
    print("2. List recent DM threads, cursed-media safe")
    print("3. Read latest messages from a thread")
    print("4. Send text message to a thread")
    print("5. Mark latest message in a thread as seen")
    print("6. React to latest message in a thread")
    print("7. Check supported methods")
    print("8. Rename thread title, if supported")
    print("0. Exit")


def main() -> int:
    try:
        cl, username, session_file = login_client()
    except KeyboardInterrupt:
        print("\nCancelled.")
        return 130
    except Exception:
        return 1

    while True:
        try:
            main_menu()
            choice = ask("\nChoose option: ", required=True)

            if choice == "1":
                show_account_info(cl)
            elif choice == "2":
                list_dm_threads_safe(cl)
            elif choice == "3":
                read_messages(cl)
            elif choice == "4":
                send_message(cl)
            elif choice == "5":
                mark_seen(cl)
            elif choice == "6":
                react_latest(cl)
            elif choice == "7":
                check_methods(cl)
            elif choice == "8":
                rename_thread(cl)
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