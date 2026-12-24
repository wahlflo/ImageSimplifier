"""Merge tiny specks, such as noise, into the area that surrounds them."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import groupby

from image_simplifier.raster_image import Rgb


@dataclass(frozen=True)
class _Run:
    """Horizontally adjacent pixels of the same label."""

    start: int
    end: int
    label: int
    region: int


@dataclass
class _Region:
    """Connected pixels of the same label."""

    label: int
    size: int
    border_lengths: Counter[int] = field(default_factory=Counter)


class _RegionMap:
    """Regions that can be merged, organized as a disjoint-set forest."""

    def __init__(self) -> None:
        self.regions: list[_Region] = []
        self._parents: list[int] = []

    def add(self, label: int, size: int) -> int:
        self.regions.append(_Region(label, size))
        self._parents.append(len(self._parents))
        return len(self._parents) - 1

    def find(self, region: int) -> int:
        """Return the region that the given region has been merged into."""
        parents = self._parents
        while parents[region] != region:
            parents[region] = parents[parents[region]]
            region = parents[region]
        return region

    def merge(self, source: int, target: int) -> None:
        """Make the source part of the target, which keeps its label."""
        source, target = self.find(source), self.find(target)
        if source == target:
            return
        self._parents[source] = target
        self.regions[target].size += self.regions[source].size
        self.regions[target].border_lengths.update(self.regions[source].border_lengths)

    def connect(self, first: int, second: int) -> None:
        """Merge two regions of the same label at the least cost."""
        first, second = self.find(first), self.find(second)
        first_borders = self.regions[first].border_lengths
        second_borders = self.regions[second].border_lengths
        if len(first_borders) < len(second_borders):
            self.merge(first, second)
        else:
            self.merge(second, first)

    def add_border(self, first: int, second: int, length: int) -> None:
        self.regions[self.find(first)].border_lengths[second] += length
        self.regions[self.find(second)].border_lengths[first] += length

    def roots(self) -> list[int]:
        return [index for index, parent in enumerate(self._parents) if index == parent]


def absorb_specks(
    labels: Sequence[int], width: int, palette: Sequence[Rgb | None], min_size: int
) -> list[int]:
    """Relabel regions of fewer than `min_size` pixels like their main neighbor.

    Transparent regions (palette entry None) neither absorb specks nor get absorbed,
    so the silhouette of the image does not change.
    """
    if min_size <= 1:
        return list(labels)
    region_map = _RegionMap()
    runs = _find_runs(labels, width, region_map)

    def size_of(region: int) -> int:
        return region_map.regions[region].size

    # The smallest first, so that specks within specks end up in the larger area.
    for index in sorted(region_map.roots(), key=size_of):
        region = region_map.regions[index]
        if region.size >= min_size or palette[region.label] is None:
            continue
        neighbor = _find_main_neighbor(index, region_map, palette)
        if neighbor is not None:
            region_map.merge(index, neighbor)

    result: list[int] = []
    for run in runs:
        label = region_map.regions[region_map.find(run.region)].label
        result.extend([label] * (run.end - run.start))
    return result


def _find_runs(
    labels: Sequence[int], width: int, region_map: _RegionMap
) -> list[_Run]:
    """Split all rows into runs and register their regions and borders."""
    all_runs: list[_Run] = []
    previous_row: list[_Run] = []
    for row_start in range(0, len(labels), width):
        row = _split_row(labels[row_start : row_start + width], region_map)
        for left, right in zip(row, row[1:]):
            region_map.add_border(left.region, right.region, 1)
        _connect_rows(previous_row, row, region_map)
        all_runs.extend(row)
        previous_row = row
    return all_runs


def _split_row(row_labels: Sequence[int], region_map: _RegionMap) -> list[_Run]:
    runs = []
    start = 0
    for label, group in groupby(row_labels):
        end = start + len(list(group))
        runs.append(_Run(start, end, label, region_map.add(label, end - start)))
        start = end
    return runs


def _connect_rows(upper: list[_Run], lower: list[_Run], region_map: _RegionMap) -> None:
    upper_index = lower_index = 0
    while upper_index < len(upper) and lower_index < len(lower):
        above, below = upper[upper_index], lower[lower_index]
        if above.label == below.label:
            region_map.connect(above.region, below.region)
        else:
            overlap = min(above.end, below.end) - max(above.start, below.start)
            region_map.add_border(above.region, below.region, overlap)
        if above.end <= below.end:
            upper_index += 1
        if below.end <= above.end:
            lower_index += 1


def _find_main_neighbor(
    index: int, region_map: _RegionMap, palette: Sequence[Rgb | None]
) -> int | None:
    """Return the visible region that shares the longest border, if there is one."""
    lengths: Counter[int] = Counter()
    for neighbor, length in region_map.regions[index].border_lengths.items():
        root = region_map.find(neighbor)
        if root != index and palette[region_map.regions[root].label] is not None:
            lengths[root] += length
    if not lengths:
        return None
    return max(lengths, key=lambda root: (lengths[root], region_map.regions[root].size))
