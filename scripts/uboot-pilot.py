#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""U-Boot serial autopilot v2 for the Wi-CAT-AX Alfin.

Waits for the FULL boot menu (last line "9: Load U-Boot ..."), then
presses the chosen option, verifying acceptance via U-Boot's
"You choosed X" echo; retries once if the press was swallowed.

Usage: uboot-pilot.py [timeout_seconds] [option_digit]
"""
import os
import sys
import time

TTY = "/dev/ttyUSB0"
LOG = os.path.join(os.path.dirname(__file__), "..", "tmp", "uboot-session.log")

timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 600.0
choose = (sys.argv[2] if len(sys.argv) > 2 else "2").encode()
MENU_END = "9: Load U-Boot code then write to Flash via TFTP"
CHOSEN = b"You choosed"

fd = os.open(TTY, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
log = open(LOG, "ab", buffering=0)
buf = b""
menu_complete = False
answered = False
confirmed = False
answer_time = 0.0
retries = 0
start = time.time()

while time.time() - start < timeout:
    try:
        chunk = os.read(fd, 4096)
    except BlockingIOError:
        chunk = b""
    if chunk:
        buf += chunk
        log.write(chunk)
        tail = buf[-3000:].decode("utf-8", "replace")
        printable = bytes(c for c in chunk if 32 <= c < 127 or c in (9, 10, 13))
        if printable:
            sys.stdout.buffer.write(printable)
            sys.stdout.flush()
        if not menu_complete and MENU_END in tail:
            menu_complete = True
            print("\n### MENU COMPLETE", flush=True)
        if menu_complete and not confirmed:
            now = time.time()
            if CHOSEN in tail[-200:].encode("utf-8", "replace"):
                confirmed = True
                print("\n### CONFIRMED BY U-BOOT", flush=True)
            elif not answered:
                time.sleep(0.05)
                os.write(fd, choose)
                answered = True
                answer_time = now
                print(f"\n### PRESSED {choose.decode()}", flush=True)
            elif now - answer_time > 1.5 and retries < 1:
                os.write(fd, choose)
                retries += 1
                answer_time = now
                print("\n### RETRY PRESS", flush=True)
        if confirmed and buf[-50:].decode("utf-8", "replace").count("\n") > 3:
            # give tftp logs a moment, then stop
            pass
    else:
        time.sleep(0.005)

print("\n### PILOT DONE", flush=True)
