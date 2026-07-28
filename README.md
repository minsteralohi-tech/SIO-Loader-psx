# PSX Serial Loader Standalone

A deliberately tiny, standalone PlayStation 1 serial EXE loader. It contains
only:

- SIO1 setup at 115200 baud, 8 data bits, no parity, 2 stop bits;
- a BIOS `tty` replacement that sends stdout through SIO1;
- the NoPS/UniROM V2 `SEXE` upload protocol;
- per-2048-byte additive checksum/retry handling; and
- a direct PS-EXE PC/GP/SP handoff.

There is no XMB, menu, controller input, audio, CD access, framebuffer, or
renderer. The television may remain black. Status is reported over serial.

## Why it is linked high in RAM

The loader is linked at `0x801E0000`, following the same useful design pattern
as the supplied `cdloader.exe`, which is a small high-memory executable. Normal
homebrew loaded around `0x80010000` can therefore be received directly without
overwriting the receiver.

The range `0x801E0000` and above is reserved while this loader is active.
Uploads whose entry point, text, or declared BSS overlaps that range are
rejected. The benefit is that the serial TTY driver remains resident after a
successful low-memory program is launched, so the new program can continue to
write to BIOS stdout.

## Build

Requirements:

- a `mipsel-none-elf-gcc` (or compatible) GCC toolchain;
- Python 3.

Windows PowerShell:

```powershell
.\build.ps1
```

If the tools are not on `PATH`:

```powershell
$env:PSXSL_GCC = "C:\path\to\mipsel-none-elf-gcc.exe"
$env:PSXSL_PYTHON = "C:\path\to\python.exe"
.\build.ps1
```

Linux/macOS:

```sh
./build.sh
```

The result is `build/psx-serial-loader.exe`. A linker map and the intermediate
ELF are kept beside it.

The downloadable source archive also includes a verified prebuilt copy at that
path, so rebuilding is optional for the first hardware test.

## Build on GitHub

This folder is already a complete GitHub repository. The workflow is at
`.github/workflows/build.yml`; it installs the Ubuntu MIPS cross-compiler,
runs the Python protocol tests, builds the PS-EXE, validates its header, and
uploads both the build and source ZIP files.

### Create the repository through the GitHub website

1. Create a new empty repository on GitHub. Do not add a README or `.gitignore`
   because this folder already contains them.
2. Open the new repository and choose **Add file -> Upload files**.
3. Upload the *contents* of `PSX-Serial-Loader-Standalone`, including
   `src`, `tools`, `tests`, `linker.ld`, `build.sh`, `build.ps1`, and
   `.github/workflows/build.yml`.
4. Commit the files to the `main` branch.
5. Open the repository's **Actions** tab and select **Build PSX Serial Loader**.
   The workflow starts automatically after the commit.
6. When it finishes, open the run and download:
   - `psx-serial-loader-build` for the PS-EXE and linker outputs;
   - `psx-serial-loader-source` for a clean source archive.

If GitHub's web uploader hides dot-folders, create
`.github/workflows/build.yml` with **Add file -> Create new file**, then paste
the workflow from this folder. The workflow file must be on the default branch
for Actions to discover it.

### Uploading with Git from PowerShell

If Git is installed, this is more reliable for preserving `.github`:

```powershell
cd C:\path\to\PSX-Serial-Loader-Standalone
git init
git add .
git commit -m "Initial standalone PSX serial loader"
git branch -M main
git remote add origin https://github.com/YOUR_NAME/YOUR_REPOSITORY.git
git push -u origin main
```

After the push, use the **Actions** tab to download the generated artifact.
The `build/` directory is intentionally ignored locally; GitHub Actions
recreates it on every build.

### Build from the GitHub Actions runner

The workflow uses `gcc-mipsel-linux-gnu`, which is available as an Ubuntu
package and is sufficient for this freestanding PS1 executable. Local builds
can continue to use the bare-metal `mipsel-none-elf-gcc` toolchain through
`PSXSL_GCC`.

## Run and transfer

Launch `psx-serial-loader.exe` on a PS1 or emulator. The loader prints:

```text
PSX Serial Loader Standalone
NoPS V2 ready; send an EXE.
```

You may use the official NoPS client:

```text
nops /exe program.exe /dest COM3 /m
```

Or use the included sender:

```powershell
python -m pip install -r tools\requirements.txt
python tools\send_exe.py COM3 program.exe --monitor
```

Linux/macOS example:

```sh
python3 tools/send_exe.py /dev/ttyUSB0 program.exe --monitor
```

`--monitor` remains connected after launch and displays TTY output. Use
`--listen` without an EXE to use the tool as a TTY-only serial monitor.

## Wire protocol

```text
PC  -> PS1  SEXE
PS1 -> PC   OKV2
PC  -> PS1  UPV2
PS1 -> PC   OKAY
PC  -> PS1  2048-byte PS-EXE header
PC  -> PS1  entry, load address, padded body size, body checksum (u32 LE)

For each body chunk (up to 2048 bytes):
PC  -> PS1  chunk bytes
PS1 -> PC   CHEK
PC  -> PS1  chunk additive checksum (u32 LE)
PS1 -> PC   MORE, or ERR! to request the same chunk again
```

The sender pads the full PS-EXE to a 2048-byte boundary, matching NoPS.

## Hardware notes

- Connect TX, RX, and ground correctly; PS1 TX goes to adapter RX and vice
  versa.
- Use a 3.3 V-compatible serial adapter, not an RS-232 voltage-level port.
- The loader uses the hardware-proven SIO1 initialization values
  `CTRL=0x40`, `BAUD=0x12`, `MODE=0xCE`, `CTRL=0x05`.
- A failed or interrupted transfer returns to the command-wait loop when
  possible. The host may need to be restarted after a timeout.
- Reset or power-cycle the console to return after the uploaded program exits.

## Project layout

```text
src/crt0.s            minimal startup and BSS clearing
src/serial.c          SIO1 byte I/O
src/tty.c             BIOS tty device replacement
src/loader.c          NoPS V2 receiver and validation
src/launch.s          cache flush and PC/GP/SP jump
src/bios_calls.s      BIOS device API trampolines
linker.ld             high-memory loader layout
tools/elf2psexe.py    ELF to PS-EXE converter
tools/send_exe.py     compatible sender and TTY monitor
tests/                host-side protocol tests
```

See `THIRD_PARTY_NOTICES.md` for protocol and build references.
