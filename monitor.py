
import os
import re
import time
import smtplib
import requests

from bs4 import BeautifulSoup
from datetime import datetime, time as dt_time
from zoneinfo import ZoneInfo
from email.message import EmailMessage


# ==========================================
# CONFIGURATION
# ==========================================

URL = "https://ratetoday.co.in/gold/chennai"

IST = ZoneInfo("Asia/Kolkata")

START = dt_time(9, 0)
STOP = dt_time(10, 30)

INTERVAL = 15

SENDER = os.environ["GMAIL_USER"]
PASSWORD = os.environ["GMAIL_APP_PASSWORD"]
RECIPIENT = os.environ["RECIPIENT_EMAIL"]


# ==========================================
# GET CHENNAI GOLD PRICES
# ==========================================

def get_prices():

    response = requests.get(
        URL,
        params={"_": int(time.time())},
        headers={
            "User-Agent": "Mozilla/5.0",
            "Cache-Control": "no-cache, no-store",
            "Pragma": "no-cache"
        },
        timeout=25
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    text = soup.get_text(" ", strip=True)

    pattern_24k = (
        r"Gold\s*24K\s*\(per\s*g\)\s*"
        r"Rs\.?\s*([\d,]+(?:\.\d+)?)"
    )

    pattern_22k = (
        r"Gold\s*22K\s*/\s*916\s*\(per\s*g\)\s*"
        r"Rs\.?\s*([\d,]+(?:\.\d+)?)"
    )

    match_24k = re.search(
        pattern_24k, text, re.IGNORECASE
    )

    match_22k = re.search(
        pattern_22k, text, re.IGNORECASE
    )

    if not match_24k or not match_22k:
        raise ValueError(
            "Could not extract 22K and 24K prices. "
            "Website format may have changed."
        )

    price_24k = float(
        match_24k.group(1).replace(",", "")
    )

    price_22k = float(
        match_22k.group(1).replace(",", "")
    )

    if price_24k <= 0 or price_22k <= 0:
        raise ValueError("Invalid gold prices received.")

    return {
        "22K": {
            "1g": price_22k,
            "8g": price_22k * 8
        },

        "24K": {
            "1g": price_24k,
            "8g": price_24k * 8
        }
    }


# ==========================================
# SEND EMAIL
# ==========================================

def send_alert(old, new, changed):

    now = datetime.now(IST)

    msg = EmailMessage()

    msg["Subject"] = "Chennai Gold Price Alert - Price Changed"
    msg["From"] = SENDER
    msg["To"] = RECIPIENT

    body = [
        "======================================",
        "       CHENNAI GOLD PRICE ALERT",
        "======================================",
        "",
        now.strftime(
            "Detected: %d-%m-%Y %I:%M:%S %p IST"
        ),
        "",
        "Price change detected in:",
        ", ".join(changed),
        "",
        "GOLD RATE DETAILS",
        ""
    ]

    # Always show 22K first, followed by 24K

    for karat in ("22K", "24K"):

        body.extend([
            "--------------------------------------",
            f"{karat} GOLD",
            "--------------------------------------",
            ""
        ])

        for weight in ("1g", "8g"):

            previous = old[karat][weight]
            current = new[karat][weight]

            difference = round(current - previous, 2)

            if difference > 0:
                direction = "INCREASED"
            elif difference < 0:
                direction = "DECREASED"
            else:
                direction = "UNCHANGED"

            body.extend([
                f"Weight: {weight}",
                f"Previous Price: Rs. {previous:,.2f}",
                f"Current Price:  Rs. {current:,.2f}",
                f"Price Difference: Rs. {difference:+,.2f}",
                f"Direction: {direction}",
                ""
            ])

    body.extend([
        "--------------------------------------",
        "Source:",
        URL,
        "",
        "Only one alert is sent per monitoring session."
    ])

    msg.set_content("\n".join(body))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:

        server.starttls()

        server.login(SENDER, PASSWORD)

        server.send_message(msg)

    print("Email alert sent successfully.")


# ==========================================
# MAIN MONITORING
# ==========================================

def main():

    baseline = None

    email_sent = False

    print("======================================")
    print("CHENNAI GOLD PRICE MONITORING STARTED")
    print("======================================")

    print("Source: RateToday")
    print("Start: 9:00 AM IST")
    print("Stop: 10:30 AM IST")
    print("Checking every 15 seconds.")

    while True:

        now = datetime.now(IST)

        # Stop at 10:30 AM

        if now.time() >= STOP:

            print("10:30 AM reached. Monitoring stopped.")
            break

        # Wait until 9:00 AM

        if now.time() < START:

            time.sleep(5)
            continue

        try:

            current = get_prices()

            print(
                now.strftime("%I:%M:%S %p IST"),
                "22K:", current["22K"]["1g"],
                "24K:", current["24K"]["1g"],
                flush=True
            )

            # Establish starting prices

            if baseline is None:

                baseline = current.copy()

                print("Initial baseline established.")

            else:

                changed = [
                    karat
                    for karat in ("22K", "24K")
                    if round(
                        current[karat]["1g"]
                        - baseline[karat]["1g"], 2
                    ) != 0
                ]

                if changed:

                    print(
                        "Price change detected:",
                        changed
                    )

                    # Send only one email

                    if not email_sent:

                        send_alert(
                            baseline,
                            current,
                            changed
                        )

                        email_sent = True

                        print(
                            "One email sent. "
                            "Further notifications disabled."
                        )

                    else:

                        print(
                            "Email already sent. "
                            "No additional emails."
                        )

                    baseline = current.copy()

                else:

                    print("No price change.")

        except Exception as error:

            print("Error:", error, flush=True)

        # Wait before next check

        now = datetime.now(IST)

        remaining = (
            datetime.combine(
                now.date(),
                STOP,
                tzinfo=IST
            ) - now
        ).total_seconds()

        if remaining > 0:

            time.sleep(min(INTERVAL, remaining))


# ==========================================
# RUN PROGRAM
# ==========================================

if __name__ == "__main__":

    main()
