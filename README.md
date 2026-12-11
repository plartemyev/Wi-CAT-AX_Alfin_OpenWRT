# Wi-CAT-AX Alfin → OpenWRT port

Goal: first-class OpenWRT support (openwrt master) for the Synertau
Wi-CAT-AX "Alfin" (Wi-Fi 6 AX1800 router, Russian "WIREless CAT" brand).

## Hardware (confirmed on-device)

| Part   | Detail |
|--------|--------|
| SoC    | MediaTek MT7621AT, 4× MIPS1004Kc threads @ 880 MHz |
| RAM    | 256 MiB DDR3 (QChip QN3B128M16H) |
| Flash  | 16 MiB SPI NOR, EON EN25QH128A |
| Radio  | MT7905DAN + MT7975DN DBDC 2T2R (PCIe IDs 14c3:7916 + 14c3:7915, Neptune/MT7915 family) |
| Ethernet | 1× WAN + 3× LAN GbE (MT7621 GSW / MT7530, DSA) |
| UART   | ttyS0 @ **57600** 8n1 |
| Buttons| RESET = GPIO18, SMART = GPIO16 (active-low) |
| LEDs   | L1–L3 and dual-color W = MT7530 hardware LEDs; GPIO14 carries the stock firmware's PPP/VPN LED signal (panel wiring unconfirmed) |
| Stock  | Wive-NG-HQ 9.10.10 → OTA-upgraded to **10.8.18.RU.24112026** |

Flash layout (fixed-partitions, vendor names preserved):

```
0x000000-0x030000 Bootloader (U-Boot 1.1.3, TFTP recovery, env inside)
0x030000-0x040000 Config    (vendor nvram, kept for stock restore)
0x040000-0x050000 Factory   (MT7915 EEPROM @0x0 size 0xe00, MACs @0x4 and @0x8004; no precal)
0x050000-0xF80000 firmware  (openwrt: legacy uImage kernel + squashfs, 15552 KiB)
0xF80000-0xFC0000 RW-FS     (vendor, preserved read-only)
0xFC0000-0x1000000 PS-FS    (vendor, preserved read-only)
```

MACs: vendor assigns WAN/LAN MACs via nvram (not in flash); port uses
Factory@0x4 (2.4 G + gmac0) and Factory@0x8004 (5 G + gmac1) as per-unit
MACs instead.

## Directory layout

- `backups/` — full flash dumps: `mtd0..7.bin` (9.10.10, md5-verified),
  `fw-10.8.18/` (current), `wicat-ax-alfin-up1-latest.bin` (stock restore
  image for U-Boot TFTP recovery, 11.1 MB legacy uImage).
- `tmp/openwrt/` — openwrt master checkout with the port:
  - `target/linux/ramips/dts/mt7621_synertau_wicat-ax-alfin.dts`
  - `target/linux/ramips/image/mt7621.mk` (`synertau_wicat-ax-alfin`,
    `$(Device/uimage-lzma-loader)` — vendor U-Boot boots legacy uImage
    only, load 0x81001000)
  - `target/linux/ramips/mt7621/base-files/etc/board.d/02_network`
  - build config: ramips/mt7621, our device, LuCI to be re-added
- `tmp/rootfs/` — unpacked 9.10.10 rootfs; `tmp/fw-latest/rootfs/` — 10.8.18
- `tmp/kern-9.10.10.bin`, `tmp/fw-latest/payload.bin` — both stock kernels

## Stock firmware analysis (clean-room notes)

- Stock radio stack: MediaTek ALPS `mt_wifi` driver (`mt7915_ap.ko`
  v7.5.0.0.P149, proprietary — never reuse) + MCU firmware `t-neptune-mp`
  (redistributable; OpenWRT ships mt76 + linux-firmware blobs instead).
- sfstudio's radio work is itemized publicly in
  https://wive-ng.ru/history.html (rate-adapt, TPC/DBDC, bndstrg/iappd
  roaming, VoW airtime, client quirks). Open-source equivalents:
  usteer/dawn (steering), hostapd (11k/v/r, WPA3, beacon protection),
  mac80211 AQL (airtime). Known open-driver gap: ~10 dB TX power
  (github.com/openwrt/mt76#871) — verify against EIRP after port.
- Licensing: Wive-NG-HQ tree is closed ("commercial access"); GPL-covered
  components in it carry the usual source-availability obligations on the
  vendor — none of which this port depends on. Wive-NG userspace must not
  be copied — clean-room only. An OpenWRT port of one's own device is
  normal practice (siblings SNR-CPE-ME2-Lite and Netgear WAX202 are
  supported upstream).

License: GPL-2.0 — the same license OpenWRT itself uses.

## Recovery path

U-Boot TFTP recovery (sibling Wi-CAT-GL PR #16364 procedure): hold RESET
while powering on → device waits ~120 s as TFTP peer at 192.168.1.1 →
push firmware bin. Verified recoverable: both stock dumps + the official
10.8.18 image are on this machine.

## Status

- [x] Recon, backups (two baselines: 9.10.10 and 10.8.18), OTA upgrade
- [x] DTS + image recipe + board.d written
- [x] Buttons mapped; switch-driven LEDs identified, GPIO LED wiring
      partially confirmed
- [x] First OpenWRT build; flashed via U-Boot menu-2 TFTP; **OpenWRT
      boots and runs** (both WiFi bands verified up with WPA2)
- [x] Ethernet port map measured on-device (LAN1 = port0/PHY0,
      W = port4); corrected DTS built
- [ ] Flash corrected image (TFTP cycle proven, repeatable)
- [ ] Calibrate buttons/LEDs/TX power on the corrected image
- [ ] Upstream PR (single commit, hardware spec + install + MAC layout
      in commit message per openwrt review rules)

Working notes (gitignored `notes/`): full research, plan and
environment how-to. Flash dumps and vendor binaries live only in the
local gitignored `backups/` — they are proprietary and never published.
