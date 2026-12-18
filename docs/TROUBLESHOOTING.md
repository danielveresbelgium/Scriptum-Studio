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

For a reproducible problem, [report a bug](../CONTRIBUTING.md) with a synthetic sample. Avoid attaching raw project files or credentials.
