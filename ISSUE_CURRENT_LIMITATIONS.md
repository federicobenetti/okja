# Issue: OpenSCAD setup blocks production, with current workflow limitations

## Summary

The app cannot validate designs or generate a production batch unless it can
find and run OpenSCAD. In the current Debian-based development environment,
OpenSCAD was not available on `PATH` and `OPENSCAD_PATH` was unset, so the app
displayed:

> OpenSCAD not found. Install it or set OPENSCAD_PATH (see README).

This is a required runtime dependency, not an optional feature: OpenSCAD is
used to measure lettering and render the STL models.

## Reproduction and impact

1. Start the app in an environment without OpenSCAD installed or configured.
2. Upload a valid order CSV.
3. Observe the missing-executable message in the sidebar.

The app disables **Validate designs** and **Generate STL batch** when the
executable cannot be found. Orders cannot proceed to production in this state.

The executable lookup checks `OPENSCAD_PATH`, the `openscad`/`openscad.com`
commands on `PATH`, and standard macOS and Windows locations. It does not
search arbitrary installation directories. Setting `OPENSCAD_PATH` to the
executable itself or installing OpenSCAD in a searched location is the
workaround. The Debian-based development-container setup now installs
OpenSCAD and Liberation Sans; an existing container must be rebuilt to apply
that setup.

## Current application limitations

- **Product scope:** The catalogue and interface currently support the
  `nameplate` product only, with oval or rounded-rectangle bases.
- **Order input:** Orders must use the app's UTF-8 CSV format; there is no
  marketplace export importer. CSV files are limited to 1 MB and 500 total
  print units, with up to 100 units per row.
- **Name support:** Names are limited to 25 characters and a tested Latin
  character repertoire, with spaces, hyphens, and apostrophes as separators.
  Other writing systems, digits, emoji, and arbitrary punctuation are
  rejected.
- **External rendering dependency:** OpenSCAD 2021.01 or newer and
  Liberation Sans Bold are required for expected rendering. The app does not
  bundle OpenSCAD or fonts. Missing or substituted fonts can change the
  result.
- **Fit checks are geometric, not print certification:** The engine measures
  the generated lettering mesh and checks its bounding-box fit against the
  base. It does not verify glyph-by-glyph font coverage, minimum stroke
  thickness, readability, adhesion, or structural strength. Oval fitting is
  intentionally conservative.
- **Export stops at STL:** The app creates one STL per ordered unit and a CSV
  manifest in a ZIP. It does not arrange print plates, assign filament or
  AMS colours, slice models, create G-code, or submit prints.
- **Manual printer workflow and review:** Users must import the STLs into
  Bambu Studio, arrange plates, select printer/material settings, review the
  sliced preview, and verify a prototype before production. STL files must
  not be sent directly to the printer.

## Resolution / acceptance criteria

- In a newly created or rebuilt Debian-based development container, the app
  can find OpenSCAD without a manual `OPENSCAD_PATH` setting.
- The missing-OpenSCAD message remains clear and production actions remain
  unavailable when OpenSCAD is genuinely absent.
- Users are informed that the app exports geometry only and that fit
  validation does not replace print and material testing.
