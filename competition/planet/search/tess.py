"""Read TESS two-minute light curves from MAST's public AWS mirror."""

import hashlib
import io
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests
from astropy.io import fits
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = "https://stpubdata.s3.amazonaws.com/tess/public/tid"
SCRIPTS = "https://archive.stsci.edu/missions/tess/download_scripts/sector"
PRODUCT = re.compile(r"(tess\d+-s(\d{4})-)(\d{16})(-\d{4}-[as]_lc\.fits)")


def session() -> requests.Session:
    client = requests.Session()
    client.headers["User-Agent"] = "PlanetHunterResearch/1 (public TESS light curve analysis)"
    retry = Retry(total=2, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    client.mount("https://", HTTPAdapter(max_retries=retry))
    return client


def product_pattern(sector: int, cache: Path) -> tuple[int, str]:
    """MAST provides filenames in shell scripts. Parse them as data, never execute."""
    path = cache / f"script_{sector}.txt"
    if not path.exists():
        response = session().get(
            f"{SCRIPTS}/tesscurl_sector_{sector}_lc.sh", headers={"Range": "bytes=0-4095"}, timeout=30
        )
        response.raise_for_status()
        path.write_bytes(response.content[:4096])
    matches = PRODUCT.findall(path.read_text(encoding="utf-8", errors="ignore"))
    patterns = {pre + "{tic:016d}" + post for pre, s, _, post in matches if int(s) == sector}
    if len(patterns) != 1:
        raise ValueError(f"Unrecognized product pattern in sector {sector}")
    return sector, patterns.pop()


def patterns(sectors: list[int], cache: Path) -> dict[int, str]:
    cache.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(4) as pool:
        return dict(pool.map(product_pattern, sectors, [cache] * len(sectors)))


def location(name: str) -> str:
    match = PRODUCT.fullmatch(name)
    if not match:
        raise ValueError("Expected a TESS light curve filename")
    _, sector, tic, _ = match.groups()
    path = "/".join(tic[i : i + 4] for i in range(0, 16, 4))
    return f"{ROOT}/s{sector}/{path}/{name}"


def read_lc(content: bytes, name: str) -> tuple[dict, dict]:
    match = PRODUCT.fullmatch(name)
    if not match:
        raise ValueError(name)
    sector, tic = int(match[2]), int(match[3])
    with fits.open(io.BytesIO(content), memmap=False) as fits_file:
        header, ext = fits_file[0].header, fits_file[1]
        if header["TICID"] != tic or header["SECTOR"] != sector or ext.header["BJDREFI"] != 2457000:
            raise ValueError(f"Unexpected target, sector or time system for {name}")
        fields = {}
        for source, keys in (
            (header, ("RA_OBJ", "DEC_OBJ", "TESSMAG", "RADIUS", "TEFF", "LOGG", "CAMERA", "CCD", "PMRA", "PMDEC")),
            (ext.header, ("CROWDSAP", "FLFRCSAP", "CDPP1_0", "PDCVAR")),
        ):
            for key in keys:
                value = source.get(key)
                fields[key.lower()] = float(value) if isinstance(value, (float, int)) and np.isfinite(value) else None
        fields.update(tic=tic, sector=sector, name=name, sha256=hashlib.sha256(content).hexdigest())
        data = ext.data
        cols = ("TIME", "PDCSAP_FLUX", "PDCSAP_FLUX_ERR", "SAP_FLUX", "MOM_CENTR1", "MOM_CENTR2", "SAP_BKG")
        select = data["QUALITY"] == 0
        for key in cols[:3]:
            select &= np.isfinite(data[key]) & (data[key] > 0)
        keys = ("time", "flux", "err", "sap", "x", "y", "bg")
        curve = {key: data[col][select].astype(float) for key, col in zip(keys, cols, strict=True)}
        fields.update(n=int(select.sum()), total=len(select))
    return fields, curve


def download(name: str, client: requests.Session, cache: Path | None = None) -> tuple[dict, dict]:
    url = location(name)
    if cache is not None and (cache / name).is_file():
        return read_lc((cache / name).read_bytes(), name)
    response = client.get(url, timeout=(6, 25))
    response.raise_for_status()
    result = read_lc(response.content, name)
    if cache is not None:
        cache.mkdir(exist_ok=True, parents=True)
        (cache / name).write_bytes(response.content)
    return result
