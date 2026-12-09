"""Build the 18-slide animated PowerPoint presentation for VoyageGaurd."""

from pathlib import Path
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

OUT_PPTX = Path("VoyageGaurd_Presentation.pptx")
VIS_DIR = Path("docs/ppt/visuals")
SHOT_DIR = Path("docs/ppt/screenshots")

# Travel-inspired Palette (matching VoyageGuard's Bootstrap / Navy theme)
NAVY = RGBColor(0x0B, 0x25, 0x45)
BLUE = RGBColor(0x0D, 0x6E, 0xFD)
TEAL = RGBColor(0x0D, 0xCA, 0xF0)
GREEN = RGBColor(0x19, 0x87, 0x54)
RED = RGBColor(0xDC, 0x35, 0x45)
AMBER = RGBColor(0xD9, 0x77, 0x06)
PURPLE = RGBColor(0x7C, 0x3A, 0xED)
BG_LIGHT = RGBColor(0xF5, 0xF7, 0xFB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
SLATE = RGBColor(0x33, 0x41, 0x55)
MUTED = RGBColor(0x64, 0x74, 0x8B)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)

P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"


def set_slide_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, title: str, subtitle: str = "", slide_num: int = 0) -> list:
    """Add consistent modern header bar + slide number and return animated shapes."""
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.1))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(1.1), Inches(13.333), Inches(0.06))
    accent.fill.solid()
    accent.fill.fore_color.rgb = BLUE
    accent.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.14), Inches(11.0), Inches(0.85))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.name = "Segoe UI"
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = WHITE

    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.name = "Segoe UI"
        p2.font.size = Pt(13)
        p2.font.color.rgb = TEAL

    if slide_num:
        badge = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(12.25), Inches(0.3), Inches(0.65), Inches(0.42))
        badge.fill.solid()
        badge.fill.fore_color.rgb = BLUE
        badge.line.fill.background()
        btf = badge.text_frame
        btf.vertical_anchor = MSO_ANCHOR.MIDDLE
        bp = btf.paragraphs[0]
        bp.text = f"{slide_num}/18"
        bp.alignment = PP_ALIGN.CENTER
        bp.font.name = "Segoe UI"
        bp.font.size = Pt(11)
        bp.font.bold = True
        bp.font.color.rgb = WHITE

    return [tb]


def add_card(slide, x: float, y: float, w: float, h: float, title: str, bullets: list[str], accent_color: RGBColor = BLUE, bg: RGBColor = WHITE):
    """Add a clean rounded card with a colored top/left accent and bullet list."""
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.adjustments[0] = 0.04
    card.fill.solid()
    card.fill.fore_color.rgb = bg
    card.line.color.rgb = BORDER
    card.line.width = Pt(1)

    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.1), Inches(h))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent_color
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(x + 0.22), Inches(y + 0.14), Inches(w - 0.34), Inches(h - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True

    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.name = "Segoe UI"
    p0.font.size = Pt(16)
    p0.font.bold = True
    p0.font.color.rgb = NAVY
    p0.space_after = Pt(6)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"•  {b}"
        p.font.name = "Segoe UI"
        p.font.size = Pt(13)
        p.font.color.rgb = SLATE
        p.space_after = Pt(4)

    return card


def add_transition_and_animations(slide, anim_shapes: list, transition_type: str = "fade") -> None:
    """Inject smooth OOXML slide transition + staggered fade-in entrance animations."""
    sld = slide._element

    # Remove existing transition/timing if present
    for tag in ("transition", "timing"):
        existing = sld.find(f"{{{P_NS}}}{tag}")
        if existing is not None:
            sld.remove(existing)

    # 1. Slide transition
    trans_xml = f'<p:transition xmlns:p="{P_NS}" spd="med" advClick="1">'
    if transition_type == "push":
        trans_xml += '<p:push dir="l"/>'
    elif transition_type == "wipe":
        trans_xml += '<p:wipe dir="r"/>'
    else:
        trans_xml += '<p:fade/>'
    trans_xml += "</p:transition>"
    sld.append(etree.fromstring(trans_xml))

    if not anim_shapes:
        return

    # 2. Staggered entrance animations (automatic afterPrevious, smooth 350ms fade)
    # Collect unique valid shape IDs
    sp_ids: list[int] = []
    for shp in anim_shapes:
        if shp is not None and hasattr(shp, "shape_id") and shp.shape_id not in sp_ids:
            sp_ids.append(shp.shape_id)

    if not sp_ids:
        return

    par_blocks = []
    bld_entries = []
    node_id = 4
    for idx, spid in enumerate(sp_ids):
        delay = "0" if idx == 0 else "180"
        par_blocks.append(
            f"""
            <p:par>
              <p:cTn id="{node_id}" fill="hold">
                <p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>
                <p:childTnLst>
                  <p:par>
                    <p:cTn id="{node_id + 1}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold">
                      <p:stCondLst><p:cond delay="0"/></p:stCondLst>
                      <p:childTnLst>
                        <p:set>
                          <p:cBhvr>
                            <p:cTn id="{node_id + 2}" dur="1" fill="hold">
                              <p:stCondLst><p:cond delay="0"/></p:stCondLst>
                            </p:cTn>
                            <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
                            <p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>
                          </p:cBhvr>
                          <p:to><p:strVal val="visible"/></p:to>
                        </p:set>
                        <p:animEffect transition="in" filter="fade">
                          <p:cBhvr>
                            <p:cTn id="{node_id + 3}" dur="350"/>
                            <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
                          </p:cBhvr>
                        </p:animEffect>
                      </p:childTnLst>
                    </p:cTn>
                  </p:par>
                </p:childTnLst>
              </p:cTn>
            </p:par>
            """
        )
        bld_entries.append(f'<p:bldP spid="{spid}" grpId="0"/>')
        node_id += 4

    timing_xml = f"""
    <p:timing xmlns:p="{P_NS}">
      <p:tnLst>
        <p:par>
          <p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">
            <p:childTnLst>
              <p:seq concurrent="1" nextAc="seek">
                <p:cTn id="2" dur="indefinite" nodeType="mainSeq">
                  <p:childTnLst>
                    <p:par>
                      <p:cTn id="3" fill="hold">
                        <p:stCondLst><p:cond delay="0"/></p:stCondLst>
                        <p:childTnLst>
                          {''.join(par_blocks)}
                        </p:childTnLst>
                      </p:cTn>
                    </p:par>
                  </p:childTnLst>
                </p:cTn>
                <p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>
                <p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>
              </p:seq>
            </p:childTnLst>
          </p:cTn>
        </p:par>
      </p:tnLst>
      <p:bldLst>
        {''.join(bld_entries)}
      </p:bldLst>
    </p:timing>
    """
    sld.append(etree.fromstring(timing_xml))


def build() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ---------------------------------------------------------
    # SLIDE 1: Title Slide
    # ---------------------------------------------------------
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, NAVY)
    # Decorative geometric accent shapes + Paris hero photo thumbnail
    deco1 = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.2), Inches(-1.2), Inches(5.2), Inches(5.2))
    deco1.fill.solid(); deco1.fill.fore_color.rgb = BLUE; deco1.line.fill.background()
    deco2 = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(0.9), Inches(1.7), Inches(0.42))
    deco2.fill.solid(); deco2.fill.fore_color.rgb = TEAL; deco2.line.fill.background()
    dtf = deco2.text_frame; dtf.vertical_anchor = MSO_ANCHOR.MIDDLE
    dp = dtf.paragraphs[0]; dp.text = "OOAD CAPSTONE"; dp.alignment = PP_ALIGN.CENTER
    dp.font.name = "Segoe UI"; dp.font.size = Pt(11); dp.font.bold = True; dp.font.color.rgb = NAVY

    title_box = s1.shapes.add_textbox(Inches(0.7), Inches(1.55), Inches(8.2), Inches(2.5))
    tf = title_box.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "VoyageGaurd"
    p.font.name = "Segoe UI"; p.font.size = Pt(54); p.font.bold = True; p.font.color.rgb = WHITE
    p2 = tf.add_paragraph(); p2.text = "Personalized Travel Itinerary & Real-Time Trip Disruption Management System"
    p2.font.name = "Segoe UI"; p2.font.size = Pt(21); p2.font.color.rgb = TEAL; p2.space_before = Pt(8)
    p3 = tf.add_paragraph(); p3.text = "Plan  ->  Book  ->  Monitor  ->  Alert  ->  Re-plan  ->  Analyse"
    p3.font.name = "Segoe UI"; p3.font.size = Pt(15); p3.font.bold = True; p3.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8); p3.space_before = Pt(14)

    # Preview photo card on right
    hero_img = Path("app/static/img/destinations/paris.jpg")
    if hero_img.exists():
        pic = s1.shapes.add_picture(str(hero_img), Inches(9.1), Inches(1.4), width=Inches(3.6))
    meta_box = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.7), Inches(4.75), Inches(7.8), Inches(1.9))
    meta_box.fill.solid(); meta_box.fill.fore_color.rgb = RGBColor(0x13, 0x31, 0x5C)
    meta_box.line.color.rgb = BLUE; meta_box.line.width = Pt(1.2)
    mtf = meta_box.text_frame; mtf.word_wrap = True
    for lbl, val in [
        ("Student Name", "[Your Name]"),
        ("Department & College", "[Department of Computer Science / Your College Name]"),
        ("Project Guide", "[Guide Name, Designation]"),
    ]:
        mp = mtf.add_paragraph() if mtf.paragraphs[0].text else mtf.paragraphs[0]
        mp.text = f"{lbl}:  {val}"
        mp.font.name = "Segoe UI"; mp.font.size = Pt(14); mp.font.color.rgb = WHITE; mp.space_after = Pt(6)
    add_transition_and_animations(s1, [deco2, title_box, meta_box], "fade")

    # ---------------------------------------------------------
    # SLIDE 2: Introduction
    # ---------------------------------------------------------
    s2 = prs.slides.add_slide(blank); set_slide_bg(s2, BG_LIGHT)
    anims = add_header(s2, "Introduction to VoyageGaurd", "A closed-loop OOAD travel planning and disruption recovery platform", 2)
    anims.append(add_card(s2, 0.6, 1.5, 5.9, 2.6, "What is VoyageGaurd?", [
        "Full-stack web application built with FastAPI, SQLAlchemy 2.x, and Bootstrap 5.",
        "Unifies destination discovery, itinerary building, reservations, and disruption recovery.",
        "Designed strictly with Object-Oriented Analysis & Design (OOAD) patterns.",
    ], BLUE))
    anims.append(add_card(s2, 6.8, 1.5, 5.9, 2.6, "Main Purpose", [
        "Link all flights, hotels, and activities under one validated Trip.",
        "Detect travel disruptions in real time via 30s background polling or admin simulation.",
        "Guide travellers from alert to confirmed rebooking while tracking system KPIs.",
    ], GREEN))
    anims.append(add_card(s2, 0.6, 4.4, 12.1, 2.5, "What the Application Offers (M1-M4)", [
        "M1+M2 (Plan & Book): Traveller profiles, 15 seeded destinations, day-by-day itinerary validator, polymorphic bookings, cancellation refund preview.",
        "M3+M4 (Monitor & Recover): Disruption impact analysis, multi-channel Observer alerts (In-App + Toast, Email, SMS), Strategy-ranked rebooking, Expense charts & 10 Admin KPIs.",
    ], TEAL))
    add_transition_and_animations(s2, anims, "push")

    # ---------------------------------------------------------
    # SLIDE 3: Why This Project?
    # ---------------------------------------------------------
    s3 = prs.slides.add_slide(blank); set_slide_bg(s3, BG_LIGHT)
    anims = add_header(s3, "Why This Project?", "Real-world motivation and limitations of conventional travel apps", 3)
    anims.append(add_card(s3, 0.6, 1.5, 3.85, 5.3, "Traveller Pain Points", [
        "Bookings scattered across separate airline, hotel, and tour apps.",
        "Accidental time overlaps or hotel dates missing flight arrivals.",
        "Last-minute flight delays silently break hotel check-ins and transfers.",
        "Unclear cancellation deadlines and refund penalties.",
    ], RED))
    anims.append(add_card(s3, 4.75, 1.5, 3.85, 5.3, "Limits of Existing Tools", [
        "Ordinary booking sites stop once payment succeeds.",
        "No automatic cross-booking consistency validation.",
        "Alerts are generic—no ranked alternative rebooking options.",
        "No closed-loop recovery metrics or budget variance tracking.",
    ], AMBER))
    anims.append(add_card(s3, 8.9, 1.5, 3.85, 5.3, "Why VoyageGaurd?", [
        "Single Trip container enforces 5 consistency rules on every edit.",
        "APScheduler monitors disruption feeds every 30 seconds.",
        "Automatically flags downstream affected bookings.",
        "Provides strategy-ranked recovery and 10 live operational KPIs.",
    ], GREEN))
    add_transition_and_animations(s3, anims, "push")

    # ---------------------------------------------------------
    # SLIDE 4: Problem Statement
    # ---------------------------------------------------------
    s4 = prs.slides.add_slide(blank); set_slide_bg(s4, BG_LIGHT)
    anims = add_header(s4, "Problem Statement", "Disconnected reservations fail when real-world schedules change", 4)
    banner = add_card(s4, 0.6, 1.5, 12.1, 1.5, "Core Problem", [
        "Modern travellers manage flights, accommodations, and activities in silos—leading to schedule conflicts, missed connections during delays, and manual, stressful rebooking without cost or policy visibility.",
    ], NAVY, RGBColor(0xE0, 0xF2, 0xFE))
    anims.append(banner)
    anims.append(add_card(s4, 0.6, 3.3, 5.9, 1.75, "Challenge 1: Silent Itinerary Conflicts", [
        "Overlapping events, infeasible airport-to-hotel transfer gaps, and misaligned check-in dates.",
    ], RED))
    anims.append(add_card(s4, 6.8, 3.3, 5.9, 1.75, "Challenge 2: Cascading Disruption Impact", [
        "A 3-hour flight delay invalidates hotel check-ins and tours, yet apps treat each booking separately.",
    ], AMBER))
    anims.append(add_card(s4, 0.6, 5.3, 5.9, 1.75, "Challenge 3: Unstructured Recovery", [
        "Users manually search alternatives without ranking by price, duration, or time deviation.",
    ], PURPLE))
    anims.append(add_card(s4, 6.8, 5.3, 5.9, 1.75, "Challenge 4: Zero Operational Visibility", [
        "No measurement of alert latency, delivery rate, rebooking turnaround, or budget variance.",
    ], BLUE))
    add_transition_and_animations(s4, anims, "fade")

    # ---------------------------------------------------------
    # SLIDE 5: Proposed Solution
    # ---------------------------------------------------------
    s5 = prs.slides.add_slide(blank); set_slide_bg(s5, BG_LIGHT)
    anims = add_header(s5, "Proposed Solution", "End-to-end closed-loop itinerary validation and disruption recovery", 5)
    anims.append(add_card(s5, 0.6, 1.5, 5.9, 2.6, "1. Unified Trip & State Machines", [
        "Links FlightBooking, HotelBooking, and ActivityBooking under one Trip.",
        "BookingStateMachine, TripStateMachine, and RebookingStateMachine prevent illegal transitions.",
        "Every state change is audited in booking_status_history.",
    ], BLUE))
    anims.append(add_card(s5, 6.8, 1.5, 5.9, 2.6, "2. Automated Consistency Engine", [
        "ItineraryValidator runs 5 checks on every add/edit/booking.",
        "Computes completeness % (days with items / total trip days).",
        "Rejects conflicting edits with HTTP 409 and clear messages.",
    ], GREEN))
    anims.append(add_card(s5, 0.6, 4.35, 5.9, 2.6, "3. Real-Time Monitor & Observer Alerts", [
        "APScheduler polls disruption feeds every 30s (plus Admin injector).",
        "Impact analysis marks downstream bookings DISRUPTED.",
        "Observer fan-out sends In-App (+ live Toast), Email, and SMS alerts.",
    ], RED))
    anims.append(add_card(s5, 6.8, 4.35, 5.9, 2.6, "4. Strategy Rebooking & Analytics", [
        "Ranks provider alternatives via Cheapest, Fastest, or ClosestTime.",
        "Replaces old booking (REBOOKED -> new CONFIRMED) and revalidates.",
        "Exposes 10 SQL-computed KPIs and Chart.js expense/admin dashboards.",
    ], TEAL))
    add_transition_and_animations(s5, anims, "wipe")

    # ---------------------------------------------------------
    # SLIDE 6: What's New in VoyageGaurd?
    # ---------------------------------------------------------
    s6 = prs.slides.add_slide(blank); set_slide_bg(s6, BG_LIGHT)
    anims = add_header(s6, "What's New in VoyageGaurd?", "Innovations and comparison with conventional travel booking apps", 6)

    # Table comparing Conventional vs VoyageGaurd
    rows, cols = 6, 3
    tbl_shape = s6.shapes.add_table(rows, cols, Inches(0.6), Inches(1.5), Inches(12.1), Inches(5.3))
    tbl = tbl_shape.table
    tbl.columns[0].width = Inches(2.9)
    tbl.columns[1].width = Inches(4.4)
    tbl.columns[2].width = Inches(4.8)
    data = [
        ("Capability", "Conventional Booking Apps", "VoyageGaurd (OOAD System)"),
        ("Itinerary Consistency", "No cross-booking checks", "5-rule ItineraryValidator + completeness %"),
        ("Booking Lifecycle", "Ad-hoc status flags", "Strict State Pattern + immutable audit log"),
        ("Disruption Handling", "Static delay email only", "Impact analysis across downstream Trip bookings"),
        ("Rebooking Options", "Manual search from scratch", "Strategy Pattern (Cheapest / Fastest / ClosestTime)"),
        ("System Observability", "No recovery/accuracy metrics", "10 live SQL KPIs + heartbeat uptime + Chart.js"),
    ]
    for r_idx, row in enumerate(data):
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r_idx == 0:
                cell.fill.fore_color.rgb = NAVY
            elif c_idx == 2:
                cell.fill.fore_color.rgb = RGBColor(0xE8, 0xF5, 0xE9)
            else:
                cell.fill.fore_color.rgb = WHITE if r_idx % 2 == 1 else RGBColor(0xF8, 0xFA, 0xFC)
            p = cell.text_frame.paragraphs[0]
            p.text = val
            p.font.name = "Segoe UI"
            p.font.size = Pt(14 if r_idx == 0 else 13)
            p.font.bold = (r_idx == 0 or c_idx == 0)
            p.font.color.rgb = WHITE if r_idx == 0 else (GREEN if c_idx == 2 else SLATE)
    anims.append(tbl_shape)
    add_transition_and_animations(s6, anims, "fade")

    # ---------------------------------------------------------
    # SLIDE 7: Key Features
    # ---------------------------------------------------------
    s7 = prs.slides.add_slide(blank); set_slide_bg(s7, BG_LIGHT)
    anims = add_header(s7, "Key Implemented Features", "Verified directly from VoyageGaurd's routers and service modules", 7)
    feats = [
        ("Traveller Profiles & Auth", ["JWT + HTTP-only cookie login", "Bcrypt password hashing", "Budget, style, food & accessibility"], BLUE),
        ("Destination Catalog", ["15 seeded global destinations", "Filter by city, country, season, budget", "Attractions, hotels & transport"], TEAL),
        ("Itinerary & Validator", ["Day-by-day Flight/Hotel/Activity/Transfer", "Overlap, hotel-cover & transfer-time checks", "Live completeness % score"], GREEN),
        ("Bookings & Cancellation", ["Polymorphic Flight/Hotel/Activity", "Simulated payment & HTML receipt", "100% / 50% / 0% refund preview"], PURPLE),
        ("Disruption & Alerts", ["30s APScheduler feed + Admin injector", "Observer fan-out: In-App, Email, SMS", "Live 5s Bootstrap Toast pop-up"], RED),
        ("Rebooking, Expenses & KPIs", ["Cheapest / Fastest / ClosestTime ranking", "Planned vs Actual Chart.js + CSV", "10 Admin KPIs + /health uptime"], AMBER),
    ]
    positions = [(0.6, 1.5), (4.75, 1.5), (8.9, 1.5), (0.6, 4.35), (4.75, 4.35), (8.9, 4.35)]
    for (title, buls, col), (x, y) in zip(feats, positions):
        anims.append(add_card(s7, x, y, 3.85, 2.55, title, buls, col))
    add_transition_and_animations(s7, anims, "push")

    # ---------------------------------------------------------
    # SLIDE 8: Technologies Used
    # ---------------------------------------------------------
    s8 = prs.slides.add_slide(blank); set_slide_bg(s8, BG_LIGHT)
    anims = add_header(s8, "Technologies Used", "Full-stack Python, SQLAlchemy, Bootstrap 5, and Docker ecosystem", 8)
    tech_cards = [
        ("Backend & API", ["Python 3.13 & FastAPI", "Pydantic v2 + email-validator", "OpenAPI / Swagger UI (/docs)", "APScheduler (Background jobs)"], BLUE),
        ("Database & ORM", ["SQLAlchemy 2.x (STI Polymorphism)", "SQLite (Dev) / PostgreSQL 16 (Docker)", "16 normalized tables + schema.sql", "Repository Pattern data layer"], GREEN),
        ("Frontend & Visualization", ["Server-rendered Jinja2 (17 pages)", "Bootstrap 5 + Bootstrap Icons", "Vanilla JS (Fetch API + Toast Poller)", "Chart.js (Expenses & Admin charts)"], TEAL),
        ("Security, Testing & DevOps", ["passlib[bcrypt] + python-jose JWT", "Role-Based Access (TRAVELLER / ADMIN)", "pytest (17 passing unit tests)", "Dockerfile + docker-compose.yml"], PURPLE),
    ]
    for (t, b, c), (x, y) in zip(tech_cards, [(0.6, 1.5), (6.8, 1.5), (0.6, 4.35), (6.8, 4.35)]):
        anims.append(add_card(s8, x, y, 5.9, 2.55, t, b, c))
    add_transition_and_animations(s8, anims, "fade")

    # ---------------------------------------------------------
    # SLIDE 9: Application Architecture
    # ---------------------------------------------------------
    s9 = prs.slides.add_slide(blank); set_slide_bg(s9, BG_LIGHT)
    anims = add_header(s9, "Application Architecture", "Layered OOAD architecture separating routers, services, patterns, and repositories", 9)
    arch_pic = s9.shapes.add_picture(str(VIS_DIR / "arch_diagram.png"), Inches(0.55), Inches(1.32), width=Inches(12.2))
    anims.append(arch_pic)
    add_transition_and_animations(s9, anims, "wipe")

    # ---------------------------------------------------------
    # SLIDE 10: Application Workflow
    # ---------------------------------------------------------
    s10 = prs.slides.add_slide(blank); set_slide_bg(s10, BG_LIGHT)
    anims = add_header(s10, "Application Workflow", "End-to-end closed loop from trip planning to disruption recovery", 10)
    wf_pic = s10.shapes.add_picture(str(VIS_DIR / "workflow_diagram.png"), Inches(0.65), Inches(1.32), width=Inches(12.0))
    anims.append(wf_pic)
    add_transition_and_animations(s10, anims, "push")

    # ---------------------------------------------------------
    # SLIDE 11: Application Screens & Working (Part 1)
    # ---------------------------------------------------------
    s11 = prs.slides.add_slide(blank); set_slide_bg(s11, BG_LIGHT)
    anims = add_header(s11, "Application Screens & Working (1/3)", "Authentication & Destination Discovery with real UI screenshots", 11)
    p_dest = s11.shapes.add_picture(str(VIS_DIR / "ann_destinations.png"), Inches(0.6), Inches(1.45), width=Inches(7.7))
    p_login = s11.shapes.add_picture(str(SHOT_DIR / "01_login.png"), Inches(8.55), Inches(1.45), width=Inches(4.2))
    anims.extend([p_dest, p_login])
    anims.append(add_card(s11, 8.55, 4.3, 4.2, 2.65, "How Users Interact", [
        "1. Search by city, country, season, max budget, or interest.",
        "2. Browse 15 seeded destinations with high-res photos.",
        "3. Sign in via JWT cookie auth (Traveller or Admin).",
    ], BLUE))
    add_transition_and_animations(s11, anims, "fade")

    # ---------------------------------------------------------
    # SLIDE 12: Application Screens & Working (Part 2)
    # ---------------------------------------------------------
    s12 = prs.slides.add_slide(blank); set_slide_bg(s12, BG_LIGHT)
    anims = add_header(s12, "Application Screens & Working (2/3)", "Traveller Dashboard & Day-by-Day Itinerary Validation", 12)
    p_dash = s12.shapes.add_picture(str(VIS_DIR / "ann_dashboard.png"), Inches(0.6), Inches(1.45), width=Inches(5.95))
    p_trip = s12.shapes.add_picture(str(VIS_DIR / "ann_trip.png"), Inches(6.78), Inches(1.45), width=Inches(5.95))
    anims.extend([p_dash, p_trip])
    anims.append(add_card(s12, 0.6, 5.35, 12.1, 1.7, "Dashboard & Itinerary Controls", [
        "Dashboard tracks upcoming trips, active disruption count, days to departure, budget progress bar, and 7-day cancellation deadlines.",
        "Trip Detail runs ItineraryValidator live when adding/editing/deleting items—blocking overlaps or invalid dates immediately.",
    ], GREEN))
    add_transition_and_animations(s12, anims, "push")

    # ---------------------------------------------------------
    # SLIDE 13: Application Screens & Working (Part 3)
    # ---------------------------------------------------------
    s13 = prs.slides.add_slide(blank); set_slide_bg(s13, BG_LIGHT)
    anims = add_header(s13, "Application Screens & Working (3/3)", "Real-Time Alerts, Expense Charts, and Admin KPI Analytics", 13)
    p_alrt = s13.shapes.add_picture(str(VIS_DIR / "ann_alerts.png"), Inches(0.55), Inches(1.42), width=Inches(4.0))
    p_exp = s13.shapes.add_picture(str(VIS_DIR / "ann_expenses.png"), Inches(4.68), Inches(1.42), width=Inches(4.0))
    p_adm = s13.shapes.add_picture(str(VIS_DIR / "ann_admin.png"), Inches(8.8), Inches(1.42), width=Inches(4.0))
    anims.extend([p_alrt, p_exp, p_adm])
    anims.append(add_card(s13, 0.55, 4.3, 4.0, 2.7, "Alerts & Rebooking", [
        "Lists active disruptions & severity.",
        "Shows IN_APP, EMAIL & SMS status.",
        "Launches 3-strategy rebooking flow.",
    ], RED))
    anims.append(add_card(s13, 4.68, 4.3, 4.0, 2.7, "Expense Variance", [
        "Planned vs Actual Chart.js bar chart.",
        "Computes budget variance per category.",
        "One-click CSV report export.",
    ], GREEN))
    anims.append(add_card(s13, 8.8, 4.3, 4.0, 2.7, "Admin Operations", [
        "Displays all 10 SQL-computed KPIs.",
        "Booking volume Chart.js doughnut.",
        "Manual disruption injector & providers.",
    ], BLUE))
    add_transition_and_animations(s13, anims, "fade")

    # ---------------------------------------------------------
    # SLIDE 14: Practical Use Case / Example Scenario
    # ---------------------------------------------------------
    s14 = prs.slides.add_slide(blank); set_slide_bg(s14, BG_LIGHT)
    anims = add_header(s14, "Practical Use Case: 3-Hour Flight Delay", "Live verified scenario: Alice's 'Paris Cultural Escape' (Trip #1)", 14)
    steps_data = [
        ("Step 1: Trip Planned", "Alice books Flight AF102 (JFK->CDG, $650) and Hotel Le Marais ($900) under Trip #1.", BLUE),
        ("Step 2: Delay Injected", "Admin injects FLIGHT_DELAY (180 mins) on Booking #1. Disruption #2 (CRITICAL) is created.", RED),
        ("Step 3: Impact & Alerts", "DisruptionMonitor flags Flight #1 & Hotel #2 DISRUPTED; emits IN_APP, EMAIL & SMS + Toast.", AMBER),
        ("Step 4: Strategy Ranking", "Alice selects CheapestStrategy: BudgetJet BJ118 ($552.50), GlobalWings ($663), Express Air ($747.50).", PURPLE),
        ("Step 5: Recovery & KPIs", "Alice accepts BudgetJet BJ118 -> Booking #8 CONFIRMED, Flight #1 REBOOKED, recovery time 0.9s.", GREEN),
    ]
    for idx, (st_title, st_desc, col) in enumerate(steps_data):
        y = 1.45 + idx * 1.12
        anims.append(add_card(s14, 0.6, y, 12.1, 0.98, st_title, [st_desc], col))
    add_transition_and_animations(s14, anims, "wipe")

    # ---------------------------------------------------------
    # SLIDE 15: Advantages and Applications
    # ---------------------------------------------------------
    s15 = prs.slides.add_slide(blank); set_slide_bg(s15, BG_LIGHT)
    anims = add_header(s15, "Advantages & Real-World Applications", "Who benefits from VoyageGaurd and where it applies", 15)
    anims.append(add_card(s15, 0.6, 1.5, 5.9, 2.6, "Key Advantages", [
        "Eliminates silent schedule conflicts before departure.",
        "Reduces rebooking stress with ranked alternatives.",
        "Transparent refund previews (100% / 50% / 0%) & expense variance.",
        "Clean, modular OOAD codebase (easy to swap provider adapters).",
    ], GREEN))
    anims.append(add_card(s15, 6.8, 1.5, 5.9, 2.6, "Target Audience", [
        "Individual & Leisure Travellers planning multi-leg trips.",
        "Corporate Travel Managers tracking policy & budget compliance.",
        "Travel Agencies & Concierge Teams handling live disruptions.",
        "Operations Admins monitoring SLA & recovery metrics.",
    ], BLUE))
    anims.append(add_card(s15, 0.6, 4.4, 12.1, 2.5, "Application Areas", [
        "Smart Tourism Portals  |  Corporate Business Travel Management  |  Airline/Hotel Disruption Concierge  |  Academic OOAD Reference Architecture",
    ], TEAL))
    add_transition_and_animations(s15, anims, "push")

    # ---------------------------------------------------------
    # SLIDE 16: Future Enhancements
    # ---------------------------------------------------------
    s16 = prs.slides.add_slide(blank); set_slide_bg(s16, BG_LIGHT)
    anims = add_header(s16, "Future Enhancements", "Planned roadmap clearly separated from currently implemented features", 16)
    anims.append(add_card(s16, 0.6, 1.5, 5.9, 2.6, "Live External GDS & Flight APIs", [
        "Planned: Replace MockAirlineAdapter / MockHotelAdapter with Amadeus, Sabre, or FlightAware live APIs via the existing ProviderAdapter interface.",
    ], BLUE))
    anims.append(add_card(s16, 6.8, 1.5, 5.9, 2.6, "Service Worker Web Push (PWA)", [
        "Planned: Add VAPID Web Push subscriptions so mobile devices receive lock-screen alerts even when the browser tab is closed.",
    ], TEAL))
    anims.append(add_card(s16, 0.6, 4.4, 5.9, 2.5, "AI Predictive Delay Risk Scoring", [
        "Planned: Train an ML model on historical route/weather delays to warn travellers before disruptions occur.",
    ], PURPLE))
    anims.append(add_card(s16, 6.8, 4.4, 5.9, 2.5, "Multi-Currency & PDF E-Tickets", [
        "Planned: Live FX conversion for expense variance and styled PDF boarding/hotel vouchers alongside HTML receipts.",
    ], AMBER))
    add_transition_and_animations(s16, anims, "fade")

    # ---------------------------------------------------------
    # SLIDE 17: Conclusion
    # ---------------------------------------------------------
    s17 = prs.slides.add_slide(blank); set_slide_bg(s17, BG_LIGHT)
    anims = add_header(s17, "Conclusion", "Summarizing VoyageGaurd's OOAD design, reliability, and impact", 17)
    anims.append(add_card(s17, 0.6, 1.5, 12.1, 2.4, "Project Summary", [
        "VoyageGaurd delivers a complete closed-loop travel platform uniting itinerary planning, validated reservations, real-time disruption monitoring, and strategy-ranked rebooking.",
        "Built strictly on OOAD principles: State, Observer, Strategy, Adapter, Repository, and Inheritance/Polymorphism.",
    ], NAVY))
    anims.append(add_card(s17, 0.6, 4.2, 3.85, 2.6, "Verified Quality", [
        "17/17 pytest unit tests passing.",
        "16 normalized SQL tables.",
        "Docker & PostgreSQL ready.",
    ], GREEN))
    anims.append(add_card(s17, 4.75, 4.2, 3.85, 2.6, "Measurable KPIs", [
        "10 live SQL metrics at /api/metrics.",
        "100% booking accuracy in demo.",
        "Sub-second recovery turnaround.",
    ], BLUE))
    anims.append(add_card(s17, 8.9, 4.2, 3.85, 2.6, "Practical Value", [
        "Saves travellers time & stress.",
        "Prevents cascading booking failures.",
        "Ready for real GDS & Twilio/SMTP.",
    ], TEAL))
    add_transition_and_animations(s17, anims, "wipe")

    # ---------------------------------------------------------
    # SLIDE 18: Thank You & Q&A
    # ---------------------------------------------------------
    s18 = prs.slides.add_slide(blank); set_slide_bg(s18, NAVY)
    circle = s18.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.8), Inches(4.5), Inches(4.5), Inches(4.5))
    circle.fill.solid(); circle.fill.fore_color.rgb = BLUE; circle.line.fill.background()

    ty_box = s18.shapes.add_textbox(Inches(1.0), Inches(1.8), Inches(11.3), Inches(3.8))
    tf = ty_box.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "Thank You!"
    p.alignment = PP_ALIGN.CENTER
    p.font.name = "Segoe UI"; p.font.size = Pt(60); p.font.bold = True; p.font.color.rgb = WHITE

    p2 = tf.add_paragraph(); p2.text = "Questions & Answers"
    p2.alignment = PP_ALIGN.CENTER
    p2.font.name = "Segoe UI"; p2.font.size = Pt(30); p2.font.color.rgb = TEAL; p2.space_before = Pt(14)

    p3 = tf.add_paragraph(); p3.text = "VoyageGaurd  |  Personalized Travel Itinerary & Real-Time Disruption Management System"
    p3.alignment = PP_ALIGN.CENTER
    p3.font.name = "Segoe UI"; p3.font.size = Pt(15); p3.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8); p3.space_before = Pt(24)

    add_transition_and_animations(s18, [ty_box], "fade")

    prs.save(OUT_PPTX)
    print(f"Saved {OUT_PPTX} with {len(prs.slides)} slides.")


if __name__ == "__main__":
    build()
