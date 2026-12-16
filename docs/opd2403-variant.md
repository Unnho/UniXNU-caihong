# 12 GB / 256 GB variant (OPD2403)

This workspace was ported on a 16 GB / 512 GB unit (`OPD2404`, serial `e04f9d16`,
300 GiB macOS layout). The changes below retarget it for the other `caihong`
SKU without touching any verified behaviour of the original board: same SoC,
same UFS host, same display, same kernel. The target unit is a 12 GB / 256 GB
OnePlus Pad 2. The properties and root-only measurements below were read from
the live target; recovery and ADB-only checks are listed separately where
they have not been exercised.

## Live target facts

App-context properties (no root required):

| property | value |
| --- | --- |
| `ro.product.model` | `OPD2403` |
| `ro.product.device` | `OP5DAAL1` |
| `ro.product.name` | `OPD2403IN` |
| `ro.soc.model` | `SM8650` |
| `ro.board.platform` | `pineapple` |
| `ro.serialno`, `ro.boot.serialno` | empty in the unprivileged app shell |
| `MemTotal` | 11,808,480 kB (12,091,883,520 B ≈ 11.26 GiB) |
| `/data` (F2FS) | 57,536,271 × 4096 B ≈ 219.48 GiB; `df -h /data` reports 219G size, 72G used, 148G available |

Root-visible hardware facts:

* `/proc/device-tree/memory` has 14 entries totaling `0x2e309e000` bytes
  (11.547 GiB): raw low (< 4 GiB) ranges total 1720.617 MiB, and the high
  ranges total `0x277800000` bytes (10104 MiB = 9.867 GiB). There is no DT
  `/reserved-memory` node at or above 4 GiB; all reserved-memory nodes are
  below 4 GiB.
* Root reports `ro.serialno=3cfa0562`, `ro.boot.serialno=3cfa0562` and
  `persist.adb.wifi.guid=adb-3cfa0562-uQR5f2`; `/proc/bootconfig` also has
  `oplusboot.serialno=3cfa0562`, `oplusboot.prjname=23978` and
  `device_info.ddr_info=1|9|0|5|12`. These root reads are not what normal
  app-context property queries return; recovery-context serial reporting has
  not been tested.
* `/dev/block/sda` is 251,108,786,176 B (233.863 GiB, 61,305,856 4096-byte
  sectors). The primary GPT is valid (`first=6`, `last=61305850`, backup at
  `61305855`, entries at LBA 2); `userdata` is entry 14 (`/dev/block/sda14`) at
  4 KiB LBA 3,769,068..61,305,850 = 235,670,663,168 B (219.485 GiB).
* Stock `recovery_a` resolves to `/dev/block/sde28`, starts at 512-byte sector
  3,003,440, is 104,857,600 B (100 MiB) and has SHA-256
  `b33d52133b5bb388cbc088be410dfaf8f3945345f40ce06cc0512d873264358f`.

## Memory (12 GB)

The live DT high memory is four banks:

| bank | live DT range | size |
| --- | --- | --- |
| `PadRam09` | `0x880000000..0x8af900000` | `0x02F900000` = 761 MiB |
| `PadRam10` | `0x8b0000000..0x8b7f00000` | `0x007F00000` = 127 MiB |
| `PadRam11` | `0x8c0000000..0x980000000` | `0x0C0000000` = 3072 MiB |
| `PadRam12` | `0x980000000..0xb00000000` | `0x180000000` = 6144 MiB |

There are no reserved-memory or firmware subtractions above 4 GiB on this SKU,
so these four ranges are the usable high `PadRam*` banks directly. The low
banks `PadRam00`–`PadRam08` stay at the upstream values (sum `0xA020000` =
160.125 MiB); live analysis confirms they are the raw DT low ranges minus DT
reserved-memory and UEFI base descriptors.

* `MemoryMapLib.c`: when `PAD_RAM_12G` is set, `PadRam09`–`PadRam12` hold the
  live DT values above. The `#else` branch preserves the original 16 GB high
  banks (`PadRam09` `0x880000000`/`0x02F700000`, `PadRam10`
  `0x8B0000000`/`0x005F00000`, `PadRam11` `0x8C0000000`/`0x140000000`,
  `PadRam12` `0xA00000000`/`0x200000000`), whose high sum is `0x375600000`
  (13.834 GiB) and descriptor total is `0x37F620000` (13.990 GiB). That branch
  is kept for the original 16 GB board and was not revalidated on this tablet.
* `caihong.dsc`: `DEFINE PAD_RAM_12G = 1`.
* `dts/opd2404.dts`: `memory@a00000000` is the 4 GiB primary contiguous
  DarwinBoot window (`0xA00000000..0xB00000000`, reg `<0xa 0x0 0x1 0x0>`),
  not the whole last physical high bank (`0x980000000..0xB00000000`, 6 GiB).
  When building the direct-UFS payload, `direct_adt()` in
  `scripts/build_pad_storage_payload.py` replaces the generated DRAM envelope
  records from the captured hardware inventory.
* `board.toml`: `owned_memory_size = "0x100000000"` (4 GiB) is the DarwinBoot
  chosen-window/span generator input (`darwinboot-memory-size`), not the size
  of the last physical bank. `scripts/build_pad_storage_payload.py` checks the
  high span as `high_end - first_high_start == owned_memory_size + 0x180000000
  = 0x280000000`; on this unit `0xB00000000 - 0x880000000 = 0x280000000`, so
  the check passes. `vm_compression_limit = 262144` reserves 4 GiB of
  compressor VA at 16 KiB pages.
* `"kern.maxvnodes" = 162431`:
  `(0x277800000 - 0x1004000) / 0x10000 + 1024 = 161407 + 1024`.
  The high-bank sizing input is `0x2767FC000 = 0x277800000 - 0x1004000`.
  This is the upstream formula (the original 16 GB branch gives `0x3745FC000 =
  0x375600000 - 0x1004000`, 226399 + 1024 = 227423) and is a vnode sizing
  input, not total usable RAM.

Descriptor arithmetic (from `MemoryMapLib.c`, 12 GB build):

| region | bytes | size |
| --- | --- | --- |
| lower banks `PadRam00`–`PadRam08` | `0xA020000` | 160.125 MiB |
| high banks `PadRam09`–`PadRam12` (live DT) | `0x277800000` | 10104 MiB = 9.867 GiB |
| sum of usable `PadRam*` descriptors | `0x281820000` | 10264.125 MiB = 10.02356 GiB |

The earlier fork values were stale: the high sum was `0x275600000` (10070
MiB), descriptor total `0x27F620000`, and `kern.maxvnodes` 161887
(`0x2745FC000`). That undercounted live DT high memory by 34 MiB (761 vs
759 MiB, 127 vs 95 MiB, and the 3+6 GiB live `PadRam11`/`PadRam12` split vs
5+4 GiB).

The Android kernel on this 12 GB unit reports `MemTotal = 11,808,480 kB =
12,091,883,520 bytes` (11.26 GiB). That is larger than the UEFI `PadRam*`
descriptor total because Android uses different reservation/accounting; it is
not the `PadRam*` sum.

## Storage (70 GiB instead of 300 GiB)

The live 256 GB disk has a 219.485 GiB `userdata` partition; its F2FS reports
57,536,271 blocks (~219.48 GiB), 38,745,564 free (~147.8 GiB) and 38,712,796
available (~147.68 GiB). `df -h /data` reports 219G size, 72G used and 148G
available (33% used). The earlier "~152 GB in use" / "free 20–30 GB" note is
stale for the current state.

`--generate-plan` derives the 70 GiB layout from the live GPT: it trims the
`userdata` end down to 1 MiB alignment (`61,305,599`, leaving a 251-sector =
1,028,096 B tail gap) and places the three macOS partitions at the end of that
aligned range:

| partition | 4 KiB LBA | size | GPT index |
| --- | --- | --- | --- |
| `userdata` (shrunk) | 3,769,068..42,955,519 | 149.484 GiB | 14 |
| `unixnu-boot` (FAT) | 42,955,520..43,217,663 | 1 GiB | 15 |
| `unixnu-root` (verified root) | 43,217,664..47,674,111 | 17 GiB | 16 |
| `unixnu-data` (APFS) | 47,674,112..61,305,599 | 52 GiB | 17 |

`unixnu-boot` starts at 4 KiB LBA 42,955,520 (512-byte sector 343,644,160).
The split leaves `160,507,707,392` bytes (149.484 GiB) for Android `userdata`;
at the current F2FS usage it fits without freeing extra space before the
split. After a bootloader unlock, `userdata` is erased anyway.

The original scripts carried absolute LBAs from the 512 GB unit
(`kPadDataLast = 123785983`, `sda15 start = 361142272`, `total = 123786240`).
A 256 GB disk has fewer sectors, so the geometry is now derived from the
unit's own GPT:

* `package/DirectUfsData.inc`: `kPadMinDataBlocks = 13631488` (52 GiB);
  `kPadDataLast = 0` disables the fixed end check while the reviewed GPT is
  still parsed and the chained-start invariant is still enforced.
* `scripts/prepare_pad_ufs_gpt.py` gained `--generate-plan`: it reads the live
  GPT in recovery, trims `userdata` to 1 MiB alignment, adds the three macOS
  entries with the sizes above, recomputes both CRCs and re-validates the
  result with the project's own `GPT` class. `--stage-recovery` replays that
  reviewed plan, and copies `gpt-layout.json` next to `plan.json` so the
  installer and the Boot updater read one record.
* The same formula was checked against the known 512 GB unit: with 300 GiB it
  reproduces `unixnu-boot` start `361142272` (512-byte units) and
  `unixnu-data` end `123785983` exactly.
* `board.toml [userdata]` keeps only a 256 GB-class capacity bound for the Root
  image builder; the real value comes from `--generate-plan`.
* Build artifacts moved to `out/ufs-70g/` (`unixnu-data.apfs`, `unixnu-boot.fat`,
  `install.json`, `boot-update.json`, `split/reviewed/`). The author's
  `evidence/ufs-100g-plan.json` is historical and is never regenerated.

## Device identity

Normal app-context property reads show empty `ro.serialno` and
`ro.boot.serialno`, so device-side guards use `ro.product.model` plus
`ro.product.device` (and geometry/recovery pins), not serial pins. Root can
read serial `3cfa0562` (see above), but that is not available to the ordinary
app-context commands used by these guards.

* `device.json`: `label = OPD2403`, `product_device = OP5DAAL1`,
  `accepted_models = ["OPD2404"]`, empty `adb_serial` / `fastboot_serial`
  bindings.
* `scripts/pad_device_identity.py`: `local_serial()` falls back to the single
  authorized ADB device when `device.json` is unbound, `accepted_models()`
  returns both SKU names.
* `patches/host/opd2404-dual-sys.patch`: upstream `partition.identity()` no
  longer aborts when recovery reports no hardware serial. The reviewed plan is
  still bound by the pinned OrangeFox build and binary, the exact disk size, the
  byte-identical live GPT and the F2FS probe; the generated `twrp.sh` accepts an
  empty binding or a matching serial and still rejects a non-empty mismatch.
* `scripts/install_pad_ufs.py`, `scripts/pad_remote_boot.{py,sh}`,
  `scripts/read_pad_boot_trace.py`, `scripts/pad_porting_survey.py`: model/device
  guards replace the serial pins; the boot geometry checks relative sizes and
  chained starts from the unit's GPT instead of the absolute `361142272`.
* `scripts/pad_remote_boot.py`: the wireless-debugging service is discovered with
  `adb mdns services` instead of the author's fixed `adb-e04f9d16-hvxyF5` mDNS
  name.
* `board.toml`: ADT `model`, `target-sub-type`, `product-name`,
  `product-description` and `unique-model` describe OPD2403 / OP5DAAL1. The
  kernel-side `compatible = "oneplus,opd2404"` and the `caihong` board name are
  unchanged because the DTS and the platform drivers match on them.

## Still tied to the original unit

These are records, not build inputs, and stay as captured:

* `evidence/*` (including `ufs-100g-plan.json`, `direct-ufs-*`, captures that
  pin serial `e04f9d16`).
* Analysis scripts that validate those records (`desktop_phases.py`,
  `observe_pad_dhcp.py`, `run_pad_connected_imports.py`,
  `run_pad_associated_tiles.py`, `build_pad_bluetooth.py`,
  `prepare_pad_a750_{gmu,inputs}.py`, `prepare_pad_touch_inputs.py`,
  `stage_pad_iris_firmware.py`). They only run against captures from the
  original tablet; a fresh capture on this unit needs its own records.
* `scripts/pad_adt_identity.py` derives `IOPlatformSerialNumber` as
  `OPD` + the 8-hex hardware serial and refuses to invent one. On this SKU
  `adb_serial` must be filled in by hand (the root-visible hardware serial is
  `3cfa0562`) before the ADT serial is injected.
* `scripts/inspect_pad_ufs_userdata.py` still reads `evidence/ufs-100g-plan.json`
  (the author's `android_userdata` record, including their `resize.f2fs`
  digest). The equivalent check for this unit is
  `scripts/install_pad_ufs.py <plan> --verify-only`, which probes the same F2FS
  geometry with the reviewed helper.
* `scripts/build_pad_firmware_probe.py` only *names*
  `evidence/ufs-100g-plan.json` in its report; it does not read it.

`scripts/pad_remote_boot.sh` now pins the live stock `recovery_a` image digest
`b33d52133b5bb388cbc088be410dfaf8f3945345f40ce06cc0512d873264358f` (was the
original unit's `329fe0…46ee66`). The restore path still verifies the image
against this pin before writing.

## Before running the recovery plan

1. Populate `sources/UniXNU` with the upstream checkout. The scripts import
   `scripts/dual_sys/{gpt,partition}.py` from there and
   `patches/host/opd2404-dual-sys.patch` must be applied (it adds the
   `recovery_version`/`recovery_script` hooks used here).
2. Build the F2FS helper as aarch64 into
   `out/ufs-70g/recovery/f2fs-shrink` from
   `sources/UniXNU/scripts/dual_sys/f2fs-shrink.c`, with the board's
   `-DF2FS_ALLOW_FSCK_VERSION_TIMESTAMP` flag from the same patch.
   `--stage-recovery` refuses a missing or wrong-architecture helper.
3. Unlock the bootloader. `pad_remote_boot.sh` requires
   `ro.boot.flash.locked=0` and `fastboot boot` needs it, but this unit reports
   `ro.boot.flash.locked=1`. Unlocking erases Android userdata, so decide the
   order first: unlock, re-provision Android, then apply the split; the macOS
   split itself never erases `userdata`.
4. Check free space only if Android data is being preserved. At the measured
   current usage no extra space needs to be freed: F2FS has ~148G available and
   the 70 GiB split leaves 149.484 GiB of `userdata`. (After an unlock the data
   partition is empty.)
5. Flash/verify the pinned OrangeFox R12.0 build; `recovery_version()` requires
   `ro.build.fox_id = 421ba5a3-ac7a-438a-b980-8b5728095b5a` and the recovery
   binary SHA-256 `d899af60…d96cf`.
6. Recovery-context serial reporting has not been tested on this unit. The host
   patch and the generated `twrp.sh` accept either an empty recovery hardware
   serial or one matching the bindings; the transport serial used for ADB (from
   `adb devices` or `device.json`) remains the plan's `serial` field, and the
   pinned recovery build/binary, exact disk size, byte-identical GPT and F2FS
   probe still bind the unit. If recovery reports a hardware serial, set
   `adb_serial` in `device.json` to it before generating the plan.
7. Then:

```sh
python3 scripts/prepare_pad_ufs_gpt.py --generate-plan out/ufs-70g/split/reviewed
python3 scripts/prepare_pad_ufs_gpt.py --stage-recovery out/ufs-70g/plan
python3 scripts/install_pad_ufs.py out/ufs-70g/plan --verify-only
```
