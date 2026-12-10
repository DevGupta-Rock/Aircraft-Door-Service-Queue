"""
Aircraft Door Service Queue
A standalone Pygame desktop simulation of aircraft turnaround ground services.
"""

import pygame
import math
import csv
import os
import time
from collections import deque
from datetime import datetime

# ─────────────────────────────────────────────
#  CONSTANTS  — window & layout
# ─────────────────────────────────────────────
WINDOW_W  = 1100
WINDOW_H  = 700
FPS       = 60
TITLE     = "Aircraft Door Service Queue"

SIDEBAR_W  = 230          # left panel
TIMELINE_H = 145          # bottom timeline strip
CANVAS_X   = SIDEBAR_W
CANVAS_Y   = 0
CANVAS_W   = WINDOW_W - SIDEBAR_W          # 870
CANVAS_H   = WINDOW_H - TIMELINE_H        # 555
TIMELINE_Y = WINDOW_H - TIMELINE_H        # 555

# ─────────────────────────────────────────────
#  COLOUR PALETTE
# ─────────────────────────────────────────────
C_BG             = (15,  20,  30)
C_SIDEBAR_BG     = (20,  27,  42)
C_SIDEBAR_BORDER = (40,  55,  80)
C_CANVAS_BG      = (18,  24,  36)
C_TIMELINE_BG    = (12,  17,  28)
C_ACCENT         = (0,  180, 220)
C_ACCENT2        = (255, 165,   0)
C_SUCCESS        = (60,  200, 100)
C_DANGER         = (220,  60,  60)
C_TEXT           = (210, 220, 235)
C_MUTED          = (100, 115, 140)
C_WHITE          = (255, 255, 255)
C_CARD_BG        = (28,  38,  58)
C_CARD_HOVER     = (36,  50,  75)
C_CARD_BORDER    = (50,  70, 100)
C_BTN_BG         = (30,  45,  70)
C_BTN_HOVER      = (45,  65, 100)
C_BTN_ACTIVE     = (0,  140, 175)
C_RUNWAY         = (35,  45,  60)
C_GATE_LINE      = (255, 200,  50)
C_AIRCRAFT       = (160, 175, 200)
C_WAITING        = (60,  80, 110)

C_CART_COLORS = {
    "Cabin Cleaning":     (80,  180, 255),
    "Catering Loading":   (255, 165,  50),
    "Lavatory Servicing": (160, 100, 220),
    "Potable Water":      (50,  210, 130),
}

# ─────────────────────────────────────────────
#  SERVICE DEFINITIONS
# ─────────────────────────────────────────────
SERVICES = {
    "Cabin Cleaning":     {"duration": 12, "short": "CLN"},
    "Catering Loading":   {"duration":  8, "short": "CTR"},
    "Lavatory Servicing": {"duration":  6, "short": "LAV"},
    "Potable Water":      {"duration":  5, "short": "H2O"},
}

# ─────────────────────────────────────────────
#  PHYSICS / POSITIONING
# ─────────────────────────────────────────────
CART_SPEED    = 3.0          # px / frame
DOOR_X_REL    = 0.42         # fraction of CANVAS_W
DOOR_Y_REL    = 0.48         # fraction of CANVAS_H
QUEUE_SPACING = 65           # px between waiting carts
CART_SIZE     = 32           # circle radius

# ─────────────────────────────────────────────
#  SIMULATION STATES
# ─────────────────────────────────────────────
STATE_IDLE      = "idle"
STATE_APPROACH  = "approach"
STATE_SERVICING = "servicing"
STATE_DEPARTING = "departing"
STATE_DONE      = "done"

SIM_STOPPED = "stopped"
SIM_RUNNING = "running"
SIM_PAUSED  = "paused"


# ─────────────────────────────────────────────
#  SERVICE JOB  model
# ─────────────────────────────────────────────
class ServiceJob:
    _id_counter = 0

    def __init__(self, service_name: str):
        ServiceJob._id_counter += 1
        self.job_id  = ServiceJob._id_counter
        self.name    = service_name
        self.color   = C_CART_COLORS[service_name]
        self.duration = SERVICES[service_name]["duration"]
        self.short   = SERVICES[service_name]["short"]

        self.scheduled_start: float | None = None
        self.scheduled_end:   float | None = None
        self.actual_start:    float | None = None
        self.actual_end:      float | None = None

        self.state    = STATE_IDLE
        self.x        = 0.0
        self.y        = 0.0
        self.target_x = 0.0
        self.target_y = 0.0
        self.progress = 0.0

    def log_dict(self):
        return {
            "Job ID":       self.job_id,
            "Service":      self.name,
            "Duration (s)": self.duration,
            "Sched Start":  f"{self.scheduled_start:.1f}s" if self.scheduled_start is not None else "-",
            "Sched End":    f"{self.scheduled_end:.1f}s"   if self.scheduled_end   is not None else "-",
            "Actual Start": f"{self.actual_start:.1f}s"    if self.actual_start    is not None else "-",
            "Actual End":   f"{self.actual_end:.1f}s"      if self.actual_end      is not None else "-",
            "Status":       self.state,
        }


# ─────────────────────────────────────────────
#  SCHEDULER  — overlap-free slot allocator
# ─────────────────────────────────────────────
class Scheduler:
    GAP = 1.5  # seconds gap between services

    def __init__(self):
        self.next_available = 0.0

    def schedule(self, job: ServiceJob):
        job.scheduled_start = self.next_available
        job.scheduled_end   = job.scheduled_start + job.duration
        self.next_available = job.scheduled_end + self.GAP

    def reschedule_all(self, jobs: list):
        self.next_available = 0.0
        for j in jobs:
            self.schedule(j)

    def reset(self):
        self.next_available = 0.0


# ─────────────────────────────────────────────
#  DRAW HELPERS
# ─────────────────────────────────────────────
def draw_rounded_rect(surf, color, rect, radius=8, border=0, border_color=None):
    pygame.draw.rect(surf, color, rect, border_radius=radius)
    if border and border_color:
        pygame.draw.rect(surf, border_color, rect, border, border_radius=radius)


def draw_text(surf, text, font, color, x, y, anchor="topleft"):
    img = font.render(text, True, color)
    r   = img.get_rect(**{anchor: (x, y)})
    surf.blit(img, r)
    return r


def draw_aircraft(surf, cx, cy, scale=1.0):
    """Simple top-down aircraft silhouette."""
    s = scale
    fuselage = [
        (cx,        cy - 80*s),
        (cx + 12*s, cy - 54*s),
        (cx + 14*s, cy + 36*s),
        (cx +  7*s, cy + 62*s),
        (cx,        cy + 70*s),
        (cx -  7*s, cy + 62*s),
        (cx - 14*s, cy + 36*s),
        (cx - 12*s, cy - 54*s),
    ]
    pygame.draw.polygon(surf, C_AIRCRAFT, fuselage)
    pygame.draw.polygon(surf, C_MUTED,    fuselage, 1)

    wing_l = [
        (cx - 13*s, cy -  8*s),
        (cx - 80*s, cy + 18*s),
        (cx - 70*s, cy + 36*s),
        (cx - 13*s, cy + 26*s),
    ]
    wing_r = [
        (cx + 13*s, cy -  8*s),
        (cx + 80*s, cy + 18*s),
        (cx + 70*s, cy + 36*s),
        (cx + 13*s, cy + 26*s),
    ]
    for poly in (wing_l, wing_r):
        pygame.draw.polygon(surf, C_AIRCRAFT, poly)
        pygame.draw.polygon(surf, C_MUTED,    poly, 1)

    tail_l = [
        (cx -  7*s, cy + 50*s),
        (cx - 30*s, cy + 68*s),
        (cx - 24*s, cy + 74*s),
        (cx -  7*s, cy + 62*s),
    ]
    tail_r = [
        (cx +  7*s, cy + 50*s),
        (cx + 30*s, cy + 68*s),
        (cx + 24*s, cy + 74*s),
        (cx +  7*s, cy + 62*s),
    ]
    for poly in (tail_l, tail_r):
        pygame.draw.polygon(surf, C_AIRCRAFT, poly)

    # Door marker
    dx = int(cx - 14*s)
    dy = int(cy - 15*s)
    pygame.draw.rect(surf, C_GATE_LINE, (dx - 3, dy - 5, 6, 10), border_radius=2)


def draw_service_cart(surf, job: ServiceJob, font_small):
    x, y = int(job.x), int(job.y)
    cs   = CART_SIZE

    # glow surface (SRCALPHA)
    glow_surf = pygame.Surface((cs * 4, cs * 4), pygame.SRCALPHA)

    if job.state == STATE_SERVICING:
        gr = int(cs * 1.3 + 3 * math.sin(time.time() * 5))
        pygame.draw.circle(glow_surf, (*job.color, 55), (cs * 2, cs * 2), gr)

    pygame.draw.circle(glow_surf, job.color, (cs * 2, cs * 2), cs - 2)
    pygame.draw.circle(glow_surf, C_WHITE,   (cs * 2, cs * 2), cs - 2, 2)

    # Progress arc during servicing
    if job.state == STATE_SERVICING and job.progress > 0:
        arc_rect = pygame.Rect(4, 4, (cs * 2 - 4) * 2 - 4, (cs * 2 - 4) * 2 - 4)
        end_angle = -math.pi / 2 + job.progress * 2 * math.pi
        try:
            pygame.draw.arc(glow_surf, C_WHITE, arc_rect, -math.pi / 2, end_angle, 3)
        except Exception:
            pass

    surf.blit(glow_surf, (x - cs * 2, y - cs * 2))
    draw_text(surf, job.short, font_small, C_WHITE, x, y, anchor="center")


# ─────────────────────────────────────────────
#  BUTTON  widget
# ─────────────────────────────────────────────
class Button:
    def __init__(self, rect, label,
                 color=C_BTN_BG, hover_color=C_BTN_HOVER,
                 active_color=C_BTN_ACTIVE, text_color=C_TEXT):
        self.rect         = pygame.Rect(rect)
        self.label        = label
        self.color        = color
        self.hover_color  = hover_color
        self.active_color = active_color
        self.text_color   = text_color
        self.hovered      = False
        self.enabled      = True

    def draw(self, surf, font):
        if not self.enabled:
            col = C_MUTED
            tc  = (80, 80, 80)
        elif self.hovered:
            col = self.hover_color
            tc  = C_WHITE
        else:
            col = self.color
            tc  = self.text_color
        draw_rounded_rect(surf, col, self.rect, radius=6,
                          border=1, border_color=C_SIDEBAR_BORDER)
        draw_text(surf, self.label, font, tc,
                  self.rect.centerx, self.rect.centery, anchor="center")

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos) and self.enabled
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos) and self.enabled:
                return True
        return False


# ─────────────────────────────────────────────
#  JOB CARD  widget
# ─────────────────────────────────────────────
class JobCard:
    HEIGHT = 60

    def __init__(self, service_name: str, y: int):
        self.name    = service_name
        self.color   = C_CART_COLORS[service_name]
        self.info    = SERVICES[service_name]
        self.rect    = pygame.Rect(6, y, SIDEBAR_W - 12, self.HEIGHT)
        self.hovered = False
        self.count   = 0

    def draw(self, surf, font_med, font_small):
        bg = C_CARD_HOVER if self.hovered else C_CARD_BG
        draw_rounded_rect(surf, bg, self.rect, radius=7,
                          border=1, border_color=self.color)
        # colour strip
        strip = pygame.Rect(self.rect.x, self.rect.y, 4, self.rect.height)
        pygame.draw.rect(surf, self.color, strip, border_radius=4)

        tx = self.rect.x + 12
        ty = self.rect.y + 7
        draw_text(surf, self.name,  font_med,   C_TEXT,  tx, ty)
        draw_text(surf, f"{self.info['duration']}s  |  x{self.count} queued",
                  font_small, C_MUTED, tx, ty + 22)

        # "+" badge
        pr = pygame.Rect(self.rect.right - 30, self.rect.centery - 12, 24, 24)
        col = self.color if self.hovered else C_CARD_BORDER
        pygame.draw.rect(surf, col, pr, border_radius=5)
        draw_text(surf, "+", font_med, C_WHITE, pr.centerx, pr.centery, anchor="center")

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                return True
        return False


# ─────────────────────────────────────────────
#  TIMELINE  renderer
# ─────────────────────────────────────────────
class TimelineRenderer:
    def __init__(self):
        self.surface = pygame.Surface((CANVAS_W, TIMELINE_H))

    def draw(self, surf, jobs, sim_time, total_duration, fonts):
        font_sm, font_med = fonts
        self.surface.fill(C_TIMELINE_BG)

        draw_text(self.surface, "SERVICE TIMELINE", font_med, C_ACCENT, 10, 6)
        draw_text(self.surface, f"t = {sim_time:.1f}s", font_sm, C_MUTED,
                  CANVAS_W - 8, 6, anchor="topright")

        BAR_X = 8
        BAR_Y = 28
        BAR_W = CANVAS_W - 16
        BAR_H = TIMELINE_H - 46     # leave room for tick labels below

        visible_dur = max(60.0, total_duration + 5)

        def tx(t):
            return BAR_X + int((t / visible_dur) * BAR_W)

        # Grid ticks every 10 s
        for tick in range(0, int(visible_dur) + 1, 10):
            gx = tx(tick)
            pygame.draw.line(self.surface, C_SIDEBAR_BORDER,
                             (gx, BAR_Y - 2), (gx, BAR_Y + BAR_H), 1)
            draw_text(self.surface, f"{tick}s", font_sm, C_MUTED,
                      gx, BAR_Y + BAR_H + 2)

        if jobs:
            row_h   = max(12, min(20, (BAR_H - 4) // len(jobs)))
            row_pad = 2

            for i, job in enumerate(jobs):
                if job.scheduled_start is None:
                    continue
                ry = BAR_Y + i * (row_h + row_pad)
                sx = tx(job.scheduled_start)
                ex = tx(job.scheduled_end)
                w  = max(ex - sx, 3)

                # Scheduled slot (dim)
                bar = pygame.Rect(sx, ry, w, row_h)
                faded = tuple(max(0, c - 100) for c in job.color)
                draw_rounded_rect(self.surface, faded, bar, radius=2,
                                  border=1, border_color=job.color)

                # Actual fill
                if job.actual_start is not None:
                    aend   = job.actual_end if job.actual_end else sim_time
                    fill_w = max(0, min(int((aend - job.actual_start) / visible_dur * BAR_W), w))
                    if fill_w > 0:
                        fill = pygame.Rect(sx, ry, fill_w, row_h)
                        pygame.draw.rect(self.surface, job.color, fill, border_radius=2)

                # Label
                if w > 28:
                    draw_text(self.surface, job.short, font_sm, C_WHITE,
                              sx + 3, ry + row_h // 2, anchor="midleft")

        # Playhead
        phx = tx(sim_time)
        pygame.draw.line(self.surface, C_ACCENT,
                         (phx, BAR_Y - 4), (phx, BAR_Y + BAR_H), 2)
        pygame.draw.polygon(self.surface, C_ACCENT, [
            (phx,     BAR_Y - 4),
            (phx - 4, BAR_Y - 11),
            (phx + 4, BAR_Y - 11),
        ])

        surf.blit(self.surface, (CANVAS_X, TIMELINE_Y))
        pygame.draw.line(surf, C_SIDEBAR_BORDER,
                         (CANVAS_X, TIMELINE_Y), (WINDOW_W, TIMELINE_Y), 1)


# ─────────────────────────────────────────────
#  MAIN APPLICATION
# ─────────────────────────────────────────────
class App:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        pygame.display.set_caption(TITLE)
        self.clock  = pygame.time.Clock()

        # Fonts
        self.font_lg  = pygame.font.SysFont("segoeui", 16, bold=True)
        self.font_med = pygame.font.SysFont("segoeui", 14, bold=True)
        self.font_sm  = pygame.font.SysFont("segoeui", 12)
        self.font_xs  = pygame.font.SysFont("segoeui", 11)

        # Simulation state
        self.jobs:       list[ServiceJob] = []
        self.queue:      deque[ServiceJob] = deque()
        self.scheduler   = Scheduler()
        self.sim_state   = SIM_STOPPED
        self.sim_time    = 0.0
        self.active_job: ServiceJob | None = None

        # ── Sidebar layout (all within 0..SIDEBAR_W, 0..WINDOW_H) ──
        # Header band: 0..48
        # "SERVICE TYPES" label: y=54
        # Job cards: y=66..66+4*(60+6)=330
        card_y = 66
        self.job_cards: list[JobCard] = []
        for name in SERVICES:
            self.job_cards.append(JobCard(name, card_y))
            card_y += JobCard.HEIGHT + 6

        # Status area: just below last card
        self._status_y = card_y + 6       # ~336

        # Buttons stacked below status (~356 onward)
        bx  = 6
        bw  = SIDEBAR_W - 12
        bh  = 30
        gap = 5
        by0 = self._status_y + 38         # ~374
        self.btn_start  = Button((bx, by0,              bw, bh), "▶  Start Simulation", active_color=C_SUCCESS)
        self.btn_reset  = Button((bx, by0 + bh + gap,   bw, bh), "↺  Reset Timeline",   active_color=C_DANGER)
        self.btn_export = Button((bx, by0 + (bh+gap)*2, bw, bh), "⬇  Export Log")

        # Close button — top-right inside canvas area
        self.btn_close = Button(
            (WINDOW_W - 36, 4, 28, 28),
            "✕",
            color=(55, 25, 25),
            hover_color=C_DANGER,
            active_color=C_DANGER,
            text_color=(200, 180, 180),
        )

        self.timeline = TimelineRenderer()
        self.notification: str | None = None
        self.notif_timer  = 0.0
        self.running      = True

    # ── helpers ─────────────────────────────
    def _total_duration(self):
        ends = [j.scheduled_end for j in self.jobs if j.scheduled_end is not None]
        return max(ends, default=60.0)

    def _door_pos(self):
        """Absolute screen coords of the aircraft door."""
        return (
            CANVAS_X + int(DOOR_X_REL * CANVAS_W),
            CANVAS_Y + int(DOOR_Y_REL * CANVAS_H),
        )

    def _waiting_pos(self, idx: int):
        """Screen position for the idx-th cart in the waiting lane."""
        door_x, door_y = self._door_pos()
        lane_y = door_y + 60
        # Carts queue to the RIGHT of the door, spaced leftward
        x = CANVAS_X + CANVAS_W - 50 - idx * QUEUE_SPACING
        x = max(CANVAS_X + 40, x)         # clamp inside canvas
        x = min(CANVAS_X + CANVAS_W - 40, x)
        return (x, lane_y)

    def _notify(self, msg: str):
        self.notification = msg
        self.notif_timer  = 3.0

    # ── job management ───────────────────────
    def add_job(self, service_name: str):
        job = ServiceJob(service_name)
        self.scheduler.schedule(job)
        self.jobs.append(job)
        self.queue.append(job)

        # Place in waiting lane
        wx, wy = self._waiting_pos(len(self.queue) - 1)
        job.x, job.y = float(wx), float(wy)
        job.target_x, job.target_y = job.x, job.y

        for card in self.job_cards:
            if card.name == service_name:
                card.count += 1

        self._notify(f"Queued: {service_name}")

    # ── controls ────────────────────────────
    def start_sim(self):
        if not self.jobs:
            self._notify("Add jobs first!")
            return
        if self.sim_state == SIM_RUNNING:
            self.sim_state = SIM_PAUSED
            self.btn_start.label = "▶  Resume"
        elif self.sim_state == SIM_PAUSED:
            self.sim_state = SIM_RUNNING
            self.btn_start.label = "⏸  Pause"
        else:
            self.sim_state = SIM_RUNNING
            self.btn_start.label = "⏸  Pause"
            self._notify("Simulation started")

    def reset_sim(self):
        for job in self.jobs:
            job.state        = STATE_IDLE
            job.actual_start = None
            job.actual_end   = None
            job.progress     = 0.0
        self.queue      = deque(self.jobs)
        self.active_job = None
        self.sim_time   = 0.0
        self.sim_state  = SIM_STOPPED
        self.btn_start.label = "▶  Start Simulation"
        self.scheduler.reschedule_all(self.jobs)
        for i, job in enumerate(self.queue):
            wx, wy = self._waiting_pos(i)
            job.x, job.y = float(wx), float(wy)
            job.target_x, job.target_y = job.x, job.y
        self._notify("Timeline reset")

    def export_log(self):
        if not self.jobs:
            self._notify("Nothing to export.")
            return
        fname = f"service_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        path  = os.path.join(os.path.dirname(os.path.abspath(__file__)), fname)
        keys  = ["Job ID", "Service", "Duration (s)",
                 "Sched Start", "Sched End", "Actual Start", "Actual End", "Status"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for job in self.jobs:
                w.writerow(job.log_dict())
        self._notify(f"Exported: {fname}")

    # ── simulation update ────────────────────
    def update(self, dt: float):
        if self.sim_state != SIM_RUNNING:
            return

        self.sim_time += dt

        # Dispatch next job when door free and slot has started
        if self.active_job is None and self.queue:
            nxt = self.queue[0]
            if nxt.scheduled_start is not None and self.sim_time >= nxt.scheduled_start:
                self.active_job = self.queue.popleft()
                self.active_job.state        = STATE_APPROACH
                self.active_job.actual_start = self.sim_time
                # Slide remaining carts forward
                for i, j in enumerate(self.queue):
                    wx, wy = self._waiting_pos(i)
                    j.target_x = float(wx)
                    j.target_y = float(wy)

        # Animate active job
        if self.active_job:
            job = self.active_job
            door_x, door_y = self._door_pos()

            if job.state == STATE_APPROACH:
                dx   = door_x - job.x
                dy   = door_y - job.y
                dist = math.hypot(dx, dy)
                if dist < CART_SPEED * 1.5:
                    job.x, job.y = float(door_x), float(door_y)
                    job.state    = STATE_SERVICING
                    job.progress = 0.0
                else:
                    job.x += (dx / dist) * CART_SPEED
                    job.y += (dy / dist) * CART_SPEED

            elif job.state == STATE_SERVICING:
                elapsed      = self.sim_time - job.actual_start
                job.progress = min(elapsed / job.duration, 1.0)
                if job.progress >= 1.0:
                    job.state      = STATE_DEPARTING
                    job.actual_end = self.sim_time
                    job.target_x   = float(door_x)
                    job.target_y   = float(CANVAS_H + 80)  # off-screen below

            elif job.state == STATE_DEPARTING:
                dx   = job.target_x - job.x
                dy   = job.target_y - job.y
                dist = math.hypot(dx, dy)
                if dist < CART_SPEED * 1.5:
                    job.state    = STATE_DONE
                    self.active_job = None
                else:
                    job.x += (dx / dist) * CART_SPEED
                    job.y += (dy / dist) * CART_SPEED

        # Smoothly slide waiting carts
        for job in self.queue:
            if abs(job.target_x - job.x) > 0.5:
                job.x += (job.target_x - job.x) * 0.12
            if abs(job.target_y - job.y) > 0.5:
                job.y += (job.target_y - job.y) * 0.12

        # All done?
        if self.jobs and all(j.state == STATE_DONE for j in self.jobs):
            self.sim_state = SIM_STOPPED
            self.btn_start.label = "▶  Start Simulation"
            self._notify("All services complete!")

    # ── drawing ──────────────────────────────
    def draw(self):
        self.screen.fill(C_BG)
        self._draw_sidebar()
        self._draw_canvas()
        self._draw_timeline()
        self._draw_notification()
        pygame.display.flip()

    def _draw_sidebar(self):
        s = self.screen
        pygame.draw.rect(s, C_SIDEBAR_BG, (0, 0, SIDEBAR_W, WINDOW_H))
        pygame.draw.line(s, C_SIDEBAR_BORDER, (SIDEBAR_W, 0), (SIDEBAR_W, WINDOW_H), 1)

        # Header
        pygame.draw.rect(s, (0, 95, 130), (0, 0, SIDEBAR_W, 48))
        draw_text(s, "DOOR SERVICE QUEUE", self.font_lg, C_WHITE,
                  SIDEBAR_W // 2, 14, anchor="midtop")
        draw_text(s, "Ground Turnaround Sim", self.font_xs, C_ACCENT,
                  SIDEBAR_W // 2, 32, anchor="midtop")

        # Section label
        draw_text(s, "SERVICE TYPES  (click to queue)", self.font_xs, C_MUTED, 8, 52)

        # Job cards
        for card in self.job_cards:
            card.draw(s, self.font_med, self.font_xs)

        # Status summary
        sy = self._status_y
        done_count = sum(1 for j in self.jobs if j.state == STATE_DONE)
        draw_text(s, f"Queue: {len(self.queue)} waiting   Done: {done_count}/{len(self.jobs)}",
                  self.font_xs, C_MUTED, SIDEBAR_W // 2, sy, anchor="midtop")

        state_col = {SIM_RUNNING: C_SUCCESS, SIM_PAUSED: C_ACCENT2, SIM_STOPPED: C_MUTED}
        state_lbl = {SIM_RUNNING: "● RUNNING", SIM_PAUSED: "⏸ PAUSED",  SIM_STOPPED: "■ STOPPED"}
        draw_text(s, state_lbl[self.sim_state], self.font_sm,
                  state_col[self.sim_state], SIDEBAR_W // 2, sy + 16, anchor="midtop")

        # Control buttons
        self.btn_start.draw(s, self.font_sm)
        self.btn_reset.draw(s, self.font_sm)
        self.btn_export.draw(s, self.font_sm)

        # Keyboard hint at bottom
        hint_y = WINDOW_H - 24
        draw_text(s, "Space=Start  R=Reset  E=Export  Esc=Quit",
                  self.font_xs, C_MUTED, SIDEBAR_W // 2, hint_y, anchor="midtop")

    def _draw_canvas(self):
        s = self.screen
        canvas_rect = pygame.Rect(CANVAS_X, CANVAS_Y, CANVAS_W, CANVAS_H)
        pygame.draw.rect(s, C_CANVAS_BG, canvas_rect)

        # Tarmac strip at bottom of canvas
        tarmac_y = CANVAS_H - 100
        pygame.draw.rect(s, C_RUNWAY, (CANVAS_X, tarmac_y, CANVAS_W, 100))

        door_x, door_y = self._door_pos()

        # Vertical gate line
        pygame.draw.line(s, (*C_GATE_LINE, 80),
                         (door_x, CANVAS_Y + 2), (door_x, tarmac_y), 1)
        draw_text(s, "GATE A7", self.font_xs, C_GATE_LINE, door_x + 4, CANVAS_Y + 4)

        # Aircraft
        draw_aircraft(s, door_x, door_y, scale=0.80)

        # Service zone ring (drawn on a temp SRCALPHA surface to get alpha)
        dz_r = 38
        zone_s = pygame.Surface((dz_r * 2 + 4, dz_r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(zone_s, (*C_GATE_LINE, 50), (dz_r + 2, dz_r + 2), dz_r, 1)
        s.blit(zone_s, (door_x - dz_r - 2, door_y - dz_r - 2))
        draw_text(s, "SERVICE ZONE", self.font_xs, C_GATE_LINE,
                  door_x, door_y - dz_r - 12, anchor="midbottom")

        # Waiting lane track line
        lane_y = door_y + 60
        pygame.draw.line(s, C_WAITING,
                         (CANVAS_X + 30, lane_y),
                         (CANVAS_X + CANVAS_W - 20, lane_y), 2)
        draw_text(s, "WAITING LANE", self.font_xs, C_MUTED,
                  CANVAS_X + CANVAS_W - 22, lane_y - 14, anchor="topright")

        # Service carts
        for job in self.jobs:
            if job.state in (STATE_IDLE, STATE_DONE):
                continue
            draw_service_cart(s, job, self.font_sm)

        # Idle hint
        if self.sim_state == SIM_STOPPED and not self.jobs:
            cx = CANVAS_X + CANVAS_W // 2
            cy = CANVAS_Y + CANVAS_H // 2
            draw_text(s, "← Click a service card to queue a job",
                      self.font_med, C_MUTED, cx, cy - 14, anchor="center")
            draw_text(s, "then press  ▶ Start Simulation",
                      self.font_sm,  C_MUTED, cx, cy + 10,  anchor="center")

        # Close button
        self.btn_close.draw(s, self.font_med)

        # Canvas border
        pygame.draw.rect(s, C_SIDEBAR_BORDER, canvas_rect, 1)

    def _draw_timeline(self):
        self.timeline.draw(
            self.screen,
            self.jobs,
            self.sim_time,
            self._total_duration(),
            (self.font_xs, self.font_sm),
        )

    def _draw_notification(self):
        if not self.notification or self.notif_timer <= 0:
            return
        msg_surf = self.font_med.render(self.notification, True, C_WHITE)
        bw = msg_surf.get_width() + 22
        bh = msg_surf.get_height() + 10
        nx = WINDOW_W // 2 - bw // 2
        ny = 6
        bg = pygame.Surface((bw, bh), pygame.SRCALPHA)
        alpha = min(220, int(self.notif_timer / 3.0 * 220))
        bg.fill((0, 120, 170, alpha))
        self.screen.blit(bg, (nx, ny))
        self.screen.blit(msg_surf, (nx + 11, ny + 5))

    # ── events ───────────────────────────────
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                elif event.key == pygame.K_SPACE:
                    self.start_sim()
                elif event.key == pygame.K_r:
                    self.reset_sim()
                elif event.key == pygame.K_e:
                    self.export_log()

            for card in self.job_cards:
                if card.handle_event(event):
                    self.add_job(card.name)

            if self.btn_start.handle_event(event):
                self.start_sim()
            if self.btn_reset.handle_event(event):
                self.reset_sim()
            if self.btn_export.handle_event(event):
                self.export_log()
            if self.btn_close.handle_event(event):
                self.running = False

    # ── main loop ────────────────────────────
    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)

            self.handle_events()
            self.update(dt)

            if self.notif_timer > 0:
                self.notif_timer = max(0.0, self.notif_timer - dt)
                if self.notif_timer == 0:
                    self.notification = None

            self.draw()

        pygame.quit()


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    app = App()
    app.run()
