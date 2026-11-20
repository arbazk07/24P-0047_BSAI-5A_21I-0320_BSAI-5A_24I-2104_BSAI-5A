"""Module D, emergency queue: release one alarm per tick in urgency order.

Simulation (Section 5, D): time starts at the first arrival tick. At each tick
every alarm whose arrival tick has been reached joins the waiting set; one
alarm is then released, the most urgent one present: priority descending,
then arrival tick ascending, then alarm_id ascending (Section 4.4). If nothing
is waiting, time jumps to the next arrival. An empty stream gives an empty
order.

* Primary: our binary heap, O(m log m) for m alarms.
* Baseline: unsorted list with a linear scan for the most urgent alarm on
  every release, O(m * q) where q is the queue length.

Both return the same release order; ``ops`` (Queues family) counts key
comparisons plus element moves, which is where they differ.
"""

from src.decisions.common import BinaryHeap, OpCounter, merge_sort


def _urgency(alarm):
    return (-alarm["priority"], alarm["tick"], alarm["alarm_id"])


def _arrivals(incidents):
    for alarm in incidents:
        if not 1 <= alarm["priority"] <= 10 or alarm["tick"] < 0:
            raise ValueError("Alarm priority must be 1 to 10 and tick nonnegative")
    return merge_sort(incidents, key=lambda alarm: (alarm["tick"], alarm["alarm_id"]))


def _summary(released, ops):
    waits = [tick - alarm["tick"] for alarm, tick in released]
    return {
        "count": len(released),
        "release_order": [alarm["alarm_id"] for alarm, _ in released],
        "release_ticks": [tick for _, tick in released],
        "max_wait": max(waits, default=0),
        "priority_weighted_wait": sum(alarm["priority"] * wait for (alarm, _), wait in zip(released, waits)),
        "last_tick": released[-1][1] if released else None,
        "ops": ops,
    }


def prioritize_alarms(incidents):
    arrivals = _arrivals(incidents)
    ops = OpCounter()
    heap = BinaryHeap(ops)
    released, index, tick = [], 0, None
    while index < len(arrivals) or len(heap):
        if not len(heap):
            tick = arrivals[index]["tick"] if tick is None else max(tick, arrivals[index]["tick"])
        while index < len(arrivals) and arrivals[index]["tick"] <= tick:
            alarm = arrivals[index]
            heap.push((_urgency(alarm), alarm["alarm_id"], alarm))
            index += 1
        _, _, alarm = heap.pop()
        released.append((alarm, tick))
        tick += 1
    return _summary(released, ops.count)


def linear_scan_alarms(incidents):
    arrivals = _arrivals(incidents)
    ops = 0
    waiting, released, index, tick = [], [], 0, None
    while index < len(arrivals) or waiting:
        if not waiting:
            tick = arrivals[index]["tick"] if tick is None else max(tick, arrivals[index]["tick"])
        while index < len(arrivals) and arrivals[index]["tick"] <= tick:
            waiting.append(arrivals[index]); index += 1; ops += 1
        best = 0
        for position in range(1, len(waiting)):
            ops += 1
            if _urgency(waiting[position]) < _urgency(waiting[best]):
                best = position
        alarm = waiting.pop(best)
        ops += len(waiting) - best + 1  # element shifts of the list removal
        released.append((alarm, tick))
        tick += 1
    return _summary(released, ops)


def fifo_alarms(incidents):
    """Naive policy for the campaign comparison: answer in arrival order."""
    arrivals = _arrivals(incidents)
    released, tick = [], None
    for alarm in arrivals:
        tick = alarm["tick"] if tick is None else max(tick, alarm["tick"])
        released.append((alarm, tick))
        tick += 1
    return _summary(released, len(arrivals))
