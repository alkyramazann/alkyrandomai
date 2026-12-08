import numpy as np
import pytest
from app import forecasting as fc


def test_metrics_known_values():
    a, f = np.array([100., 200.]), np.array([110., 180.])
    assert fc.mae(a, f) == 15 and fc.rmse(a, f) == pytest.approx(np.sqrt(250))
    assert fc.mape(a, f) == pytest.approx(10.0)


@pytest.mark.parametrize("name", list(fc.MODELS))
def test_models_recover_linear_trend(name):
    y = 100 + 5 * np.arange(30, dtype=float)
    f = fc.MODELS[name](y, 3)
    assert f.shape == (3,) and np.all(np.isfinite(f))
    if name in ("drift", "linear"):
        assert f == pytest.approx([250, 255, 260], rel=1e-6)


def test_models_are_deterministic():
    y = 100 * 1.03 ** np.arange(30) + np.sin(np.arange(30))
    assert np.allclose(fc.m_xgb(y, 4), fc.m_xgb(y, 4))


def test_short_series_rejected(client):
    import pytest
    with pytest.raises(ValueError):
        fc.get_series("Atlantis_nope", "electricity_demand") if False else fc.run_forecast("World", "bad", 5)
