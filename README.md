# BookMend

BookMend is a desktop bench for planning the repair of binding edges on a paper archive volume. It compares the surveyed clearance of the existing spine with a proposed assembly of paper guards and a full-length removable lining.

## Start

With Python 3.11+ and Tk 8.6, run `python -m bookmend` from the repository. The application ships with three synthetic survey samples and a small synthetic material catalog. No network, service or account is needed. The bench keeps the current trial in memory until the window closes or another sample is opened.

## Two measurements of the same spine

When the archive's back is arched, the straight rule laid along the axis reads shorter than the soft tape pressed against the curved back, and the difference is not the same everywhere. Each survey interval therefore keeps both its straight-rule position (`start`–`end`) and its own taped length (`tape_mm`). Leave `tape_mm` blank only when the volume lies flat.

Every loss, guard and trial band keeps the straight-rule positions that identify it. A cut blank takes the taped length of exactly the intervals it covers, plus the chosen physical lap at each end (the lap also adds to the missing edge depth). The whole volume is never rescaled by a single factor. Stock, tray and cutting outputs use those taped lengths; the spine map and the fit inspection keep the axis positions and show both figures.

## Walk through a repair

1. Open **Estuary ledger**. Its 65–105 mm spine interval has only 160 µm before repair. Under normal tension it needs 200 µm of reserve. The default trial leaves 30 µm of slack where G06 and G19 overlap.
2. Select G06, change its stock to `strong`, and choose **Apply guard**. It still passes its local cutting check. The thicker guard turns part of the trial band red. Click the affected band to see the active layers and reserve. Export becomes unavailable.
3. Put `kozo` back and apply. Try `cross` to see how a rejected guard becomes an uncovered loss. To model a fresh clearance measurement, select a spine interval and apply its trial reading. The original column on the map retains the survey reading.
4. With an assemblable trial, export the SVG. Each group identifies a blank, its material, the straight-rule extent and the taped cut length; the rectangle is drawn at 1:1 to the taped length and the arrow follows the fiber direction. Print at actual size and check the 20 mm scale line before cutting.
5. Open **Arched parish roll** to see the two measurements disagree. Its 150 mm axis spans 162 mm on the tape, and A12 is cut to 28.8 mm taped length for a 28 mm axis extent.

Spine positions run from the head to the tail in millimetres. An arched interval's taped length divides over its axis extent, so a blank is neither stretched nor shrunk by the whole volume. A guard extends by the chosen lap at both ends of its measured loss and adds one lap to the missing edge depth. The bench requires a 3 mm minimum lap and a blank fully on the spine. It checks stock dimensions, grain direction, reversible rating and tension. A dry-fit band accumulates the material gauges wherever accepted blanks overlap. It passes when trial clearance covers that stack plus the tension reserve. Both the material ratings and the sizing rules are synthetic workshop rules.

## Public tests

```bash
python3 -B -m unittest discover -s tests -p 'test_bench.py' -v
xvfb-run -a -s '-screen 0 1280x850x24' python3 -B -m unittest discover -s tests -p 'test_desktop.py' -v
```

The desktop test uses the real Tk widgets and supplies an isolated path for the save dialog. On a system with a desktop display, run the second Python command directly.

## Workshop tools

Save a case to retain both the original survey and the current trial, including the tape lengths. Survey intake checks exact CSV readings and losses before opening a new trial; the reading table has a `tape_mm` column that may be blank when the back is flat. The inventory records material properties, supplier lots, sheet balances and their movements. Use the inventory button to make new material keys selectable in the current trial. Set BOOKMEND_INVENTORY to choose the inventory file.

Stock planning places the current rectangular blanks (at their taped lengths) on entered supplies, without changing the chosen materials. The tray check is a separate physical staging estimate. The fit inspection lists intervals and part notes from the existing bench calculation and can print a working report with both the axis extent and the taped length.

The additional tools verify a measuring gauge against reference blocks, size a storage folder and its physical SVG folds, maintain a local envelope of actual repair photographs, and record a signed return checklist. These records are stored separately from the repair measurements.
