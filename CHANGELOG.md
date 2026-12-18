# Changelog

## 0.6.1-beta

- Fixed an empty Table tab when external OCR returned tab-separated lines. Leading, internal and trailing blank cells now survive conversion of rectangular rows.
- Added Historical Table OCR for external vision models and local recovery of table structure from older transcripts.
- Added detection of complete rectangular Markdown and simple HTML tables. Ambiguous input stays available for manual conversion and review.
- Preserved original XML while editing cells, moving rows and recording checks. Corrected tables retain their structure in PDF, DOCX and HTML. CSV and Excel CSV support the active table.

## 0.6.0-beta

First public Scriptum Studio prerelease, based on the 0.5.1 portable application.

- Introduced Scriptum Studio branding, Windows file metadata and a bilingual About dialog.
- Added first-run preference import with a separate credential namespace.
- Retained Standalone and Native packages, local restoration, streaming and region OCR.
- Included combined export with linked image revisions, PDF preview, DOCX, HTML and paired ZIP output.
