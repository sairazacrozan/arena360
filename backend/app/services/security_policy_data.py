"""Demonstration pre-entry security and bag-rule policies for all five ARENA360 venues."""

DEMO_POLICY_NOTICE = (
    "Demonstration venue security policy for hackathon simulation — not an official real-world rulebook."
)

VENUE_SECURITY_POLICIES: dict[str, dict] = {
    "kaveri-arena": {
        "venue_id": "kaveri-arena",
        "venue_name": "Kaveri Arena",
        "policy_title": "Stadium Matchday Security & Clear-Bag Guide",
        "bag_size_limit": "Clear tote up to 30 cm x 15 cm x 30 cm, or one small clutch up to 12 cm x 18 cm",
        "clear_bag_required": True,
        "clear_bag_note": "Clear-bag express lanes move faster at North Gate B and East Gate C.",
        "permitted_items": [
            "Clear plastic tote or small clutch within size limit",
            "Empty reusable plastic water bottle (refill stations past security)",
            "Mobile phone, power bank (under 20,000 mAh), and prescription medication with label",
            "Foldable rain poncho or sun cap (no large golf umbrellas)",
        ],
        "prohibited_items": [
            "Backpacks, opaque duffels, or laptop bags above 30 cm",
            "Glass bottles, metal flasks, cans, or outside commercial alcohol",
            "Drones, laser pointers, airhorns, fireworks, or selfie sticks",
            "Long rigid umbrellas or folding chairs",
        ],
        "screening_steps": [
            "Open bags and empty metallic items into the screening tray before the archway.",
            "Keep your digital pass brightness high or open My Passes offline screenshot fallback.",
            "Use Gate B West or Gate C East dedicated step-free medical & family inspection lanes if carrying medical gear.",
        ],
        "digital_ticket_readiness": [
            "Have your Kaveri Arena QR pass ready before reaching the magnetic cordon.",
            "Screenshot or preload your pass in My Passes in case stadium cellular traffic spikes.",
            "Each pass admits one guest per scan — duplicate scans are blocked at the gate.",
        ],
        "checklist_items": [
            {"id": "clear-bag", "label": "Packed essentials in a compliant clear bag or small clutch"},
            {"id": "no-prohibited", "label": "Removed power banks >20,000 mAh, metal flasks, and umbrellas"},
            {"id": "qr-ready", "label": "Opened QR pass on phone with brightness up"},
            {"id": "gate-checked", "label": "Checked GateFlow for fastest eligible entrance"},
        ],
    },
    "neela-lagoon": {
        "venue_id": "neela-lagoon",
        "venue_name": "Neela Lagoon Water Park",
        "policy_title": "Water Park Splash-Safe Entry & Locker Guide",
        "bag_size_limit": "Swim tote or soft daypack up to 40 cm x 30 cm x 20 cm for locker storage",
        "clear_bag_required": False,
        "clear_bag_note": "Soft waterproof dry bags and clear pouches are recommended for quick visual bag checks.",
        "permitted_items": [
            "Swimwear without exposed metal zippers or rivets (required on body slides)",
            "Waterproof phone pouch with neck lanyard, towels, and plastic reef-safe sunscreen",
            "Sealed infant food/formula and empty plastic refill bottle",
            "Aqua shoes with soft rubber soles",
        ],
        "prohibited_items": [
            "Glass containers, ceramic bottles, or sharp hair accessories",
            "Loose action cameras on high-speed slides without manufacturer chest mount",
            "Pool floats wider than 90 cm or personal hard coolers",
            "Alcoholic beverages or smoking/vaping devices outside designated exterior areas",
        ],
        "screening_steps": [
            "Unzip beach totes at Cabana Priority or Main Entry screening desks.",
            "Tap or scan your RFID wristband / QR pass at the wet-deck turnstile.",
            "Store valuables in Zone B lockers before heading to Wave Lagoon or Reef Drops.",
        ],
        "digital_ticket_readiness": [
            "Keep your Neela Lagoon digital pass handy until wristband pairing is completed at check-in.",
            "Cabana guests can use Cabana Priority Lane for faster check-in.",
            "Verify swim footwear and eyewear straps before entering slide queues.",
        ],
        "checklist_items": [
            {"id": "swim-tote", "label": "Packed swim bag without glass containers or hard coolers"},
            {"id": "waterproof-pouch", "label": "Secured phone & RFID pass in a waterproof pouch"},
            {"id": "safe-swimwear", "label": "Confirmed slide-safe swimwear (no exposed metal zippers)"},
            {"id": "entry-lane", "label": "Checked GateFlow for Cabana Priority or Main Entry wait times"},
        ],
    },
    "aravalli-park": {
        "venue_id": "aravalli-park",
        "venue_name": "Aravalli Adventure Park",
        "policy_title": "Adventure Park Ride-Safe Bag & Screening Guide",
        "bag_size_limit": "Daypack up to 42 cm x 32 cm x 22 cm (must fit ride station cubbies or plaza lockers)",
        "clear_bag_required": False,
        "clear_bag_note": "Clear pouches speed up coaster queue locker checks; oversized bags require Main Plaza lockers.",
        "permitted_items": [
            "Compact daypacks, belt bags, and zipped jacket pockets",
            "Closed-toe athletic footwear (required on thrill rides and ziplines)",
            "Plastic reusable water bottles and personal snacks for dietary needs",
            "Sunglasses with retention strap and hat",
        ],
        "prohibited_items": [
            "Loose selfie sticks, unstrapped GoPros, or drones",
            "Glass bottles, pocket knives, tools, or aerosol cans",
            "Large rolling suitcases or hard camping coolers",
            "Skateboards, scooters, or roller shoes inside park pathways",
        ],
        "screening_steps": [
            "Walk through contactless metal detection with belt bags and backpacks open for visual check.",
            "Verify closed-toe shoes before heading toward Thrill Coaster North or Zipline Plaza.",
            "Families with strollers can use Family Plaza Turnstiles for wider gate access.",
        ],
        "digital_ticket_readiness": [
            "Have all Explorer Day Passes open for fast group scanning at Main Plaza Gate.",
            "Check height and accessibility guidance in GateFlow before splitting up.",
            "Each pass validates once per park entry.",
        ],
        "checklist_items": [
            {"id": "closed-shoes", "label": "Wearing closed-toe athletic shoes for rides"},
            {"id": "compact-bag", "label": "Daypack fits ride cubby dimensions (< 42 cm)"},
            {"id": "loose-items", "label": "Removed selfie sticks, glass items, and loose poles"},
            {"id": "group-passes", "label": "Verified group Explorer Day Passes are ready in My Passes"},
        ],
    },
    "bayview-resort": {
        "venue_id": "bayview-resort",
        "venue_name": "Bayview Coastal Resort",
        "policy_title": "Coastal Resort Welcome & Guest Access Guide",
        "bag_size_limit": "Tote bags and weekend carry-ons welcomed (valet bell desk assists with checked luggage)",
        "clear_bag_required": False,
        "clear_bag_note": "Relaxed hospitality welcome — no clear-bag mandate, discreet bag tag check for day visitors.",
        "permitted_items": [
            "Resort beach totes, personal toiletries, cameras, and reef-safe sunblock",
            "Strollers, mobility aids, and personal wellness equipment",
            "Reusable insulated tumblers for poolside hydration bars",
        ],
        "prohibited_items": [
            "Consumer drones over pool, spa, and private villa decks",
            "Loud portable Bluetooth party speakers in quiet wellness coves",
            "Glassware inside the infinity pool perimeter (acrylic drinkware provided)",
            "Open flames, fireworks, or unauthorized motorized watercraft",
        ],
        "screening_steps": [
            "Present your Ocean Suite Digital Key or Day Resort Pass at Lobby Welcome Desk or Valet Drop.",
            "Use Beach Access Gate for direct coastal walkway arrival with step-free paving.",
            "Leave checked luggage with Bellman Desk for room delivery while enjoying the pool.",
        ],
        "digital_ticket_readiness": [
            "Keep your Bayview digital pass or stay key active for poolside ordering and beach cove access.",
            "Check accessible ramp routes if traveling with strollers or wheelchairs.",
        ],
        "checklist_items": [
            {"id": "resort-key", "label": "Confirmed Ocean Suite Digital Key or Resort Day Pass in My Passes"},
            {"id": "pool-acrylic", "label": "Left glass items & drones out of pool/cove day tote"},
            {"id": "arrival-gate", "label": "Selected Valet Drop or Beach Access Gate via GateFlow"},
        ],
    },
    "deccan-pavilion": {
        "venue_id": "deccan-pavilion",
        "venue_name": "Deccan Live Pavilion",
        "policy_title": "Concert Pavilion Fast-Lane Security & Clear-Bag Guide",
        "bag_size_limit": "Clear bag up to 30 cm x 15 cm x 28 cm or small evening clutch up to 14 cm x 20 cm",
        "clear_bag_required": True,
        "clear_bag_note": "Clear-bag policy enforced for concert nights so Box & Mezzanine doors move smoothly.",
        "permitted_items": [
            "Clear concert pouch or compact evening clutch within size limit",
            "Hearing protection earplugs, phone, and pocket-sized charger",
            "Prescribed medical devices / inhalers declared at Accessible Gate B",
        ],
        "prohibited_items": [
            "Backpacks, opaque totes, camera bags, or laptop sleeves",
            "DSLR cameras with detachable telephoto lenses, audio recorders, or iPads/tablets",
            "Outside food, bottles, cans, glow sticks, or laser pointers",
            "Poster tubes, signs larger than A3, or studded belts/chains",
        ],
        "screening_steps": [
            "Separate phones, keys, and metallic accessories before magnetometer screening.",
            "VIP Mezzanine & Box holders may bypass general queues via VIP Mezzanine Doors.",
            "Step-free lift access to Box Level operates directly inside Accessible Gate B.",
        ],
        "digital_ticket_readiness": [
            "Open your Deccan Live digital pass before approaching Plaza Door A or VIP Mezzanine Doors.",
            "Keep screen brightness at maximum for fast optical barcode reading.",
            "Duplicate scans from screenshots shared online are rejected automatically.",
        ],
        "checklist_items": [
            {"id": "clear-clutch", "label": "Switched to a clear pouch or small evening clutch"},
            {"id": "no-pro-gear", "label": "Left backpacks, outside bottles, and pro cameras at home"},
            {"id": "mezzanine-qr", "label": "Digital pass loaded with screen brightness up"},
            {"id": "door-checked", "label": "Checked GateFlow for VIP Mezzanine or Gate B wait times"},
        ],
    },
}


def get_venue_security_policy(venue_id: str) -> dict | None:
    policy = VENUE_SECURITY_POLICIES.get(venue_id)
    if policy is None:
        return None
    return {
        **policy,
        "is_demo_policy": True,
        "notice": DEMO_POLICY_NOTICE,
    }
