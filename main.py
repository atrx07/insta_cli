#!/usr/bin/env python3

from __future__ import annotations

import getpass
import os
import time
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
            index = int(choice)
            session_file = sessions[index - 1]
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
        title("Instagram CLI Lab Login")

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


def read_messages(cl: Client, thread: dict[str, Any]) -> None:
    clear()
    title("Read Thread Messages")

    amount = ask("Amount [10]: ") or "10"

    try:
        messages = cl.direct_messages(int(thread["id"]), amount=int(amount))
        ok(f"Fetched {len(messages)} messages.")

        for msg in messages:
            print(f"\n{C.BLUE}Message ID:{C.RESET} {msg.id}")
            print(f"User ID: {msg.user_id}")
            print(f"Type: {msg.item_type}")
            print(f"Text: {msg.text}")

    except Exception as exc:
        err(f"Message read failed: {exc}")

    wait()


def send_message(cl: Client, thread: dict[str, Any]) -> None:
    clear()
    title("Send Text Message")

    print(f"{C.DIM}Target: {thread['title']}{C.RESET}")
    text = ask("Message: ", required=True)

    confirm = ask("Confirm send? [y/N]: ").lower()
    if confirm != "y":
        warn("Cancelled.")
        wait()
        return

    try:
        msg = cl.direct_send(text=text, thread_ids=[int(thread["id"])])
        ok(f"Message sent. ID: {msg.id}")

    except Exception as exc:
        err(f"Send failed: {exc}")

    wait()


def mark_seen(cl: Client, thread: dict[str, Any]) -> None:
    clear()
    title("Mark Thread Seen")

    try:
        success = cl.direct_send_seen(int(thread["id"]))
        ok("Marked as seen.") if success else warn("Operation returned false.")

    except Exception as exc:
        err(f"Mark seen failed: {exc}")

    wait()


def react_latest(cl: Client, thread: dict[str, Any]) -> None:
    clear()
    title("React To Latest Message")

    emoji = ask("Emoji [❤]: ") or "❤"

    try:
        messages = cl.direct_messages(int(thread["id"]), amount=1)

        if not messages:
            warn("No messages found.")
            wait()
            return

        latest = messages[0]

        success = cl.direct_send_reaction(
            thread_id=int(thread["id"]),
            message_id=int(latest.id),
            emoji=emoji,
            client_context=getattr(latest, "client_context", None),
            target_item_type=getattr(latest, "item_type", None),
        )

        ok("Reaction sent.") if success else warn("Reaction returned false.")

    except Exception as exc:
        err(f"Reaction failed: {exc}")

    wait()


def rename_thread(cl: Client, thread: dict[str, Any]) -> None:
    clear()
    title("Rename Group Thread")

    if not thread["is_group"]:
        err("Rename is only shown for group threads.")
        wait()
        return

    if not hasattr(cl, "direct_thread_update_title"):
        err("direct_thread_update_title() is not available in this instagrapi build.")
        wait()
        return

    print(f"{C.DIM}Current title: {thread['title']}{C.RESET}")
    new_title = ask("New title: ", required=True)

    confirm = ask(f"Rename group to '{new_title}'? [y/N]: ").lower()
    if confirm != "y":
        warn("Cancelled.")
        wait()
        return

    try:
        result = cl.direct_thread_update_title(int(thread["id"]), new_title)
        thread["title"] = new_title
        ok(f"Rename request completed: {result}")

    except Exception as exc:
        err(f"Rename failed: {exc}")

    wait()


def mute_thread(cl: Client, thread: dict[str, Any]) -> None:
    clear()
    title("Mute Thread")

    if not hasattr(cl, "direct_thread_mute"):
        err("direct_thread_mute() is not available.")
        wait()
        return

    try:
        result = cl.direct_thread_mute(int(thread["id"]))
        ok(f"Mute request completed: {result}")

    except Exception as exc:
        err(f"Mute failed: {exc}")

    wait()


def unmute_thread(cl: Client, thread: dict[str, Any]) -> None:
    clear()
    title("Unmute Thread")

    if not hasattr(cl, "direct_thread_unmute"):
        err("direct_thread_unmute() is not available.")
        wait()
        return

    try:
        result = cl.direct_thread_unmute(int(thread["id"]))
        ok(f"Unmute request completed: {result}")

    except Exception as exc:
        err(f"Unmute failed: {exc}")

    wait()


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


def thread_operations_menu(cl: Client, thread: dict[str, Any]) -> None:
    while True:
        clear()
        title("Thread Operations")
        show_thread_details(thread)

        print(f"\n{C.BOLD}{C.CYAN}Available Operations{C.RESET}")
        print("1. Read latest messages")
        print("2. Send text message")
        print("3. Mark latest message as seen")
        print("4. React to latest message")

        next_option = 5

        can_rename = thread["is_group"] and hasattr(cl, "direct_thread_update_title")
        if can_rename:
            rename_option = next_option
            print(f"{rename_option}. Rename group title")
            next_option += 1
        else:
            rename_option = None

        can_mute = hasattr(cl, "direct_thread_mute")
        if can_mute:
            mute_option = next_option
            print(f"{mute_option}. Mute thread")
            next_option += 1
        else:
            mute_option = None

        can_unmute = hasattr(cl, "direct_thread_unmute")
        if can_unmute:
            unmute_option = next_option
            print(f"{unmute_option}. Unmute thread")
            next_option += 1
        else:
            unmute_option = None

        print("0. Back to main menu")

        choice = ask("\nChoose operation: ", required=True)

        if choice == "1":
            read_messages(cl, thread)
        elif choice == "2":
            send_message(cl, thread)
        elif choice == "3":
            mark_seen(cl, thread)
        elif choice == "4":
            react_latest(cl, thread)
        elif rename_option is not None and choice == str(rename_option):
            rename_thread(cl, thread)
        elif mute_option is not None and choice == str(mute_option):
            mute_thread(cl, thread)
        elif unmute_option is not None and choice == str(unmute_option):
            unmute_thread(cl, thread)
        elif choice == "0":
            return
        else:
            warn("Unknown operation.")
            time.sleep(1)


def list_threads_flow(cl: Client) -> None:
    clear()
    title("List Threads")

    amount_raw = ask("Amount [10]: ") or "10"

    try:
        amount = int(amount_raw)
    except ValueError:
        err("Amount must be a number.")
        wait()
        return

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

        selected = next(
            (thread for thread in threads if str(thread["index"]) == selection),
            None,
        )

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


def check_methods(cl: Client) -> None:
    clear()
    title("Tool Check")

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


def main_menu() -> None:
    clear()
    print(f"{C.BOLD}{C.CYAN}Instagram CLI Lab{C.RESET}")
    print(f"{C.DIM}Controlled test-account automation tool{C.RESET}\n")
    print(f"{C.YELLOW}* Mandatory inputs are marked with yellow stars.{C.RESET}\n")

    print("1. Show account info")
    print("2. List threads")
    print("3. Tool check")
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
                show_account_info(cl)
            elif choice == "2":
                list_threads_flow(cl)
            elif choice == "3":
                check_methods(cl)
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
