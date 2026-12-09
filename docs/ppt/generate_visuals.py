"""Generate high-DPI architecture, workflow, and annotated screenshot visuals for the PPTX."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path("docs/ppt/visuals")
SHOT_DIR = Path("docs/ppt/screenshots")


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def draw_rounded_box(draw: ImageDraw.ImageDraw, xy: tuple[int, int, int, int], fill: str, outline: str | None = None, width: int = 2, radius: int = 18):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def draw_arrow(draw: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, color: str = "#0D6EFD", width: int = 4):
    draw.line((x1, y1, x2, y2), fill=color, width=width)
    # Arrowhead
    import math
    angle = math.atan2(y2 - y1, x2 - x1)
    size = 13
    p1 = (x2 - size * math.cos(angle - math.pi / 6), y2 - size * math.sin(angle - math.pi / 6))
    p2 = (x2 - size * math.cos(angle + math.pi / 6), y2 - size * math.sin(angle + math.pi / 6))
    draw.polygon([(x2, y2), p1, p2], fill=color)


def build_architecture_diagram() -> None:
    W, H = 1600, 900
    img = Image.new("RGB", (W, H), "#F5F7FB")
    d = ImageDraw.Draw(img)
    f_title = _font(26, bold=True)
    f_sub = _font(20, bold=False)
    f_small = _font(17, bold=False)

    # Layer 1: Presentation Layer
    draw_rounded_box(d, (60, 30, 1540, 160), "#0B2545", "#0D6EFD", 3)
    d.text((90, 48), "PRESENTATION LAYER (Server-Rendered UI + Client JS)", fill="#0DCAF0", font=f_title)
    d.text((90, 92), "Jinja2 Templates (17 Pages)  |  Bootstrap 5  |  Chart.js (Analytics & Expenses)  |  Vanilla Fetch API + Live Toast Poller (5s)", fill="#FFFFFF", font=f_sub)

    draw_arrow(d, 800, 160, 800, 215, "#0D6EFD", 5)

    # Layer 2: FastAPI Routers & Security
    draw_rounded_box(d, (60, 220, 1540, 345), "#FFFFFF", "#0D6EFD", 3)
    d.text((90, 236), "API & ROUTING LAYER (FastAPI REST + Page Routers)", fill="#0B2545", font=f_title)
    d.text((90, 280), "auth | travellers | destinations | trips | bookings | disruptions | rebooking | expenses | dashboard | admin | /health  (JWT + Role RBAC)", fill="#334155", font=f_sub)

    draw_arrow(d, 800, 345, 800, 400, "#0D6EFD", 5)

    # Layer 3: OOAD Service & Pattern Layer
    draw_rounded_box(d, (60, 405, 1120, 650), "#FFFFFF", "#198754", 3)
    d.text((90, 422), "OOAD SERVICE & DESIGN PATTERN LAYER", fill="#198754", font=f_title)
    boxes = [
        (85, 475, 410, 545, "ItineraryValidator\n5 Consistency Rules", "#E8F5E9", "#198754"),
        (430, 475, 755, 545, "Booking & Cancellation\nState Machine + Refunds", "#E3F2FD", "#0D6EFD"),
        (775, 475, 1095, 545, "DisruptionMonitor\nObserver Fan-out", "#FFEBEE", "#DC3545"),
        (85, 560, 410, 630, "RebookingService\nStrategy Pattern Ranking", "#FFF8E1", "#D97706"),
        (430, 560, 755, 630, "NotificationService\nIn-App, Email, SMS Gateways", "#F3E5F5", "#7C3AED"),
        (775, 560, 1095, 630, "Analytics & Expense\n10 KPIs + CSV Reports", "#E0F7FA", "#0891B2"),
    ]
    for x1, y1, x2, y2, txt, bg, brd in boxes:
        draw_rounded_box(d, (x1, y1, x2, y2), bg, brd, 2, 12)
        d.text((x1 + 14, y1 + 10), txt, fill="#0F172A", font=f_small)

    # Side Box: APScheduler + Provider Adapters
    draw_rounded_box(d, (1150, 405, 1540, 520), "#FFF3CD", "#D97706", 3)
    d.text((1175, 420), "APScheduler (Background)", fill="#92400E", font=f_title)
    d.text((1175, 462), "30s Disruption Feed Poll\n30s Heartbeat & 60s Reminders", fill="#451A03", font=f_small)

    draw_rounded_box(d, (1150, 535, 1540, 650), "#E0F2FE", "#0284C7", 3)
    d.text((1175, 550), "ProviderAdapter Layer", fill="#075985", font=f_title)
    d.text((1175, 592), "MockAirline | MockHotel\nMockActivity (Config-Swappable)", fill="#0C4A6E", font=f_small)

    draw_arrow(d, 1150, 462, 1120, 462, "#D97706", 4)
    draw_arrow(d, 1120, 592, 1150, 592, "#0284C7", 4)
    draw_arrow(d, 590, 650, 590, 705, "#198754", 5)

    # Layer 4: Repository & Database
    draw_rounded_box(d, (60, 710, 1540, 865), "#0F172A", "#38BDF8", 3)
    d.text((90, 728), "REPOSITORY & PERSISTENCE LAYER (SQLAlchemy 2.x ORM)", fill="#38BDF8", font=f_title)
    d.text((90, 775), "16 Normalized Tables: traveller, destination, attraction, trip, itinerary, itinerary_item, booking, booking_status_history,", fill="#E2E8F0", font=f_sub)
    d.text((90, 812), "payment, cancellation_policy, disruption, notification, rebooking_request, expense, change_request_log, health_check_log", fill="#94A3B8", font=f_sub)

    img.save(OUT_DIR / "arch_diagram.png")
    print("Saved arch_diagram.png")


def build_workflow_diagram() -> None:
    W, H = 1600, 860
    img = Image.new("RGB", (W, H), "#F5F7FB")
    d = ImageDraw.Draw(img)
    f_hdr = _font(22, bold=True)
    f_txt = _font(17, bold=False)

    steps = [
        ("1. Register & Search", "Traveller logs in,\nfilters 15 destinations\n& attractions", "#E3F2FD", "#0D6EFD"),
        ("2. Plan Trip", "Create Trip (dates,\nbudget) & day-by-day\nItineraryItems", "#E8F5E9", "#198754"),
        ("3. Validate Rules", "ItineraryValidator\nchecks overlaps, hotels,\ntravel time & days", "#FFF8E1", "#D97706"),
        ("4. Book & Pay", "Flight/Hotel/Activity\nDRAFT -> PENDING ->\nCONFIRMED + Receipt", "#E0F7FA", "#0891B2"),
        ("5. Monitor Feed", "APScheduler (30s) or\nAdmin injects delay /\ncancellation event", "#FFEBEE", "#DC3545"),
        ("6. Impact & Alert", "Mark affected bookings\nDISRUPTED; emit In-App,\nEmail, SMS + Toast", "#FCE4EC", "#C2185B"),
        ("7. Strategy Rebook", "Rank alternatives via\nCheapest / Fastest /\nClosestTime strategy", "#F3E5F5", "#7C3AED"),
        ("8. Recover & KPIs", "Old -> REBOOKED, New ->\nCONFIRMED, Revalidate\n& update 10 KPIs", "#E8F5E9", "#15803D"),
    ]

    # Top row: steps 1..4, Bottom row: steps 5..8 (snake flow)
    coords = [
        (70, 80), (440, 80), (810, 80), (1180, 80),
        (1180, 480), (810, 480), (440, 480), (70, 480),
    ]
    bw, bh = 330, 250

    for i, ((title, desc, bg, brd), (x, y)) in enumerate(zip(steps, coords)):
        draw_rounded_box(d, (x, y, x + bw, y + bh), bg, brd, 4, 20)
        draw_rounded_box(d, (x, y, x + bw, y + 58), brd, brd, 1, 16)
        d.text((x + 18, y + 14), title, fill="#FFFFFF", font=f_hdr)
        d.text((x + 20, y + 84), desc, fill="#0F172A", font=f_txt)

    # Arrows
    for i in range(3):
        x1 = coords[i][0] + bw
        y1 = coords[i][1] + bh // 2
        x2 = coords[i + 1][0]
        draw_arrow(d, x1 + 4, y1, x2 - 6, y1, "#0D6EFD", 5)

    # Down arrow 4 -> 5
    draw_arrow(d, coords[3][0] + bw // 2, coords[3][1] + bh + 6, coords[4][0] + bw // 2, coords[4][1] - 8, "#DC3545", 5)

    # Right-to-left arrows 5 -> 6 -> 7 -> 8
    for i in range(4, 7):
        x1 = coords[i][0]
        y1 = coords[i][1] + bh // 2
        x2 = coords[i + 1][0] + bw
        draw_arrow(d, x1 - 4, y1, x2 + 6, y1, "#198754", 5)

    img.save(OUT_DIR / "workflow_diagram.png")
    print("Saved workflow_diagram.png")


def annotate_screenshot(src_name: str, out_name: str, callouts: list[tuple[int, int, str, str]]) -> None:
    """Draw crisp numbered callout badges onto a real captured UI screenshot."""
    src = SHOT_DIR / src_name
    img = Image.open(src).convert("RGB")
    d = ImageDraw.Draw(img)
    f_num = _font(22, bold=True)
    f_lbl = _font(17, bold=True)

    for idx, (x, y, label, color) in enumerate(callouts, 1):
        r = 20
        d.ellipse((x - r, y - r, x + r, y + r), fill=color, outline="#FFFFFF", width=3)
        d.text((x - 7, y - 14), str(idx), fill="#FFFFFF", font=f_num)
        # Label pill beside badge
        tw = len(label) * 9 + 24
        lx = min(img.width - tw - 10, x + r + 8)
        ly = y - 16
        draw_rounded_box(d, (lx, ly, lx + tw, ly + 32), "#0B2545", color, 2, 10)
        d.text((lx + 10, ly + 5), label, fill="#FFFFFF", font=f_lbl)

    img.save(OUT_DIR / out_name)
    print(f"Saved {out_name}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_architecture_diagram()
    build_workflow_diagram()

    annotate_screenshot("02_destinations.png", "ann_destinations.png", [
        (180, 175, "Search & Filter Bar", "#0D6EFD"),
        (360, 320, "High-Res Destination Cards", "#198754"),
        (1170, 110, "Quick Plan Trip CTA", "#D97706"),
    ])
    annotate_screenshot("04_dashboard.png", "ann_dashboard.png", [
        (220, 185, "Live Trip & Alert KPIs", "#0D6EFD"),
        (350, 390, "Days to Departure & Budget Bar", "#198754"),
        (950, 390, "Cancellation Deadlines", "#DC3545"),
    ])
    annotate_screenshot("05_trip_itinerary.png", "ann_trip.png", [
        (320, 195, "Live Consistency & Completeness", "#198754"),
        (230, 380, "Add & Validate Item Form", "#0D6EFD"),
        (780, 380, "Day-by-Day Timeline", "#7C3AED"),
    ])
    annotate_screenshot("07_alerts.png", "ann_alerts.png", [
        (260, 210, "Disruption Severity & Rebook", "#DC3545"),
        (820, 210, "IN_APP / EMAIL / SMS Log", "#0D6EFD"),
    ])
    annotate_screenshot("08_expenses.png", "ann_expenses.png", [
        (450, 195, "Budget Variance Summary", "#198754"),
        (800, 360, "Chart.js Planned vs Actual", "#0D6EFD"),
        (1140, 105, "CSV Export", "#D97706"),
    ])
    annotate_screenshot("09_admin.png", "ann_admin.png", [
        (320, 170, "10 Live System KPIs", "#0D6EFD"),
        (280, 520, "Inject Disruption Simulator", "#DC3545"),
        (850, 520, "Booking Volume Chart.js", "#198754"),
    ])


if __name__ == "__main__":
    main()
