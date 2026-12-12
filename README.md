# Wi-CAT-AX Alfin → OpenWRT port

Goal: first-class OpenWRT support (openwrt master) for the Synertau
Wi-CAT-AX "Alfin" (Wi-Fi 6 AX1800 router, Russian "WIREless CAT" brand).

## Hardware (confirmed on-device)

| Part   | Detail |
|--------|--------|
| SoC    | MediaTek MT7621AT, 4× MIPS1004Kc threads @ 880 MHz |
| RAM    | 256 MiB DDR3 (QChip QN3B128M16H) |
| Flash  | 16 MiB SPI NOR, cFeon/EON EN25QH128A (marked `QH128A-104HIP`, JEDEC `1c 7018`) |
| Radio  | MT7905DAN + MT7975DN DBDC 2T2R (PCIe IDs 14c3:7916 + 14c3:7915, Neptune/MT7915 family) |
| Ethernet | 1× WAN + 3× LAN GbE (MT7621 GSW / MT7530; WAN = `gmac1` via MT7530 PHY0, LAN3/LAN2/LAN1 = switch ports 1/2/4, port 3 unused) |
| UART   | ttyS0 @ **57600** 8n1 |
| Buttons| RESET = GPIO18, SMART = GPIO16 (active-low) |
| LEDs   | POWER = hardwired; MESH (`green:status`) = GPIO13 active-low (blinks during boot/upgrade only, off when running); W amber (`amber:wan`) = GPIO14 active-low; W green (`green:wan`) = GPIO15 active-low; WIFI = `mt76-phy0` (active-high, `netdev` activity trigger on `br-lan` so both radios blink it); L1–L3 = MT7530 hardware LEDs |
| Power  | 12 V / 1 A DC barrel, center-positive (core +, jacket −) |
| Stock  | Wive-NG-HQ 9.10.10 → OTA-upgraded to **10.8.18.RU.24112026** |

The single WIFI LED is driven by `mt76-phy0` with a `netdev` trigger on
`br-lan`, so activity from both radios blinks it. `br-lan` also carries the
wired LAN ports, so wired traffic blinks it too; this avoids a custom
per-radio trigger on the one physical LED.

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
- `openwrt/` — tracked OpenWRT port files (`dts`, `config.fragment`, and
  patches for `mt7621.mk`, `01_leds`, `02_network`, plus the dt-bindings
  schema additions), synced with `tmp/openwrt/`.
- `scripts/` — `dtbs-check.sh` plus the lab helpers used during bring-up.
- `tmp/openwrt/` — openwrt master checkout with the port:
  - `target/linux/ramips/dts/mt7621_synertau_wicat-ax-alfin.dts`
  - `target/linux/ramips/image/mt7621.mk` (`synertau_wicat-ax-alfin`,
    `$(Device/uimage-lzma-loader)` — vendor U-Boot boots legacy uImage
    only, load 0x80001000)
  - `target/linux/ramips/mt7621/base-files/etc/board.d/01_leds`
  - `target/linux/ramips/mt7621/base-files/etc/board.d/02_network`
  - `target/linux/generic/pending-6.18/980-dt-bindings-add-synertau.patch`
  - build config: `openwrt/config.fragment` (see *Building*)
- `tmp/rootfs/` — unpacked 9.10.10 rootfs; `tmp/fw-latest/rootfs/` — 10.8.18
- `tmp/kern-9.10.10.bin`, `tmp/fw-latest/payload.bin` — both stock kernels

## Building

Base: openwrt/openwrt commit `4ed7f5477eb0cd01b554fbcf7d56920c9b58771f`
(Linux 6.18.66).  The browser installation path needs LuCI and an initramfs
image; `openwrt/config.fragment` records those non-default symbols.

```
cp openwrt/config.fragment tmp/openwrt/.config
cd tmp/openwrt
make defconfig
make -j"$(nproc)" V=s
```

The images land in `tmp/openwrt/bin/targets/ramips/mt7621/`.

## DTS validation

The device tree is checked with dtschema's `dt-validate`.  The kernel
bindings need the Synertau vendor prefix, the board compatible and the
`band@N` nodes; all are in
`openwrt/patches/0004-dt-bindings-add-Synertau.patch` (applied by the
build as `target/linux/generic/pending-6.18/980-dt-bindings-add-synertau.patch`).
The OpenWrt `openwrt,uimage` partition binding allows the standard `label`
and `reg` properties via
`openwrt/patches/0005-openwrt-uimage-allow-label-reg.patch`; the build tree
already has the edited
`target/linux/generic/files/Documentation/devicetree/bindings/mtd/partitions/openwrt,uimage.yaml`.

```
python3 -m venv tmp/dtschema-venv
tmp/dtschema-venv/bin/pip install dtschema
scripts/dtbs-check.sh
```

The script restricts validation to the device-relevant schemas.  A full
`dtbs_check` still reports pre-existing warnings from the shared MT7621 dtsi
(i2s, mmc, xhci, tphy, ethernet, PCIe bridge), not from this board.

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

The initramfs image in step 1 runs from RAM and does **not** write flash;
you can return to stock by power-cycling. The sysupgrade in step 2 writes
flash; only do that after saving a stock backup/revert plan (see
*Stock firmware and revertibility*).

The stock updater accepts any uImage whose header covers the whole file, so
the unmodified OpenWRT initramfs image flashes straight from the vendor web
UI (verified on 10.8.18):

1. Stock web UI (`http://192.168.1.1`, `Admin`/`Admin`) → *Administration →
   System Management → Firmware update from file* → choose
   `openwrt-ramips-mt7621-synertau_wicat-ax-alfin-initramfs-kernel.bin` →
   *Update* (answer the filename warning with `yes`). The device reboots
   into OpenWRT running from RAM (`192.168.1.1`, root, no password). This
   step does not touch the flash.
2. OpenWRT LuCI → *System → Backup / Flash Firmware* → upload
   `openwrt-ramips-mt7621-synertau_wicat-ax-alfin-squashfs-sysupgrade.bin` →
   *Continue*. The device now runs OpenWRT from flash. Back up stock first.

The vendor `RW-FS`/`PS-FS` partitions stay untouched, so stock can be
restored at any time **provided you have your own stock image/backup**:
LuCI → *Flash image* → stock `.bin`, with *Keep settings* off and *Force
upgrade* on (the vendor image carries no OpenWRT metadata). The vendor image
is not distributed here.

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

## Stock firmware and revertibility

The stock Wive-NG-HQ image is **proprietary**. It is not redistributed with
this project and is not part of any release. There is no public stock
firmware repository/download; the only known official sources are the
vendor update service reached from a running stock device (stock Web UI
update check / `fwupdate -c check`/`-c install`) and vendor support. A GPL
source request to the vendor covers its GPL components, not the whole
proprietary image.

Before a permanent OpenWrt install:

1. **Back up the stock flash.** Over stock SSH (`Admin`/`Admin`, legacy SCP):
   ```
   for i in 0 1 2 3 4 5 6; do
     ssh Admin@192.168.1.1 "dd if=/dev/mtd$i of=/tmp/mtd$i.bin"
     scp -O Admin@192.168.1.1:/tmp/mtd$i.bin backups/stock-$(date +%F)/
   done
   ```
   The flash is a **plug-in SOIC-8 mezzanine** (U450/U8); a SOIC-8 clip dump
   is the most complete backup. Keep the dump off-device.
2. If possible, capture the vendor restore image through the stock update
   check or request it from vendor support; keep it locally and do not
   publish it.
3. The OpenWrt release assets contain only OpenWrt images. Without a stock
   image/backup you can still recover OpenWrt with the bootloader, but
   reverting to stock may require vendor support or re-flashing the SPI
   mezzanine.

The author's local `backups/` (9.10.10, 10.8.18 and the official restore
image) are not published.

## Recovery path

Two recovery paths are verified on this unit.

Hold RESET while powering on (no serial needed): U-Boot prints
`RESET button pressed!` and enters Rescue Mode at `192.168.1.1`. From a
host at `192.168.1.131/24`, push **your own** stock restore image with a
TFTP client (the vendor image is not distributed here):

```
tftp 192.168.1.1
binary
put wicat-ax-alfin-up1-latest.bin firmware.bin
```

The bootloader verifies the uImage and writes it; the unit boots stock
10.8.18. Verified end-to-end (TFTP blocks 21734-21748, `Verifying
Checksum ... OK`, `Copy 11134750 bytes to Flash...`).

The U-Boot menu option 2 path over the 57600 serial console is also
verified:

1. Connect the host to LAN1 and configure it as `192.168.1.131/24`; serve
   your own stock image (or an OpenWrt image) by TFTP.
2. Connect the 3.3 V UART adapter (57600 8n1) and power on.
3. At the U-Boot menu press `2`; answer `Y`, accept device IP
   `192.168.1.1` and server IP `192.168.1.131`, and enter the filename.
4. Wait for the transfer and burn; the board reboots.

The author's local stock dumps and official 10.8.18 restore image are not
distributed. The release assets can recover OpenWrt with the OpenWrt image;
reverting to stock requires your own vendor image/backup.

## Unofficial snapshot releases

Prebuilt images are published as GitHub pre-releases while the upstream PR
is under review:

https://github.com/plartemyev/Wi-CAT-AX_Alfin_OpenWRT/releases/tag/snapshot-20261213

They are unofficial snapshot builds, with no warranty. The assets include
the initramfs image (RAM-only; try this first), the sysupgrade image (writes
flash), the manifest, SHA-256 sums, `config.fragment`, the port patches and
the license. The proprietary stock firmware is **not** included. See
`RELEASE.md` for the release notes, source/build details and the exact
`gh release create` command.

## Status

- [x] Recon, backups (two baselines: 9.10.10 and 10.8.18), OTA upgrade
- [x] DTS + image recipe + `01_leds` + `02_network` written and verified
- [x] All 4 Ethernet jacks mapped empirically (`L1`=port4, `L2`=port2,
      `L3`=port1, port3 unused, `W`=`gmac1` via MT7530 PHY0)
- [x] All 4 Factory MACs mapped (`0x4`, `0x8004`, `0xe000`, `0xe006`)
- [x] Buttons (`SMART`=GPIO16, `RESET`=GPIO18) and LEDs (`MESH`=GPIO13,
      `W` amber=GPIO14, `W` green=GPIO15, `WIFI`=`mt76-phy0` netdev on
      `br-lan` so both radios blink it, `L1–L3` HW, `POWER` hardwired)
      mapped and verified on-device
- [x] Hold-RESET Rescue Mode TFTP restore verified end-to-end (stock
      10.8.18, no serial); U-Boot menu-2 TFTP and `sysupgrade`
      (`sysupgrade -T` compat 1.1 + `sysupgrade -n`) also verified
- [x] TFTP-less install verified: stock web UI → `initramfs-kernel.bin` →
      LuCI `sysupgrade`; one-step over stock SSH (`mtd_write`); and back to
      stock through LuCI
- [x] Rebuilt image with the `openwrt,uimage` partition compatible flashed;
      kernel/rootfs/rootfs_data split and jffs2 overlay verified
- [x] A/B against stock 10.8.18 (wired NAT, 2.4/5 GHz throughput, TX power
      per regulatory domain): TX power equal to stock once the regulatory
      cap is lifted; PPE hardware flow offloading ahead of stock's HW NAT.
      With `country RU` the driver applies 20 dBm in 5150–5350 MHz and
      23 dBm in 5650–5850 MHz (wireless-regdb 2026.09.03)
- [x] Both Wi-Fi bands (2.4 GHz + 5 GHz HE80) verified with lab client
      (symmetric RSSI, 0 TX retries/failures) and gigabit WAN DHCP + DNS +
      NAT verified end-to-end
- [x] Device DTS checked with `scripts/dtbs-check.sh` (full `dtbs_check`
      still reports pre-existing warnings from the shared MT7621 dtsi)
- [x] ToH/device-page data and cleaned photos staged in local
      `notes/device-page/` (wiki page to publish after merge)
- [x] Stock-firmware/revertibility guidance added (vendor image proprietary,
      not distributed; backup/update paths documented)
- [x] GitHub pre-release `snapshot-20261213` published (unofficial; OpenWrt
      images only; proprietary stock image not included)
- [x] Upstream PR opened: https://github.com/openwrt/openwrt/pull/27453
- [ ] Publish the draft ToH/device page (requires manual new brand creation, draft staged)

Working notes (gitignored `notes/`): full research, plan and
environment how-to. Flash dumps and vendor binaries live only in the
local gitignored `backups/` — they are proprietary and never published.
