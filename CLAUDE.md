# Lift Log: notes for whoever works on this next

Static site on GitHub Pages (branch `main`, root): https://sushant-ships.github.io/lift-log/
Owner: Sushant. Style rules he gave: short plain answers, no em dashes, ask if unclear.

**Read `CONTEXT.md` first.** It has what the owner asked for, what he rejected, and what is still open.

## What it is
A workout tracker for his "4 Days Upper Lower" cut program (Legs, Upper A, Upper B, Arms + Shoulders) with a
real-time 3D form demo on every exercise. He uses the demos to check his own form, so machine layout and joint
angles matter more than decoration. He liked the muscle-highlight look of anatomy apps (Pennate) and the
MacroFactor "Levels" body map.

## Layout
- `index.html`            the whole app (generated, do not hand-edit; edit `pipeline/site/index.tpl.html`)
- `js/viewer.js`          bundled three.js viewer (generated from `pipeline/web/viewer.js`)
- `data/char.*`           the body: mesh, skeleton, skin weights, per-vertex muscle masks
- `data/ex/NN.bin`        one file per exercise: 25 pose samples (bone rotations) + machine parts
- `data/poster/NN.jpg`    still shown before the 3D canvas takes over
- `sw.js`, `manifest.webmanifest`  offline + installable
- `pipeline/`             everything that generates the above

## Pipeline (`pipeline/build_all.sh` runs all of it)
1. `build_char.py`  reads the MakeHuman base mesh + default rig + weights (CC0 data files from
   github.com/makehumancommunity/mpfb2, folder `src/mpfb/data`; clone it to `pipeline/mpfb2` or set `MPFB_DATA`).
   It parses the files directly with numpy. It does NOT install or enable the MPFB Blender add-on.
   Applies the male/young/muscular macro targets, keeps 74 bones, paints 18 soft muscle masks and shorts.
2. `scene.py`       vector helpers, the pose solver (`solve(pose)` -> joint positions + a world rotation per bone),
   skinning in numpy, machine primitives (box / cylinder / sphere), and `penetration()` for the clipping check.
3. `ex_defs.py`     the 23 exercises. Each has `build()` (static machine), `pose(s)` (s=0 stretched/start, s=1
   contracted), `dyn(D, J, s)` (moving machine parts placed from the solved joints).
4. `bake.py`        samples each exercise, writes `out/ex/NN.bin`, and prints a clipping report. A line that is not
   "OK" means some body part sits more than 2 cm inside a machine part (hands get 3 cm extra because they wrap
   grips; cables are ignored). Keep it at 23 of 23 clean.
5. `web/viewer.js`  three.js viewer: skinned mesh, slerp between samples at display frame rate, orbit drag,
   view presets, muscle highlight, weekly-sets heat map.
6. `site/build_site.py` + `site/poster.js`  assemble the site and render posters in headless Chromium.

Coordinates in Python: x forward, y = character's left, z up, metres. Converted to three.js (y up) in `bake.py`.

## Pose keys (see `scene.solve`)
`P` hip centre, `t=(th, al)` torso direction, `yaw`, `curl` (spine flexion), `nod`;
hands: `lh/rh` palm grip targets + `lep/rep` elbow poles, or angle pairs `ua/fa`;
grip: `g` bar axis through the palm, `pn` which way the palm should face, `fist`;
feet: `lf/rf` ankle targets + `lkp/rkp` knee poles, or explicit `lkn/lan`; `ft` sole direction.

## Checks to run after any change
- `python3 bake.py`  -> every line "OK"
- `node site/sheet.js <dir> default <ids>` then `python3 site/sheet_montage.py <dir> <ids>` -> look at the poses
- `node site/site_test.js` against a local server on port 8733 -> logs a set, timer, finish, progress; no page errors

## Known limits / ideas
- Machines are generic versions of each machine type, not scans of his gym's exact units. If he sends photos,
  match pad, pivot and handle positions in `ex_defs.py`.
- The body is one smooth skin with coloured muscle regions, not a cut-away anatomical model with fibres.
- Wrists are kept straight; no facial animation; feet are bare.
- Data lives in localStorage on the device (keys `ll_sessions`, `ll_draft`, `ll_timer`, `ll_sel`). No sync.
  He has a Supabase project for another app (Focus Log); sync could be added the same way if he asks.
