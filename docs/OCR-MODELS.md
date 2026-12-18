# Models for OCR

| Task | Starting point | Check |
| --- | --- | --- |
| Structured historical transcription | Stanford Churro-3B or Churro-3B GGUF profile | Verify HistoricalDocument XML, line order and table cells. |
| Plain transcription | Vision-capable Gemma 4 with Generic | Compare names, punctuation, dates and uncertain characters. |
| Historical registers | Historical Table OCR with Qwen4-35B-A3B UD-IQ4_XS via Strata Desktop | Compare the first and last cells of each row with the scan. |

## Choosing a table profile

**Historical Table OCR** asks the external model for a single HTML table with one row per visible entry, explicit empty cells and header cells for visible headings. It asks for original spelling, no inferred dates or repeated surnames, and `[?]` for illegible characters. Review every prediction. The editor converts supported responses to Table, TableRow and TableCell elements in the working XML.

**Generic Vision OCR** can also produce a table when the response contains consistently tab-separated rows. Native Churro and the external Churro profiles can supply structured XML directly.

Live selection tests with Qwen4 through Strata preserved all three blank cells in a five-row, four-column synthetic register with both external profiles. The table regression tests for Churro and Gemma 4 used fixtures and simulated responses. The author previously reported successful OCR tests of Churro-3B and Gemma 4 through Unsloth. These observations apply to the setups tested. No accuracy or performance ranking is implied.

## Model and quantization selection

Choose the model in the inference application. Confirm that the quantized build and its vision components work together. Keep the same input crop and prompt when comparing two builds. Record omissions and substitutions, especially dates and abbreviations. Use the image test before processing a collection.

## Stanford OVAL Churro-3B terms

The [model agreement](https://huggingface.co/stanford-oval/churro-3B/blob/main/LICENSE) is the Qwen Research License from Alibaba Cloud. Its non-commercial grant is limited to research or evaluation. Seek separate permission for commercial use. Redistribution has agreement and notice obligations. Check the terms of derivatives, including quantized versions. The [Churro software](https://github.com/stanford-oval/Churro) and Scriptum Studio have separate licenses.

Review the terms supplied with your specific Gemma model or any other model before use. Neither release contains weights.
