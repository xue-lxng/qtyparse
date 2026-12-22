from tests.helpers import COUNT, MASS, VOLUME, Case

CASES: tuple[Case, ...] = (
    ("Rice 500 g", MASS, "500"),
    ("Rice 5KG", MASS, "5000"),
    ("250 grams of butter", MASS, "250"),
    ("Milk 1 liter", VOLUME, "1000"),
    ("Milk 1.5 litres", VOLUME, "1500"),
    ("Cola 330ml", VOLUME, "330"),
    ("two liters of water", VOLUME, "2000"),
    ("Eggs, ten pieces", COUNT, "10"),
)
