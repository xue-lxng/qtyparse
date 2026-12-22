from tests.helpers import COUNT, MASS, VOLUME, Case

CASES: tuple[Case, ...] = (
    ("Молоко 930 мл", VOLUME, "930"),
    ("500 ml", VOLUME, "500"),
    ("500 миллилитров", VOLUME, "500"),
    ("250 милилитров", VOLUME, "250"),
    ("Вино 75 cl", VOLUME, "750"),
    ("Сок 1,5 литра", VOLUME, "1500"),
    ("Вода 0.5 л.", VOLUME, "500"),
    ("5 l", VOLUME, "5000"),
    ("2 lt", VOLUME, "2000"),
    ("2 ltr", VOLUME, "2000"),
    ("0,33 литры", VOLUME, "330"),
    ("0,25 мл", VOLUME, "0.25"),
    ("два литра воды", VOLUME, "2000"),
    ("Вес нетто: 0,25 кг", MASS, "250"),
    ("две штуки 50 грамм", MASS, "50"),
    ("две штуки 50 грамм", COUNT, "2"),
)
