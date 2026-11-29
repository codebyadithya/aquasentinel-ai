import sys
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worker.sentinel1 import SnapUnavailable, create_s1_grd_graph, resolve_gpt


def test_sentinel1_graph_records_calibration_and_optional_filter() -> None:
    graph = ET.fromstring(
        create_s1_grd_graph(Path("input.safe"), Path("output.tif"), speckle_filter=True)
    )
    operators = [node.findtext("operator") for node in graph.findall("node")]
    assert operators == [
        "Read",
        "Apply-Orbit-File",
        "ThermalNoiseRemoval",
        "Remove-GRD-Border-Noise",
        "Calibration",
        "Speckle-Filter",
        "Terrain-Correction",
        "Write",
    ]
    calibration = graph.find("node[@id='Calibrate']/parameters")
    assert calibration is not None
    assert calibration.findtext("outputSigmaBand") == "true"
    assert calibration.findtext("outputImageScaleInDb") == "false"


def test_snap_path_must_resolve_to_a_file(tmp_path: Path) -> None:
    with pytest.raises(SnapUnavailable):
        resolve_gpt(str(tmp_path / "missing-gpt.exe"))


def test_sentinel1_graph_rejects_unknown_coefficient() -> None:
    with pytest.raises(ValueError, match="Unsupported backscatter coefficient"):
        create_s1_grd_graph(Path("input.safe"), Path("output.tif"), coefficient="unknown")
