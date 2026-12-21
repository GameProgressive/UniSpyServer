from typing import NamedTuple


class Criteria(NamedTuple):
    species: int
    gender: int
    level: int
    wanted_species: int
    wanted_gender: int
    min_level: int
    max_level: int

    def valid(self) -> bool:
        return (
            self.species != 0
            and self.wanted_species != 0
            and 1 <= self.level <= 100
            and self.gender <= 3
            and self.wanted_gender <= 3
            and (self.max_level == 0 or self.min_level <= self.max_level)
        )

    def accepts(self, partner: "Criteria") -> bool:
        return (
            self.wanted_species == partner.species
            and self.wanted_gender in (3, partner.gender)
            and self.min_level <= partner.level <= (self.max_level or 255)
        )
