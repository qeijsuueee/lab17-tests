from datetime import datetime, timedelta

BOARD_SIZE = 10


def validate_coord(x: int, y: int) -> bool:
    return 0 <= x < BOARD_SIZE and 0 <= y < BOARD_SIZE


def validate_fleet(ships: list[list[tuple[int, int]]]) -> bool:
    """Проверяет стандартный флот (1x4, 2x3, 3x2, 4x1) и отсутствие касаний."""
    lengths = sorted([len(s) for s in ships])
    if lengths !=[1,1,1,1,2,2,2,3,3,4]:
        return False
    occupied = set()
    for ship in ships:
        for x, y in ship:
            if not validate_coord(x, y):
                return False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if (x + dx, y + dy) in occupied and (x + dx, y + dy) not in ship:
                        return False
        occupied.update(ship)
    return True


def process_shot(
    ships: list[set[tuple[int, int]]],
    hits: set[tuple[int, int]],
    misses: set[tuple[int, int]],
    target: tuple[int, int],
) -> str:
    if not validate_coord(*target):
        return "invalid"
    if target in hits or target in misses:
        return "repeat"
    for ship in ships:
        if target in ship:
            hits.add(target)
            if ship.issubset(hits):
                return "sunk"
            return "hit"
    misses.add(target)
    return "miss"


def all_sunk(ships: list[set[tuple[int, int]]], hits: set[tuple[int, int]]) -> bool:
    return all(ship.issubset(hits) for ship in ships)


def can_shoot(last_shot: datetime | None, now: datetime, cooldown_sec: int = 2) -> bool:
    if last_shot is None:
        return True
    return (now - last_shot) >= timedelta(seconds=cooldown_sec)  