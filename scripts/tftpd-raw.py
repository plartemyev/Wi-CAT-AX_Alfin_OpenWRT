#!/usr/bin/env python3
"""Raw-socket TFTP server (L2) for the Alfin U-Boot flasher.

Serves files over enp2s0u2 bypassing the kernel/firewall stack.
Speaks classic TFTP + OACK for "timeout" option, source port 69.

Lab tool only: no path filtering on requested filenames — run it
solely against the direct U-Boot link, never on a shared network.
"""
import socket
import struct
import sys
import time

IFACE = "enp2s0u2"
OUR_IP = "192.168.1.131"
ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
BLK = 512

s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0003))
s.bind((IFACE, 0x0003))
own_mac = bytes.fromhex(open(f"/sys/class/net/{IFACE}/address").read().strip().replace(":", ""))
own_ip = socket.inet_aton(OUR_IP)
print(f"raw tftpd on {IFACE} ({OUR_IP}) root={ROOT}", flush=True)


def cksum(data):
    if len(data) % 2:
        data += b"\x00"
    s_ = 0
    for i in range(0, len(data), 2):
        s_ += (data[i] << 8) | data[i + 1]
    while s_ >> 16:
        s_ = (s_ & 0xFFFF) + (s_ >> 16)
    return (~s_) & 0xFFFF


def frame(dst_mac, src_ip, dst_ip, udp, sport=69):
    udp_len = len(udp)
    pseudo = src_ip + dst_ip + struct.pack("!BBH", 0, 17, udp_len)
    uchk = cksum(pseudo + udp) or 0xFFFF
    udp = udp[:6] + struct.pack("!H", uchk) + udp[8:]
    ip = struct.pack("!BBHHHBBH", 0x45, 0, 20 + udp_len, 0, 0x4000 & 0x1FFF, 64, 17, 0) + src_ip + dst_ip
    ichk = cksum(ip)
    ip = ip[:10] + struct.pack("!H", ichk) + ip[12:]
    return dst_mac + own_mac + struct.pack("!H", 0x0800) + ip + udp


def send_tftp(dst_mac, dst_ip, dport, payload):
    if isinstance(dst_ip, str):
        dst_ip = socket.inet_aton(dst_ip)
    udp = struct.pack("!HHHH", 69, dport, 4 + len(payload), 0) + payload
    pkt = frame(dst_mac, own_ip, dst_ip, udp)
    s.send(pkt)


def parse(frame_data):
    if len(frame_data) < 42 or frame_data[12:14] != b"\x08\x00":
        return None
    ip = frame_data[14:]
    if (ip[0] >> 4) != 4 or ip[9] != 17:
        return None
    ihl = (ip[0] & 0xF) * 4
    udp = ip[ihl:]
    sport, dport, ulen = struct.unpack("!HHH", udp[:6])
    if dport != 69:
        return None
    return frame_data[6:12], socket.inet_ntoa(ip[12:16]), sport, udp[8:ulen]


file_data = None
f_dst_mac = f_dst_ip = f_dport = None
blk = 1
last_send = 0.0
acked = 0
rrq_seen = time.time()

while True:
    try:
        f = s.recv(1600)
    except socket.timeout:
        f = None
    s.settimeout(0.3)
    parsed = parse(f) if f else None
    if parsed:
        dst_mac, src_ip, sport, payload = parsed
        if payload[0:2] == b"\x00\x01":  # RRQ
            parts = payload[2:].split(b"\x00")
            fname = parts[0].decode(errors="replace")
            opts = parts[1:]
            print(f"RRQ '{fname}' from {src_ip}:{sport} opts={opts}", flush=True)
            try:
                file_data = open(f"{ROOT}/{fname}", "rb").read()
            except OSError as e:
                print("open failed:", e, flush=True)
                continue
            f_dst_mac, f_dst_ip, f_dport = dst_mac, src_ip, sport
            blk = 1
            acked = 0
            rrq_seen = time.time()
            if opts and opts[0]:
                options = opts[1:]  # skip mode ("octet"), keep name/value pairs
                oack = b"\x00\x06" + b"\x00".join(o for o in options if o) + b"\x00"
                send_tftp(f_dst_mac, f_dst_ip, f_dport, oack)
                print("sent OACK", options, flush=True)
            else:
                chunk = file_data[:BLK]
                send_tftp(f_dst_mac, f_dst_ip, f_dport, b"\x00\x03" + struct.pack("!H", 1) + chunk)
                print("sent block 1", flush=True)
            last_send = time.time()
        elif payload[0:2] == b"\x00\x04" and file_data:  # ACK
            ablk = struct.unpack("!H", payload[2:4])[0]
            if ablk == 0:  # OACK acked → start data
                blk = 1
            elif ablk == blk - 1 or (ablk < blk and ablk > 0):
                pass
            if ablk == blk - 1:
                chunk = file_data[(blk - 1) * BLK:(blk - 1) * BLK + BLK]
                send_tftp(f_dst_mac, f_dst_ip, f_dport, b"\x00\x03" + struct.pack("!H", blk) + chunk)
                blk += 1
                last_send = time.time()
                if blk % 500 == 0:
                    print(f"block {blk}/{len(file_data) // BLK + 1}", flush=True)
                if (blk - 1) * BLK >= len(file_data):
                    print("TRANSFER COMPLETE", flush=True)
    if file_data and time.time() - last_send > 2.5:
        # retransmit current block on stall
        chunk = file_data[(blk - 1) * BLK:(blk - 1) * BLK + BLK]
        send_tftp(f_dst_mac, f_dst_ip, f_dport, b"\x00\x03" + struct.pack("!H", blk) + chunk)
        last_send = time.time()
        print("retransmit", blk, flush=True)
    if file_data and time.time() - rrq_seen > 60:
        file_data = None
        print("session timeout, resetting", flush=True)
