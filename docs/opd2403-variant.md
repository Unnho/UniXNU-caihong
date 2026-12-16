# 12 GB / 256 GB variant (OPD2403)

This workspace was ported on a 16 GB / 512 GB unit (`OPD2404`, serial `e04f9d16`,
300 GiB macOS layout). The changes below retarget it for the other `caihong`
SKU without touching any verified behaviour of the original board: same SoC,
same UFS host, same display, same kernel.

Facts read from the target tablet (no root required):

| property | value |
| --- | --- |
| `ro.product.model` | `OPD2403` |
| `ro.product.device` | `OP5DAAL1` |
| `ro.product.name` | `OPD2403IN` |
| `ro.soc.model` | `SM8650` |
| `ro.board.platform` | `pineapple` |
| `MemTotal` | 11,808,480 kB |
| `/data` (F2FS) | 57,536,271 × 4096 B ≈ 219.5 GiB |
| `ro.serialno`, `ro.boot.serialno` | empty |

## Memory (12 GB)

The 16 GB board and the 12 GB variant differ only in the last high DRAM bank
(`PadRam12`, reported to the ADT as `owned_memory_size`). The high banks start
at `0x880000000`, and `PadRam12` begins at `0xA00000000`: it is `0x200000000`
(8 GiB) on 16 GB, so the high window ends at `0xC00000000`, and `0x100000000`
(4 GiB) when `PAD_RAM_12G` is set, so the 12 GB variant ends the window 4 GiB
earlier at `0xB00000000`:

* `MemoryMapLib.c`: `PadRam12` is `0x100000000` bytes when `PAD_RAM_12G` is set.
* `caihong.dsc`: `DEFINE PAD_RAM_12G = 1` (so the same tree still builds the
  16 GB map with `PAD_RAM_12G = 0`).
* `dts/opd2404.dts`: `memory@a00000000` is `<0xa 0x0 0x1 0x0>`.
* `board.toml`: `owned_memory_size = "0x100000000"` is this last bank only,
  `"kern.maxvnodes" = 161887` (`0x2745FC000 / 64 KiB + 1024`), and
  `vm_compression_limit = 262144` (4 GiB compressor reservation at 16 KiB pages).

Descriptor arithmetic (from `MemoryMapLib.c`, 12 GB build):

| region | bytes | size |
| --- | --- | --- |
| lower banks `PadRam00`–`PadRam08` | `0xA020000` | 160.125 MiB |
| high banks `PadRam09`–`PadRam12` | `0x275600000` | 9.834 GiB |
| sum of usable `PadRam*` descriptors | `0x27F620000` | 9.990 GiB |

For 16 GB (`PAD_RAM_12G = 0`) the high banks sum to `0x375600000` (13.834 GiB)
and the descriptor total is `0x37F620000` (13.990 GiB). The `maxvnodes` input
follows the upstream convention of excluding the `0x1004000` high prefix from
the high-bank sum: `0x2745FC000 = 0x275600000 - 0x1004000` (the upstream 16 GB
value `0x3745FC000` is `0x375600000 - 0x1004000` and gives 227423 by the same
formula). It is the vnode sizing input, not total usable RAM.
`scripts/build_pad_storage_payload.py` checks the DT high-window span as
`high_end - 0x880000000 == owned_memory_size + 0x180000000` (the 6 GiB from
`0x880000000` to `0xA00000000` plus the last bank, i.e. `0x280000000` for
12 GB) instead of the old hard-coded `0x380000000`.

The Android kernel on this 12 GB unit reports `MemTotal = 11,808,480 kB =
12,091,883,520 bytes` (11.26 GiB). That is larger than the 12 GB descriptor
total because Android's `MemTotal` uses different reservation/accounting; it is
not the UEFI `PadRam*` sum.

## Storage (70 GiB instead of 300 GiB)

Measured Android userdata is ~219 GiB, so a 70 GiB macOS window still leaves
~149 GiB for Android:

| partition | size | GPT entry |
| --- | --- | --- |
| `unixnu-boot` (FAT) | 1 GiB | 15 |
| `unixnu-root` (verified root) | 17 GiB | 16 |
| `unixnu-data` (APFS) | 52 GiB | 17 |
| `userdata` (shrunk) | remainder | 14 |

The original scripts carried absolute LBAs from the 512 GB unit
(`kPadDataLast = 123785983`, `sda15 start = 361142272`, `total = 123786240`).
A 256 GB disk has fewer sectors, and its exact size cannot be read without
root, recovery or ADB, so the geometry is now derived from the unit's own GPT:

* `package/DirectUfsData.inc`: `kPadMinDataBlocks = 13631488` (52 GiB);
  `kPadDataLast = 0` disables the fixed end check while the reviewed GPT is
  still parsed and the chained-start invariant is still enforced.
* `scripts/prepare_pad_ufs_gpt.py` gained `--generate-plan`: it reads the live
  GPT in recovery, shrinks `userdata` to 1 MiB alignment, adds the three macOS
  entries with the sizes above, recomputes both CRCs and re-validates the result
  with the project's own `GPT` class. `--stage-recovery` replays that reviewed
  plan, and it copies `gpt-layout.json` next to `plan.json` so the installer and
  the Boot updater read one record.
* The same formula was checked against the known 512 GB unit: with 300 GiB it
  reproduces `unixnu-boot` start `361142272` (512-byte units) and
  `unixnu-data` end `123785983` exactly.
* `board.toml [userdata]` keeps only a 256 GB-class capacity bound for the Root
  image builder; the real value comes from `--generate-plan`.
* Build artifacts moved to `out/ufs-70g/` (`unixnu-data.apfs`, `unixnu-boot.fat`,
  `install.json`, `boot-update.json`, `split/reviewed/`). The author's
  `evidence/ufs-100g-plan.json` is historical and is never regenerated.

## Device identity

This SKU publishes no readable serial, so device-side guards use
`ro.product.model:ro.product.device`:

* `device.json`: `label = OPD2403`, `product_device = OP5DAAL1`,
  `accepted_models = ["OPD2404"]`, empty serial bindings.
* `scripts/pad_device_identity.py`: `local_serial()` falls back to the single
  authorized ADB device when `device.json` is unbound, `accepted_models()`
  returns both SKU names.
* `patches/host/opd2404-dual-sys.patch`: upstream `partition.identity()` no
  longer aborts when recovery reports no hardware serial. The reviewed plan is
  still bound by the pinned OrangeFox build and binary, the exact disk size, the
  byte-identical live GPT and the F2FS probe; `twrp.sh` accepts the same empty
  binding and still rejects a non-empty mismatch.
* `scripts/install_pad_ufs.py`, `scripts/pad_remote_boot.{py,sh}`,
  `scripts/read_pad_boot_trace.py`, `scripts/pad_porting_survey.py`: model/device
  guards replace the serial pins; the boot geometry check became
  `boot + 1 GiB = root`, `root + 17 GiB = data`, `data = 52 GiB` instead of the
  absolute `361142272`.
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
* `scripts/pad_remote_boot.sh` saves and restores the stock `recovery_a` image
  and checks it against SHA-256 `329fe0…46ee66`. It reads that digest from the
  image the first time it runs (`verified stock.new "$stock"`), so a different
  firmware build fails closed with `SHA-256 mismatch` instead of skipping the
  restore; recapture the digest only after verifying the 100 MiB
  `sde28`/LBA-`3003440` recovery partition from this unit.
* Analysis scripts that validate those records (`desktop_phases.py`,
  `observe_pad_dhcp.py`, `run_pad_connected_imports.py`,
  `run_pad_associated_tiles.py`, `build_pad_bluetooth.py`,
  `prepare_pad_a750_{gmu,inputs}.py`, `prepare_pad_touch_inputs.py`,
  `stage_pad_iris_firmware.py`). They only run against captures from the
  original tablet; a fresh capture on this unit needs its own records.
* `scripts/pad_adt_identity.py` derives `IOPlatformSerialNumber` as
  `OPD` + the 8-hex hardware serial and refuses to invent one. On this SKU
  `adb_serial` must be filled in by hand (e.g. from `fastboot getvar serialno`)
  before the ADT serial is injected.
* `scripts/inspect_pad_ufs_userdata.py` still reads `evidence/ufs-100g-plan.json`
  (the author's `android_userdata` record, including their `resize.f2fs`
  digest). The equivalent check for this unit is
  `scripts/install_pad_ufs.py <plan> --verify-only`, which probes the same F2FS
  geometry with the reviewed helper.
* `scripts/build_pad_firmware_probe.py` only *names*
  `evidence/ufs-100g-plan.json` in its report; it does not read it.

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
   order first: unlock, re-provision Android, then free space (step 4); the
   macOS split itself never erases `userdata`.
4. Free 20–30 GB on the tablet: the split leaves ~149 GiB of Android userdata
   and ~152 GB is currently in use. (After an unlock the data partition is
   empty, so this step is only needed when Android data is preserved.)
5. Flash/verify the pinned OrangeFox R12.0 build; `recovery_version()` requires
   `ro.build.fox_id = 421ba5a3-ac7a-438a-b980-8b5728095b5a` and the recovery
   binary SHA-256 `d899af60…d96cf`.
6. In recovery, `getprop ro.serialno` is expected to be empty on this SKU. The
   host patch and the board `twrp.sh` accept that empty binding; the transport
   serial used for ADB (from `adb devices` or `device.json`) remains the plan's
   `serial` field, and the recovery build hash plus the byte-identical GPT still
   bind the unit. If recovery *does* report a serial, set `adb_serial` in
   `device.json` to it before generating the plan.
7. Then:

```sh
python3 scripts/prepare_pad_ufs_gpt.py --generate-plan out/ufs-70g/split/reviewed
python3 scripts/prepare_pad_ufs_gpt.py --stage-recovery out/ufs-70g/plan
python3 scripts/install_pad_ufs.py out/ufs-70g/plan --verify-only
```
