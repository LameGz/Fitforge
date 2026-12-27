"""Enumerate each eligible one-slot swap and rerun the supplied scorer."""

from rule_engine import _layer_role, _resolve_roles, _roles
from visual_critic import clean


def rank_repairs(before, pool, score, locked_item_ids=(), allow_wishlist=False):
    items = before["items"]
    used = set(before["item_ids"])
    options = []
    for index, old in enumerate(_resolve_roles(items)):
        if old["id"] in locked_item_ids:
            continue
        role = _layer_role(old)
        for new in pool:
            status = new.get("inventory", {}).get("status", "available")
            wish = new.get("is_wishlist") or status == "wishlist"
            if (
                new["id"] in used
                or role not in _roles(new)
                or status not in ("available", "wishlist")
                or (wish and not allow_wishlist)
            ):
                continue
            after = score([*items[:index], new, *items[index + 1 :]])
            delta = after["overall"] - before["overall"]
            key = max(
                after["dims"],
                key=lambda k: after["dims"][k]["score"] - before["dims"][k]["score"],
            )
            dim = after["dims"][key]
            rationale = (
                f"{dim['label']} {before['dims'][key]['score']} → {dim['score']}。"
                + dim["note"]
            )
            name = clean(new.get("name"), "备选单品")
            instruction = f"把{clean(old.get('name'), '原单品')}换成{'待购的' if wish else ''}{name}。"
            if role in ("top", "mid_layer", "outerwear"):
                instruction += "将领边理平，沿前襟留一条纵向分界。"
            else:
                instruction += after["wear_actions"][0]
            fix = {
                "action": "swap",
                "target_item_id": old["id"],
                "replacement_item_id": new["id"],
                "instruction": instruction,
                "expected_delta": delta,
            }
            options.append(
                {"one_fix": fix, "after": after, "delta": delta, "rationale": rationale}
            )
    # Break ties by directly resolving the observed region, then prefer owned pieces.
    roles = {p["item_id"]: p["role"] for p in before["placements"]}
    focus = {"C1": "top", "C2": "bottom", "C4": "bottom", "C5": "shoes"}
    targets = {focus.get(f["code"]) for f in before["fatal"]}
    owned = {
        i["id"]
        for i in pool
        if not i.get("is_wishlist")
        and i.get("inventory", {}).get("status") != "wishlist"
    }

    def order(option):
        fix = option["one_fix"]
        return (
            -option["delta"],
            fix["replacement_item_id"] not in owned,
            roles[fix["target_item_id"]] not in targets,
        )

    return sorted(options, key=order)[:3]


def attach_best(before, options):
    if options and options[0]["delta"] > 0:
        before.update(one_fix=options[0]["one_fix"], after=options[0]["after"])
    return before
