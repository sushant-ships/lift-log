# Lift Log

A workout tracker where every exercise has a 3D demo you can rotate, so you can check your form between sets.

**[Try it](https://sushant-ships.github.io/lift-log/)** (no account, works on a phone)

| Leg press | Bench press |
|---|---|
| ![Leg press demo](data/poster/00.jpg) | ![Bench press demo](data/poster/07.jpg) |

## Why I made it

I use it to check my own form at the gym. That means joint angles, grip and machine position have to be right. A good-looking demo that shows bad form is worse than no demo.

## What it does

- **23 exercises in 3D.** Drag to rotate, switch between side, front and back views, slow it down, or light up the muscles being worked.
- **Set logging.** Shows last session's numbers and warm-up weights, flags personal bests, and runs a rest timer that keeps going when the phone is locked.
- **Progress.** A 3D muscle map of weekly sets, an estimated one-rep max for each lift, and session history you can export and import.
- **Opens offline** after your first visit. A demo you haven't opened yet still needs a connection.

Everything stays in your browser. There is no account and no server.

## How it works

1. **Body.** Python reads the MakeHuman base mesh and skeleton, shapes it, and marks 18 muscle regions on it.
2. **Motion.** Each exercise is a small Python function that says where the hips, hands and feet are at every point in the rep. A pose solver turns that into a rotation for each bone.
3. **Collision check.** The build samples each exercise at 25 positions and measures how far the body sits inside any machine part. More than 2 cm fails. Hands get a little extra room because they wrap around grips.
4. **Browser.** Three.js plays the finished motion, moves the camera and colors the muscles.

The collision check exists because of a real bug. In version 1 the leg press sled passed straight through the legs. Now all 23 exercises have to pass before a change goes live.

## Tech

- **App:** JavaScript, Three.js, HTML and CSS, with a service worker for offline use
- **Pipeline:** Python with NumPy and SciPy
- **Hosting:** GitHub Pages

Built with AI coding tools (Claude Code). I set the requirements, tested it and sent back what was wrong. Build notes are in [`CLAUDE.md`](CLAUDE.md).

## Run it

```
python3 -m http.server 8000
```

Then open http://localhost:8000.

## Credits

Body model: MakeHuman base mesh and rig (CC0). 3D engine: three.js (MIT).
