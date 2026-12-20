"""Straight-through edge slots (projection ports)."""

from md_doc import mermaid as m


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
