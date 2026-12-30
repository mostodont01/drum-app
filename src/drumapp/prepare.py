"""Make small Opus copies of the originals and copy them to the tablet. The originals are only ever read."""
import os
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .library import find_files


def ffmpeg():
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
    except ImportError:
        return "ffmpeg"
    return get_ffmpeg_exe()


def fetch(source, dest, tries=4, wait=2):
    """Copy over the network in plain reads and check the size (the SMB mount sometimes stops halfway)."""
    for attempt in range(tries):
        try:
            size = source.stat().st_size
            with open(source, "rb") as r, open(dest, "wb") as w:
                while chunk := r.read(1 << 20):
                    w.write(chunk)
            if dest.stat().st_size == size:
                return
            error = OSError(f"incomplete copy of {source.name}")
        except OSError as e:
            error = e
        if attempt < tries - 1:
            time.sleep(wait * (attempt + 1))
    raise error


def encode(source, dest, bitrate, tmp):
    """Original -> Opus. The result appears under its final name only when it is complete."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, local = tempfile.mkstemp(suffix=source.suffix, dir=tmp)
    os.close(fd)
    part = dest.with_name(f"{dest.name}.part")
    try:
        fetch(source, Path(local))
        run = subprocess.run([ffmpeg(), "-nostdin", "-y", "-v", "error", "-xerror", "-threads", "1", "-i", local,
                              "-map", "0:a:0", "-c:a", "libopus", "-b:a", bitrate, "-f", "opus", str(part)],
                             check=False, capture_output=True, text=True)
        if run.returncode:
            raise OSError((run.stderr.strip().splitlines() or ["ffmpeg failed"])[-1])
        os.replace(part, dest)
    finally:
        os.unlink(local)
        part.unlink(missing_ok=True)


def prepare(source, dest, bitrate="112k", workers=4, progress=None):
    """Encode every song that has no copy yet or changed since. Returns (made, errors)."""
    source, dest = Path(source), Path(dest)
    if source.resolve() == dest.resolve():
        raise ValueError("the copies need their own folder")
    todo = []
    for rel, (_, mtime) in sorted(find_files(source).items()):
        out = dest / (os.path.splitext(rel)[0] + ".opus")
        if not out.exists() or out.stat().st_mtime < mtime:
            todo.append((source / rel, out))
    errors = []
    with tempfile.TemporaryDirectory(prefix="drumapp-") as tmp, ThreadPoolExecutor(workers) as pool:
        jobs = {pool.submit(encode, src, out, bitrate, tmp): src for src, out in todo}
        for n, job in enumerate(as_completed(jobs), 1):
            if job.exception():
                errors.append(f"{jobs[job].name}: {job.exception()}")
            if progress:
                progress(n, len(todo))
    return len(todo) - len(errors), errors


def sync_commands(library, index, host):
    """The rsync runs that bring a tablet up to date: new songs first, then the index."""
    ssh = ["rsync", "-rt", "--timeout=60", "--info=progress2", "--exclude=*.part"]
    return [ssh + [f"{Path(library)}/", f"{host}:drum-library/"],
            ["rsync", "-t", "--mkpath", str(index), f"{host}:.local/share/drumapp/index.db"]]
