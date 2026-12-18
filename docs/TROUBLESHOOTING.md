# Troubleshooting

| Symptom | First checks |
| --- | --- |
| Application does not open | Verify the checksum, extract the complete ZIP again and close another running instance. Check Windows security history. |
| Connection refused | Start the API server. Verify its loopback address, port and base path. |
| Authentication error | Check the selected provider and re-enter the key for this address. |
| Text succeeds, image fails | Check image support, the vision adapter and the exact model ID. |
| Response stalls | Disable streaming for JSON-only APIs. Try a smaller region and check the timeout. Esc cancels the current request. |
| Invalid XML | Check the Churro profile and inspect raw output for truncation. Use Generic for plain text. |
| Combined export unavailable | Reconnect the unchanged source and choose a linked revision. Transcript-only export can preserve unlinked text. |
| Native probe fails | Check the separate Python environment, GPU driver, BF16 support and local model files. |
| Unexpected page breaks | Compare with the PDF preview. Other applications may paginate differently. |

## A transcript is visible but the table is empty

A finish reason of `stop` says the model finished its reply. It does not establish that the reply contains cells. A project saved in 0.6.0-beta may have only Line elements in its XML.

1. Save a copy of the project. Apply pending XML changes first.
2. Open **Table** and choose **Detect table from transcript**. Detection can recover rectangular tab-separated rows, a complete Markdown table with a separator row or a simple HTML table. It leaves inconsistent row widths and merged HTML cells for review.
3. For aligned text, try **Convert text to table** and choose two or more spaces, tabs, semicolons or vertical bars. If boundaries are unclear, use one column per line and arrange cells manually. Verify the result against the image.
4. If the transcript lacks column boundaries, use **Historical Table OCR** with a smaller selection that includes the headings. Only start a new request if you want to run OCR again.

For CSV, select the active table and the corrected version in a single transcript export. If the reading text was edited independently, save those edits separately before resetting it from XML to reflect table edits.

For a reproducible problem, [report a bug](../CONTRIBUTING.md) with a synthetic sample. Avoid attaching raw project files or credentials.
