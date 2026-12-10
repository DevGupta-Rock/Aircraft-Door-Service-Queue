# Aircraft Door Service Queue

A standalone Pygame desktop simulation of aircraft turnaround ground services.

## Requirements

- Python 3.10+ (**Python 3.14 supported** — use `pygame-ce`)
- `pygame-ce` ≥ 2.5

```bash
pip install pygame-ce
```

> **Note:** The standard `pygame` package has no wheel for Python 3.13+.
> Use `pygame-ce` (Community Edition) — it is a drop-in replacement and is
> already the package installed when you see `pygame-ce 2.x.x` in the output.

## Run

```bash
python main.py
```

## Features

| Feature | Description |
|---|---|
| **Job Cards** | Sidebar cards for Cabin Cleaning, Catering Loading, Lavatory Servicing, Potable Water — click to queue |
| **Waiting Lane** | Visual staging queue where carts line up and smoothly slide forward |
| **Service Zone** | Animated cart approach → docking → progress ring → departure cycle |
| **Overlap Prevention** | Sequential scheduler assigns non-overlapping time slots; no two carts share the door zone |
| **Timeline** | Live Gantt-style timeline at the bottom with scheduled bars, actual fill, and a playhead |
| **Start / Pause** | Space bar or button toggles simulation play/pause |
| **Reset** | Re-queues all jobs, resets sim clock and cart positions |
| **Export** | Writes a timestamped `service_log_<datetime>.csv` to the project folder |

## Keyboard Shortcuts

| Key | Action |
|---|---|
| `Space` | Start / Pause simulation |
| `R` | Reset timeline |
| `E` | Export service log |
| `Esc` | Quit |

## Architecture

```
main.py
├── Constants & colour palette
├── ServiceJob       — data model for a queued service
├── Scheduler        — overlap-prevention time-slot allocator
├── Button           — reusable UI widget
├── JobCard          — clickable sidebar service card
├── TimelineRenderer — Gantt timeline canvas
└── App              — main game loop, event handling, draw calls
```
