from src.tools.prereq_resolver import resolve_prerequisites
from src import catalog_cache


def setup_module():
    catalog_cache.reset_cache()
    catalog_cache.warm_from_local()


def test_topo_order_respects_prereqs():
    ordered = resolve_prerequisites(["COURSERA-ML-101"])
    assert "COURSERA-PY-101" in ordered or "COURSERA-PANDAS-101" in ordered or "COURSERA-STAT-101" in ordered
    if "COURSERA-ML-101" in ordered and "COURSERA-STAT-101" in ordered:
        assert ordered.index("COURSERA-STAT-101") < ordered.index("COURSERA-ML-101")


def test_no_duplicates():
    ordered = resolve_prerequisites(["COURSERA-ML-101", "COURSERA-PANDAS-101", "COURSERA-ML-101"])
    assert len(ordered) == len(set(ordered))
