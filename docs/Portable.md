# Scriptum Studio · Portable

Extract the entire folder and open ScriptumStudio.exe. Keep OCRClient.exe and _internal beside it. Windows x64, beta release. Settings and recovery are stored under %LOCALAPPDATA%\ScriptumStudio.Portable. Keep original images with your projects. No connection is needed for document work.

Choose AI Settings, select the local API and enter its base URL including /v1 where required. Select or enter a model ID. Test text and image separately. Save, select an OCR profile and use Full page, Selection or Both parts. Server support varies. Leave reasoning effort blank and token usage off unless supported. Switch streaming off for JSON-only servers. Churro profiles expect HistoricalDocument XML. Generic and Custom expect plain text. Esc stops the request. Incomplete text is kept in the Incomplete tab and project drafts. Check the original before copying it into your transcript. Save your project to retain drafts.

Pak de hele map uit en start ScriptumStudio.exe. Kies Settings → Language → NL. Documentbewerking werkt offline. Kies AI-instellingen voor een lokale server. Test tekst en beeld apart. Controleer het model en het OCR-profiel voor elke scan. Esc stopt de opdracht. Onvolledige tekst blijft afzonderlijk bewaard in het project. Sla het project samen met de originele bron op.

Only the optional Native edition can use an existing independent BF16 backend. Configure its Python and local model in Settings. No models are supplied.

# Scriptum Studio 0.6.1-beta

## Nederlands

Open Bestand → Exporteren, de werkbalkknop of Ctrl+E. Kies bovenaan de transcriptie. Een nummer verwijst naar de opgeslagen versie. Kies daarna inhoud, bereik en formaat. PDF, DOCX en HTML combineren tekst en beeld. Een ZIP bevat gekoppelde PNG- en UTF-8-tekstbestanden met dezelfde naam. Kies Alleen transcriptie om TXT, XML, JSON en bij een actieve XML-tabel CSV of Excel-CSV te gebruiken.

Het standaardbeeld is de invoer van de OCR-taak. Een nieuwe selectie of zoom verandert de opgeslagen coördinaten niet. Origineel en Gerestaureerd wisselen de beeldbron met behoud van de opgeslagen geometrie en uitsnede. Een geïmporteerde tekst zonder verifieerbare beeldkoppeling kan alleen zelfstandig als tekst worden uitgevoerd. Afbeeldingen kunnen los van de transcriptie worden uitgevoerd. Een nieuwe OCR-taak is nooit nodig.

Kies Alle gekoppelde segmenten voor de hele reeks, of kies de gewenste transcriptie voor één segment. Alle beschikbare pagina’s gebruikt bij beeldexport elke bronpagina en bij gecombineerde export de beschikbare gekoppelde resultaten in paginavolgorde, inclusief meerdere versies. Controleer het aantal onderdelen vóór export. Onderbroken taken zijn apart te kiezen. Een ontbrekende bronkoppeling kan niet door een nieuwe selectie worden vervangen.

Gebruik Indeling voor papier, richting, marges, lettergrootte en beeldbreedte. Bij Automatisch volgt de beeldkolom de beeldverhouding. Voorbeeld toont een PDF-weergave van de gekozen instellingen. Pas de opties aan en klik opnieuw op Voorbeeld. Word en browsers kunnen pagina’s anders afbreken. ZIP en PNG bevatten geen paginaopmaak. Gegevens biedt afzonderlijke velden. De documenttitel, variant en transcriptieversie worden voor iedere nieuwe dialoog opnieuw uit het document afgeleid. De algemene instellingen worden na een geslaagde export onthouden. Bestaande bestanden blijven staan. Bij een naamconflict volgt een numeriek achtervoegsel.

## English

Choose File → Export or Ctrl+E. Pick the saved transcript, content, scope and format. The linked image is reconstructed from the recorded page, restoration recipe, image operations, crop, adjustments and rotation. Zoom and later selections do not affect it. A missing link prevents a combined export. Use Transcript only to access the legacy text and table formats.

Choose All linked segments and transcripts for batch output. All available pages includes every source page in image mode and the linked results in page order in combined mode, including revisions. Select separate files to get one automatically numbered file per item. Incomplete jobs are listed separately. Preview shows the PDF layout. Word and browsers may reflow content. ZIP contains matching PNG and UTF-8 text files. Existing files are preserved by adding a numeric suffix. General preferences are retained after export.




## Tables in 0.6.1-beta

External OCR users can select Historical Table OCR for registers. Check every row against the scan. Empty cells stay empty and [?] marks illegible writing. For older results, choose Table → Detect table from transcript. This runs locally. Convert text to table lets you choose a separator or keep one line per row. Review manual boundaries before export. Transcribe as table asks for confirmation before contacting the selected external server.

Use the corrected version for table exports. The original XML remains unchanged. If you edit the reading text separately, it remains independent of table changes. Use the reset-from-XML action to resynchronize only if you no longer need those independent edits.
