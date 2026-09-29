"""The plan catalogue shared by the demo seed and the production seed."""
from collections import defaultdict

from app.models.plan import Plan
from app.utils.seed_plans import PLAN_DEFINITIONS


def test_slugs_are_unique():
    slugs = [d["slug"] for d in PLAN_DEFINITIONS]
    assert len(slugs) == len(set(slugs))


def test_every_definition_maps_onto_real_plan_columns():
    columns = {c.key for c in Plan.__table__.columns}
    for d in PLAN_DEFINITIONS:
        assert set(d) <= columns, f"{d['slug']} has unknown fields {set(d) - columns}"
        assert {"slug", "plan_group", "name", "price_cents", "billing_interval", "limits"} <= set(d)


def test_free_is_free_and_paid_tiers_come_in_all_three_intervals():
    by_group = defaultdict(list)
    for d in PLAN_DEFINITIONS:
        by_group[d["plan_group"]].append(d)
    assert [d["price_cents"] for d in by_group["free"]] == [0]
    for group in ("pro", "institution"):
        assert sorted(d["billing_interval"] for d in by_group[group]) == ["month", "week", "year"]
        assert all(d["price_cents"] > 0 for d in by_group[group])


def test_annual_is_cheaper_per_year_than_paying_monthly():
    """The pricing page advertises annual as a saving; keep that true."""
    for group in ("pro", "institution"):
        price = {d["billing_interval"]: d["price_cents"] for d in PLAN_DEFINITIONS
                 if d["plan_group"] == group}
        assert price["year"] < price["month"] * 12
