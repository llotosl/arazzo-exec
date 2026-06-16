from __future__ import annotations

from pathlib import Path

from devspec.feature_pack import create_feature_pack


def test_feature_pack_uses_x_ae_extensions(tmp_path: Path) -> None:
    feature_dir = create_feature_pack(
        tmp_path,
        feature_id="INV-417",
        title="Retry invoice charge",
        service="billing-api",
        stack="fastapi",
        database="postgres",
        include_redpanda=True,
        include_temporal=True,
        include_job=True,
        base_url="http://127.0.0.1:8000",
    )

    arazzo = (feature_dir / "workflows" / "feature.arazzo.yaml").read_text(encoding="utf-8")
    readme = (feature_dir / "README.md").read_text(encoding="utf-8")

    assert "x-ae-temporal" in arazzo
    assert "x-ae-db" in arazzo
    assert "x-ae-job" in arazzo
    assert "x-ae-runtime" in arazzo
    assert "x-" + "devspec" not in arazzo
    assert "Do not add Hurl files" in readme
