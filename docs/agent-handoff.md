# Agent handoff — OPD2403 / OP5DAAL1 (12 GB / 256 GB) UniXNU-Caihong fork

This is the operational handoff for the next agent continuing the `Unnho/UniXNU-caihong` fork for the 12 GB / 256 GB OnePlus Pad 2 target identified as **OPD2403 / OP5DAAL1** (SM8650, `pineapple`). It is written for a headless session with the user physically present and able to boot the tablet into Android, Fastboot, or recovery as needed.

The authoritative board notes are [`docs/opd2403-variant.md`](opd2403-variant.md). This document adds the repository state, missing-input inventory, end-to-end build and headless-device workflow, and pitfalls that are not all repeated there.

> **Accuracy rule:** distinguish what was measured on this tablet, what was implemented and compiled, what was only observed on the historical 16 GB unit, and what is still unverified. Do not turn a compile result or a script check into a claim that the target hardware booted. In particular, the OrangeFox recovery flow and recovery-context serial reporting are still **untested on this unit**.

---

## 1. Current repository state

- Repository: `https://github.com/Unnho/UniXNU-caihong.git` (`origin`)
- Historical upstream remote: `https://github.com/breezeczz/UniXNU-caihong.git` (`upstream`)
- Branch: `main`
- Current HEAD: `98935dc046a1d6e267de6873be0fec95de483337`
  — `fix(opd2403): match live high DRAM banks, vnode sizing and recovery pin`
- Tree status at handoff: clean; `main` is 22 commits ahead of `upstream/main` (`b8519d5`).
- The latest fork commits add the OPD2403 identity, live 70 GiB GPT planning, resumable recovery stage, 52 GiB Data size, relative boot geometry, updated `Recovery_a` digest, and the live 12 GB high-bank/vnode sizing fix.
- Next build number policy: **the next staged server/build MUST be `v424`** (see `AGENTS.md`). Do not create a parallel numbering series.
- Git policy: do not commit or push unless the user explicitly requests it. This handoff document was published to `origin/main` under explicit authorization; that does not authorize future commits or pushes.
- GPU acceptance gate: do **not** run the on-device acceptance checklist automatically. It is triggered only by an explicit user instruction to run acceptance tests for changes affecting `drivers/PadNativeMetal/`, `package/PadA750*`, `package/PadDpu*`, or GPU/display/memory-coherence paths.
- **Legacy wording in `AGENTS.md`:** the file still contains OPD2404/`e04f9d16` identity text from the original unit. Its build/git/acceptance rules apply, but the authoritative target identity for this unit is `OPD2403` / `OP5DAAL1` (`device.json`, `board.toml`, `docs/opd2403-variant.md`); do not let the legacy identity override it.

### What exists in this workspace right now

The Android-side workspace has the Git checkout only. The following ignored/local inputs are **absent** at handoff:

- `sources/` (no `UniXNU`, `llvm-pad`, `UniXNU-sheng`, `UniXNU-sm8550-common`, `uefi-caihong`, `xnu-git`, `ShengUfs`, or `llvm-pad` checkout)
- `evidence/`
- `out/`
- `.cache/` (no toolchain, runtime tools, Linux Metal SDK/Mesa cache, or firmware build cache)
- `local.toml`

Tool availability in the current Android app sandbox:

- `git`, `python3`, and `gh` are present.
- `adb` and `fastboot` are **not** installed/present.
- `su` works; `rish`/Shizuku is not usable as a substitute for host ADB/Fastboot.
- The repo has no Apple system images, XNU source tree, vendor firmware binaries, SDKs, keys, or historical device captures.

Consequently, the build scripts, package/install scripts, and evidence generators **cannot run end-to-end in this workspace as handed over**. Restoring the missing inputs on a proper Linux host with Android platform tools (`adb`, `fastboot`) is a prerequisite; do not fabricate evidence JSON or pretend a build ran. `gh` authentication is available for fetching authorized sources, but never print or persist tokens.

---

## 2. Non-negotiable operating rules

1. **Confirm you are talking to the right tablet.** The target is model `OPD2403`, product device `OP5DAAL1`, SoC `SM8650`, platform `pineapple`. Normal app-context `adb shell` reports an empty serial; do not expect `ro.serialno` to be non-empty in ordinary app-context shells. Root reads show hardware serial `3cfa0562`.
2. **Never fall back to another connected device.** If the tablet disappears, stop. Never use `e04f9d16`, `ea5d37f8`, `XIGUADBG001`, or any other tablet/phone from the historical notes or another workspace. `next build` work is directed only at this tablet.
3. **No lease workflow is required.** The user previously superseded the lease/queue workflow ("don't use the device lock; operate the device directly"). Work directly with the bound unit.
4. **Bootloader state — verify before any write or temporary Fastboot boot.** The user states the target is already bootloader-unlocked. However, the last live probe on this SKU reported `ro.boot.flash.locked=1`; treat the property as stale/unreliable and verify the real lock state with Fastboot (`fastboot getvar unlocked`, and/or `fastboot oem device-info`) before writing anything or invoking `fastboot boot`. Do not silently bypass a failing lock guard; resolve the discrepancy first. Unlocking wipes Android userdata, so know whether the unit is truly unlocked before planning data preservation.
5. **Only required device operations are authorized as part of this continuation.** Read-only probes are safe. Flashing, formatting, repartitioning, or destructive writes must be intentional steps of the requested bring-up, not exploratory commands. Never run broad acceptance suites unless explicitly asked.
6. **Respect the recovery trust boundary.** The split/install flow is gated on the pinned OrangeFox build, recovery binary digest, byte-identical live GPT, exact disk geometry, and F2FS probe. Do not edit those pins to "make it pass"; diagnose first.
7. **Keep board-specific changes board-specific.** `package/` and `drivers/PadNativeMetal/` changes belong in this fork; shared upstream sources and toolchain base (`/opt/unixnu-linux`) must not be modified as a shortcut.

---

## 3. Target hardware and live measurement summary

### 3.1 Identity

| Property / source | Value |
| --- | --- |
| `ro.product.model` | `OPD2403` |
| `ro.product.device` | `OP5DAAL1` |
| `ro.product.name` | `OPD2403IN` |
| `ro.soc.model` | `SM8650` |
| `ro.board.platform` | `pineapple` |
| App-context `ro.serialno` / `ro.boot.serialno` | empty |
| Root-visible `ro.serialno` / `ro.boot.serialno` | `3cfa0562` |
| Root-visible `persist.adb.wifi.guid` | `adb-3cfa0562-uQR5f2` |
| Bootconfig | `oplusboot.serialno=3cfa0562`, `oplusboot.prjname=23978`, `device_info.ddr_info=1\|9\|0\|5\|12` |

`device.json` currently has:

- `label = "OPD2403"`
- `product_device = "OP5DAAL1"`
- `accepted_models = ["OPD2404"]`
- `adb_serial = ""`, `fastboot_serial = ""`
- `reserved_cdc_serial = "UNIXNUPADDBG001"`
- `excluded_serials = ["ea5d37f8", "XIGUADBG001"]`

Important consequences:

- Runtime board guards in `pad_remote_boot.py`, `pad_remote_boot.sh`, `install_pad_ufs.py`, and `prepare_pad_ufs_gpt.py` check `ro.product.model:ro.product.device = OPD2403:OP5DAAL1`, not the serial, because app-context serial is empty.
- `scripts/pad_device_identity.py::local_serial()` falls back to the single authorized ADB device only if `device.json` has no serial. That fallback fails if more than one ADB device is connected; in that case bind `adb_serial` explicitly.
- Several builders/capture scripts expect a non-empty `device.json` `adb_serial` and historical captures pin `e04f9d16`. Before using or regenerating such records, set the serial field to this unit's actual transport/hardware serial (verify what `adb devices` or `fastboot getvar serialno` reports; root hardware serial is `3cfa0562`, which would make `pad_adt_identity.py` derive an Apple-style `OPD3CFA0562` identifier). Do not leave old `e04f9d16` values in newly generated target records.
- `accepted_models` is only the compatibility list; `label` supplies `OPD2403`. Historical analysis scripts that hardcode `OPD2404` / `e04f9d16` must not be pointed at fresh records blindly.

### 3.2 Memory map (12 GB SKU)

Live `/proc/device-tree/memory` has **14 entries totaling `0x2e309e000` bytes**. The four live high banks above 4 GiB are:

| Bank | Live DT range | Size |
| --- | --- | --- |
| `PadRam09` | `0x880000000..0x8af900000` | `0x02F900000` = 761 MiB |
| `PadRam10` | `0x8b0000000..0x8b7f00000` | `0x007F00000` = 127 MiB |
| `PadRam11` | `0x8c0000000..0x980000000` | `0x0C0000000` = 3072 MiB |
| `PadRam12` | `0x980000000..0xb00000000` | `0x180000000` = 6144 MiB |

Derived values that must remain consistent with the code:

- High-bank usable sum: `0x277800000` bytes = **10104 MiB** (9.867 GiB).
- Lower banks `PadRam00`–`PadRam08`: `0xA020000` = 160.125 MiB.
- Descriptor total: `0x281820000` bytes = 10264.125 MiB (10.02356 GiB).
- `MemoryMapLib.c` selects the 12 GB high banks when `PAD_RAM_12G` (set in `firmware/Platforms/OnePlus/caihongPkg/caihong.dsc`); the `#else` branch preserves the historical 16 GB layout.
- `board.toml` `"kern.maxvnodes" = 162431`, from `(0x277800000 - 0x1004000) / 0x10000 + 1024`; high-bank sizing input is `0x2767FC000`.
- `board.toml` `owned_memory_size = "0x100000000"` (4 GiB) is the **DarwinBoot chosen-window/span input**, not the size of the last physical bank. The high-bank span check is `high_end - first_high_start == owned_memory_size + 0x180000000 == 0x280000000`; live values `0xB00000000 - 0x880000000` satisfy it.
- `dts/opd2404.dts` `memory@a00000000` is the 4 GiB primary contiguous DarwinBoot window (`0xA00000000..0xB00000000`), not the whole last bank.
- Android's `MemTotal` (`11,808,480 kB = 12,091,883,520 B`) uses different reservation/accounting and is **not** the UEFI `PadRam*` descriptor total. Do not "correct" the descriptor math to match Android.
- `vm_compression_limit = 262144` reserves 4 GiB of compressor VA at 16 KiB pages.

These values correspond to current HEAD `98935dc`; older fork commits had stale high-bank values (high sum `0x275600000`, vnode limit `161887`). Do not reintroduce them.

### 3.3 Storage, F2FS, and recovery pins

- `MemTotal` aside, the live data partition is F2FS with 57,536,271 × 4096-byte blocks (~219.48 GiB); at probe time free blocks were 38,745,564 (~147.8 GiB) and available blocks 38,712,796 (~147.68 GiB). `df -h /data` reported 219G size, 72G used, 148G available (33% used).
- `/dev/block/sda` = `251,108,786,176` bytes (233.863 GiB), 61,305,856 × 4096-byte sectors. Live GPT: primary at LBA 0 with entries at LBA 2, `first=6`, last usable LBA `61305850`, backup header at `61305855`; live `userdata` is index 14 at 4 KiB LBA `3,769,068..61,305,850`.
- Stock `recovery_a` resolves to `/dev/block/sde28`:
  - start (512-byte sector) `3003440`
  - size `104,857,600` bytes (100 MiB)
  - SHA-256 `b33d52133b5bb388cbc088be410dfaf8f3945345f40ce06cc0512d873264358f`
- `misc` is `/dev/block/sda3`, 1 MiB (as checked by `pad_remote_boot.sh`).

The **70 GiB layout** derived by `scripts/prepare_pad_ufs_gpt.py --generate-plan` trims `userdata` end to 1 MiB alignment (`61,305,599`, leaving a 251-sector / 1,028,096-byte tail gap) and places three partitions at the tail:

| Partition | 4 KiB LBA range | Size | GPT index |
| --- | --- | --- | --- |
| `userdata` (shrunk) | `3,769,068..42,955,519` | 149.484 GiB | 14 |
| `unixnu-boot` (FAT) | `42,955,520..43,217,663` | 1 GiB | 15 |
| `unixnu-root` (verified root) | `43,217,664..47,674,111` | 17 GiB | 16 |
| `unixnu-data` (APFS) | `47,674,112..61,305,599` | 52 GiB | 17 |

`unixnu-boot` starts at 512-byte sector `343,644,160`. The split leaves `160,507,707,392` bytes (149.484 GiB) for Android `userdata`; current usage fits without freeing extra space.

Pinned OrangeFox R12.0 recovery requirement (enforced by `recovery_guard()` in `prepare_pad_ufs_gpt.py`):

- `ro.bootmode=recovery`
- `ro.boot.slot_suffix=_a`
- `init.svc.recovery=running`
- `ro.orangefox.boot=1`
- `ro.build.fox_id=421ba5a3-ac7a-438a-b980-8b5728095b5a`
- `ro.orangefox.release.version=R12.0`
- `twrp.all.users.decrypted=true`
- `/system/bin/recovery` SHA-256 = `d899af60cd2c0b3ae660f200dc1e86c366aec9ad8da457ccffa9f0b4dedd96cf`
- kernel exposes `f2fs_ioc_resize_fs` in `/proc/kallsyms` (for online shrink)

The fork does **not** include the OrangeFox image or the 100 MiB remote launcher. They must be supplied from the appropriate pinned/verified artifacts; never substitute a different recovery or launcher and call it verified.

### 3.4 Historical 16 GB / 512 GB unit records — do not reuse as target facts

The following docs are **historical** records from the original OPD2404 / `e04f9d16` 16 GB unit and are explicitly marked as such at their tops:

- `docs/usb-and-device-debugging.md` — historical serial `e04f9d16`, stock recovery digest `329fe065…`, 300 GiB layout, old SSH/LAN details (192.168.2.x).
- `docs/wireless-debugging.md` — historical mDNS service `adb-e04f9d16-hvxyF5`, serial `e04f9d16`, old launcher digest, old 300 GiB layout and IPs.
- Historical `evidence/ufs-100g-plan.json` and captures under `out/first-device-boot/…` or `out/power-caihong/…` (if restored from elsewhere) belong to OPD2404 and are **not build inputs for the target variant**.
- The old launcher `out/remote-boot/launcher-v2.img` (100 MiB, historical SHA-256 `d289a2c4…d58830e`) is a historical artifact; wireless launch still requires a properly built/verified 100 MiB launcher at that path, but do not assume the old file is present or valid for this unit.
- `usage` in `docs/usb-and-device-debugging.md` and `docs/wireless-debugging.md` still shows OPD2404 pins; only use those docs for general tool strategy, not literal serials/commands.

---

## 4. Repository structure and where behavior lives

| Path | Purpose / notes |
| --- | --- |
| `board.toml` | Format-2 board configuration: OPD2403/OP5DAAL1 ADT identity, 16 KiB page size, SM8650/`sm8550` feeds, kernel config/patch series, direct-UFS payload, 4 GiB owned window, `kern.maxvnodes=162431`, package layout, `data_gib=32` for the runtime profile. |
| `porting.toml` | Structured porting record and capability/evidence entries; contains historical OPD2404 evidence references, so treat status text as project history, not fresh target verification. |
| `feeds.toml` | sm8550 SoC shared hardware feed pinned to `23b2049fcd9e30356161def84231334fb55ecca9`. |
| `device.json` | Bound device identity and runtime serial fields (`adb_serial`, `fastboot_serial` currently empty). |
| `local.toml.example` | Template for host-only local paths (`ShengUfs`, `UniXNU-sm8550-common`, `xnu-git`). Copy to ignored `local.toml` and point at local checkouts; never commit `local.toml`. |
| `configs/` | `opd2404_macos_defconfig`, `opd2404_storage_macos.config`; kernel storage/direct-UFS flags. |
| `dts/opd2404.dts` | Board device tree; low memory plus 4 GiB high window. |
| `firmware/` | Project Mu / UEFI `caihongPkg`, `MemoryMapLib.c` (`PAD_RAM_12G` live banks), DSC/INF, DarwinBoot and UFS/display patches under `firmware/patches/`. |
| `package/` | Board kernel/kext-side drivers: UFS/Sheng storage, direct-UFS Data provider (`DirectUfsData.inc`), DPU/display, CPU DVFS (`PadCpuFreq.cpp`), A750 GPU, Wi-Fi/Bluetooth, audio, thermal, touch, coverd, etc. |
| `package/DirectUfsData.inc` | `kPadBootBlocks=262144` (1 GiB), `kPadRootBlocks=4456448` (17 GiB), `kPadMinDataBlocks=13631488` (52 GiB), `kPadDataLast=0` (accept reviewed GPT end). |
| `patches/` | Board XNU patches (`patches/xnu/` plus `edge-series`), host build patch `patches/host/opd2404-dual-sys.patch`, Mesa/Turnip, Wi-Fi, Bluetooth, Iris33, Adreno patches. |
| `drivers/PadNativeMetal/` | Route-3 zero-Vulkan Adreno 750 Metal front end: `air-to-nir`, `pm4-a740`, `metal-plan`, `backend-xnu-adreno`, `native-metal-v2-ffi`, `NativeAdrenoMetalV2.mm`. Mesa compiler static-library pin in manifests/README is `85fda3b36405bcaea8bffc64aa4f2651dc90770d`. |
| `drivers/PadAudioHal/` | CoreAudio HAL plugin source (`OPD2404Audio.driver`). |
| `scripts/` | Builders, staging/packaging, GPT planning, image installation, remote boot, capture and diagnostics. Key scripts listed below. |
| `toolchain/` | Isolated LLVM/arm64e compiler recipe (`build.py`), `llvm-pad.patch`, wrapper, Linux ldid/SDK boot tool preparation. |
| `tools/` | Small host/device inspection utilities and tests. |
| `docs/` | Target variant notes plus historical USB/wireless/GPU/display notes; `gpu-acceptance-criteria.md` is the explicit-request-only acceptance checklist. |

### Key scripts

- Build/runtime/kernel:
  - `scripts/build_pad_storage_kernel.py` — builds linked 16 KiB XNU kernel with board flags. `--direct-ufs`, `--edge-scheduler`, `--gop-display`, `--a750-graphics`, `--wifi-stack`, `--bluetooth`, `--iris33`, etc. Emits `evidence/direct-ufs-kernel-build.json` or `evidence/direct-ufs-edge-kernel-build.json`. Requires `--direct-ufs` for `--gop-display`, Wi-Fi stack, GMU/DMA paths, etc.
  - `scripts/build_pad_storage_runtime.py` — `--direct-ufs` prepares the profile trust bundle runtime without a Data ramdisk; writes runtime files under the storage work tree.
  - `scripts/build_pad_storage_payload.py` — `--direct-ufs` builds the direct-UFS payload and boot FAT; emits `evidence/direct-ufs-payload-build.json` (or checkpoint variant). Requires the linked `direct-ufs-kernel-build.json`, `hardware.json`, `out/ufs-70g/unixnu-data.apfs.json` (exact 52 GiB), root-policy build, etc.
  - `scripts/build_pad_native_metal_r3.py` — builds and audits/signs `NativeAdrenoMetal.bundle` into `out/gpu-a750-inputs/linux-native-metal-r3` with `plugin-build.json`.
  - `scripts/stage_pad_dualmode.py` — stages a new boot FAT/build from a verified parent plus new kernel, GPU bundle, coverd/audio addon; emits `payload-build.json` and `boot.fat` (1 GiB).
- Images/policies/seed:
  - `scripts/prepare_pad_images.py` — prepare unchanged profile root images (`OS`, `SystemOS`, `App`) and record `evidence/macos-root-images.json`.
  - `scripts/make_pad_root_policies.py` — builds verified root trust policies and `evidence/root-policy-build.json`; requires pinned kit revision `974f043d0c71ba2e60331483a41c6c6d35274ee3` and owner keys under the host tree.
  - `scripts/build_pad_userdata.py` — creates the root-window userdata image and records `evidence/userdata-image-build.json`.
  - `scripts/make_pad_data_linux.py` — formats the APFS Data seed; for direct UFS use `--raw-apfs --gib 52` (see pitfall below). Writes `out/ufs-70g/unixnu-data.apfs` and `.json`.
- Device-side install/recovery:
  - `scripts/prepare_pad_ufs_gpt.py` — `--generate-plan`, `--stage-recovery`, `--continue-after-resize`.
  - `scripts/install_pad_ufs.py` — `--verify-only`, full image install (Root/Data/Boot), `--update-boot [--boot-build …]`.
  - `scripts/pad_remote_boot.py` + `pad_remote_boot.sh` — USB/wireless boot launch, `--update-only`, `--usb-resident`, `--setup-wireless`, `--restore`.
  - `scripts/read_pad_boot_trace.py` — reads the Boot partition tail trace via relative geometry (portable to this SKU).
  - `scripts/pad_device_identity.py` — device binding/identity helpers.
- Auxiliary host tools:
  - `scripts/build_pad_coverd.py`, `build_pad_audio_hal.py`, `build_pad_armcpu.py`, `build_pad_display.py`, `build_pad_entry.py`, `build_pad_firmware_probe.py`, etc. Most require existing `.cache/pad-metal-linux`, Apple SDK/caches, pinned firmware captures, or a configured kernel tree.

---

## 5. Host prerequisites and missing-input manifest

### 5.1 Required source pins

| Component | Revision / source | How used |
| --- | --- | --- |
| UniXNU upstream | `429d337ca53c8f88759710c4daf35bd6ff502f5f` (`https://github.com/UniXNU/UniXNU`) into `sources/UniXNU` | Imported by kernel/payload/root-policy/dual-sys scripts; must also apply `patches/host/opd2404-dual-sys.patch`. |
| XNU source | `ac9718fb1af618d5ce8678d0dc6e8a58f252216f` into `sources/xnu-git` (referenced as `xnu`) | Kernel build source material. |
| Mu-Silicium firmware | `fb4efb37b4ac289ce83ad94c7acb73defb87955c` into isolated `sources/uefi-caihong`; pass via `UNIXNU_UEFI` | Firmware build; `prepare_pad_firmware.py` hard-checks revision and path. |
| sm8550 shared SoC feed | `23b2049fcd9e30356161def84231334fb55ecca9` into `sources/UniXNU-sm8550-common` | SoC feed from `feeds.toml`. |
| UniXNU-sheng | layout expects `sources/UniXNU-sheng` (module source for audio/HAL/GPR, etc.); pin as required by upstream lock/profile | Audio/sheng helpers and some build scripts. |
| ShengUfs | `sources/ShengUfs` per `local.toml.example` | Storage/driver component. |
| Root-policy kit | revision `974f043d0c71ba2e60331483a41c6c6d35274ee3` | Checked by `make_pad_root_policies.py`. |
| LLVM for pad toolchain | `58c46bae21181fb4240cf964461bea738d96d50e` | Patched by `toolchain/llvm-pad.patch`; built by `toolchain/build.py`. |
| Mesa compiler reference | `85fda3b36405bcaea8bffc64aa4f2651dc90770d` | Required by Route-3 native Metal compiler static archives; check `drivers/PadNativeMetal` README/manifest. |

`feeds.toml` is the source definition; upstream fetch tooling may also write `unixnu.lock` (not present in this checkout). Follow upstream UniXNU fetch/defconfig instructions as needed, but do not replace the explicit pins above.

### 5.2 Host toolchain setup

Base requirement for rebuilding the isolated compiler (per `toolchain/README.md` and `toolchain/build.py`):

- Linux host, Python 3, Git, CMake/Ninja, clang-21/clang++-21, lld, and an existing UniXNU Linux support tree at `/opt/unixnu-linux` (or pass `--base-toolchain <path>`).
- `toolchain/build.py` hardcodes `/usr/bin/clang-21` and `/usr/bin/clang++-21` as the compilers for the isolated LLVM build. `scripts/make_pad_root_policies.py` also hardcodes `/usr/bin/clang-21` for its host signer adapter, so provide it at that path (or adjust the host invocation deliberately).
- The base tree must contain `CommandLineTools/usr/bin/clang` and `CommandLineTools/SDKs/MacOSX.sdk`.
- No LLVM/Clang test suites are built (intentionally disabled).

From repo root:

```sh
python3 toolchain/build.py --jobs 16
export UNIXNU_TOOLCHAIN="$PWD/.cache/pad-toolchain"
```

What this produces (isolated to this checkout):

- `sources/llvm-pad` — pinned LLVM checkout
- `.cache/llvm-pad-build` — build directory
- `.cache/pad-toolchain` — installed/copy prefix, wrapper `CommandLineTools/usr/bin/clang`, metadata `pad-compiler.json`

Notes:

- The script copies non-`llvm` entries from the base toolchain into the isolated prefix.
- `UNIXNU_TOOLCHAIN` must be an absolute path when invoking project builders.
- The wrapper/patcher supports restricted pointer-authentication qualifiers used by this XNU tree; unsupported static authenticated-null objects fail explicitly. Do not strip PAC/qualifiers or disable pointer authentication to make a build pass. Hardware PAC execution remains unverified by compile checks alone.

### 5.3 Prepare upstream source and host patch

Example layout (choose your host locations and reflect them in `local.toml`):

```sh
git clone https://github.com/UniXNU/UniXNU.git sources/UniXNU
git -C sources/UniXNU checkout 429d337ca53c8f88759710c4daf35bd6ff502f5f
git -C sources/UniXNU apply "$PWD/patches/host/opd2404-dual-sys.patch"
```

The host patch is required because:

- it updates `scripts/dual_sys/f2fs-shrink.c` with the `F2FS_ALLOW_FSCK_VERSION_TIMESTAMP` exception;
- it changes upstream `partition.py::identity(adb, recovery_version=None)` so recovery may report no hardware serial while the pinned recovery/GPT/disk checks still bind the unit, and adds the `recovery_version` hook used by `prepare_pad_ufs_gpt.py`.

Also create ignored `local.toml` (copy `local.toml.example`) with local checkouts as appropriate. Keep `device.json` authoritative for device identity.

### 5.4 Missing evidence inputs — recreate from this target, never copy historical captures blindly

Scripts read many JSON records under `evidence/` and artifacts under `out/`. None are present in this checkout. The important ones and their roles:

| Record / artifact | Produced or supplied by | Key checks / notes |
| --- | --- | --- |
| `evidence/linux-image-tools.json` | Host runtime preparation matching pinned `ipsw`/Linux image tool | Contains `binary_sha256` and version checked by `prepare_pad_images.py`. Must correspond to `.cache/runtime-tools/ipsw`. |
| `evidence/macos-root-images.json` | `python3 scripts/prepare_pad_images.py` | Pinned profile images `OS`, `SystemOS`, `App` and their SHA-256/volume UUIDs. Needs selected macOS IPSW cache/SDK data. |
| `evidence/root-policy-build.json` | `python3 scripts/make_pad_root_policies.py` | Requires same root images record, `sources/UniXNU`, pinned root kit, owner keys, host build tools. |
| `evidence/userdata-image-build.json` | `python3 scripts/build_pad_userdata.py` | Root-window image metadata; records `image` path, `image_bytes`, `image_sha256`, serial binding. |
| `out/ufs-70g/unixnu-data.apfs` + `.json` | `make_pad_data_linux.py <path> --raw-apfs --gib 52` | Must be exactly 52 GiB (`image_bytes == 52 << 30`), `direct_ufs_partition=true`, consistent `volume_uuid` with kernel config. |
| `evidence/hardware.json` | Captured from **this** target (CPU list, memory banks, `initial_handoff_bank`) | Payload builder checks high/low banks, CPUs, memory window span. Historical OPD2404 captures have different high banks/topology and must not be reused. |
| `evidence/direct-ufs-gop-device.json` | Device probe capture on this target; required by GOP payload/kernel | Must contain `gop_hardware_verified`, `ready_to_boot_observed`, `no_ramdisk` all true before `--gop-display` builds/stages. |
| `evidence/opd2404-ipi-inputs.json` | Device capture / board input | Payload builder checks route serial equals `device.json` `adb_serial`, supports SPI window 1008..1015, and matches unused stock FDT SPIs. Must match target binding. |
| `evidence/opd2404-native-apfs.json` | Device-verified native APFS/sealed install record | Installer reads `standard_install.boot_sha256` as required boot digest pairing. Do not fabricate; must correspond to a real verified install/restore. |
| `evidence/charger-opd2404.json` | Device/board record | USB boot path reads `installed_desktop.firmware` path and `firmware_sha256`; carrier must exist and hash-match before temporary Fastboot boot. |
| `evidence/direct-ufs-kernel-build.json` | `build_pad_storage_kernel.py --direct-ufs …` (non-edge output name) | Base linked 16 KiB kernel record consumed by installer/verifier. |
| `evidence/direct-ufs-edge-kernel-build.json` | `build_pad_storage_kernel.py --direct-ufs --edge-scheduler …` | Edge scheduler kernel record used by `stage_pad_dualmode.py --kernel-build`. |
| `evidence/direct-ufs-payload-build.json` (and checkpoint variants) | `build_pad_storage_payload.py --direct-ufs …` | Manifest of root/data/boot images and kernel SHA, bootstrap geometry (`tg0=2`, `tg1=1`, `l2_block_bytes=32 MiB`), no Android/Data ramdisk. |
| `out/power-caihong/<build>/payload-build.json`, `kernel-build.json`, `boot.fat`, `boot-update.json` | Staged build / installer | Consumed by `pad_remote_boot.py --boot-build …` and `install_pad_ufs.py --update-boot --boot-build …`. |
| `out/remote-boot/launcher-v2.img` | Verified 100 MiB recovery launcher | Required for wireless launch; size and digest checked by uploader/script. Historical digest is not a current guarantee. |
| `out/ufs-70g/recovery/f2fs-shrink` | Cross-compile helper (below) | Must be aarch64 static executable with `F2FS_ALLOW_FSCK_VERSION_TIMESTAMP`; `--stage-recovery` refuses wrong architecture/missing helper. |
| `out/ufs-70g/split/reviewed/*` | `prepare_pad_ufs_gpt.py --generate-plan out/ufs-70g/split/reviewed` | `gpt-primary.before/after`, `gpt-backup.before/after`, `gpt-layout.json`; generated from live target GPT in recovery. |
| `out/ufs-70g/plan/*` | `prepare_pad_ufs_gpt.py --stage-recovery out/ufs-70g/plan` | `plan.json`, `gpt-layout.json`, `SHA256SUMS`, recovery script bundle, etc. Installer reads it. |
| `out/ufs-70g/install.json`, `boot-update.json` | `install_pad_ufs.py`, `--update-boot` | Receipts with readback flags; installer refuses an existing `install.json`. |

Some scripts also accept/require firmware capture records (`display-oracle-source.json`, `a750-platform-inputs.json`, etc.). Those are host/device capture dependencies outside this fork; if absent, rebuild only the parts you have valid inputs for, and record what was not tested.

---

## 6. Build pipeline

The documented "mainline" flow in `README.md` assumes a verified prior build/evidence tree already exists. From this empty checkout, first restore sources, toolchain, Apple system inputs, device captures, and evidence. The steps below describe the dependency order and the commands verified against source. Do not claim a fresh-host end-to-end build has succeeded until every prerequisite and verification succeeds.

### 6.1 Environment and helper

```sh
cd /data/user/0/com.oc.ide/files/tmp/xnu/fork   # or your clone
export UNIXNU_TOOLCHAIN="$PWD/.cache/pad-toolchain"
export UNIXNU_UEFI="$PWD/sources/uefi-caihong"
# Host Android tools must be on PATH when doing device steps:
export PATH="$PATH:/path/to/android-sdk/platform-tools"
```

Set `UNIXNU_TOOLCHAIN` to the absolute path, not a relative path. Use `UNIXNU_UEFI` only with the isolated `sources/uefi-caihong` checkout at the pinned Mu-Silicium revision.

### 6.2 Recovery helper (needed before GPT planning/staging)

The helper must run on Android arm64 in recovery. `prepare_pad_ufs_gpt.py` expects it at `out/ufs-70g/recovery/f2fs-shrink` and performs an offline probe/architecture check. Example build command (use the aarch64 static cross compiler available on your host; adjust sysroot/flags if your `f2fs-shrink.c` needs them):

```sh
mkdir -p out/ufs-70g/recovery
aarch64-linux-gnu-gcc -O2 -static \
  -DF2FS_ALLOW_FSCK_VERSION_TIMESTAMP \
  -o out/ufs-70g/recovery/f2fs-shrink \
  sources/UniXNU/scripts/dual_sys/f2fs-shrink.c
file out/ufs-70g/recovery/f2fs-shrink
```

The source comes from the pinned `sources/UniXNU` checkout after applying `patches/host/opd2404-dual-sys.patch`. The macro is required because the timestamp exception is compiled conditionally. `--stage-recovery` checks that the helper is aarch64 (and refuses missing/wrong-architecture helpers).

### 6.3 Prepare root images, policies, and root window

After restoring the selected macOS profile inputs and `evidence/linux-image-tools.json`:

```sh
# 1. Verify/prepare unchanged OS / SystemOS / App root images
python3 scripts/prepare_pad_images.py

# 2. Build verified-root policies / owner trust data
#    (creates/uses host owner keys; requires pinned root-policy kit)
python3 scripts/make_pad_root_policies.py

# 3. Build the root-window userdata image metadata
python3 scripts/build_pad_userdata.py
```

Outputs and checks:

- `prepare_pad_images.py` verifies image SHA-256 values and writes `evidence/macos-root-images.json`.
- `make_pad_root_policies.py` verifies kit revision `974f043d…`, prepares host signer keys under the work tree, builds against `sources/UniXNU`, and writes `evidence/root-policy-build.json`. It intentionally does not run the upstream test suite.
- `build_pad_userdata.py` writes the root image path into `out/build/.../storage/userdata/` and `evidence/userdata-image-build.json` (and requires `adb_serial` in `device.json` for the recorded binding).

### 6.4 Prepare the 52 GiB direct-UFS Data APFS image

```sh
python3 scripts/make_pad_data_linux.py \
  out/ufs-70g/unixnu-data.apfs \
  --raw-apfs --gib 52
```

Requirements and pitfalls:

- Must run as root on Linux with APFS tooling (`mkapfs`, `apfsck`) and kernel support for mounting the selected macOS OS image and APFS volumes. `make_pad_data_linux.py` checks `geteuid() == 0` and `3 <= gib <= 1024`.
- **Use `--gib 52` for this 70 GiB direct-UFS pipeline**, not the script default `32` and not `board.toml`'s runtime `data_gib=32`. `build_pad_storage_payload.py` explicitly rejects a Data image whose `image_bytes != 52 << 30`, and `install_pad_ufs.py` requires the Data image length to equal the 52 GiB partition size. (`32` is the runtime profile's seed size, not the direct-UFS partition image.)
- The script verifies the source OS image against `evidence/macos-root-images.json`, creates an APFS volume with a fresh UUID, links paths from the template, runs `apfsck`, and writes the sidecar `.json`.
- Preserve the generated `volume_uuid`: `build_pad_storage_kernel.py` reads it and writes `XNU_OWNER_DATA_VOLUME_UUID`; payload/installer later verify that the kernel config, payload, and `unixnu-data.apfs.json` agree.

### 6.5 Build the native 16 KiB direct-UFS kernel

The mainline kernel build command in README is:

```sh
UNIXNU_TOOLCHAIN=.cache/pad-toolchain python3 scripts/build_pad_storage_kernel.py
```

For the full desktop profile described in the README/porting notes, the script exposes the relevant flags (`--direct-ufs`, `--edge-scheduler`, `--gop-display`, `--a750-graphics`, `--wifi-stack`, `--bluetooth`, `--iris33`, and supporting A750/GOP flags). For example, the documented full feature set corresponds to combining:

```sh
UNIXNU_TOOLCHAIN="$PWD/.cache/pad-toolchain" python3 scripts/build_pad_storage_kernel.py \
  --direct-ufs --edge-scheduler --gop-display \
  --a750-graphics --wifi-stack --bluetooth --iris33
```

However, verify the exact flag set against the parent/evidence you restore before using it; the compact README command is valid only when the script's expected defaults/evidence already come from a known verified tree. Regardless of flags:

- `--direct-ufs` is required for direct UFS storage, GOP display, Wi-Fi stack, GMU SMMU contexts, and Iris33 (Iris33 specifically requires direct-UFS too).
- `--gop-display` requires `evidence/direct-ufs-gop-device.json` with `gop_hardware_verified`, `ready_to_boot_observed`, and `no_ramdisk` truthy.
- `--wifi-stack` requires both `--direct-ufs` and `--gop-display`.
- `--bluetooth` requires `--wifi-stack`.
- `--edge-scheduler` requires `--direct-ufs` and writes `evidence/direct-ufs-edge-kernel-build.json`; without it the report is `evidence/direct-ufs-kernel-build.json`.
- The build checks `XNU_TOOLCHAIN`/isolated compiler, patches, strict prelink completeness (`mapping_complete`, empty `missing`/`stubbed`), and selected page size 16384. It must not silently fall back to 4 KiB or disable PAC.
- The linked kernel is emitted under the build work tree with `kernel/kernel.json`; the report records `kernel`, `kernel_sha256`, `data_volume_uuid`, `selected_page_size`, and flags. Keep the report and `kernel.json` together.

### 6.6 Build the Route-3 native Metal plugin

```sh
python3 scripts/build_pad_native_metal_r3.py
```

Optional `--seed-cache <dir>` embeds a precompiled A750 Format-v3 air cache. This is not the same as a runtime build of Vulkan/Turnip: Route 3 links only Mesa compiler static archives and must pass the script's `Zero Vulkan / Zero m2v / Zero blr / Zero xpaci` and PAC audits. It writes `out/gpu-a750-inputs/linux-native-metal-r3/` with:

- `staging/NativeAdrenoMetal.bundle`
- `plugin-build.json` (includes `plugin.cdhash`, bytes, Mesa revision metadata)

Requirements that are absent here include the `.cache/pad-metal-linux` SDK/LLVM/clang/ldid-metal setup and Mesa compiler static archives referenced by the script (`libfreedreno_ir3.a`, `libnir.a`, util libs, etc.). Do not hand-edit the audit checks or bypass missing libraries.

### 6.7 Build root index / Data / payload and staged dual-mode build

For a first direct-UFS image, after root images/policies/Data are ready:

```sh
# Build the payload manifest/boot FAT from the linked direct-UFS kernel.
# This consumes evidence/direct-ufs-kernel-build.json, evidence/hardware.json,
# out/ufs-70g/unixnu-data.apfs.json, and policy data.
python3 scripts/build_pad_storage_payload.py --direct-ufs
```

The payload builder writes `evidence/direct-ufs-payload-build.json`, `evidence/direct-ufs-<checkpoint>-build.json` for checkpoints, and `out/ufs-70g/unixnu-boot.fat` (plus `unixnu-root.img` link). It enforces:

- `XNU_OWNER_DATA_MOUNT` and a 52 GiB direct-UFS Data image with matching UUID;
- no Android or Data ramdisk;
- leading/staged kernel SHA-256 and symbol checks for the selected hardware blocks;
- memory span from `hardware.json` and board `owned_memory_size` (see memory map above);
- linked bootstrap geometry (`tg0=2`, `tg1=1`, `l2_block_bytes=32 MiB`) and exact output payload records.

Then build the daily dual-mode boot image from a verified parent:

```sh
python3 scripts/stage_pad_dualmode.py \
  --parent out/power-caihong/native-metal-r3-v205 \
  --kernel-build evidence/direct-ufs-edge-kernel-build.json \
  --gpu-bundle out/gpu-a750-inputs/linux-native-metal-r3 \
  --output out/power-caihong/native-metal-r3-v206
```

This is the README's documented mainline example and uses parent `native-metal-r3-v205`. From an empty checkout, no such parent exists; you must first create/restore a verified parent build and matching evidence. `stage_pad_dualmode.py`:

- validates the parent `payload-build.json`, the new kernel record (16 KiB, complete mapping, no missing/stubbed, SHA match);
- copies/replaces `EFI/UniXNU/Payloads/kernel.macho` in the 1 GiB `boot.fat`;
- adds `unixnu-coverd` (built with `scripts/build_pad_coverd.py`) and optional audio HAL (`build_pad_audio_hal.py`) into the GPU/addon bundle, rewrites the trust cache to include new CDHashes, and verifies readback;
- writes `boot.fat`, `kernel.macho`, `kernel-build.json`, `payload-build.json` in the output directory.

The default `--kernel-build` is `evidence/direct-ufs-edge-kernel-build.json`; the default `--parent` example path is historical and must point to an actual verified parent on your restored host. Coverd and audio HAL builds require `.cache/pad-metal-linux` Apple SDK/cross tools and should not be replaced with historical binaries on a fresh unit without verifying provenance.

**Numbering:** when the user requests the next staged build, name it `v424` (then `v425`, etc.). Do not use `full-adapt-v*` or reset numbering.

### 6.8 Firmware artifacts (if rebuilding UEFI)

`scripts/prepare_pad_firmware.py` requires `UNIXNU_UEFI` to point to `sources/uefi-caihong`, checks `HEAD == fb4efb37…`, copies `firmware/Platforms` and `firmware/Resources` into the checkout, copies DarwinBoot from `sources/UniXNU/drivers/DarwinBoot/DarwinBootPkg`, applies the pinned DarwinBoot patches, and imports/composes firmware inputs. It does not accept an arbitrary UEFI tree path. Firmware rebuild also needs the Mu-Silicium build toolchain/cache (`stuart`/CLANGPDB/SDK), which is not present here.

---

## 7. Headless device workflow

All device commands below must target the bound tablet only. When `device.json` serial fields are blank and exactly one ADB device is attached, `pad_device_identity.py` can discover that one device; with multiple devices, bind the correct serial first. Verify identity **and** `sys.boot_completed=1` before any upload/flash.

### 7.1 Verify Android / root / unlock state

```sh
adb devices
adb -s <transport-serial> shell \
  'getprop ro.product.model; getprop ro.product.device; getprop sys.boot_completed'
# expected:
# OPD2403
# OP5DAAL1
# 1

adb -s <transport-serial> shell 'su -c "id"'
# expected uid=0(root) (Magisk/root available)

adb -s <transport-serial> shell \
  'su -c "getprop ro.serialno; getprop ro.boot.serialno; getprop ro.boot.flash.locked"'
# root-visible serial should be 3cfa0562; do not trust flash.locked alone
```

To verify bootloader unlock, reboot to bootloader and check Fastboot directly:

```sh
adb -s <transport-serial> reboot bootloader
fastboot -s <transport-serial> getvar unlocked
# expect: unlocked: yes
fastboot -s <transport-serial> getvar serialno
# check this matches the transport serial expected by scripts
```

Return to Android with `fastboot reboot` if you are not proceeding to recovery/launch. Remember a real unlock wipes userdata; if that has not happened yet, stop and clarify/plan with the user rather than assuming data is preserved. If `fastboot getvar unlocked` says `no`, do not write/flash or bypass `pad_remote_boot.sh`'s lock guard. The user states it is unlocked; a stale `ro.boot.flash.locked=1` property in Android reporting 1 must be investigated because `pad_remote_boot.sh` explicitly checks `[ "$(getprop ro.boot.flash.locked)" = 0 ]`.

### 7.2 Recovery setup and OrangeFox validation

The split requires a root ADB connection inside pinned OrangeFox R12.0 with `/data` decrypted and the required recovery properties. Verify all of them before planning:

```sh
adb devices
adb -s <recovery-transport-serial> shell 'getprop ro.bootmode; getprop ro.boot.slot_suffix; getprop init.svc.recovery; getprop ro.orangefox.boot; getprop ro.build.fox_id; getprop ro.orangefox.release.version; getprop twrp.all.users.decrypted'
# must match the guard values listed in section 3.3

adb -s <recovery-transport-serial> shell \
  'sha256sum /system/bin/recovery; grep -w f2fs_ioc_resize_fs /proc/kallsyms | head'
# digest must be d899af60...bd96cf; symbol must be present
```

If `/system/bin/recovery` differs, the build is not the pinned recovery; stop. How OrangeFox is booted/flashed is unit-dependent (hardware key combo or temporary Fastboot boot with a verified pinned recovery image). The fork does not include it; do not assume the historical OPD2404 image is identical. If recovery reports a non-empty hardware serial, bind that serial in `device.json` (`adb_serial`) before generating the plan; if recovery reports empty serial, the host patch/scripts accept the empty binding through the recovery script but the ADB transport serial still identifies the device. This behavior has **not been tested on OPD2403**.

### 7.3 Plan/stage/verify the 70 GiB GPT split

Run from a host with ADB and the target booted into validated recovery. Note that `--generate-plan` creates `out/ufs-70g/split/reviewed` with `mkdir(exist_ok=False)` — the directory must not already exist. Do not regenerate after installing unless you deliberately restart from a clean state, because new partitions get fresh random UUIDs.

```sh
# 1. Read live GPT and write reviewed before/after regions for this unit
python3 scripts/prepare_pad_ufs_gpt.py --generate-plan out/ufs-70g/split/reviewed

# 2. Replay/verify the reviewed regions and stage the recovery workflow
#    (uses the aarch64 out/ufs-70g/recovery/f2fs-shrink and writes out/ufs-70g/plan)
python3 scripts/prepare_pad_ufs_gpt.py --stage-recovery out/ufs-70g/plan

# 3. Read-only verification of recovery, both GPT copies, partition ranges,
#    and Android F2FS geometry after the split; no image writes
python3 scripts/install_pad_ufs.py out/ufs-70g/plan --verify-only
```

What the scripts enforce:

- `--generate-plan` checks no existing `unixnu*` partition, single `userdata` at index 14 and last, 4096-byte F2FS block alignment, and derives the 1 GiB / 17 GiB / 52 GiB tail entries. It writes `gpt-primary.before`, `gpt-backup.before`, `gpt-primary.after`, `gpt-backup.after`, `gpt-layout.json`, recalculating CRCs and validating GPTs.
- `--stage-recovery` compares the live disk/GPT to the reviewed plan, validates OrangeFox guard/digest and UFS geometry, runs the project's `prepare()` with the board `f2fs-shrink`, and copies `gpt-layout.json` into `out/ufs-70g/plan` plus appends its SHA-256 to `SHA256SUMS`.
- If the F2FS resize completes but OrangeFox's `/sdcard` bind mount stops before GPT write, **do not reboot or manually write GPT**. Ensure recovery is still in ADB mode (`sys.usb.state=adb`) and resume using:

```sh
python3 scripts/prepare_pad_ufs_gpt.py --continue-after-resize out/ufs-70g/plan
```

`continue_after_resize()` reads `plan.json`, requires the `/tmp/unixnu-dual-<32hex>` recovery bundle marker, confirms the live GPT still equals the original reviewed `before` copies, verifies the stage marker `F2FS resize verified; GPT still original`, unmounts `/sdcard`, reruns the offline helper and writes both reviewed GPT copies. It then reads back and confirms the `after` copies. If its guard fails, diagnose rather than editing scripts to bypass.

- The rsync/ADB transport serial used at generation must remain consistent for `--stage-recovery`; don't switch between USB/blank binding and wireless endpoint serial midway.

### 7.4 Full image installation (Root / Data / Boot)

After `--verify-only` succeeds and the full build artifacts/evidence are present:

```sh
python3 scripts/install_pad_ufs.py out/ufs-70g/plan
```

This performs destructive writes to the three new partitions, not Android `userdata`. Expected writes and checks:

- `unixnu-root.img` -> `/dev/block/sda16` (`unixnu-root`), SHA-256/readback verified
- `unixnu-data.apfs` -> `/dev/block/sda17` (`unixnu-data`), SHA-256/readback verified
- `unixnu-boot.fat` -> `/dev/block/sda15` (`unixnu-boot`), SHA-256/readback verified
- Records progress in `out/ufs-70g/install.json` with `complete: true` only after all readbacks; it refuses to start if `install.json` already exists.

Prerequisites enforced by the installer include:

- recovery identity/layout matches the prepared plan;
- both GPT copies equal reviewed `gpt-*.after` bytes;
- symlinks, sysfs starts, partition sizes, and F2FS blocks match;
- no holders/mounts on the macOS target partitions;
- `evidence/direct-ufs-payload-build.json`, `evidence/direct-ufs-kernel-build.json`, `evidence/userdata-image-build.json`, `evidence/opd2404-native-apfs.json` (`standard_install.boot_sha256`), and `out/ufs-70g/unixnu-data.apfs.json` are present and consistent;
- image hashes/sizes match, and images are sent via zstd/dd with SHA-256 readback.

If evidence records are missing or tied to the wrong unit/volume UUID, stop and rebuild the relevant artifact; do not synthesize evidence files.

### 7.5 Boot/update commands and device-state modes

`scripts/pad_remote_boot.py` is the main host entry point.

**USB update and temporary Fastboot boot (no launcher writes):**

```sh
python3 scripts/pad_remote_boot.py \
  --boot-build out/power-caihong/native-metal-r3-v206
```

Default USB path:

1. verifies bound identity (`OPD2403:OP5DAAL1`, `sys.boot_completed=1`) and USB route;
2. verifies the carrier path/digest from `evidence/charger-opd2404.json` (`installed_desktop.firmware`, `firmware_sha256`);
3. verifies the installed Boot GPT/payload, uploads/updates `unixnu-boot` (1 GiB `boot.fat`) with compression and SHA check;
4. reboots to bootloader, checks Fastboot `serialno`, `product=pineapple`, `unlocked=yes`, and USB route unchanged;
5. runs `fastboot boot <carrier>` for a temporary boot; on failure tries `fastboot reboot` if the bound device is still present.

**Update Boot only (stay in Android):**

```sh
python3 scripts/pad_remote_boot.py \
  --boot-build out/power-caihong/native-metal-r3-v206 \
  --update-only
```

**Boot already-installed build without re-uploading 1 GiB boot.fat:**

```sh
python3 scripts/pad_remote_boot.py --usb-resident
# alias: --resident
```

This invokes temporary USB Fastboot boot after verifying the bound Android/route. The `pad_remote_boot.sh boot-ready` helper verifies GPT/geometry/carrier before reboot.

**Update Boot from rooted Android while preserving Root/Data (no recovery needed):**

```sh
python3 scripts/install_pad_ufs.py out/ufs-70g/plan \
  --update-boot --boot-build out/power-caihong/native-metal-r3-v206
```

This also writes `out/ufs-70g/boot-update.json` with verified SHA-256 readback; it checks Android identity, complete `install.json`, matching serial, GPT, 1 GiB Boot partition size/start, no holders/mounts, and compressed write/readback.

**Wireless launch (requires a verified 100 MiB launcher image):**

```sh
# optionally enable wireless debugging over bound USB first
python3 scripts/pad_remote_boot.py --setup-wireless

# connect via host IP and discovered port (or pass --port)
python3 scripts/pad_remote_boot.py \
  --host <android-ip> \
  --boot-build out/power-caihong/native-metal-r3-v206
```

Wireless launch path:

- root ADB must be the paired wireless debugging transport; `connect()` queries `adb mdns services` for `_adb-tls-connect._tcp` matching `<host>:port` unless `--port` is given, then checks model/product device and `service.adb.tls.port`/`id -u` (0).
- `run_update(..., launch=True)` requires `out/remote-boot/launcher-v2.img` at exactly 104,857,600 bytes, uploads/compresses boot and launcher via root ADB, and calls the on-device helper `launch`, which:
  - checks Android boot completion, OTA snapshot/state clear, no existing `armed` marker;
  - checks the 70 GiB relative boot/root/data geometry and neighbor offsets (`1 GiB`, `17 GiB`, `52 GiB` partition sizes; root starts Boot start + 2,097,152 512-byte sectors; data starts root start + 35,651,584 sectors), battery capacity >= 10, Boot unmounted;
  - verifies Boot payload SHA-256 and disk readback;
  - verifies original stock `recovery_a` digest and saves `stock.img`; validates/creates BCB (`caihong-once`) and checks no pending Android bootloader request;
  - writes the launcher to `recovery_a` with readback, sets the one-time BCB and `armed`, removes staging, then asks Android to reboot to recovery (`sys.powerctl reboot,recovery`), clearing only `/sys/kernel/dload/emmc_dload` (not the `qcom_dload_mode` parameter, which would enable dump mode).
- `--restore` restores and verifies stock `recovery_a` and clears the BCB if it matches `caihong-once`, removing `armed`. Use this first if a previous launch left `armed` set or failed midway.

**Wireless caveats / historical notes:**

- The historical docs describe using unicast mDNS queries against the Android IP's port 5353 with `dig`; `pad_remote_boot.py` now discovers via `adb mdns services` and accepts `--port`/`--host`. If mDNS discovery fails, use the actual Android wireless IP plus explicitly verified port; don't assume the old `192.168.2.x` addresses or old service name.
- Wait for `sys.boot_completed=1` before launching; adbd may advertise before boot completes.
- Historical spoofable/blocking `dig` parsing bugs and stale IPs are covered in `docs/wireless-debugging.md`, but treat all concrete serials/IPs there as historical.
- `pad_remote_boot.sh` requires `ro.boot.flash.locked=0` on Android and root-capable ADB in recovery; battery capacity must be at least 10%. If the property still reads 1 despite user unlock confirmation, resolve that before flashing.

### 7.6 Boot behavior and restore expectations

- USB `--boot-build` ultimately uses a **temporary Fastboot boot** of the UEFI carrier; it does not overwrite `recovery_a`. `--usb-resident` skips re-uploading Boot.
- Wireless `--boot-build` temporarily replaces `recovery_a` with the 100 MiB launcher and sets a one-time BCB; `--restore` is the recovery path for an interrupted/armed launch. This behavior is implemented in scripts and historically exercised on the 16 GB unit; it is **not yet exercised on this OPD2403 unit**.
- `install_pad_ufs.py --verify-only` is safe read-only verification of the selected recovery/plan/layout after split, but still requires a validated recovery connection.
- Kernel boot trace (1 MiB tail of Boot partition at offset 1023 MiB) can be read with `scripts/read_pad_boot_trace.py` using relative geometry; check its `--help` for `--manifest`/device mode. It reads traces, it does not boot.

---

## 8. Pitfalls, gotchas, and known boundaries

1. **`--gib 52`, not 32.** `board.toml` `[payload.runtime] data_gib = 32` and the script default 32 are for the runtime seed profile; the 70 GiB direct-UFS Data partition is 52 GiB. Both `build_pad_storage_payload.py` and `install_pad_ufs.py` reject a 32 GiB direct-UFS Data image. Build with `make_pad_data_linux.py … --raw-apfs --gib 52` and propagate its JSON volume UUID into the kernel config/build.
2. **`owned_memory_size` is not the last bank size.** `0x100000000` is the 4 GiB DarwinBoot window/span input; do not change it to 6 GiB or to the 12 GB total. The high span check uses `0x100000000 + 0x180000000 = 0x280000000`.
3. **Do not rewrite vnode math to Android MemTotal.** `kern.maxvnodes=162431` comes from the live high-bank sum formula in section 3.2. The Android `MemTotal` number includes different accounting/reservations.
4. **`ro.boot.flash.locked=1` may be stale/misleading, but it matters to scripts.** The user says the tablet is bootloader-unlocked. Still verify via Fastboot before any write and do not silently bypass the `pad_remote_boot.sh` guard. If Fastboot says locked, stop.
5. **App-context serial is empty, root serial is `3cfa0562`.** Some scripts/captures require a non-empty `device.json` `adb_serial`; set it consistently (`adb_serial` and `fastboot_serial` as appropriate) once you confirm the transport serial. Keep `label=OPD2403`, `product_device=OP5DAAL1` and do not restore `e04f9d16`.
6. **OrangeFox guard is strict, and the recovery binary path is `/system/bin/recovery`.** Verify all properties, binary SHA-256, `f2fs_ioc_resize_fs` symbol, and `/data` decryption before `--generate-plan`/`--stage-recovery`. Missing/mismatched recovery means stop, not edit guard constants.
7. **`--generate-plan` output directory must not exist.** For a fresh reviewed plan, ensure `out/ufs-70g/split/reviewed` is absent (move aside if re-running deliberately). The reviewed regions are bound to the live GPT and generated random partition UUIDs; do not mix old plans with new splits.
8. **Do not regenerate the reviewed plan after installation.** `install_pad_ufs.py` checks the live GPT equals the plan's `gpt-*.after` and refuses an existing `install.json`. Preserve the original `out/ufs-70g/split/reviewed`, `out/ufs-70g/plan`, and evidence artifacts for traceability.
9. **OrangeFox `/sdcard` bind mount.** If F2FS resize completes and GPT write is interrupted by the bind mount, use `--continue-after-resize out/ufs-70g/plan`; do not reboot or manually edit GPT. It requires still in ADB recovery mode and original GPT bytes.
10. **Battery and BCB guards.** `pad_remote_boot.sh` requires Android battery `capacity >= 10`, `sys.boot_completed=1`, no OTA `/metadata/ota/state` or snapshots, no pending BCB request, and existing `armed` absent. `armed` leftovers require `--restore` first. The script intentionally avoids writing `qcom_dload_mode` because that parameter can enable dump mode.
11. **Missing launcher/carrier/evidence.** Wireless launch fails if `out/remote-boot/launcher-v2.img` is absent or not 100 MiB. USB temporary boot requires `evidence/charger-opd2404.json` plus its hash-pinned carrier file. Missing evidence should fail closed; do not invent or reuse historical OPD2404 JSON as target facts.
12. **Historical records are incompatible with fresh target claims.** Old `e04f9d16` serials, `329fe065…` recovery digest, 300 GiB geometry, 100 GiB layout, `ufs-100g-plan.json`, 16 GB high banks, and old launcher digest are historical only. See section 3.4.
13. **Do not run analysis scripts pinning OPD2404/e04f9d16 against this unit.** `docs/opd2403-variant.md` lists scripts tied to original captures (e.g. `prepare_pad_a750_inputs.py`, `prepare_pad_touch_inputs.py`, `build_pad_bluetooth.py`, `docs`-cited capture validators). A fresh capture on this tablet needs its own records and matching serial binding.
14. **No Google/Vulkan shortcut.** Route 3 must remain zero `metal2vulkan` / Vulkan ICD/Turnip runtime; `build_pad_native_metal_r3.py` audits symbols/map for forbidden dependencies and checks PAC. Do not disable those audits or fall back to legacy GPU stack to get a build.
15. **Compile ≠ hardware verification.** Kernel/payload/stage scripts check records and SHA-256 readbacks, not that the target successfully boots. Claims about desktop, GPU, recovery resume, Wi-Fi, Bluetooth, etc. require live device observations logged under fresh evidence.
16. **GPU acceptance only on explicit request.** Do not run the 6-item acceptance suite automatically after any build or change. Only when the user explicitly asks to run acceptance tests for qualifying paths should `docs/gpu-acceptance-criteria.md` be executed, including `hw.opd2404_gpu_fault_reset == 0` and WindowServer error checks.
17. **Version numbering.** Next staged build MUST be `v424`; keep all build/log/screenshot/staging directories in the monotonic `vXXX` series. Do not use `full-adapt-v*` or copy historical numbering.
18. **Git.** Do not commit/push without explicit request. Keep `local.toml`, `sources/`, `out/`, `evidence/`, `.cache/` ignored as configured.

---

## 9. Suggested continuation checklist

- [ ] Restore host tooling: `UNIXNU_TOOLCHAIN`, `UNIXNU_UEFI`, `adb`, `fastboot`, Linux APFS tools, Apple profile inputs, Linux Metal build cache as needed.
- [ ] Fetch/pin `sources/UniXNU`, apply `patches/host/opd2404-dual-sys.patch`; populate `sources/xnu-git`, `sources/uefi-caihong`, `sources/UniXNU-sm8550-common`, `sources/UniXNU-sheng`, `sources/ShengUfs`, and `local.toml`.
- [ ] Create target-device evidence records fresh for OPD2403/OP5DAAL1/SM8650 (do not reuse `e04f9d16` captures). Set `device.json` serial fields to the verified transport serial.
- [ ] Rebuild/verify the isolated 16 KiB compiler and confirm kernel/payload mapping completeness (16 KiB pages, zero missing/stubbed).
- [ ] Build/verify root images/policies, `out/ufs-70g/unixnu-data.apfs` with `--raw-apfs --gib 52`, and cross-compiled `out/ufs-70g/recovery/f2fs-shrink`.
- [ ] Build the direct-UFS kernel/payload and (if targeting desktop) stage `v424` with `stage_pad_dualmode.py` using a real verified parent/kernel/GPU/coverd inputs.
- [ ] On device: confirm identity, boot completed, root ADB; confirm Fastboot `unlocked: yes`; confirm battery and recovery state.
- [ ] Boot verified OrangeFox R12.0; check guard properties/binary digest/F2FS symbol/decryption. Verify recovery serial behavior on this unit and bind `adb_serial` accordingly.
- [ ] Run `--generate-plan out/ufs-70g/split/reviewed`, `--stage-recovery out/ufs-70g/plan`, `install_pad_ufs.py out/ufs-70g/plan --verify-only`. Use `--continue-after-resize` if the recovery bind mount interrupts the split.
- [ ] Run full install; verify readbacks/`install.json`; then use USB `--boot-build`, `--usb-resident`, `--update-only`, or wireless launch/`--restore` as appropriate for the requested work.
- [ ] Observe and record actual device behavior (boot trace, panic/console, kernel version, logs) before declaring success; keep remaining limitations explicit (recovery serial reporting, wireless launch/restore on this SKU, full native boot, GPU acceptance gate, etc.).
- [ ] Do not commit/push or run acceptance tests without explicit user request; use `v424` for the next build.

---

## 10. Quick file index

- [`docs/opd2403-variant.md`](opd2403-variant.md) — live target facts, memory math, GPT geometry, identity changes, remaining ties to original unit.
- [`AGENTS.md`](../AGENTS.md) — constraints, authorization boundaries, build numbering, GPU acceptance gate, Git policy.
- [`README.md`](../README.md) — project overview, mainline build/staging/boot commands, missing local inputs list.
- [`board.toml`](../board.toml), [`porting.toml`](../porting.toml), [`feeds.toml`](../feeds.toml) — board/porting configuration and pinned feed.
- [`device.json`](../device.json) — bound identity fields.
- [`package/DirectUfsData.inc`](../package/DirectUfsData.inc) — direct-UFS partition block counts and chain validation.
- [`scripts/prepare_pad_ufs_gpt.py`](../scripts/prepare_pad_ufs_gpt.py), [`scripts/install_pad_ufs.py`](../scripts/install_pad_ufs.py) — GPT plan/stage/resume and image install/update.
- [`scripts/pad_remote_boot.py`](../scripts/pad_remote_boot.py), [`scripts/pad_remote_boot.sh`](../scripts/pad_remote_boot.sh) — USB/wireless boot, setup, restore, BCB/geometry/battery guards.
- [`scripts/build_pad_storage_kernel.py`](../scripts/build_pad_storage_kernel.py), [`scripts/build_pad_storage_payload.py`](../scripts/build_pad_storage_payload.py), [`scripts/stage_pad_dualmode.py`](../scripts/stage_pad_dualmode.py) — kernel/payload/staging pipeline and evidence checks.
- [`scripts/build_pad_native_metal_r3.py`](../scripts/build_pad_native_metal_r3.py) — Route-3 native Metal plugin build/audit.
- [`toolchain/README.md`](../toolchain/README.md), [`toolchain/build.py`](../toolchain/build.py) — isolated LLVM/arm64e compiler rebuild.
- [`docs/gpu-acceptance-criteria.md`](gpu-acceptance-criteria.md) — only-on-explicit-request GPU/performance acceptance checklist.
