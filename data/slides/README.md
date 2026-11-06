# Optional original lecture PDFs

The 38 prepared source-text pages needed by this prototype are bundled under
`data/evaluation/course_path_dev_v1`. Full PDFs are optional and are not committed.

To enable opening the original PDF at a citation's page number, put the six PDFs
listed in `data/evaluation/course_path_dev_v1/corpus_manifest.json` in this folder,
or set `COURSE_SLIDES_DIR` in `backend/.env` to the folder containing them. Preserve
their filenames. PDF serving uses the manifest allowlist; arbitrary paths are not
accepted by the API.
