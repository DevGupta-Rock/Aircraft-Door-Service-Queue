# IBM Bob Usage Guide - Aircraft Door Service Queue

This document outlines how **IBM Bob** was applied to build the **Aircraft Door Service Queue** application using Pygame.

## 1. Role & Persona Definition
IBM Bob acted as a **Senior Pygame Developer** skilled in timeline scheduling animations, queue state machines, and visual service workflow rendering in Pygame.

## 2. Prompt Engineering Strategy
* **Queue Scheduling Engine:** Instructed Bob to manage vehicle arrival times and service durations, preventing door overlap collisions.
* **Pygame Rendering Loop:** Maintained a smooth 60fps simulation loop animating service carts moving from the staging lane to the aircraft door.

## 3. Iterative Refinement & Collaboration Workflow
1. **Pygame Window Setup:** Initialized an apron turnaround workstation canvas.
2. **Cart Sprites:** Created animated vehicle sprites representing catering and cleaning trucks.
3. **Timeline Manager:** Added start/pause simulation controls and a completion progress bar.

## 4. Verification & Testing
Tested overlap prevention logic and verified animation smoothness across multiple queued vehicles.