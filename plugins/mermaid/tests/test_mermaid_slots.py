"""Straight-through edge slots (projection ports)."""

from md_doc_mermaid import render as m


def test_meet_splits_the_offset_between_both_ends():
    # centres 30 apart, both sides 100 wide: the edge crosses midway, straight at both ends
    x = m._meet(0.0, 40.0, 30.0, 40.0)
    assert x == 15.0


def test_meet_without_overlap_returns_far_centre():
    assert m._meet(0.0, 10.0, 100.0, 10.0) == 100.0


def test_projected_slots_sit_under_their_far_ends():
    assert m._projected_slots([-20.0, 20.0], 40.0) == [-20.0, 20.0]


def test_projected_slots_refuse_crowding_or_overflow():
    assert m._projected_slots([-4.0, 4.0], 40.0) is None  # too close: an even comb reads better
    assert m._projected_slots([-60.0, 20.0], 40.0) is None  # beyond the side


def test_lone_edge_runs_straight_when_aimed_inside_the_side():
    out = m._slot_offsets([(0, "in", 20.0)], 0.0, 100.0, 0.8, {(0, "in"): 15.0})
    assert out == {(0, "in"): 15.0}
    # no aim (or an aim beyond the side): the middle, as before
    assert m._slot_offsets([(0, "in", 20.0)], 0.0, 100.0, 0.8) == {(0, "in"): 0.0}


def test_spread_channels_separates_unrelated_parallel_runs():
    routes = {
        0: [(0, 0), (0, 50), (100, 50), (100, 90)],
        1: [(40, 0), (40, 58), (140, 58), (140, 90)],
        2: [(10, 0), (10, 54), (60, 54), (60, 90)],  # same source as 0: left alone
    }
    ends = {0: ("a", "x"), 1: ("b", "y"), 2: ("a", "z")}
    moved = m._spread_channels(routes, ends)
    assert moved
    assert abs(routes[0][1][1] - routes[1][1][1]) >= m._TRACK_GAP - 0.01


def test_spread_channels_leaves_edges_with_a_shared_target_together():
    routes = {
        0: [(0, 0), (0, 50), (100, 50), (100, 90)],
        1: [(40, 0), (40, 52), (100, 52), (100, 90)],
    }
    assert not m._spread_channels(routes, {0: ("a", "t"), 1: ("b", "t")})
