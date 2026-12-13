"""Deterministic rule-based fallback assistant when Gemini AI is unavailable."""
import re
from typing import Any

from app.schemas.buddy import BuddyRecommendationCardSchema
from app.services.buddy_tools import BuddyToolContext, execute_tool

FALLBACK_PROVIDER_NOTICE = (
    "Gemini AI is temporarily unavailable. This reply uses live ARENA360 venue data via local fallback."
)


def _extract_budget(lower_msg: str) -> float | None:
    match = re.search(r"(?:under|below|less than|max|rs\.?|inr|₹)\s*₹?\s*(\d{2,4})", lower_msg)
    if match:
        return float(match.group(1))
    return None


def _extract_seat_count(lower_msg: str) -> int:
    if "two " in lower_msg:
        return 2
    if "three " in lower_msg:
        return 3
    if "four " in lower_msg:
        return 4
    match = re.search(r"(\d)\s*seat", lower_msg)
    if match:
        return max(1, min(6, int(match.group(1))))
    return 1


async def generate_fallback_reply(
    *,
    message: str,
    ctx: BuddyToolContext,
    error_reason: str | None = None,
) -> tuple[str, str]:
    """Answer read-only requests directly from verified ARENA360 services."""
    lower = message.lower()
    want_accessible = ctx.default_require_accessible or any(
        k in lower for k in ("wheelchair", "accessible", "step-free", "ramp", "mobility")
    )
    parts: list[str] = [f"*(Fallback mode — {FALLBACK_PROVIDER_NOTICE})*"]

    if any(k in lower for k in ("plan", "itinerary", "full visit", "organize my visit")):
        ent = await execute_tool("recommend_entrance", {"require_accessible": want_accessible}, ctx)
        menu = await execute_tool("search_menu_items", {}, ctx)
        shuttle = await execute_tool("recommend_shuttle", {"require_accessible": want_accessible}, ctx)
        parking = await execute_tool("recommend_parking", {"require_accessible": want_accessible}, ctx)

        plan_steps = []
        if ent.get("has_recommendation") and ent.get("recommended_gate"):
            g = ent["recommended_gate"]["gate"]
            plan_steps.append(
                {
                    "step": "1. Entry (GateFlow · Simulated estimate)",
                    "detail": f"{g['name']} — {g['wait_display']} wait + {g['walk_time_mins']} min walk.",
                }
            )
        top_items = (menu.get("items") or [])[:2]
        if top_items:
            names = ", ".join(f"{it['name']} (₹{int(it['price_inr'])})" for it in top_items)
            plan_steps.append({"step": "2. SeatServe Dining", "detail": f"Popular available picks: {names}."})
        if shuttle.get("recommended_shuttle"):
            sh = shuttle["recommended_shuttle"]
            plan_steps.append(
                {
                    "step": "3. Shuttle",
                    "detail": f"{sh['route_name']} ({sh['departure_window']}, {sh['seats_remaining']} seats left).",
                }
            )
        if parking.get("recommended_parking"):
            pk = parking["recommended_parking"]
            plan_steps.append(
                {
                    "step": "4. Parking (Simulated occupancy)",
                    "detail": f"{pk['zone_name']} ({pk['available_spaces']} open bays, {pk['walking_time_mins']} min walk).",
                }
            )
        ctx.cards.append(
            BuddyRecommendationCardSchema(
                card_type="visit_plan",
                title=f"Suggested Visit Plan · {ctx.venue.name}",
                subtitle="Built directly from current queue, menu, and transport data",
                badge="Visit Plan",
                items=plan_steps,
                cta_label="Explore Entrances",
                cta_path="/gates",
                is_simulated=True,
            )
        )
        parts.append(f"Here is a practical plan for **{ctx.venue.name}** using live venue records:")
        for st in plan_steps:
            parts.append(f"- **{st['step']}**: {st['detail']}")
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if any(k in lower for k in ("bag", "backpack", "prohibited", "security", "allowed inside", "bring inside", "umbrella", "bottle")):
        pol = await execute_tool("get_security_and_bag_policy", {}, ctx)
        if pol.get("ok"):
            parts.append(f"**{pol['policy_title']}** *(Demonstration policy)*:")
            parts.append(f"- **Bag guidance**: {pol['bag_size_limit']} ({pol['clear_bag_note']})")
            parts.append("- **Permitted**: " + "; ".join(pol["permitted_items"][:3]))
            parts.append("- **Prohibited**: " + "; ".join(pol["prohibited_items"][:3]))
        else:
            parts.append(pol.get("error") or f"Check the Pre-Entry Security Guide on Entrances for {ctx.venue.name}.")
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if any(k in lower for k in ("where is my car", "my car", "parked", "parking pin", "saved car", "car location")):
        pin_res = await execute_tool("get_my_parking_pin", {}, ctx)
        if pin_res.get("has_saved_pin"):
            parts.append(pin_res["directions_guidance"])
        else:
            parts.append(pin_res.get("message") or f"No saved car pin found at {ctx.venue.name}.")
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if any(k in lower for k in ("stock", "sold out", "available items", "availability")):
        stock_res = await execute_tool("get_concession_availability", {}, ctx)
        items = stock_res.get("items") or []
        if items:
            parts.append(f"Current concession availability at **{ctx.venue.name}**:")
            for it in items[:6]:
                status_text = f"{it['stock_quantity']} left" if it["in_stock"] else "Sold out / closed"
                parts.append(f"- **{it['name']}** ({it['vendor_name']}) — ₹{int(it['price_inr'])} · {status_text}")
        else:
            parts.append(f"No concession items found at {ctx.venue.name}.")
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if any(k in lower for k in ("where is my", "track", "my order", "order status")):
        res = await execute_tool("get_my_orders", {}, ctx)
        orders = res.get("orders") or []
        if not orders:
            parts.append(f"You don't have any food orders at **{ctx.venue.name}** yet.")
        else:
            parts.append(f"Found **{len(orders)}** order(s) on your account at **{ctx.venue.name}**:")
            for o in orders[:3]:
                parts.append(f"- **{o['order_reference']}** ({o['vendor_name']}): **{o['status_label']}** — {o['status_message']}")
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if any(k in lower for k in ("food", "menu", "veg", "eat", "hungry", "drink", "meal", "₹", "price")):
        max_price = _extract_budget(lower)
        dietary = "vegan" if "vegan" in lower else ("vegetarian" if "veg" in lower else None)
        res = await execute_tool(
            "search_menu_items",
            {"max_price_inr": max_price, "dietary": dietary},
            ctx,
        )
        items = res.get("items") or []
        if not items:
            parts.append(f"No matching available items were found right now at **{ctx.venue.name}**. Check the full menu on SeatServe.")
        else:
            parts.append(f"Here are matching menu items at **{ctx.venue.name}**:")
            for it in items[:6]:
                parts.append(
                    f"- **{it['name']}** — ₹{int(it['price_inr'])} ({it['vendor_name']}, {it['dietary_label'] or 'Standard'})"
                )
            parts.append("To place an order while AI action staging is offline, please open **Food & Drinks**.")
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if want_accessible or any(k in lower for k in ("gate", "entrance", "queue", "wait", "crowd")):
        rec = await execute_tool("recommend_entrance", {"require_accessible": want_accessible}, ctx)
        if rec.get("has_recommendation") and rec.get("recommended_gate"):
            g = rec["recommended_gate"]["gate"]
            parts.append(
                f"Recommended entrance at **{ctx.venue.name}** (simulated queue estimate): **{g['name']}** — {g['wait_display']} wait + {g['walk_time_mins']} min walk."
            )
            if g.get("accessibility_detail"):
                parts.append(f"- Access info: {g['accessibility_detail']}")
            parts.append(f"- Directions: {g['directions']}")
        else:
            parts.append(rec.get("explanation") or "No suitable open entrance is currently available; please contact venue staff.")
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if any(k in lower for k in ("shuttle", "bus", "ride")):
        min_seats = _extract_seat_count(lower)
        avail = await execute_tool(
            "get_shuttle_availability",
            {"min_seats": min_seats, "require_accessible": want_accessible},
            ctx,
        )
        shuttles = avail.get("shuttles") or []
        if not shuttles:
            parts.append(f"No bookable shuttles with {min_seats}+ seats matched right now at **{ctx.venue.name}**.")
        else:
            parts.append(f"Available shuttles with **{min_seats}+** seat(s) at **{ctx.venue.name}**:")
            for s in shuttles[:4]:
                parts.append(
                    f"- **{s['route_name']}** ({s['departure_window']}, {s['bay']}) — **{s['seats_remaining']}** seats left"
                )
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if any(k in lower for k in ("park", "parking", "car")):
        pk_res = await execute_tool("recommend_parking", {"require_accessible": want_accessible}, ctx)
        pk = pk_res.get("recommended_parking")
        if pk:
            parts.append(
                f"**{pk['zone_name']}** is recommended ({pk['available_spaces']} open bays in simulated occupancy, {pk['walking_time_mins']} min walk). Parking is informational only."
            )
        else:
            parts.append(pk_res.get("parking_guidance") or "No open parking zones reported right now.")
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if any(k in lower for k in ("pass", "ticket", "qr", "access")):
        acc = await execute_tool("check_venue_access", {}, ctx)
        parts.append(acc.get("guidance", "Check My Passes for current pass eligibility."))
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    if any(k in lower for k in ("deliver", "cabana", "lounger", "seat", "spot", "table", "zone")):
        locs = await execute_tool("get_delivery_locations", {}, ctx)
        loc_list = locs.get("delivery_locations") or []
        parts.append(f"SeatServe delivers to **{len(loc_list)}** spots at **{ctx.venue.name}**:")
        for loc in loc_list[:5]:
            parts.append(f"- **{loc['short_label']}** ({loc['type_label']}): {loc['runner_note']}")
        return "\n".join(parts), FALLBACK_PROVIDER_NOTICE

    details = await execute_tool("get_venue_details", {}, ctx)
    ent = await execute_tool("recommend_entrance", {"require_accessible": want_accessible}, ctx)
    parts.append(
        f"**{details['name']}** ({details['type_label']}, {details['city']}) · Hours: {details['hours_display']}."
    )
    if ent.get("has_recommendation") and ent.get("recommended_gate"):
        g = ent["recommended_gate"]["gate"]
        parts.append(f"Current quickest entrance (simulated estimate): **{g['name']}** ({g['wait_display']} wait).")
    return "\n".join(parts), FALLBACK_PROVIDER_NOTICE
