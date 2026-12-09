# Historical source fingerprints

The pilot records store SHA-256 digests of the renderer, grader and inference source. These two files preserve the exact historical bytes of `grade.py` and `run_protocol.py` for checking those digests. The active versions one directory up use package-relative imports. The original end-to-end inference runner and prelaunch wording lock are included inside the raw archives.
