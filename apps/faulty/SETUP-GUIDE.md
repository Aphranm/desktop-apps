# Faulty - One-Command Setup Guide (Windows)

`faulty` is a JavaFX 21 desktop app (University Campus Facility Fault Reporting &
Maintenance Tracking System). It needs **JDK 21**, **JavaFX 21** and **IntelliJ IDEA**.

`setup-faulty.cmd` is a single, self-contained command that sets up everything on a
PC that has nothing installed, on a PC that already has some of the tools, or on a
PC that already has all of them. Run it once; it opens IntelliJ ready to run.

---

## 1. Quick start (the single command)

The script sits inside the `faulty` folder:

```bat
"C:\Users\aphra\Desktop\Projects\faulty\setup-faulty.cmd"
```

You can also just **double-click `setup-faulty.cmd`** in File Explorer.
The script works from any folder or drive (no need to `cd` into the project first):
it locates the `faulty` project on its own, and can also be copied somewhere else
and run from there.

To give the project to someone else, send them the whole `faulty` folder (it already
contains `setup-faulty.cmd` and this guide). On their PC they double-click
`setup-faulty.cmd`, or run from `cmd`:

```bat
cd /d "D:\wherever\they\put\faulty"
setup-faulty.cmd
```

If the project is stored somewhere else than the script, pass its path as the one
optional argument:

```bat
setup-faulty.cmd "D:\some folder\faulty"
```

**Requirements:** Windows 10/11 (x64), internet only for whatever is missing, and
clicking "Yes" on a Windows UAC prompt if a package has to be installed. It takes a
few minutes on a fresh PC and only a few seconds when everything is already present.

**Before running:** save your work and close IntelliJ IDEA if it is open with
unsaved changes. The script briefly closes IntelliJ (it has to update IntelliJ's own
configuration), then reopens it on the project at the end.

Everything the script does is safe to repeat - run it again any time.

---

## 2. What the single command does

| Step | If the tool is already installed | If the tool is missing |
|------|----------------------------------|------------------------|
| 1. Find project | Looks next to the script, then in Desktop/Projects/faulty, Desktop/faulty, Documents, Downloads, `source\repos`, OneDrive folders and common `C:\` / `D:\` paths, then searches Desktop/Documents/Downloads. Asks you for the path only if all of that fails. | - |
| 2. JDK 21 | Checks `JAVA_HOME`, `PATH`, every JDK already registered in IntelliJ, standard install folders (Eclipse Adoptium, Oracle/Java, Microsoft, BellSoft, Zulu, Corretto, ...) and non-standard folders on fixed drives (for example `D:\jdk21`). Uses the newest JDK 21 found. | Installs Eclipse Temurin 21 with `winget install EclipseAdoptium.Temurin.21.JDK`. If winget is unavailable or fails, downloads Temurin 21 from the Adoptium API into `%LOCALAPPDATA%\FaultyDeps\jdk-21` (no admin rights needed). |
| 3. JavaFX 21 SDK | Checks `JAVAFX_HOME`, `%USERPROFILE%\javafx\javafx-sdk-*`, Downloads/Desktop/Documents and common folders (`C:\javafx*`, `C:\tools\javafx*`, ...). Needs the 21.x SDK (a folder containing `lib\javafx.controls.jar`). | Downloads the latest JavaFX 21 LTS Windows x64 SDK zip from GluonHQ (`openjfx-21.x_windows-x64_bin-sdk.zip`, about 53 MB) and extracts it to `%USERPROFILE%\javafx\javafx-sdk-<version>`. |
| 4. IntelliJ IDEA | Checks `IDEA_HOME`, `PATH`, `Program Files\JetBrains`, `AppData\Local\Programs`, JetBrains Toolbox, the Windows uninstall registry, and non-standard folders on fixed drives (for example `D:\intelji\IntelliJ IDEA 2026.2.3`). Uses the newest version found. | Installs **IntelliJ IDEA Community Edition** (free) with `winget install JetBrains.IntelliJIDEA.Community`. To install Ultimate instead: `set FAULTY_IDEA_PACKAGE=JetBrains.IntelliJIDEA.Ultimate` before running the script. |
| 5. Visual C++ runtime | Checks `vcruntime140.dll` and `msvcp140.dll`. | Installs `Microsoft.VCRedist.2015+.x64` with winget (JavaFX's native DLLs need it). |
| 6. Connect JavaFX + JDK to IntelliJ | Reuses a JDK 21 that is already registered in IntelliJ (for example the entry named `21`). Otherwise registers the detected JDK 21 in IntelliJ's JDK table as `21` (or `21 (2)`, `21 (3)`, ... if that name is taken). | - |
| 7. Configure the project | Writes the IntelliJ project files listed in section 3, including the run configuration with all JavaFX VM options. Old `.idea` files are backed up first. | - |
| 8. Verify | Compiles all sources once with the detected JDK 21 + JavaFX 21 (`javac`). If this fails, the script stops, prints the compiler output and does not open IntelliJ. | - |
| 9. Open IntelliJ | Starts `idea64.exe "<project folder>"`. | - |

When everything is already there, the script simply prints where each tool was found
and re-applies the project configuration (idempotent).

### Files the script writes into the project

| File | Purpose |
|------|---------|
| `.idea/libraries/javafx-sdk-<version>.xml` | Project library pointing at the JavaFX `lib` folder (for example `$USER_HOME$/javafx/javafx-sdk-21.0.12/lib`). Old `javafx*sdk*.xml` library files are replaced so there are no duplicates. |
| `faulty.iml` | Module `faulty`: `src` is the source folder and the module depends on the JavaFX project library. |
| `.idea/modules.xml` | Tells IntelliJ that `faulty.iml` is the module of the project. |
| `.idea/misc.xml` | Project SDK = the registered JDK 21, language level = 21. |
| `.idea/workspace.xml` | Run configuration **`FacilityFaultApp`** (Application, module `faulty`, main class `ui.FacilityFaultApp`, JRE 21) with VM options:<br>`--module-path "<JavaFX lib folder>" --add-modules javafx.controls,javafx.graphics,javafx.base` |
| `.idea/.gitignore` | Default IntelliJ ignore list. |

Before anything is replaced, the old `.idea` folder is copied to
`%LOCALAPPDATA%\FaultyDeps\backups\<date-time>\idea\`. If the script had to change
IntelliJ's global `jdk.table.xml`, that file is backed up there as well.

### Where things are stored

| Item | Location |
|------|----------|
| Setup script (self-contained, ~52 KB) | `faulty\setup-faulty.cmd` |
| JavaFX 21 SDK | existing location if found, otherwise `%USERPROFILE%\javafx\javafx-sdk-<version>` |
| JDK 21 | existing location if found, otherwise installed by winget (normally under `C:\Program Files\Eclipse Adoptium\jdk-21*`) or fallback `%LOCALAPPDATA%\FaultyDeps\jdk-21` |
| IntelliJ IDEA | existing location if found, otherwise installed by winget (normally under `C:\Program Files\JetBrains\...`) |
| Script downloads, fallback JDK, backups | `%LOCALAPPDATA%\FaultyDeps` |

---

## 3. After the script finishes

1. Wait until IntelliJ IDEA finishes indexing (progress bar at the bottom).
   On a brand-new IntelliJ install, accept its first-run prompts if any appear
   (licence/data-sharing); the project opens right after.
2. Check the run configuration list in the top toolbar shows **`FacilityFaultApp`**
   (not "Current File").
3. Click the green **Run** button (or press `Shift+F10`).
4. The window **"University Campus Facility Fault Reporting & Maintenance Tracking
   System"** opens with the sample fault tickets. You can now add, update, filter and
   delete tickets.

Do not use right-click > Run on `FacilityFaultApp.java` for the first run: that creates
a fresh configuration without the JavaFX VM options. Always use the existing
`FacilityFaultApp` configuration.

---

## 4. Troubleshooting

| Problem | What to do |
|---------|------------|
| `Error: JavaFX runtime components are missing` | You started the app with a run configuration that has no JavaFX VM options (for example right-click > Run). Select **`FacilityFaultApp`** in the toolbar and press Run. The script can also restore the configuration - just run `setup-faulty.cmd` again. |
| `javafx.*` imports are red in the editor | Re-run `setup-faulty.cmd`. If it still happens: File > Project Structure > Project and check SDK is a JDK 21; then File > Invalidate Caches... > Invalidate and Restart. |
| `Cannot find JDK '21'` / "Project SDK is not defined" | Re-run `setup-faulty.cmd` (it registers the JDK in IntelliJ). Or set it manually in File > Project Structure > Project > SDK. |
| `Could not find the 'faulty' project` | Pass the full path: `setup-faulty.cmd "C:\full\path\to\faulty"` (the folder that contains `src\ui\FacilityFaultApp.java`). |
| Script closed my IntelliJ | Expected. It has to update IntelliJ's JDK table and the project's `.idea` files. It reopens IntelliJ on the project when done. Save work before running it. |
| `winget is not available` / winget install fails | The script falls back to a direct JDK download and still configures everything if a JDK 21 already exists somewhere. If JavaFX/IntelliJ could not be installed: install **JDK 21** from <https://adoptium.net/temurin/releases/?version=21>, **JavaFX 21 SDK (Windows x64)** from <https://gluonhq.com/products/javafx/> (extract to `%USERPROFILE%\javafx\javafx-sdk-<version>`), and **IntelliJ IDEA** from <https://www.jetbrains.com/idea/download/>, then run `setup-faulty.cmd` again - it will detect them and finish the wiring. |
| Company policy blocks the script / PowerShell | The wrapper only uses built-in Windows PowerShell 5.1. If it is blocked, follow the manual fallback steps below. |
| SmartScreen shows a warning for `setup-faulty.cmd` | It is a plain text script you can read in Notepad. If you trust where you got it: More info > Run anyway. |
| Download seems stuck | Large downloads (JDK ~190 MB, IntelliJ ~1 GB) run through winget/curl with progress output. Check your internet connection/proxy and run the script again; already downloaded pieces are reused or redownloaded cleanly. |
| I upgraded/changed JavaFX or JDK later | Just run `setup-faulty.cmd` again. It picks up the new JDK 21 / JavaFX 21, rewrites the library, run configuration and `misc.xml`, and backs up the previous `.idea`. |

### Manual fallback (without the script)

1. Install **JDK 21** (Eclipse Temurin recommended).
2. Download **JavaFX 21 SDK** for Windows x64 from <https://gluonhq.com/products/javafx/>
   and extract it to `%USERPROFILE%\javafx\javafx-sdk-21.x` (the folder that contains
   `lib\javafx.controls.jar`).
3. Install **IntelliJ IDEA** (Community or Ultimate) and open the `faulty` folder.
4. File > Project Structure > Project: **SDK** = your JDK 21, **Language level** = 21.
5. File > Project Structure > Libraries > `+` > Java: select the JavaFX `lib` folder,
   name it `javafx-sdk-21`, and make sure the `faulty` module depends on it.
6. Run > Edit Configurations... > `+` > Application:
   - Name: `FacilityFaultApp`
   - Main class: `ui.FacilityFaultApp`
   - Module: `faulty`
   - JRE: 21
   - VM options:
     `--module-path "C:\Users\<you>\javafx\javafx-sdk-21.x\lib" --add-modules javafx.controls,javafx.graphics,javafx.base`
7. OK, then Run.

---

## 5. Cleanup (optional)

- Remove the downloaded backups/cache: delete `%LOCALAPPDATA%\FaultyDeps`.
- Remove the JavaFX SDK the script installed: delete `%USERPROFILE%\javafx` (only if you
  don't use JavaFX elsewhere).
- Packages installed by the script can be removed normally from
  Settings > Apps (e.g. "Eclipse Temurin JDK with Hotspot 21", "IntelliJ IDEA
  Community Edition", "Microsoft Visual C++ 2015-2022 Redistributable (x64)").
- The script itself adds nothing to startup and runs nothing in the background.

---

## 6. Notes

- The script is a `.cmd` wrapper with an embedded PowerShell 5.1 script, so it is one
  file and needs no separate `.ps1`.
- It is intentionally "opinionated": it rewrites `faulty.iml` and the project's
  `.idea\*.xml` files every time it runs so the project is always wired correctly.
  Keep project-specific IntelliJ settings in mind (the old `.idea` is backed up).
- It targets 64-bit Windows. The JavaFX download is the `windows-x64` SDK.
- The app's stylesheet `/ui/styles.css` is not part of the project; the app falls back
  to inline styling and works fine. The two `javac` notes about deprecated API and
  unchecked operations are harmless.
