# Context from the chat that built this (so a new session does not start cold)

Read this with `CLAUDE.md`. It records what the owner asked for, what he rejected, and what is still open.

## How he wants to work
- Short, plain, execution-focused answers. No motivational filler. No em dashes.
- Ask when something is unclear instead of guessing.
- He wants accuracy over decoration: "I need you to be accurate." State what was checked and what was not.

## Why the animations exist
He uses them to check his own form in the gym. So joint angles, range of motion, grip, pad and pivot positions
matter most. A pretty but wrong demo is a failure.

## History of what he asked for, in order
1. A PDF of the program for a friend, then "good visualization", then exercise pictures.
2. "I want animations not real people."
3. "Make it aesthetic, or even better make a website like MacroFactor workouts that tracks everything."
4. He liked the black line-drawing style of the first version, and wanted a real website on its own URL.
5. Then: make it "100x better", realistic like the Pennate 3D anatomy model, with a body map like MacroFactor
   "Levels" (average weekly sets per muscle, blue scale). Complaints about version 1:
   - frame rate too low, looked laggy (the old videos doubled frames on the lowering phase)
   - on the 45 degree leg press the sled went through the legs. "Just make sure nothing like that."
6. Asked how to change RIR on a set. It is now a tap-to-pick number per set.

## The program the site tracks ("4 Days Upper Lower", 6 cycles, deload in cycle 6)
Rules he set: every exercise in the 4 to 10 rep range, no supersets, max 3 sets per exercise in practice
(he said 4 sets on one exercise is not what he wants; torso rotation is 4 only because it is 2 per side),
no extra leg work on upper days.
Machine choices he made, which the demos must respect:
- Shoulder press is a plate-loaded machine, not a barbell overhead press.
- Row is a plate-loaded machine with neutral grip, not pin-loaded.
- Machine pullover (plate-loaded) replaces lat pulldown.
- Lateral raises are machine only.
- Pull-ups are machine-assisted, overhand grip. Weight logged is the assistance, so lower is better.
- Bench is touch and go on both days: heavy 4 to 6 on Upper A, about 10 percent lighter for 6 to 8 on Upper B.
- Leg press is the 45 degree sled type; calf raises are done on the same machine.
The exact sets, reps, RIR, rest and warm-up schemes are in `pipeline/site/program.json`.

## Open items he may ask for next
- Match the machines to his gym's real units. They are generic versions of each machine type. Ask him for
  photos and adjust pad, pivot and handle positions in `pipeline/ex_defs.py`.
- More realistic look. He pointed at a cut-away anatomy model with visible muscle fibres. The current body is a
  smooth skin with coloured muscle regions. Getting closer needs a different model or textures.
- Check on a real phone. So far it was tested in a phone-sized test browser and on his desktop GPU only.
- Offline mode (service worker) was not confirmed working in a normal browser.
- Sync across devices. Data is in localStorage only. He has Supabase experience from another app.
- The first version's line-drawing videos were removed. If he misses that style, a toon or outline material
  on the 3D model is the cheap way to bring it back.

## Hard rules for whoever continues
- Keep `python3 pipeline/bake.py` at 23 of 23 "OK" (the clipping check) before pushing.
- Look at the result before saying it is fixed: render the sheets, do not trust the numbers alone.
- Do not install or enable the MPFB Blender add-on. The pipeline reads the MakeHuman data files directly.
- Pushing to `main` deploys the live site. He asked for that workflow.
