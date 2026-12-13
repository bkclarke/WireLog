"""Records that break the rule that a tension member is used only while installed on a winch,
one at a time (Maintenance › Record checks). The forms keep new records to it; these are
older ones, or ones a check had to let through (Winch Wench's, an edit that left a cast's
winch and start alone). Nothing here changes a record: each is fixed by hand.
"""

from dataclasses import dataclass

from wwdb.models import Cast, WireLocation


@dataclass
class CastProblem:
    cast: Cast
    problem: str


@dataclass
class Overlap:
    winch: object
    date: object  # the first day of it
    wires: list


def cast_problems():
    """Casts with no tension member, or one other than the one on their winch on their
    start date. Newest first."""
    on = {}  # (winch id, day) -> the tension member on it then

    def wire_on(winch, day):
        key = (winch.pk, day)
        if key not in on:
            on[key] = winch.wire_on(day)
        return on[key]

    problems = []
    casts = (Cast.objects.filter(startdate__isnull=False)
             .select_related('winch', 'wire').order_by('-startdate'))
    for cast in casts:
        if cast.winch is None:
            if cast.wire is None:
                problems.append(CastProblem(cast, 'No winch and no tension member.'))
            continue
        day = cast.startdate.date()
        installed = wire_on(cast.winch, day)
        if cast.wire is None and installed is None:
            problems.append(CastProblem(cast, f'No tension member: none was on {cast.winch} on {day}.'))
        elif cast.wire is None:
            problems.append(CastProblem(cast, f'No tension member, but {installed} was on {cast.winch} on {day}.'))
        elif installed is None:
            problems.append(CastProblem(cast, f'{cast.wire} was not on {cast.winch} on {day}: no tension member was.'))
        elif installed != cast.wire:
            problems.append(CastProblem(cast, f'Credited to {cast.wire}, but {installed} was on {cast.winch} on {day}.'))
    return problems


def winch_overlaps():
    """Winches with more than one tension member on them at once: the first day of each
    stretch, by winch."""
    moves = list(WireLocation.objects.filter(wireid__isnull=False)
                 .select_related('winch', 'wireid').order_by('date', 'id'))
    winches = {m.winch for m in moves if m.winch_id}
    overlaps = []
    for winch in sorted(winches, key=str):
        wires = {m.wireid for m in moves if m.winch_id == winch.pk}
        if len(wires) < 2:
            continue
        days = sorted({m.date for m in moves if m.date and m.wireid in wires})
        was = set()
        for day in days:
            here = {w for w in wires
                    if (move := WireLocation.previous_for(w, day)) is not None and move.winch_id == winch.pk}
            if len(here) > 1 and here != was:
                overlaps.append(Overlap(winch, day, sorted(here, key=str)))
            was = here if len(here) > 1 else set()
    return overlaps
