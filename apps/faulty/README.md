# Faulty — University Campus Facility Fault Reporting & Maintenance Tracking System

**A JavaFX 21 desktop app for logging, prioritising, assigning and resolving facility faults across a university campus — classrooms, labs, dormitories, lighting, plumbing and network.**

Built with **Java 21 + JavaFX 21**. Source-only release (no installer).

[Full one-command setup guide →](SETUP-GUIDE.md)

---

## Features

- **Fault ticket management** — create, update and delete tickets with ticket ID, building/room location, fault category, fault type, priority, status, assigned technician / handling note, and description.
- **Emergency vs standard faults** — `StandardFault` and `EmergencyFault` ticket types. Emergency tickets are highlighted in red/bold and carry a **response SLA target in hours** (shown in the *Handling / SLA* column).
- **Live dashboard** — total, open and resolved ticket counters update as you work.
- **Search & filters** — search by ID, location or description; filter by status, category, or "open/emergency only".
- **Status workflow** — Open → In Progress → Resolved, with colour-coded status text in the table.
- **Table view** — colour-coded status and priority columns, sortable rows, row selection populates the detail form for quick editing.
- **Input validation** — required fields and positive-integer priority are enforced with clear messages.
- **Clean layered design** — `model` (tickets), `service` (`MaintenanceService` business logic + filtering), `ui` (`FacilityFaultApp` JavaFX interface).

---

## Quick Start (Windows, one command)

1. Clone/download this repository.
2. Open the `apps\faulty` folder and **double-click `setup-faulty.cmd`** (or run it from a terminal).
3. The script finds or installs everything missing — **JDK 21** (Eclipse Temurin), **JavaFX 21 SDK** and **IntelliJ IDEA Community** — registers the JDK, writes the IntelliJ run configuration with the JavaFX VM options, compiles the project to verify it, and opens it in IntelliJ IDEA.
4. Press **Run** on the `FacilityFaultApp` run configuration.

It is safe to run the script again at any time (idempotent). Full details, what it installs and how it works: **[SETUP-GUIDE.md](SETUP-GUIDE.md)**.

> Requires Windows 10/11 x64, internet only for whatever is missing, and clicking "Yes" on a UAC prompt if a package has to be installed.

### Manual run (any OS with JDK 21 + JavaFX 21)

```bash
# From apps/faulty
javac --module-path "C:\path\to\javafx-sdk-21\lib" --add-modules javafx.controls -d out $(find src -name "*.java")
java --module-path "C:\path\to\javafx-sdk-21\lib" --add-modules javafx.controls -cp out ui.FacilityFaultApp
```

In IntelliJ IDEA, add the JavaFX `lib` folder as a library and set VM options:

```text
--module-path "C:\path\to\javafx-sdk-21\lib" --add-modules javafx.controls
```

---

## Project Structure

```text
faulty/
├── src/
│   ├── model/
│   │   ├── Identifiable.java      # interface: getId()
│   │   ├── FaultTicket.java       # abstract base ticket (id, location, category, priority, status, description)
│   │   ├── StandardFault.java     # standard fault ticket
│   │   └── EmergencyFault.java    # emergency fault ticket
│   ├── service/
│   │   └── MaintenanceService.java # CRUD, filtering, dashboard counts, validation
│   └── ui/
│       └── FacilityFaultApp.java  # JavaFX UI (form, table, dashboard, filters, status bar)
├── setup-faulty.cmd               # self-contained Windows setup (PowerShell embedded)
├── SETUP-GUIDE.md                 # detailed setup documentation
└── README.md
```

---

## Using the App

1. **Log Fault** — fill in location, category, fault type, priority, status, technician/handling and description, then click **Log Fault**.
2. **Update Ticket** — select a row in the table, edit the fields, click **Update Ticket**.
3. **Delete Ticket** — select a row and click **Delete Ticket**.
4. **Search / Filter** — type in the search box or pick a status/category filter; the counters reflect the filtered view.
5. **Clear** — reset the form and filters.

---

## Keywords

Faulty, campus facility management, facility fault reporting, maintenance tracking system, university maintenance, fault ticket, JavaFX 21, Java 21, JDK 21, IntelliJ IDEA, desktop application, Java project, student project, CRUD, TableView, MVC, OOP.
