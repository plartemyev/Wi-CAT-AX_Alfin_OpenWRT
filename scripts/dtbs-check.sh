#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Run the device-relevant part of dtbs_check against a built DTB.
#
# Requires dtschema's dt-validate (see the "DTS validation" README section).
# The kernel source must include the schema updates from
# openwrt/patches/0004-dt-bindings-add-Synertau.patch; the build applies them
# via target/linux/generic/pending-6.18/980-dt-bindings-add-synertau.patch.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
DTB=${1:-}
if [ -z "$DTB" ]; then
	DTB=$(ls "$ROOT"/tmp/openwrt/build_dir/target-*/linux-ramips_mt7621/image-mt7621_synertau_wicat-ax-alfin.dtb 2>/dev/null | head -n 1 || true)
fi
if [ -z "$DTB" ] || [ ! -f "$DTB" ]; then
	echo "DTB not found; build the image first or pass a DTB path" >&2
	exit 1
fi

KERNEL_DIR=${KERNEL_DIR:-$(ls -d "$ROOT"/tmp/openwrt/build_dir/target-*/linux-ramips_mt7621/linux-* 2>/dev/null | head -n 1 || true)}
if [ -z "$KERNEL_DIR" ] || [ ! -d "$KERNEL_DIR/Documentation/devicetree/bindings" ]; then
	echo "kernel source not found; set KERNEL_DIR to a prepared OpenWrt kernel tree" >&2
	exit 1
fi
BINDINGS=$KERNEL_DIR/Documentation/devicetree/bindings

if ! grep -q 'synertau,wicat-ax-alfin' "$BINDINGS/mips/ralink.yaml"; then
	echo "kernel bindings lack the Synertau board entry; apply openwrt/patches/0004-dt-bindings-add-Synertau.patch" >&2
	exit 1
fi

if [ -n "${DT_VALIDATE:-}" ]; then
	:
elif command -v dt-validate >/dev/null 2>&1; then
	DT_VALIDATE=dt-validate
elif [ -x "$ROOT/tmp/dtschema-venv/bin/dt-validate" ]; then
	DT_VALIDATE=$ROOT/tmp/dtschema-venv/bin/dt-validate
else
	echo "dt-validate not found; create tmp/dtschema-venv and pip install dtschema" >&2
	exit 1
fi

SCHEMAS='mips/ralink:net/wireless/mediatek,mt76:mtd/partitions:leds:input/gpio-keys:nvmem'
OUT=$("$DT_VALIDATE" -l "$SCHEMAS" -s "$BINDINGS" "$DTB" 2>&1 || true)

# Keep only diagnostics for this DTB; schema parse warnings from unrelated
# bindings are not device failures.
FILTERED=$(printf '%s\n' "$OUT" | awk -v dtb="$DTB" '
	index($0, dtb ":") == 1 { keep = 1; print; next }
	/^\t/ { if (keep) print; next }
	{ keep = 0 }
')
if [ -n "$FILTERED" ]; then
	printf '%s\n' "$FILTERED"
	exit 1
fi
echo "dtbs_check: OK ($DTB)"
