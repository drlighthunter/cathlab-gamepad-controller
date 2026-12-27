import time
from cathlab_controller.config import default_bindings
from cathlab_controller.mapper import Mapper
from cathlab_controller.models import Command


def test_motion_blocked_without_deadman():
    m = Mapper(default_bindings(), manufacturer_id="philips", mode="carm")
    # left stick right (RAO) without LB held
    snap = {"axis:0": 0.9}
    events = m.process(snap, ts=time.time())
    rao = [e for e in events if e.command == Command.CARM_RAO.value]
    assert rao, "expected RAO event"
    assert rao[0].blocked_reason is not None
    assert "Deadman" in rao[0].blocked_reason


def test_motion_allowed_with_deadman():
    m = Mapper(default_bindings(), manufacturer_id="philips", mode="carm")
    snap = {"axis:0": 0.9, "button:4": 1.0}  # LB held
    events = m.process(snap, ts=time.time())
    rao = [e for e in events if e.command == Command.CARM_RAO.value]
    assert rao
    assert rao[0].blocked_reason is None
    assert rao[0].vendor_command.startswith("PHILIPS_")


def test_mode_toggle_blocks_table_in_carm_mode():
    m = Mapper(default_bindings(), manufacturer_id="philips", mode="carm")
    # right stick up maps to table_up but requires deadman and is table-only
    snap = {"axis:3": -0.9, "button:4": 1.0}
    events = m.process(snap, ts=time.time())
    tup = [e for e in events if e.command == Command.TABLE_UP.value]
    assert tup
    assert tup[0].blocked_reason is not None
    assert "CARM mode" in tup[0].blocked_reason or "TABLE mode" in tup[0].blocked_reason


def test_fluoro_not_blocked_by_deadman():
    m = Mapper(default_bindings(), manufacturer_id="philips", mode="carm")
    snap = {"axis:5": 1.0}  # RT
    events = m.process(snap, ts=time.time())
    fluoro = [e for e in events if e.command == Command.FLUORO.value]
    assert fluoro
    assert fluoro[0].blocked_reason is None


def test_capability_block_for_mobile_carm_profile():
    m = Mapper(default_bindings(), manufacturer_id="skanray", mode="carm")
    snap = {"axis:0": 0.9, "button:4": 1.0}
    events = m.process(snap, ts=time.time())
    rao = [e for e in events if e.command == Command.CARM_RAO.value]
    assert rao
    assert rao[0].blocked_reason is not None
    assert "motorized C-arm" in rao[0].blocked_reason


def test_estop_latches_until_reset():
    m = Mapper(default_bindings(), manufacturer_id="philips", mode="carm")
    # press start (emergency stop)
    events = m.process({"button:7": 1.0}, ts=1.0)
    assert any(e.command == Command.EMERGENCY_STOP.value for e in events)
    assert m.estop_latched is True
    # further commands ignored while latched
    events2 = m.process({"axis:5": 1.0}, ts=1.1)  # fluoro
    assert events2 == []  # latched: no events emitted
    # reset (default has no reset binding; simulate directly)
    m.estop_latched = False
    events3 = m.process({"axis:5": 1.0}, ts=1.2)
    assert any(e.command == Command.FLUORO.value for e in events3)
