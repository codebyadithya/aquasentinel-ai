from __future__ import annotations

import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


class SnapUnavailable(RuntimeError):
    pass


def resolve_gpt(configured_path: str | None) -> str:
    executable = configured_path or shutil.which("gpt")
    if not executable or not Path(executable).is_file():
        raise SnapUnavailable("SNAP GPT is not configured or was not found on PATH")
    return executable


def create_s1_grd_graph(input_path: Path, output_path: Path, *, dem_name: str = "Copernicus 90m Global DEM", coefficient: str = "Sigma0", speckle_filter: bool = False) -> str:
    """Create a reproducible SNAP GPT graph; speckle filtering is opt-in."""
    if coefficient not in {"Sigma0", "Beta0", "Gamma0"}:
        raise ValueError("Unsupported backscatter coefficient")
    root = ET.Element("graph", id="AquaSentinel_S1_GRD")
    ET.SubElement(root, "version").text = "1.0"

    def node(name: str, operator: str, source: str | None = None, parameters: dict[str, str] | None = None):
        element = ET.SubElement(root, "node", id=name)
        ET.SubElement(element, "operator").text = operator
        sources = ET.SubElement(element, "sources")
        if source:
            ET.SubElement(sources, "sourceProduct").text = source
        params = ET.SubElement(element, "parameters")
        for key, value in (parameters or {}).items():
            ET.SubElement(params, key).text = value
        return name

    node("Read", "Read", parameters={"file": str(input_path)})
    node("Orbit", "Apply-Orbit-File", "Read", {"continueOnFail": "false"})
    node("Thermal", "ThermalNoiseRemoval", "Orbit", {"removeThermalNoise": "true"})
    node("BorderNoise", "Remove-GRD-Border-Noise", "Thermal", {"selectedPolarisations": ""})
    node("Calibrate", "Calibration", "BorderNoise", {"outputSigmaBand": str(coefficient == "Sigma0").lower(), "outputBetaBand": str(coefficient == "Beta0").lower(), "outputGammaBand": str(coefficient == "Gamma0").lower(), "outputImageScaleInDb": "false"})
    last = "Calibrate"
    if speckle_filter:
        node("Speckle", "Speckle-Filter", last, {"filter": "Lee", "filterSizeX": "5", "filterSizeY": "5"})
        last = "Speckle"
    node("Terrain", "Terrain-Correction", last, {"demName": dem_name, "pixelSpacingInMeter": "10.0", "mapProjection": "AUTO:42001", "saveSelectedSourceBand": "true"})
    node("Write", "Write", "Terrain", {"file": str(output_path), "formatName": "GeoTIFF-BigTIFF"})
    return ET.tostring(root, encoding="unicode")


def run_s1_grd(gpt_path: str | None, input_path: Path, output_path: Path, graph_path: Path, *, timeout_seconds: int = 7200, speckle_filter: bool = False, dem_name: str = "Copernicus 90m Global DEM") -> dict:
    gpt = resolve_gpt(gpt_path)
    graph_path.parent.mkdir(parents=True, exist_ok=True)
    graph_path.write_text(create_s1_grd_graph(input_path, output_path, dem_name=dem_name, speckle_filter=speckle_filter), encoding="utf-8")
    try:
        result = subprocess.run([gpt, str(graph_path), "-q", "1"], capture_output=True, text=True, timeout=timeout_seconds, check=False)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("SNAP GPT processing exceeded its time limit") from exc
    if result.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
        # Do not return provider paths or arbitrary SNAP logs to API clients.
        raise RuntimeError(f"SNAP GPT processing failed (exit {result.returncode})")
    return {"processor": "ESA SNAP GPT", "coefficient": "Sigma0", "units": "linear power", "speckle_filter": speckle_filter, "dem_name": dem_name, "graph_path": str(graph_path)}


def linear_backscatter_to_db(values):
    import numpy as np

    array = np.asarray(values, dtype=np.float32)
    output = np.full(array.shape, np.nan, dtype=np.float32)
    valid = np.isfinite(array) & (array > 0)
    output[valid] = 10 * np.log10(array[valid])
    return output
