"""Synthetic valid decprofile fixture for round-25 tests."""
import decision_audit_common as common


def make_type_stats(t, menus=1000, count1=400, count2=600, ranked=500, low=300, nofinite=0, single=0,
                    policy_eq=500, policy_diff=500, gap_edges=None):
    ranked = ranked
    gap = ranked - nofinite - single
    buckets = {"lt0": 0, "0_50": low, "50_100": 0, "100_250": 0, "250_500": 0, "500_1000": 0,
               "gt1000": max(0, gap - low)}
    st = {
        "selectionPath": "direct" if t in common.DIRECT_PATH_TYPES else "search",
        "menus": menus, "count1Menus": count1, "countGe2Menus": count2,
        "policyArgmaxEqualsDeployedMenus": policy_eq,
        "policyArgmaxDiffersDeployedMenus": policy_diff,
        "rankedMenus": ranked, "unrankedMenus": count2 - ranked,
        "noFiniteMenus": nofinite, "singleFiniteMenus": single,
        "stopIdMenus": 0, "policyStopMenus": 0, "deployedStopMenus": 0, "top1StopMenus": 0,
        "top1EqualsDeployedMenus": min(ranked, 400),
        "gapBucketCounts": buckets, "gapMenus": gap,
        "gapSum": 1000.0 if gap > 0 else None, "gapMin": 0.0 if gap > 0 else None,
        "gapMax": 100.0 if gap > 0 else None, "lowConfMenus": low,
        "seats": {"0": menus // 2, "1": menus - menus // 2},
        "turnBands": {"turn_le_8": menus // 3, "turn_9_14": menus // 3,
                      "turn_ge_15": menus - 2 * (menus // 3)},
    }
    if t == "STANDARD_ACTION":
        st["policyArgmaxIdHistogram"] = {"10": count2}
        st["deployedIdHistogram"] = {"10": count2}
    return st


def make_profile(games=200, seed=45100, threads=14, low_conf=300, freq_menus=1200, sell_menus=0):
    by_type = {}
    for t in common.PROFILE_TYPES:
        if t == "SELL_CARDS":
            by_type[t] = make_type_stats(t, menus=sell_menus, count1=0, count2=0, ranked=0, low=0,
                                         policy_eq=0, policy_diff=0)
        elif t in common.DIRECT_PATH_TYPES:
            by_type[t] = make_type_stats(t, menus=1000, count1=200, count2=800, ranked=0, low=0,
                                         policy_eq=500, policy_diff=500)
        else:
            menus = 12000 if t == "BUILD_CARD" else 2000
            c2 = menus if t == "BUILD_CARD" else 1200
            ranked = min(500, c2)
            by_type[t] = make_type_stats(t, menus=menus, count1=menus - c2, count2=c2, ranked=ranked,
                                         low=min(low_conf, ranked), policy_eq=menus // 2,
                                         policy_diff=menus - menus // 2)
    counters = {"totalMenus": 0, "otherMenus": 50, "countGe2Menus": 0, "searchPublishedMenus": 0,
                "directPathMenus": 0, "rankedMenus": 0, "unrankedMenus": 0, "noFiniteMenus": 0,
                "singleFiniteMenus": 0, "policyArgmaxMissing": 0, "invalidChoiceErrors": 0,
                "missingAfterChoiceErrors": 0, "nonFiniteErrors": 0}
    for t in common.PROFILE_TYPES:
        st = by_type[t]
        counters["totalMenus"] += st["menus"]
        counters["countGe2Menus"] += st["countGe2Menus"]
        counters["rankedMenus"] += st["rankedMenus"]
        counters["unrankedMenus"] += st["unrankedMenus"]
        counters["noFiniteMenus"] += st["noFiniteMenus"]
        counters["singleFiniteMenus"] += st["singleFiniteMenus"]
        if t in common.DIRECT_PATH_TYPES:
            counters["directPathMenus"] += st["countGe2Menus"]
        else:
            counters["searchPublishedMenus"] += st["rankedMenus"]
    return {"type": "decprofile", "schema": "decprofile_v1", "games": games, "seed": seed, "threads": threads,
            "counters": counters, "byType": by_type}
