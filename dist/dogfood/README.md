# AILang CAD — test drive

Early CAD shell for design feedback. Linux x86_64. This is the same program as `./CAD/scripts/run_cad_app.sh` in the repo: a compiled Gtk window and the `cad_app.x` kernel.

Not a product release. Expect crashes and unfinished tools. Do not use it for production parts.

## Install (Ubuntu, Debian, Pop!_OS, and other Linux)

From the unzipped folder:

```bash
bash install.sh
bash scripts/run_dogfood.sh
```

`install.sh` uses sudo. It installs the desktop libraries and PostgreSQL, creates database `cad_db`, and a login role named `bob`. The shipped binary always connects as `bob` on port 5432. Your Linux user name does not have to be bob. The role is trusted only from this machine, and only for `cad_db`.

| System | Packages |
|--------|----------|
| Ubuntu / Debian / Pop!_OS | `apt` — `libgtk-3-0` (or `libgtk-3-0t64`), `postgresql` |
| Fedora | `dnf` — `gtk3`, `postgresql-server` |
| Arch | `pacman` — `gtk3`, `postgresql` |

You need a graphical session (X11 or XWayland). Wayland-only with no X socket will not open a window.

| Flag | Meaning |
|------|---------|
| `--run` | Install, then launch CAD |
| `--deps-only` | Packages only, no database |
| `--no-sudo` | Skip package install and database setup |
| `--full` | Clone the monorepo and rebuild (not needed for this zip) |

## What to try

Orbit with the left button, zoom with the wheel, sketch with a click. Right button cancels. The tool bars come from the Gtk window.

A sample sketch is in `samples/`. File → Import DXF, or:

```bash
bash scripts/cad_cmd.sh import --path samples/diamond.dxf --wait
bash scripts/cad_shot.sh /tmp/view.png
```

## Feedback

What felt wrong, slow, or unlike the CAD tool you use:

- Sketching on a face versus starting on a plane
- Pad, cut, loft, fillet, and where the command should live
- The browser tree, the timeline, and file open/save
- Anything that crashed, and what you had just done

Session log after a crash: `/tmp/cad_app/session.log` (previous run is `session.prev.log`).

GitHub: https://github.com/AiLang-Author/Ailang-Self-Hosting-

Contact: smc.collins1977@gmail.com

License: SCSL v1.0 (`LICENSE`). Personal and academic use is free. Commercial use needs a license.

Thanks — Sean / 2 Paws Machine and Engineering
