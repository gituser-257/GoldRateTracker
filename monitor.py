
import os
import re
import time
import smtplib
import requests

from bs4 import BeautifulSoup
from datetime import datetime, time as dt_time
from zoneinfo import ZoneInfo
from email.message import EmailMessage

URL = "https://globalgoldrate.com/en/gold/india/chennai/"
IST = ZoneInfo("Asia/Kolkata")

START = dt_time(9, 0)
STOP = dt_time(10, 30)
INTERVAL = 60

SENDER = os.environ["GMAIL_USER"]
PASSWORD = os.environ["GMAIL_APP_PASSWORD"]
RECIPIENT = os.environ["RECIPIENT_EMAIL"]


def get_prices():
    response = requests.get(
        URL,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=25
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    text = soup.get_text(" ", strip=True)

    pattern = (
        r"The gold rate in Chennai today is\s*₹\s*([\d,]+(?:\.\d+)?)"
        r"\s*per 10 grams for 24K gold and\s*₹\s*([\d,]+(?:\.\d+)?)"
        r"\s*for 22K"
    )

    match = re.search(pattern, text, re.IGNORECASE)

    if not match:
        raise ValueError("Gold prices not found in webpage.")

    return {
        "24K": float(match.group(1).replace(",", "")),
        "22K": float(match.group(2).replace(",", ""))
    }


def send_alert(old, new, changed):

    now = datetime.now(IST)

    msg = EmailMessage()
    msg["Subject"] = "Chennai Gold Price Changed!"
    msg["From"] = SENDER
    msg["To"] = RECIPIENT

    body = [
        "CHENNAI GOLD PRICE ALERT",
        "",
        now.strftime("Detected: %d-%m-%Y %I:%M:%S %p IST"),
        "",
        "Gold prices per 10 grams:",
        ""
    ]

    for karat in changed:
        difference = new[karat] - old[karat]

        body.extend([
            f"{karat} Gold",
            f"Previous: Rs. {old[karat]:,.2f}",
            f"Current: Rs. {new[karat]:,.2f}",
            f"Change: Rs. {difference:+,.2f}",
            "Direction: " + (
                "INCREASED" if difference > 0 else "DECREASED"
            ),
            ""
        ])

    body.extend([
        "Source:",
        URL
    ])

    msg.set_content("\n".join(body))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(SENDER, PASSWORD)
        server.send_message(msg)

    print("Alert email sent.")


def main():

    baseline = None

    print("Chennai gold monitoring started.")

    while True:

        now = datetime.now(IST)

        if now.time() >= STOP:
            print("10:30 AM reached. Monitoring stopped.")
            break

        if now.time() < START:
            time.sleep(10)
            continue

        try:
            current = get_prices()

            if baseline is None:
                baseline = current.copy()
                print("Starting prices:", baseline)

            else:
                changed = [
                    k for k in ("22K", "24K")
                    if current[k] != baseline[k]
                ]

                if changed:
                    print("Price change detected:", changed)

                    send_alert(baseline, current, changed)

                    baseline = current.copy()

                else:
                    print(
                        now.strftime("%I:%M:%S %p"),
                        "No change:",
                        current
                    )

        except Exception as error:
            print("Error:", error)

        remaining = (
            datetime.combine(now.date(), STOP, tzinfo=IST)
            - datetime.now(IST)
        ).total_seconds()

        if remaining > 0:
            time.sleep(min(INTERVAL, remaining))


if __name__ == "__main__":
    main()
