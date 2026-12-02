# aroma-next-action

> [!IMPORTANT]
> **NEW in `v1.0.5` (`@v1`) — Universal Root-App Bridge + Native Android Touch GUI (`ANI V26.12-RC4`):**
> Every ZIP packaged with `Miustone/aroma-next-action@v1` — including **`magisk` modules, `anykernel3` custom kernels, and `installer` mods** — now launches **directly inside Magisk, KernelSU & APatch Manager** with the **full 60–120Hz Material 3 Touch GUI + Stereo Speaker Audio** on Android 10–17+ (auto-injecting a zero-bloat self-cleaning `module.prop` + `SKIPUNZIP=1` `customize.sh` when needed, plus **`handover_to_recovery()`** support for Recovery-only flashes)!

Reusable GitHub Action to package **Magisk / KernelSU / APatch modules**, **[AnyKernel3 custom kernels](https://github.com/Miustone/AROMA-Next-AnyKernel3)**, and **Custom ROMs / Mods** with the latest **[AROMA-Next-Installer (`ANI`)](https://github.com/Miustone/AROMA-Next-Installer)** binaries, **AROMA-Next-Filemanager (`ANF`)**, and Material 3 You UI assets — **without committing ~6 MB of binaries or 270+ UI assets into your Git repository!**

---

## How the Zero-Bloat Magic Works

Normally, shipping an AROMA-powered Android module, kernel, or ROM meant vendoring **~280 files (~6–7 MB)** of compiled `arm64`/`arm32` ELF binaries, themes, fonts, icons, language packs, and boilerplate dispatchers directly into every single Git repo — and manually re-copying them every time `ANI` gets a new feature or display fix.

**`Miustone/aroma-next-action@v1` eliminates all of that completely:**

```text
  Your Tiny Git Repo (pure source!)             Miustone/AROMA-Next-Installer (Release)
  ├─ module.prop / customize.sh / anykernel.sh  ├─ arm64-v8a & armeabi-v7a ANI+ANF binaries
  ├─ META-INF/.../aroma-config                  ├─ AMOLED Modern + 7 Classic Themes
  └─ (optional) custom scripts/icons/overrides  ├─ 17 Material 3 Icons + 7 SIL OFL Fonts
                         │                      └─ Magisk/KSU/APatch & Recovery dispatchers
                         └──────────┬───────────┘
                                    ▼
                    [ Miustone/aroma-next-action@v1 ]
                     1. Fetches requested/latest ANI release
                     2. Extracts chosen template + architectures
                     3. Overlays YOUR files on top (your overrides always win!)
                     4. Normalizes LF line endings & Unix 0755/0644 permissions
                                    │
                                    ▼
            dist/YourProject-AROMA.zip  (Ready to flash in Recovery & Root Apps!)
```

### What You Get Automatically — Zero Maintenance
- **Zero Binaries in Git:** Keep **only** your own scripts, configs, and payload files in Git (e.g., `ADSD` dropped **277 vendored files** down to just **6 pure source files**!).
- **Automatic `ANI` + `ANF` Upgrades:** Pin `aroma_version: latest` and every new release of your module/kernel automatically inherits the latest **60–120Hz DRM/KMS fixes**, **Native Android `BOOTMODE=1` Touch GUI + Stereo Speaker Audio (`SurfaceControl` + `AudioTrack` inside Magisk / KernelSU / APatch!)**, **AMOLED Modern Material 3 UI**, **Full-Screen Landscape Rotation**, **5 Live Sound Packs**, **PNG screenshots**, automatic **Volume Key Fallback**, and **ANF Bootloop-Saver**!
- **Smart Overlay Precedence:** Template defaults are laid down first, then your `source_dir` overlays on top — so overriding a single file (like a custom `magisk-installer`, custom splash, or custom icon) works effortlessly while inheriting everything else.
- **Zero Windows/CRLF or Permission Bugs:** Automatically strips `\r\n` → `\n` on `.sh`, `.edify`, `.prop`, `aroma-config`, and `update-binary`, and writes exact Unix `0755`/`0644` permissions inside the ZIP.

---

## Automated Ecosystem Registry (`registry.json` & `ANI-Online`)

Every public GitHub repository built with `Miustone/aroma-next-action@v1` is **automatically discovered, verified, and listed** in our live catalog:
- **[`REGISTRY.md`](REGISTRY.md)** — Human-readable live showcase table of all active `ANI` projects.
- **[`registry.json`](registry.json)** / **[`registry.tsv`](registry.tsv)** — Machine-readable catalog consumed live by **[`Miustone/ANI-Online`](https://github.com/Miustone/ANI-Online)** (browse, verify & download/install any active `ANI` project directly in Recovery via USB-C LAN or in Magisk / KernelSU / APatch App!).
- **Weekly Self-Cleaning Pruner (`.github/workflows/registry-sync.yml`):** Automatically removes deleted, archived, or non-`ANI` repositories every Monday at 03:00 UTC. Pass `register: 'false'` in `action.yml` to opt out, or pass `registry_token` for instant post-build refresh pings.

---

## Live Production Showcases

All official companion repositories run **`Miustone/aroma-next-action@v1`** in live GitHub Actions CI:

| Repository | Template | What's in Git? | Auto-Bundled in CI |
| :--- | :--- | :--- | :--- |
| **[`Miustone/ANI-Root-AIO`](https://github.com/Miustone/ANI-Root-AIO)** | `anykernel3` | Zero-fork Root AIO dispatcher (`Magisk`, `Kitsune`, `KernelSU`, `KSU-Next`, `SukiSU-Ultra`, `APatch`) | Full `ANI` + native `inputbox()` SuperKey + weekly upstream fetch |
| **[`Miustone/ANI-RootHiding-AIO`](https://github.com/Miustone/ANI-RootHiding-AIO)** | `magisk` | Zero-fork Modern Root Hiding Stack (18 upstream modules & APKs) | Full `ANI` + `ANF` + daily upstream version-lock CI |
| **[`Miustone/ANI-Debloater`](https://github.com/Miustone/ANI-Debloater)** | `magisk` | **6 pure files** in `module/` *(277 vendored ANI files removed!)* | Full `ANI` + `ANF` + AMOLED Modern + 4-stage automated test suite |
| **[`Miustone/ANI-SmaliPatcher`](https://github.com/Miustone/ANI-SmaliPatcher)** | `magisk` | On-device `services.jar` patcher + 108 KB native C11 in-recovery DEX patcher | Full `ANI` + `ANF` + `0.21s` native recovery patching + 4-stage test suite |
| **[`Miustone/ANI-DFE-RO2RW`](https://github.com/Miustone/ANI-DFE-RO2RW)** | `installer` | Universal `super.img` RO2RW + Disable Force Encryption script & tools | Full `ANI` + `ANF` + interactive headroom slider + 4-stage test suite |
| **[`Miustone/ANI-DeviceTree-Forge`](https://github.com/Miustone/ANI-DeviceTree-Forge)** | `installer` | On-device recovery/ROM device-tree dumper | Full `ANI` + `ANF` + dual-mode dump pipeline |
| **[`Miustone/NLSound`](https://github.com/Miustone/NLSound)** | `magisk` | Audio payload + `aroma-config` + custom `magisk-installer` override | Full `ANI` + `ANF` + custom override preserved + `sh -n` / ZIP verification |
| **[`Miustone/AROMA-Next-AnyKernel3`](https://github.com/Miustone/AROMA-Next-AnyKernel3)** | `anykernel3` | Authentic `osm0sis/AnyKernel3` + `aroma-config` + `tools/ak3-aroma.sh` | Full `ANI` + `ANF` + interactive `slider(...)` ZRAM + Dry-Run Guard |

---

## Quick Usage

### 1. Magisk / KernelSU / APatch Module (`template: magisk`)
```yaml
name: Build Module with AROMA-Next (ANI)
on: [push, release]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Package with AROMA-Next-Installer (ANI)
        id: ani
        uses: Miustone/aroma-next-action@v1
        with:
          source_dir: .
          template: magisk
          aroma_version: latest
          architectures: arm64,arm32
          output_zip: dist/MyModule-AROMA.zip
          github_token: ${{ secrets.GITHUB_TOKEN }}

      - uses: actions/upload-artifact@v4
        with:
          name: MyModule-AROMA
          path: ${{ steps.ani.outputs.zip_path }}
```

### 2. AnyKernel3 Custom Kernel (`template: anykernel3`)
Designed for kernels based on **[Miustone/AROMA-Next-AnyKernel3](https://github.com/Miustone/AROMA-Next-AnyKernel3)**:
```yaml
      - name: Package Custom Kernel with AROMA-Next (ANI)
        uses: Miustone/aroma-next-action@v1
        with:
          source_dir: .
          template: anykernel3
          aroma_version: latest
          architectures: arm64
          output_zip: dist/MyKernel-AnyKernel3-AROMA.zip
          github_token: ${{ secrets.GITHUB_TOKEN }}
```

### 3. Custom ROM / Traditional Flashable Mod (`template: installer`)
```yaml
      - name: Package Flashable Mod with AROMA-Next (ANI)
        uses: Miustone/aroma-next-action@v1
        with:
          source_dir: .
          template: installer
          aroma_version: V26.12-RC4
          architectures: arm64,arm32
          output_zip: dist/MyMod-AROMA.zip
          github_token: ${{ secrets.GITHUB_TOKEN }}
```

---

## Inputs

| Input | Default | Description |
| :--- | :--- | :--- |
| `source_dir` | `.` | Your repository directory containing `aroma-config`, `customize.sh`, `module.prop`, `anykernel.sh`, etc. Files here override template defaults. |
| `template` | `magisk` | Base `ANI` template to merge: `magisk`, `anykernel3`, `installer`, or `none`. |
| `aroma_version` | `latest` | Release tag of `Miustone/AROMA-Next-Installer` (e.g. `V26.12-RC4` or `latest`). |
| `architectures` | `arm64,arm32` | Comma-separated `ANI` binaries to bundle (`arm64`, `arm32`, `x86_64`). |
| `output_zip` | `dist/aroma-next-package.zip` | Path to output flashable ZIP. |
| `normalize_lf` | `true` | Automatically converts `.sh`, `.edify`, `.prop`, `aroma-config`, and `update-binary` to Unix LF (`\n`). |
| `check_config` | `true` | Runs the static Edify linter on `aroma-config` (UTF-8, syntax, balanced `if`/`endif`, registered ANI functions, `@icon` warnings). |
| `universal_root_app` | `true` | Auto-injects a zero-bloat self-cleaning `module.prop` + `SKIPUNZIP=1` `customize.sh` bridge into `anykernel3`/`installer` ZIPs lacking `module.prop` so they launch directly inside **Magisk, KernelSU & APatch Manager** with full Touch GUI! |
| `exclude` | *(empty)* | Optional newline-separated glob patterns to omit from `source_dir`. |
| `github_token` | *(empty)* | Pass `${{ secrets.GITHUB_TOKEN }}` to avoid GitHub API rate limits. |

## Outputs

| Output | Description |
| :--- | :--- |
| `zip_path` | Absolute path to the generated flashable ZIP. |
| `zip_size` | ZIP size in bytes. |
| `aroma_release` | Resolved `Miustone/AROMA-Next-Installer` release tag used. |

---

## Related Repositories

- **[Miustone/AROMA-Next-Installer](https://github.com/Miustone/AROMA-Next-Installer)** — Core `ANI` engine, `ANF` Filemanager & full **[Developer Wiki](https://github.com/Miustone/AROMA-Next-Installer/blob/main/WIKI.md)**
- **[Miustone/AROMA-Next-AnyKernel3](https://github.com/Miustone/AROMA-Next-AnyKernel3)** — Live custom-kernel installer template (Android 10–16+ GKI 2.0 & Non-GKI)
- **[Miustone/ADSD](https://github.com/Miustone/ADSD)** — AROMA Dynamic Systemless Debloater (6 pure source files in `module/`)
- **[Miustone/NLSound](https://github.com/Miustone/NLSound)** — NLSound AROMA-Next Edition (Hi-Fi Audio Module)

## License

Licensed under the **Apache License 2.0** — Copyright (C) 2026 Miustone.
