"""Pick the detector: a local directory, a pinned Hub repository, or the placeholder."""

from pathlib import Path

from prguard.config import RuntimeConfig
from prguard.detector.base import Detector
from prguard.detector.heuristic import HeuristicDetector


def make_detector(config: RuntimeConfig, directory: Path | None = None) -> Detector:
    if directory is None and config.detector_repo:
        if not config.detector_revision:
            raise ValueError("detector_revision must pin the Hugging Face commit")
        from huggingface_hub import snapshot_download

        directory = Path(snapshot_download(config.detector_repo, revision=config.detector_revision))
    if directory is None:
        return HeuristicDetector()

    from prguard.detector.onnx_detector import OnnxDetector

    return OnnxDetector(directory, config.threads)
