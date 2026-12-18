# Connect a local vision server

Start your inference application, load a model with image input and enable its OpenAI-compatible chat service. Copy the base URL. A model download alone does not start a server.

1. Open AI Settings and choose the matching provider. For Unsloth select Unsloth Desktop.
2. Enter a loopback base such as `http://127.0.0.1:1234/v1`. Replace the port and path with those shown by your application. Omit /models and /chat/completions.
3. Enter a local API key only if required. Remembered keys use Windows Credential Manager. Check the destination before saving.
4. Test the connection and models, then select or enter the exact model ID. Test text and image independently. The image test uses synthetic content.
5. Start with reasoning effort blank and usage reporting off. Save, choose the [OCR profile](OCR-MODELS.md) and try a small selection.
6. If output stops mid-page, check the server context limit, output token limit and timeout. Review Incomplete before retrying.

## Register workflow with Strata Desktop

Select Strata Desktop and the model ID shown by your server. After saving the connection, choose **Historical Table OCR** in the main window. Select the full width of a small group of rows and click **Selection**. The live Qwen4 test used a maximum of 4096 output tokens. Larger selections may need to be split.

For a new reading of an existing result, use **Transcribe as table** on the empty Table tab. Check whether the confirmation names the selection or the full page before continuing. To reuse existing text locally, choose **Detect table from transcript** instead.

Only localhost, 127.0.0.1 and [::1] are accepted. A local server can still be a proxy. Verify its logging and network settings before processing confidential material.
