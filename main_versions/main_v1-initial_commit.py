#!/usr/bin/env python3
"""
Instagram CLI Lab using instagrapi.

For test accounts and controlled personal testing only.
Keep usage slow, manual, and consent-based.
"""

from __future__ import annotations

import getpass
import json
import sys
import time
from pathlib import Path
from typing import Optional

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


def safe_filename(username: str) -> str:
    allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-"
    return "".join(ch for ch in username if ch in allowed) or "ig_session"


def pause(seconds: float = 1.0) -> None:
    time.sleep(seconds)


def ask(prompt: str) -> str:
    return input(prompt).strip()


def login_client() -> tuple[Client, str, Path]:
    print("\n=== Instagram CLI Lab Login ===")
    username = ask("Username: ")
    password = getpass.getpass("Password: ")

    session_file = SESSION_DIR / f"{safe_filename(username)}.json"

    cl = Client()

    if session_file.exists():
        print(f"[+] Found saved session: {session_file}")
        try:
            cl.load_settings(session_file)
        except Exception as exc:
            print(f"[!] Could not load session file: {exc}")

    try:
        print("[*] Logging in...")
        cl.login(username, password)
        cl.dump_settings(session_file)
        print(f"[+] Logged in as {username}")
        print(f"[+] Session saved to {session_file}")
        return cl, username, session_file

    except TwoFactorRequired:
        print("\n[!] Two-factor authentication is required.")
        verification_code = ask("Enter 2FA code: ")

        cl.two_factor_login(verification_code)
        cl.dump_settings(session_file)

        print("[+] 2FA login successful.")
        return cl, username, session_file

    except ChallengeRequired:
        print("\n[!] Instagram triggered a challenge.")
        print("Open Instagram app/browser, complete the challenge, then try again.")
        raise

    except BadPassword:
        print("\n[!] Bad username/password.")
        raise

    except PleaseWaitFewMinutes:
        print("\n[!] Instagram says: please wait a few minutes.")
        print("Stop testing for now. Fresh/test accounts get spicy fast.")
        raise

    except Exception:
        print("\n[!] Login failed.")
        raise


def print_thread(thread, index: Optional[int] = None) -> None:
    users = ", ".join(
        getattr(user, "username", str(getattr(user, "pk", "")))
        for user in getattr(thread, "users", [])
    )

    title = getattr(thread, "thread_title", None) or getattr(thread, "title", None) or "(no title)"
    thread_id = getattr(thread, "id", None) or getattr(thread, "thread_id", None) or getattr(thread, "pk", None)

    prefix = f"{index}. " if index is not None else ""
    print(f"{prefix}{title}")
    print(f"   thread_id: {thread_id}")
    print(f"   users: {users or 'unknown'}")


def show_account_info(cl: Client) -> None:
    print("\n=== Account Info ===")
    print(f"user_id: {cl.user_id}")

    try:
        info = cl.account_info()
        print(f"username: {info.username}")
        print(f"full_name: {info.full_name}")
        print(f"is_private: {info.is_private}")
        print(f"profile_pic_url: {info.profile_pic_url}")
    except Exception as exc:
        print(f"[!] Could not fetch account info: {exc}")


def list_dm_threads(cl: Client, amount: int = 10):
    print("\n=== Recent DM Threads ===")

    threads = cl.direct_threads(amount=amount)

    if not threads:
        print("[!] No threads found.")
        return []

    for idx, thread in enumerate(threads, start=1):
        print_thread(thread, idx)

    return threads


def read_thread_messages(cl: Client) -> None:
    thread_id = ask("Thread ID: ")
    amount = ask("Amount of latest messages [10]: ") or "10"

    try:
        messages = cl.direct_messages(int(thread_id), amount=int(amount))
        print(f"\n=== Latest {len(messages)} messages ===")

        for msg in messages:
            user_id = getattr(msg, "user_id", "unknown")
            text = getattr(msg, "text", None)
            item_type = getattr(msg, "item_type", "unknown")
            msg_id = getattr(msg, "id", "unknown")
            timestamp = getattr(msg, "timestamp", "")

            print("-" * 50)
            print(f"id: {msg_id}")
            print(f"user_id: {user_id}")
            print(f"type: {item_type}")
            print(f"time: {timestamp}")
            print(f"text: {text}")

    except Exception as exc:
        print(f"[!] Failed to read messages: {exc}")


def send_text_to_thread(cl: Client) -> None:
    thread_id = ask("Thread ID: ")
    text = ask("Message text: ")

    if not text:
        print("[!] Empty message cancelled.")
        return

    confirm = ask(f"Send this message to thread {thread_id}? [y/N]: ").lower()
    if confirm != "y":
        print("[*] Cancelled.")
        return

    try:
        msg = cl.direct_send(text=text, thread_ids=[int(thread_id)])
        print(f"[+] Sent. Message id: {getattr(msg, 'id', 'unknown')}")
    except Exception as exc:
        print(f"[!] Send failed: {exc}")


def mark_latest_seen(cl: Client) -> None:
    thread_id = ask("Thread ID: ")

    try:
        ok = cl.direct_send_seen(int(thread_id))
        print("[+] Marked seen." if ok else "[!] Could not mark seen.")
    except Exception as exc:
        print(f"[!] Failed: {exc}")


def react_to_latest_message(cl: Client) -> None:
    thread_id = ask("Thread ID: ")
    emoji = ask("Emoji reaction [❤]: ") or "❤"

    try:
        messages = cl.direct_messages(int(thread_id), amount=1)
        if not messages:
            print("[!] No messages found.")
            return

        latest = messages[0]
        message_id = int(latest.id)

        ok = cl.direct_send_reaction(
            thread_id=int(thread_id),
            message_id=message_id,
            emoji=emoji,
            client_context=getattr(latest, "client_context", None),
            target_item_type=getattr(latest, "item_type", None),
        )

        print("[+] Reaction sent." if ok else "[!] Reaction failed.")

    except Exception as exc:
        print(f"[!] Failed: {exc}")


def check_title_update_support(cl: Client) -> None:
    print("\n=== Capability Check ===")

    method_names = [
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

    for name in method_names:
        print(f"{name}: {'YES' if hasattr(cl, name) else 'NO'}")


def rename_thread_title(cl: Client) -> None:
    if not hasattr(cl, "direct_thread_update_title"):
        print("[!] Your installed instagrapi does not have direct_thread_update_title().")
        print("[*] Update from the latest GitHub version or the PR branch that added it.")
        return

    thread_id = ask("Thread ID: ")
    new_title = ask("New title: ")

    if not new_title:
        print("[!] Empty title cancelled.")
        return

    confirm = ask(f"Rename thread {thread_id} to '{new_title}'? [y/N]: ").lower()
    if confirm != "y":
        print("[*] Cancelled.")
        return

    try:
        result = cl.direct_thread_update_title(int(thread_id), new_title)
        print(f"[+] Rename result: {result}")
    except Exception as exc:
        print(f"[!] Rename failed: {exc}")


def export_threads_json(cl: Client) -> None:
    amount = ask("How many threads to export? [10]: ") or "10"
    output = Path(ask("Output file [threads_export.json]: ") or "threads_export.json")

    try:
        threads = cl.direct_threads(amount=int(amount))
        data = []

        for thread in threads:
            data.append(
                {
                    "id": getattr(thread, "id", None),
                    "title": getattr(thread, "thread_title", None) or getattr(thread, "title", None),
                    "users": [
                        {
                            "pk": getattr(user, "pk", None),
                            "username": getattr(user, "username", None),
                            "full_name": getattr(user, "full_name", None),
                        }
                        for user in getattr(thread, "users", [])
                    ],
                }
            )

        output.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[+] Exported {len(data)} threads to {output}")

    except Exception as exc:
        print(f"[!] Export failed: {exc}")


def menu() -> None:
    print(
        """
=== Instagram CLI Lab ===

1. Show account info
2. List recent DM threads
3. Read latest messages from a thread
4. Send text message to a thread
5. Mark latest message in a thread as seen
6. React to latest message in a thread
7. Check supported methods
8. Rename thread title, if supported
9. Export recent threads to JSON
0. Exit
"""
    )


def main() -> int:
    try:
        cl, username, session_file = login_client()
    except KeyboardInterrupt:
        print("\n[*] Cancelled.")
        return 130
    except Exception as exc:
        print(f"[!] Startup failed: {exc}")
        return 1

    while True:
        try:
            menu()
            choice = ask("Choose option: ")

            if choice == "1":
                show_account_info(cl)

            elif choice == "2":
                amount = ask("Amount [10]: ") or "10"
                list_dm_threads(cl, int(amount))

            elif choice == "3":
                read_thread_messages(cl)

            elif choice == "4":
                send_text_to_thread(cl)

            elif choice == "5":
                mark_latest_seen(cl)

            elif choice == "6":
                react_to_latest_message(cl)

            elif choice == "7":
                check_title_update_support(cl)

            elif choice == "8":
                rename_thread_title(cl)

            elif choice == "9":
                export_threads_json(cl)

            elif choice == "0":
                print("[*] Bye. Do not summon the rate-limit demon.")
                break

            else:
                print("[!] Unknown option.")

            pause(0.8)

        except LoginRequired:
            print("[!] Login required again. Session probably expired.")
            break

        except PleaseWaitFewMinutes:
            print("[!] Instagram says wait a few minutes. Stop testing for now.")
            break

        except ClientError as exc:
            print(f"[!] Instagrapi client error: {exc}")

        except KeyboardInterrupt:
            print("\n[*] Exiting.")
            break

        except Exception as exc:
            print(f"[!] Unexpected error: {exc}")

    try:
        cl.dump_settings(session_file)
    except Exception:
        pass

    return 0


if __name__ == "__main__":
    raise SystemExit(main())