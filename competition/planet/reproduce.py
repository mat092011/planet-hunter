"""Score the published adapter without an account or a persistent output directory."""

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

from huggingface_hub import hf_hub_download

ADAPTER = "mat092011/halo-planet-hunter"
REVISION = "9139de40cb1a3df6f7c5c2ac7c930cac990801d3"
SHA256 = {
    "adapter_config.json": "67428df7d977174e1c1f7be1b8559ecd8f4dd97149a96ed231d2fefe24c24064",
    "adapter_model.safetensors": "432ef6ca7ada12fad70ab7401135eb83749209d7d8faf5cf61987abee15cc00b",
}


def snapshot() -> Path:
    """Resolve both files at the measured revision and verify their contents."""
    folders = set()
    for filename, digest in SHA256.items():
        path = Path(hf_hub_download(ADAPTER, filename, revision=REVISION, token=False))
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected digest for {filename}")
        folders.add(path.parent)
    if len(folders) != 1:
        raise ValueError("Expected a single snapshot")
    return folders.pop()


def main():
    directory = Path(tempfile.mkdtemp(prefix="planet-")) / "scores"
    adapter = snapshot()
    sys.stdout.write(f"Predictions and metrics go to {directory}\n")
    sys.stdout.flush()
    subprocess.run(
        [sys.executable, "-m", "competition.planet.evaluate", "--adapter", str(adapter), "--out", str(directory)],
        check=True,
    )


if __name__ == "__main__":
    main()
