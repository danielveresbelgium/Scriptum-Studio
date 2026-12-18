# Models for OCR

| Task | Starting point | Check |
| --- | --- | --- |
| Structured historical transcription | Stanford Churro-3B or Churro-3B GGUF profile | Verify HistoricalDocument XML, line order and table cells. |
| Plain transcription | Vision-capable Gemma 4 with Generic | Compare names, punctuation, dates and uncertain characters. |

The author reports successful practical tests of both families through Unsloth. These observations apply to the setups tested. No accuracy or performance ranking is implied.

## Model and quantization selection

Choose the model in the inference application. Confirm that the quantized build and its vision components work together. Keep the same input crop and prompt when comparing two builds. Record omissions and substitutions, especially dates and abbreviations. Use the image test before processing a collection.

## Stanford OVAL Churro-3B terms

The [model agreement](https://huggingface.co/stanford-oval/churro-3B/blob/main/LICENSE) is the Qwen Research License from Alibaba Cloud. Its non-commercial grant is limited to research or evaluation. Seek separate permission for commercial use. Redistribution has agreement and notice obligations. Check the terms of derivatives, including quantized versions. The [Churro software](https://github.com/stanford-oval/Churro) and Scriptum Studio have separate licenses.

Review the terms supplied with your specific Gemma model or any other model before use. Neither release contains weights.
