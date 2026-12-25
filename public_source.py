"""Public data reader for FreeInference. See README for attribution.

Run only for the public Harvard trace. No customer data or AI API is involved.
Requires Python 3.10+, pyarrow and curl. Raw identifiers never enter the export.
"""

import collections
import concurrent.futures
import datetime
from functools import partial
import hashlib
import io
import json
import re
import subprocess
import tempfile
import time
import pyarrow.parquet as pq

REVISION = "f65ece8f88f53e3d4e86766b565b8bc3f79344b1"
PROJECT = "harvardMadsys/freeinference_agentic_trace"
BASE = "https://huggingface.co/datasets/" + PROJECT + "/resolve/" + REVISION + "/"
TREE = (
    "https://huggingface.co/api/datasets/"
    + PROJECT
    + "/tree/"
    + REVISION
    + "?recursive=true"
)
MONTHS = ["2026-06", "2026-07", "2026-08"]
COLUMNS = [
    "session_id",
    "start_ms",
    "prompt_tokens",
    "completion_tokens",
    "cache_read_tokens",
]


def require(cond, message):
    if not cond:
        raise ValueError(message)


def fetch(url, lo=None, hi=None, size=None):
    """Bound downloads even if the server doesn't honour a byte range."""
    # Some mirrors time out for an individual signed Range while serving
    # adjacent smaller spans correctly. Keep the requested bytes identical.
    cmd = [
        "curl",
        "-q",
        "--proto",
        "=https",
        "--proto-redir",
        "=https",
        "-fsSL",
        "--http1.1",
        "--max-time",
        "45",
        "--connect-timeout",
        "15",
        "--max-filesize",
        "2097152",
        "-w",
        "\n%{http_code}\t%header{content-range}",
    ]
    if lo is not None:
        require(0 <= lo < hi <= size and hi - lo <= 2097152, "invalid range")
        cmd += ["--range", f"{lo}-{hi - 1}"]
    options = ["", "?download=1", "?download=true", "?raw=1", ""]
    for attempt, query in enumerate(options):
        p = subprocess.run(
            cmd
            + (["-4"] if attempt in (1, 2) else [])
            + [url + (query if "?" not in url else "")],
            capture_output=True,
        )
        data, _, meta = p.stdout.rpartition(b"\n")
        status, _, span = meta.partition(b"\t")
        if not p.returncode:
            if lo is None and status == b"200":
                return data
            if (
                lo is not None
                and status == b"206"
                and len(data) == hi - lo
                and span.strip() == f"bytes {lo}-{hi - 1}/{size}".encode()
            ):
                return data
        if attempt == 2 and lo is not None and hi - lo > 65536:
            mid = lo + (hi - lo) // 2
            return fetch(url, lo, mid, size) + fetch(url, mid, hi, size)
        if attempt != 4:
            time.sleep(2**attempt)
    raise IOError(
        f"Unexpected HTTP {status!r}, length {len(data)}, {span[:60]!r} for {url.split('/')[-3:]} {lo}..{hi}"
    )


def week(pair, *, main_only=False, observe=None):
    req, ses = pair
    size, path = req["size"], req["path"]
    sessions = fetch(BASE + ses["path"])
    require(len(sessions) == ses["size"], "session file size")
    if "lfs" in ses:
        require(
            hashlib.sha256(sessions).hexdigest() == ses["lfs"]["oid"], "sessions hash"
        )
    else:
        require(
            hashlib.sha1(b"blob %d\0" % len(sessions) + sessions).hexdigest()
            == ses["oid"],
            "sessions hash",
        )
    ids = (
        pq.ParquetFile(io.BytesIO(sessions))
        .read(columns=["session_id", "user_id", "parent_session_id"])
        .to_pydict()
    )
    people = dict(zip(ids["session_id"], ids["user_id"]))
    require(
        len(people) == len(ids["session_id"])
        and None not in people
        and None not in people.values(),
        "ambiguous user mapping",
    )
    audit = collections.Counter(sessions=len(people), bytes_downloaded=len(sessions))
    parents = dict(zip(ids["session_id"], ids["parent_session_id"]))
    for session, parent in parents.items():
        require(
            parent is None or (parent in people and people[parent] == people[session]),
            "unmatched parent or owner",
        )
        audit["main_sessions" if parent is None else "child_sessions"] += 1
    totals = collections.defaultdict(collections.Counter)
    url = BASE + path
    tail = fetch(url, max(0, size - 65536), size, size)
    audit["bytes_downloaded"] += len(tail)
    require(tail[-4:] == b"PAR1", "invalid Parquet file")
    extra = int.from_bytes(tail[-8:-4], "little") + 8
    if extra > len(tail):
        part = fetch(url, size - extra, size - len(tail), size)
        audit["bytes_downloaded"] += len(part)
        tail = part + tail
    # Sparse scratch file. Only data in the first fourteen fields ever crosses
    # the network (plus the footer). Only the five selected fields are decoded.
    with tempfile.TemporaryFile() as f:
        f.write(b"PAR1")
        f.seek(size - len(tail))
        f.write(tail)
        f.flush()
        pf = pq.ParquetFile(f)
        schema = pf.schema.names
        require(
            [schema[x] for x in (0, 3, 11, 12, 13)] == COLUMNS, "column layout changed"
        )
        for i in range(pf.num_row_groups):
            rg = pf.metadata.row_group(i)

            def start(c):
                return (
                    c.dictionary_page_offset
                    if c.has_dictionary_page
                    else c.data_page_offset
                )

            lo = start(rg.column(0))
            hi = start(rg.column(13)) + rg.column(13).total_compressed_size
            require(hi <= start(rg.column(14)), "range reached unselected content")
            part = fetch(url, lo, hi, size)
            audit["bytes_downloaded"] += len(part)
            f.seek(lo)
            f.write(part)
            f.flush()
        pf = pq.ParquetFile(f)
        for batch in pf.iter_batches(
            columns=COLUMNS, use_threads=False, batch_size=10000
        ):
            cols = batch.to_pydict()
            for s, dt, p, c, cache in zip(*(cols[k] for k in COLUMNS)):
                require(s in people and dt is not None, "incomplete join or time")
                require(min(p or 0, c or 0, cache or 0) >= 0, "negative token count")
                account = people[s]
                mm = datetime.datetime.fromtimestamp(
                    dt // 1000, datetime.timezone.utc
                ).isoformat()[:7]
                audit["requests"] += 1
                child = parents[s] is not None
                audit["child_requests" if child else "main_requests"] += 1
                if main_only and child:
                    audit["excluded_child"] += 1
                    continue
                if mm not in MONTHS:
                    audit["outside"] += 1
                    continue
                rec = totals[(mm, account)]
                rec["requests"] += 1
                rec["missing_input"] += p is None
                rec["missing_output"] += c is None
                rec["missing_cache"] += cache is None
                p, c, cache = p or 0, c or 0, cache or 0
                rec["clamped"] += cache > p
                rec["input"] += p
                rec["output"] += c
                rec["cache"] += min(cache, p)
                if observe is not None:
                    observe(mm, account, dt, p, c, min(cache, p))
        require(audit["requests"] == pf.metadata.num_rows, "incomplete read")
    print(path.split("/")[1], "OK", flush=True)
    return audit, totals


def read_trace(*, main_only=False, observe=None):
    tree = json.loads(fetch(TREE))
    groups = collections.defaultdict(dict)
    for entry in tree:
        m = re.fullmatch(
            r"release/(\d{4}-\d\d-\d\d_\d{4}-\d\d-\d\d)/processed/(sessions|requests)\.parquet",
            entry["path"],
        )
        if m:
            groups[m[1]][m[2]] = entry
    require(len(groups) == 16, "expected all sixteen releases")
    jobs = [(g["requests"], g["sessions"]) for _, g in sorted(groups.items())]
    audit, final = collections.Counter(), collections.defaultdict(collections.Counter)
    with concurrent.futures.ThreadPoolExecutor(
        max_workers=1 if observe is not None else 3
    ) as pool:
        for summary, block in pool.map(
            partial(week, main_only=main_only, observe=observe), jobs
        ):
            audit.update(summary)
            for key, counts in block.items():
                final[key].update(counts)
    # Metrics only. No account IDs, raw requests, prompts or dates below month.
    data = {
        m: sorted(
            [dict(v) for (mm, _), v in final.items() if m == mm],
            key=lambda x: (x["requests"], x["input"], x["output"], x["cache"]),
        )
        for m in MONTHS
    }
    require(
        sum(v["requests"] for month in data.values() for v in month)
        + audit["outside"]
        + audit["excluded_child"]
        == audit["requests"],
        "row count",
    )
    return {"revision": REVISION, "audit": dict(audit)}
