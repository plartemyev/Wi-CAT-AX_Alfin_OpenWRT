# Wi-CAT-AX Alfin OpenWrt snapshot (unofficial)

Pre-release snapshot for the **Synertau Wi-CAT-AX Alfin** (MT7621AT +
MT7905DAN/MT7975DN). This is an **unofficial** build for testing while the
device support is under upstream review. No warranty; OpenWrt is GPL-2.0.

**Hardware:** MT7621AT, 256 MiB RAM, 16 MiB cFeon/EON EN25QH128A (QH128A-104HIP), MT7905DAN + MT7975DN DBDC, 1 WAN + 3 LAN, 12 V / 1 A center-positive.

## Assets

- `openwrt-ramips-mt7621-synertau_wicat-ax-alfin-initramfs-kernel.bin`
  — RAM-only image. **Try this first.** It does not write flash; power-cycle
  to return to stock.
- `openwrt-ramips-mt7621-synertau_wicat-ax-alfin-squashfs-sysupgrade.bin`
  — permanent flash image; writes flash. Back up stock first.
- `openwrt-ramips-mt7621-synertau_wicat-ax-alfin.manifest`
- `sha256sums`, `config.buildinfo`, `feeds.buildinfo`, `version.buildinfo`
- `openwrt/config.fragment`, port patches and `LICENSE`
- source: this repository at the matching tag + upstream OpenWrt commit
  `4ed7f5477eb0cd01b554fbcf7d56920c9b58771f`

Known image SHA-256:

```
33ba71531ef55de475d43b239324a2324bb4c541b460e06780e719036dcd0d82  initramfs-kernel.bin
101c9fc7cf7e82aff3ad4f7d1faa640d3e6335f56dc2801522f0343c9512b3ca  squashfs-sysupgrade.bin
```

## Try it without committing

1. From stock Wive-NG-HQ, open `http://192.168.1.1` (`Admin`/`Admin`).
2. *Administration → System Management → Firmware update from file*.
3. Choose the `initramfs-kernel.bin`; upload; answer `yes` to the filename
   warning.
4. The router boots OpenWrt from RAM at `192.168.1.1` (root, no password).
   Power-cycle to return to stock; no flash was written.

The stock updater validates the uImage header/CRC/size, not a signature,
so the unmodified initramfs image is accepted.

## Permanent install

1. **Back up your stock flash first.** The stock vendor image is
   proprietary and is **not** included in this release; there is no public
   stock-firmware download. See the repository README, “Stock firmware and
   revertibility”.
2. From the RAM OpenWrt, LuCI → *System → Backup / Flash Firmware* → upload
   the `squashfs-sysupgrade.bin`; continue.
3. Or, from stock SSH, write the sysupgrade image to `Kernel_RootFS` with
   `mtd_write`; reboot once after the first boot so the overlay is formatted.

The vendor `RW-FS`/`PS-FS` partitions are preserved read-only, but reverting
to stock still requires **your own** stock image/backup.

## Recovery

- **Hold RESET while powering on** → U-Boot Rescue Mode at `192.168.1.1`.
  From `192.168.1.131/24`, push an image with a TFTP client;
  the bootloader verifies and writes it.
- **U-Boot menu 2** over the 57600 8n1 serial console: serve an image from
  `192.168.1.131/24`, press `2`, answer `Y`, accept `192.168.1.1` /
  `192.168.1.131`, enter the filename.
- These can recover OpenWrt with the OpenWrt image. Reverting to stock needs
  your own vendor image/full-flash backup.

The proprietary stock Wive-NG-HQ image is **not redistributed**; the GPL
source the vendor owes covers its GPL components, not the full image. The
only known official source is the vendor update service from a running
stock device (stock Web UI update check / `fwupdate`) or vendor support.
A full flash dump made before flashing is the reliable revert path; the
flash is a plug-in SOIC-8 mezzanine (U450/U8).

## Source / license

The image is an OpenWrt build (GPL-2.0 and component licenses). The
corresponding source is this repository plus the upstream OpenWrt source at
commit `4ed7f5477eb0cd01b554fbcf7d56920c9b58771f`; the tracked port files are
in `openwrt/`, including `config.fragment`, the DTS and the patch snapshots.
The image contains no Wive-NG-HQ code and no proprietary Wive-NG-HQ image; it uses OpenWrt's redistributable mt76/linux-firmware blobs. See
`LICENSE`.

The test image was built from the local staging tree; the device support
commit is staged as `f4e530cbc` (not yet upstream). The final upstream
commit may differ; rebuild after review changes.

## CI / release size

No CI is used for this snapshot: the release assets are ~8.3/8.6 MB and fit
well under GitHub’s 2 GiB per-file release limit. Public-repo Actions
minutes are free, but a full OpenWrt source build is heavy on the standard
hosted runner (disk/time); a local build or a larger/self-hosted runner is
more practical. The release assets are uploaded from the local build.

## Maintainer publishing command

```
gh release create snapshot-20261213 \
  --repo plartemyev/Wi-CAT-AX_Alfin_OpenWRT \
  --prerelease \
  --title "Wi-CAT-AX Alfin OpenWrt snapshot (unofficial)" \
  --notes-file RELEASE.md \
  tmp/openwrt/bin/targets/ramips/mt7621/openwrt-ramips-mt7621-synertau_wicat-ax-alfin-initramfs-kernel.bin \
  tmp/openwrt/bin/targets/ramips/mt7621/openwrt-ramips-mt7621-synertau_wicat-ax-alfin-squashfs-sysupgrade.bin \
  tmp/openwrt/bin/targets/ramips/mt7621/openwrt-ramips-mt7621-synertau_wicat-ax-alfin.manifest \
  tmp/openwrt/bin/targets/ramips/mt7621/sha256sums \
  tmp/openwrt/bin/targets/ramips/mt7621/config.buildinfo \
  tmp/openwrt/bin/targets/ramips/mt7621/feeds.buildinfo \
  tmp/openwrt/bin/targets/ramips/mt7621/version.buildinfo \
  tmp/openwrt/bin/targets/ramips/mt7621/profiles.json \
  openwrt/config.fragment \
  openwrt/patches/0001-mt7621.mk-add-Synertau-Wi-CAT-AX-Alfin.patch \
  openwrt/patches/0002-02_network-add-Synertau-Wi-CAT-AX-Alfin.patch \
  openwrt/patches/0003-01_leds-add-Synertau-Wi-CAT-AX-Alfin.patch \
  openwrt/patches/0004-dt-bindings-add-Synertau.patch \
  openwrt/patches/0005-openwrt-uimage-allow-label-reg.patch \
  LICENSE
```

The tag should be created at the repository commit containing this file.
Use `--prerelease`; the release is a testing snapshot, not an official
OpenWrt release.
