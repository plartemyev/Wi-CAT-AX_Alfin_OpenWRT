#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Minimal userspace ARP responder for the Alfin TFTP link.

Answers ARP "who-has 192.168.1.131" (and .2) requests arriving on
enp2s0u2, bypassing the host kernel/firewall. Runs until killed.
"""
import socket
import struct
import sys

IFACE = "enp2s0u2"
OUR_IPS = {socket.inet_aton("192.168.1.131"), socket.inet_aton("192.168.1.2")}

s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0806))
s.bind((IFACE, 0x0806))
s.settimeout(2)

own_mac = open(f"/sys/class/net/{IFACE}/address").read().strip()
mac = bytes.fromhex(own_mac.replace(":", ""))
print(f"responding on {IFACE} as {own_mac}", flush=True)

while True:
    try:
        frame = s.recv(2048)
    except socket.timeout:
        continue
    if len(frame) < 42 or frame[21:22] != b"\x01":  # ARP request opcode
        continue
    sender_mac = frame[22:28]
    sender_ip = frame[28:32]
    target_ip = frame[38:42]
    if target_ip not in OUR_IPS:
        continue
    reply = (
        frame[0:6]
        + mac
        + struct.pack("!H", 0x0806)
        + struct.pack("!HHBBH", 1, 0x0800, 6, 4, 2)
        + mac
        + target_ip
        + sender_mac
        + sender_ip
        + b"\x00" * 18
    )
    s.send(reply)
    print("replied ARP for", ".".join(map(str, target_ip)), flush=True)
