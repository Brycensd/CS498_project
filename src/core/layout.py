"""The gym's layout - walls, sections and subsections - with lookups and display labels.

A climb only stores the subsections it touches; its sections and walls, and every label
that says where it is ("S-Curve to The Point · Back 1"), come from here so all features
describe places the same way. Pure Python, no flet imports.
"""

from __future__ import annotations

from collections.abc import Iterable

from core.models import Climb, Section, Subsection, Wall
from core.repositories import ClimbRepository


class GymLayout:
    def __init__(
        self,
        walls: Iterable[Wall],
        sections: Iterable[Section],
        subsections: Iterable[Subsection],
    ) -> None:
        self._walls = {w.id: w for w in walls}
        self._sections = {s.id: s for s in sections}
        self._subsections = {s.id: s for s in subsections}
        self.walls: list[Wall] = sorted(self._walls.values(), key=lambda w: (w.position, w.id))
        self.sections: list[Section] = sorted(self._sections.values(), key=self.section_sort_key)

    @classmethod
    def load(cls, repo: ClimbRepository) -> GymLayout:
        return cls(repo.list_walls(), repo.list_sections(), repo.list_subsections())

    # Lookups

    def wall(self, wall_id: str | None) -> Wall | None:
        return self._walls.get(wall_id) if wall_id else None

    def section(self, section_id: str) -> Section | None:
        return self._sections.get(section_id)

    def sections_on(self, wall_id: str) -> list[Section]:
        """The sections listed on a wall: its own by number, then any that continue onto it
        from another wall."""
        own = [s for s in self.sections if s.wall_id == wall_id]
        continuing = [s for s in self.sections if s.also_on_wall_id == wall_id]
        return own + continuing

    def subsections_of(self, section_id: str) -> list[Subsection]:
        subs = [s for s in self._subsections.values() if s.section_id == section_id]
        return sorted(subs, key=lambda s: (s.position, s.id))

    def section_photo(self, section: Section) -> str | None:
        """The whole-section photo, or the first subsection photo for a section that no single
        photo shows (e.g. one wrapping around the end of a wall)."""
        if section.wall_image:
            return section.wall_image
        return next((s.image for s in self.subsections_of(section.id) if s.image), None)

    def climb_subsections(self, climb: Climb) -> list[Subsection]:
        """The climb's subsections from start to finish, skipping unknown ids."""
        return [self._subsections[i] for i in climb.subsection_ids if i in self._subsections]

    def climb_sections(self, climb: Climb) -> list[Section]:
        """The sections the climb touches, in climbing order, each once."""
        found: dict[str, Section] = {}
        for sub in self.climb_subsections(climb):
            section = self._sections.get(sub.section_id)
            if section is not None:
                found.setdefault(section.id, section)
        return list(found.values())

    def home_section(self, climb: Climb) -> Section | None:
        """The section the climb starts in; "View Section" buttons open this one."""
        sections = self.climb_sections(climb)
        return sections[0] if sections else None

    # Ordering

    def section_sort_key(self, section: Section) -> tuple[int, int, str]:
        wall = self._walls.get(section.wall_id)
        return (wall.position if wall else 0, section.number, section.id)

    def climb_sort_key(self, climb: Climb) -> tuple[int, int, int, str]:
        """Orders climbs along the gym: by wall, then section, then starting subsection."""
        subs = self.climb_subsections(climb)
        home = self.home_section(climb)
        if home is None:
            return (0, 0, 0, "")
        return (*self.section_sort_key(home)[:2], subs[0].position, subs[0].id)

    # Labels

    def section_label(self, section: Section) -> str:
        """E.g. "Back 1"."""
        wall = self._walls.get(section.wall_id)
        return f"{wall.short_name} {section.number}" if wall else f"Section {section.number}"

    def subsection_names(self, section: Section) -> str:
        """E.g. "S-Curve · The Point"."""
        return " · ".join(s.name for s in self.subsections_of(section.id))

    def climb_path(self, climb: Climb) -> str:
        """The subsections the climb crosses, e.g. "S-Curve to The Point"."""
        return " to ".join(s.name for s in self.climb_subsections(climb)) or "Unknown"

    def climb_sections_label(self, climb: Climb) -> str:
        """E.g. "Back 1", or "Back 2–3" for a climb that crosses into the next section."""
        sections = self.climb_sections(climb)
        if not sections:
            return "Unknown"
        first, last = sections[0], sections[-1]
        if first is last:
            return self.section_label(first)
        if all(s.wall_id == first.wall_id for s in sections):
            return f"{self.section_label(first)}–{last.number}"
        return " to ".join(self.section_label(s) for s in sections)

    def climb_location(self, climb: Climb) -> str:
        """Where the climb is, e.g. "S-Curve to The Point · Back 1"."""
        if not self.climb_sections(climb):
            return "Unknown"
        return f"{self.climb_path(climb)} · {self.climb_sections_label(climb)}"

    def place_names(self, climb: Climb) -> str:
        """Names of the climb's subsections and walls, for text search. Section numbers are
        left out so that searching "3" doesn't match every climb in a section 3."""
        names = [s.name for s in self.climb_subsections(climb)]
        for section in self.climb_sections(climb):
            for wall_id in (section.wall_id, section.also_on_wall_id):
                wall = self.wall(wall_id)
                if wall is not None and wall.name not in names:
                    names.append(wall.name)
        return " ".join(names)
