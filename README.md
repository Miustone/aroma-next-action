# aroma-next-action

Reusable GitHub Action to package **Magisk / KernelSU / APatch modules**, **[AnyKernel3 custom kernels](https://github.com/Miustone/AROMA-Next-AnyKernel3)**, and **Custom ROMs / Mods** with the latest **[AROMA-Next-Installer (`ANI`)](https://github.com/Miustone/AROMA-Next-Installer)** binaries, **AROMA-Next-Filemanager (`ANF`)**, and Material 3 You UI assets — **without committing ~5 MB of binaries into your Git repository!**

---

## Why Use `aroma-next-action`?

- **Zero Binaries in Your Repo:** Keep only your own `aroma-config`, `customize.sh`, `module.prop`, `anykernel.sh`, and payload files in Git.
- **Always Up-to-Date `ANI` + `ANF`:** Automatically downloads the requested (or `latest`) release from [`Miustone/AROMA-Next-Installer`](https://github.com/Miustone/AROMA-Next-Installer/releases) — including 64-bit `arm64-v8a` & `armeabi-v7a` binaries, **AMOLED Modern** Material 3 theme, **17 redesigned icons**, **7 SIL OFL fonts**, and **ANF** built-in.
- **Zero Windows/CRLF or Permission Bugs:** Automatically normalizes `.sh`, `.edify`, `.prop`, `aroma-config`, and `update-binary` to Unix LF (`\n`) and sets proper `0755` executable bits inside the generated ZIP.
- **Clean Overlay Merging:** Template base files are laid down first, then your `source_dir` files override them — so you can customize any icon, theme, splash, or script cleanly.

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
          aroma_version: V26.11-RC5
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
| `aroma_version` | `latest` | Release tag of `Miustone/AROMA-Next-Installer` (e.g. `V26.11-RC5` or `latest`). |
| `architectures` | `arm64,arm32` | Comma-separated `ANI` binaries to bundle (`arm64`, `arm32`, `x86_64`). |
| `output_zip` | `dist/aroma-next-package.zip` | Path to output flashable ZIP. |
| `normalize_lf` | `true` | Automatically converts `.sh`, `.edify`, `.prop`, `aroma-config`, and `update-binary` to Unix LF (`\n`). |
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

## License

Licensed under the **Apache License 2.0** — Copyright (C) 2026 Miustone.
