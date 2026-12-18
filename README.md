# Scriptum Studio

**Restore a scan, transcribe the page and publish both together.** Scriptum Studio is a Windows desktop application by Daniel Vinck for historical manuscripts, family archives and other scanned documents. Compare each reading with its source and keep corrections in a project.

**[Download the recommended Standalone ZIP for Windows x64](https://github.com/danielveresbelgium/Scriptum-Studio/releases/download/v0.6.1-beta/Scriptum-Studio-0.6.1-beta-Standalone-Windows-x64.zip)**<br>
[Download the latest release and checksums](https://github.com/danielveresbelgium/Scriptum-Studio/releases) · [Installation](docs/INSTALLATION.md) · [AI setup](docs/AI-CONFIGURATION.md) · [Troubleshooting](docs/TROUBLESHOOTING.md)

![Main window with a garden journal open](docs/images/main.png)

## Key features

- Open images and PDFs, adjust the scan and compare restoration results offline.
- Read a whole page, a selected passage or both sides of a spread.
- Review live output, edit transcripts and inspect structured XML and tables.
- Export a linked image beside its transcript or save matching files in a ZIP.
- Work in English or Dutch. Switch languages in Settings.

## Quick start

1. Extract the complete ZIP into a new folder. Run **ScriptumStudio.exe**.
2. Open a scan with **Ctrl+O**. Try **Document Restoration** or adjust the image. No AI server is needed for document editing or restoration.
3. For external OCR, start your own inference application with a vision model. Open **AI Settings**, enter its address and test an image.
4. Choose an OCR profile and select **Full page**. Compare the result with the scan and correct the text.
5. Save your project alongside the original. Press **Ctrl+E** to preview or export.

## System requirements

Windows x64 with space for the ZIP, about 300 MB for the extracted program and additional space for projects. Large scans require more memory. OCR hardware requirements depend on your chosen model and inference application.

### Standalone Edition

Recommended for most users. No separate installation of Python, PyTorch, CUDA or Churro OCR is required to run the application. **External OCR requires a compatible inference application and a vision model that you choose and install separately.** No model is included.

### Native Edition

Includes the external workflow and an optional worker for an existing Churro OCR environment. Native inference requires a separate Python environment with Churro OCR, CUDA-enabled PyTorch, Transformers, Hugging Face Hub, a BF16-capable NVIDIA GPU with a compatible driver and local Churro-3B weights. See [Native setup](docs/INSTALLATION.md).

## Supported inference providers

| Provider | Evidence |
| --- | --- |
| Unsloth Desktop | Successful practical tests reported by the author with Stanford Churro-3B and Gemma 4. |
| Strata Desktop | Live selection OCR with Qwen4-35B-A3B UD-IQ4_XS using Generic Vision OCR and Historical Table OCR on a synthetic register. |
| LM Studio, Ollama, llama.cpp server and custom OpenAI-compatible servers | Connection presets only. Image input, streaming and model support need verification with your installation. |

### Configuring an AI connection

In **AI Settings**, choose the provider and paste its loopback API base URL, including /v1 if required. Test the connection, select the exact model ID, then test text and image input separately. Save the profile. [Connection guide](docs/AI-CONFIGURATION.md)

### Using Churro-3B through Unsloth

Load a vision-enabled Churro-3B build in Unsloth, enable its local API and use the address it displays. Select **Unsloth Desktop** in Scriptum Studio. After a successful image test, choose a Churro OCR profile for HistoricalDocument XML. Check the first result before running a batch.

### Recommended OCR models and quantization selection

Start with Stanford Churro-3B for structured historical transcription or a vision-capable Gemma 4 variant for plain text with the Generic profile. Check the model terms first. Choose a quantization that fits your hardware and retains image support. Compare readings on the same scan before committing to a model. [Model guide](docs/OCR-MODELS.md)

## Screenshots and workflow

These captures show the actual application. The garden journal uses a handwriting font and a manually entered transcript. The register example shows a separate live OCR test.

### Full page OCR

Use **Full page** for a single page in reading order. For dense layouts, check column order and the final lines of the response.

![Journal with its sample transcript](docs/images/transcript.png)

### Selection OCR

Choose the selection tool, drag around the passage and run **Selection**. Leave a small margin around ascenders and descenders.

![Selection around three lines](docs/images/selection.png)

### Both Parts

Choose a vertical or horizontal split and move the divider into the gutter. **Both parts** runs left then right or top then bottom. Check the boundary for words cut in two.

### Transcribe a historical register

1. Choose a configured external vision server and **Historical Table OCR**. Select a few complete rows, including the column headings and the outer edges of the register.
2. Run **Selection**. In **Table**, check each row against the scan. Pay special attention to empty surname and date fields. The prompt asks the model to mark illegible writing with `[?]`.
3. Correct cells, add or move rows and set each row’s review status. **Original XML** retains the original response in Studio’s XML format. Table edits update **Corrected XML**.
4. Save the project. Press **Ctrl+E** and select the corrected transcript. Choose **Transcript only** for CSV or Excel CSV of the active table. PDF, DOCX and HTML can show the table alongside the scan.

![Selection OCR with four register columns and blank cells preserved](docs/images/historical-table.png)

This capture shows live Qwen4 output on a fictional register set in a handwriting font. Check the [profile guide](docs/OCR-MODELS.md) before processing a collection.

**Already have a transcript?** If the Table tab has no rows, try **Detect table from transcript**. It works locally, including on older projects. **Convert text to table** lets you choose a separator. Check manual boundaries before accepting the result as accurate. **Transcribe as table** asks for confirmation before starting a new external request.

### Document restoration

Open **Document Restoration**, compare the original with the processed page and apply the result. Switch between original and restored input for OCR. Check faint pencil marks before accepting a stronger filter.

![Restoration comparison](docs/images/restoration.png)

### Live transcription

Enable streaming in AI Settings to see partial text when the server supports it. Press **Esc** to cancel. Review interrupted output in **Incomplete** and save the project to keep drafts.

![AI Settings with empty credentials](docs/images/settings.png)

### Transcript editing

Select a result and edit the Text tab while checking the source. Inspect original and corrected XML for structured responses. Save the project before switching documents.

### Combined image and transcript export

Press **Ctrl+E**, choose the transcript revision, content and scope, then preview the layout. Use linked segments for batches. Keep original files available so the application can verify the image link.

![PDF preview with the source and transcript side by side](docs/images/preview.png)

### Supported export formats

| Content | Formats |
| --- | --- |
| Image and transcript | PDF, DOCX, HTML or ZIP with matching PNG and UTF-8 text files |
| Image | PNG, plus document and archive options |
| Transcript | TXT, XML, JSON and document formats |
| Active XML table | CSV or Excel CSV |

## Privacy and local processing

Editing works offline. External OCR sends image data and prompts to the configured loopback server. That application may log or forward requests. Check its policies before opening private records. Preferences and recovery data remain on the PC. Protect project files and exports as you would the original scan.

## Troubleshooting

If text works but images fail, check vision support and the selected model ID. Disable streaming for JSON-only servers. For missing image links, locate the unchanged source. See [common problems](docs/TROUBLESHOOTING.md).

## Building from source

See [build and validation instructions](docs/BUILDING.md) for the pinned Python environment, regression suite and PyInstaller onedir packages.

## Known limitations

This Windows beta requires manual review of AI output. Provider presets cannot guarantee compatibility. The preview shows PDF pagination. Word and browsers can reflow the document. Portable application files still use a local Windows profile.

## Roadmap

Priorities for feedback include more provider tests, difficult multi-column layouts and export fidelity across document viewers.

## Contributing

See [Contributing](CONTRIBUTING.md), [security reporting](SECURITY.md) and the [changelog](CHANGELOG.md). Use synthetic or public-domain examples when reporting issues.

## Credits and acknowledgements

Developed by Daniel Vinck, building on Churro Document Studio. Thanks to Stanford OVAL, the Churro community and the maintainers of the libraries listed in [third-party notices](THIRD_PARTY_NOTICES.md). This is an independent project.

## License

The application retains its [MIT license](LICENSE). Libraries and models have separate terms. The [Churro-3B model terms](docs/OCR-MODELS.md) restrict use under the supplied research license.
