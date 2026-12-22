"""FlatGeobuf outputs carry the CRS of their coordinates (issue: wrong CRS label).

Outputs in a projected ``target_crs`` get a GeoJSON ``crs`` member, which
``PfRiskResult._fc_to_fgb`` writes into the FlatGeobuf header.  WGS84 outputs
stay unchanged (no ``crs`` member, FlatGeobuf labelled EPSG:4326).
"""

from __future__ import annotations

import io

import geopandas as gpd
import pytest

from pluvial_flood_risk.processes._pfr_base import PfRiskResult, _crs_member, _with_crs

# A square building in Hamburg, in EPSG:25832 (metres) and EPSG:4326 (degrees).
SQUARE_25832 = [[[565000.0, 5934000.0], [565010.0, 5934000.0], [565010.0, 5934010.0],
                 [565000.0, 5934010.0], [565000.0, 5934000.0]]]
SQUARE_4326 = [[[10.0, 53.55], [10.0001, 53.55], [10.0001, 53.5501], [10.0, 53.5501],
                [10.0, 53.55]]]


def _collection(coordinates: list) -> dict:
    return {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "id": "b1",
            "properties": {"pluvial_flood_risk_well_being": 0.5},
            "geometry": {"type": "Polygon", "coordinates": coordinates},
        }],
    }


def _read_fgb(data: bytes) -> gpd.GeoDataFrame:
    return gpd.read_file(io.BytesIO(data))


class TestCrsMember:
    @pytest.mark.parametrize("crs", [None, "EPSG:4326", "OGC:CRS84"])
    def test_none_for_wgs84(self, crs: str | None) -> None:
        assert _crs_member(crs) is None

    def test_projected_crs(self) -> None:
        member = _crs_member("EPSG:25832")
        assert member == {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::25832"}}

    def test_wgs84_collection_unchanged(self) -> None:
        fc = _collection(SQUARE_4326)
        assert _with_crs(fc, "EPSG:4326") == fc


class TestFlatGeobufCrs:
    def test_projected_output_keeps_its_crs(self) -> None:
        fc = _with_crs(_collection(SQUARE_25832), "EPSG:25832")
        gdf = _read_fgb(PfRiskResult._fc_to_fgb(fc))
        assert gdf.crs.to_epsg() == 25832
        assert gdf.total_bounds.tolist() == pytest.approx([565000.0, 5934000.0, 565010.0, 5934010.0])

    def test_wgs84_output_stays_wgs84(self) -> None:
        gdf = _read_fgb(PfRiskResult._fc_to_fgb(_collection(SQUARE_4326)))
        assert gdf.crs.to_epsg() == 4326

    @pytest.mark.parametrize(
        ("field", "serializer"),
        [
            ("risk_buildings", "risk_buildings_to_fgb"),
            ("voronoi_diagram", "voronoi_diagram_to_fgb"),
        ],
    )
    def test_result_serializers_use_the_crs(self, field: str, serializer: str) -> None:
        result = PfRiskResult(**{field: _with_crs(_collection(SQUARE_25832), "EPSG:25832")})
        gdf = _read_fgb(getattr(result, serializer)())
        assert gdf.crs.to_epsg() == 25832
