import ast

from conftest import ROOT

CONFIG = ROOT / "smartems" / "config.py"


def other_modules():
    for path in [*ROOT.glob("*.py"), *(ROOT / "smartems").rglob("*.py")]:
        if path != CONFIG:
            yield path.name, ast.parse(path.read_text(encoding="utf-8"))


def assigned_names(tree):
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}


def test_no_module_redefines_a_setting():
    settings = assigned_names(ast.parse(CONFIG.read_text(encoding="utf-8")))
    settings = {name for name in settings if name.isupper()}
    assert settings
    assert {name: found for name, tree in other_modules() if (found := assigned_names(tree) & settings)} == {}


def test_places_are_only_written_in_the_configuration():
    """Une latitude de Tunis écrite ailleurs serait une copie qu'on oublierait de changer"""
    copies = {
        (name, node.value)
        for name, tree in other_modules() for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, float) and 36.5 < node.value < 37.2
    }
    assert copies == set()


def test_places_are_inside_the_map():
    from smartems import config
    west, south, east, north = config.MAP_BOUNDS
    places = [*config.STATIONS, *config.HOSPITALS, *config.TUNIS_ZONES]
    points = [(p["lat"], p["lon"]) for p in places] + [config.MAP_CENTER, config.DEFAULT_PATIENT]
    assert all(south < lat < north and west < lon < east for lat, lon in points)


def test_traffic_never_makes_a_trip_faster():
    from smartems import config
    fluid, dense, rush = (config.TRAFFIC_LEVELS[k] for k in ("fluide", "dense", "pointe"))
    for road in ("major", "minor"):
        assert 1 == fluid[road] <= dense[road] <= rush[road]
    assert not set(config.RUSH_HOURS) & set(config.DENSE_HOURS)


def test_levels_are_in_a_coherent_order():
    from smartems import config
    assert config.MIN_LEVEL < config.CLINIC_LEVEL < config.AMBULANCE_LEVEL < config.MAX_LEVEL
    assert all(config.MIN_LEVEL <= level <= config.MAX_LEVEL for level in config.URGENCY_LEVELS.values())
