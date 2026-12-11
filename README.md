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
| Ethernet | 1× WAN + 3× LAN GbE (MT7621 GSW / MT7530, DSA: `wan`=port0/ethphy0, `lan3`=port1, `lan2`=port2, port3 unused, `lan1`=port4) |
| UART   | ttyS0 @ **57600** 8n1 |
| Buttons| RESET = GPIO18, SMART = GPIO16 (active-low) |
| LEDs   | POWER = hardwired; MESH (`green:status`) = GPIO13 active-low (blinks during boot/upgrade only, off when running); W amber (`amber:wan`) = GPIO14 active-low; W green (`green:wan`) = GPIO15 active-low; WIFI = `mt76-phy0` (active-high); L1–L3 = MT7530 hardware LEDs |
| Stock  | Wive-NG-HQ 9.10.10 → OTA-upgraded to **10.8.18.RU.24112026** |

Flash layout (fixed-partitions, vendor names preserved):

```
0x000000-0x030000 Bootloader (U-Boot 1.1.3, TFTP recovery, env inside)
0x030000-0x040000 Config    (vendor nvram, kept for stock restore)
0x040000-0x050000 Factory   (MT7915 EEPROM @0x0 size 0xe00; MACs @0x4 2.4G, @0x8004 5G, @0xe000 LAN, @0xe006 WAN/label; no precal)
0x050000-0xF80000 firmware  (openwrt: legacy uImage kernel + squashfs, 15552 KiB)
0xF80000-0xFC0000 RW-FS     (vendor, preserved read-only)
0xFC0000-0x1000000 PS-FS    (vendor, preserved read-only)
```

MACs: all four unique per-unit factory MACs live in `Factory` —
`@0x4` (2.4 GHz), `@0x8004` (5 GHz), `@0xe000` (`gmac0` / LAN), and
`@0xe006` (`gmac1` / WAN, matching the chassis sticker label).

## Directory layout

- `backups/` — full flash dumps: `mtd0..7.bin` (9.10.10, md5-verified),
  `fw-10.8.18/` (current), `wicat-ax-alfin-up1-latest.bin` (stock restore
  image for U-Boot TFTP recovery, 11.1 MB legacy uImage).
- `openwrt/` — tracked OpenWRT port files (`dts` + patches for
  `mt7621.mk`, `01_leds`, `02_network`), synced with `tmp/openwrt/`.
- `tmp/openwrt/` — openwrt master checkout with the port:
  - `target/linux/ramips/dts/mt7621_synertau_wicat-ax-alfin.dts`
  - `target/linux/ramips/image/mt7621.mk` (`synertau_wicat-ax-alfin`,
    `$(Device/uimage-lzma-loader)` — vendor U-Boot boots legacy uImage
    only, load 0x80001000)
  - `target/linux/ramips/mt7621/base-files/etc/board.d/01_leds`
  - `target/linux/ramips/mt7621/base-files/etc/board.d/02_network`
  - build config: upstream default ramips/mt7621 profile for this device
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
  mac80211 AQL (airtime). TX power is not a concern on this board: with
  the regulatory cap lifted, output tracks stock within about 1 dB.
- Licensing: Wive-NG-HQ tree is closed ("commercial access"); GPL-covered
  components in it carry the usual source-availability obligations on the
  vendor — none of which this port depends on. Wive-NG userspace must not
  be copied — clean-room only. An OpenWRT port of one's own device is
  normal practice (siblings SNR-CPE-ME2-Lite and Netgear WAX202 are
  supported upstream).

License: GPL-2.0 — the same license OpenWRT itself uses.

## Installation (from stock firmware, no TFTP needed)

The stock updater accepts any uImage whose header covers the whole file, so
the unmodified OpenWRT initramfs image flashes straight from the vendor web
UI (verified on 10.8.18):

1. Stock web UI (`http://192.168.1.1`, `Admin`/`Admin`) → *Administration →
   System Management → Firmware update from file* → choose
   `openwrt-ramips-mt7621-synertau_wicat-ax-alfin-initramfs-kernel.bin` →
   *Update* (answer the filename warning with `yes`). The device reboots
   into OpenWRT running from RAM (`192.168.1.1`, root, no password).
2. OpenWRT LuCI → *System → Backup / Flash Firmware* → upload
   `openwrt-ramips-mt7621-synertau_wicat-ax-alfin-squashfs-sysupgrade.bin` →
   *Continue*. The device now runs OpenWRT from flash.

The vendor `RW-FS`/`PS-FS` partitions stay untouched, so stock can be
restored at any time: LuCI → *Flash image* → stock `.bin`, with *Keep
settings* off and *Force upgrade* on (the vendor image carries no OpenWRT
metadata).

Two steps are needed because stock's `fwupdate` rejects the squashfs
`sysupgrade` image as-is: it demands a data CRC over the whole file, while
the OpenWRT kernel needs the header size to equal the kernel length in
order to locate the rootfs.

Over stock SSH the `sysupgrade` image can be written in one step,
bypassing `fwupdate`:

```
scp -O openwrt-ramips-mt7621-synertau_wicat-ax-alfin-squashfs-sysupgrade.bin \
    Admin@192.168.1.1:/tmp/openwrt.bin
ssh Admin@192.168.1.1 mtd_write -r write /tmp/openwrt.bin Kernel_RootFS
```

(Stock's SSH needs the legacy SCP protocol, hence `-O`.) Reboot once more
after that first boot before changing settings: the raw write covers only
the image's blocks, so OpenWRT starts on a temporary overlay while it
formats the writable partition.

## Recovery path

U-Boot TFTP recovery (sibling Wi-CAT-GL PR #16364 procedure): hold RESET
while powering on → device waits ~120 s as TFTP peer at 192.168.1.1 →
push firmware bin. Verified recoverable: both stock dumps + the official
10.8.18 image are on this machine.

## Status

- [x] Recon, backups (two baselines: 9.10.10 and 10.8.18), OTA upgrade
- [x] DTS + image recipe + `01_leds` + `02_network` written and verified
- [x] All 4 Ethernet jacks mapped empirically (`L1`=port4, `L2`=port2,
      `L3`=port1, port3 unused, `W`=port0/`ethphy0`)
- [x] All 4 Factory MACs mapped (`0x4`, `0x8004`, `0xe000`, `0xe006`)
- [x] Buttons (`SMART`=GPIO16, `RESET`=GPIO18) and LEDs (`MESH`=GPIO13,
      `W` amber=GPIO14, `W` green=GPIO15, `WIFI`=`mt76-phy0`, `L1–L3` HW,
      `POWER` hardwired) mapped and verified on-device
- [x] U-Boot menu-2 TFTP flash and OpenWRT `sysupgrade` (`sysupgrade -T`
      compat 1.1 + `sysupgrade -n`) verified end-to-end
- [x] TFTP-less install verified: stock web UI → `initramfs-kernel.bin` →
      LuCI `sysupgrade`; one-step over stock SSH (`mtd_write`); and back to
      stock through LuCI
- [x] A/B against stock 10.8.18 (wired NAT, 2.4/5 GHz throughput, TX power
      per regulatory domain): TX power equal to stock once the regulatory
      cap is lifted; PPE hardware flow offloading ahead of stock's HW NAT.
      With `country RU` the driver applies 20 dBm in 5150–5350 MHz and
      23 dBm in 5650–5850 MHz (wireless-regdb 2026.09.03)
- [x] Both Wi-Fi bands (2.4 GHz + 5 GHz HE80) verified with lab client
      (symmetric RSSI, 0 TX retries/failures) and gigabit WAN DHCP + DNS +
      NAT verified end-to-end
- [ ] Upstream PR (single commit, hardware spec + install + MAC layout
      in commit message per openwrt review rules)

Working notes (gitignored `notes/`): full research, plan and
environment how-to. Flash dumps and vendor binaries live only in the
local gitignored `backups/` — they are proprietary and never published.
