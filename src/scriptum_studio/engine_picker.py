import json
import sys
from pathlib import Path
from .brand import NATIVE, FROZEN
from .ai_provider import PROVIDERS
from .ai_ocr import PROMPTS
from PySide6.QtCore import QTimer
from PySide6.QtGui import QTextCursor
from dataclasses import asdict, replace

from PySide6.QtCore import QProcess, QSettings
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
)

from .storage import ROOT
from .translations import tr2 as t


class EnginePicker:
    def __init__(self, w):
        self.w = w
        self.settings = QSettings(str(ROOT / "ai.ini"), QSettings.IniFormat)
        self.row = QHBoxLayout()
        self.label = QLabel()
        self.status = QLabel()
        from PySide6.QtCore import Qt

        self.status.setTextFormat(Qt.PlainText)
        self.w.statusBar().addPermanentWidget(self.status)
        self.combo = QComboBox()
        self.combo.addItem("Churro OCR" if NATIVE else "—", "")
        for code, label in PROVIDERS.items():
            self.combo.addItem(label, code)
        self.variant = QComboBox()
        self.variant.addItems(list(PROMPTS))
        self.variant.setCurrentText(
            self.settings.value("ocr/variant", "Generic Vision OCR")
        )
        self.variant.currentTextChanged.connect(
            lambda value: self.settings.setValue("ocr/variant", value)
        )
        self.combo.setCurrentIndex(
            max(0, self.combo.findData(self.settings.value("ocr/provider", "")))
        )
        self.prompt = QPushButton()
        self.prompt.clicked.connect(self.edit)
        self.configure = QPushButton()
        self.configure.clicked.connect(self.configure_profile)
        self.limit = QSpinBox()
        self.limit.setRange(1, 1048576)
        self.limit.setValue(self.settings.value("ocr/tokens", 4096, type=int))
        self.limit.valueChanged.connect(
            lambda n: self.settings.setValue("limits/" + self.combo.currentData(), n)
        )
        self.limit_label = QLabel("Max. output tokens")
        for item in [
            self.label,
            self.combo,
            self.configure,
            self.prompt,
            self.limit_label,
            self.limit,
        ]:
            self.row.addWidget(item)
        self.row.addStretch()
        self.combo.currentIndexChanged.connect(self.refresh)
        self.combo.setMinimumContentsLength(17)
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.translate()

    def translate(self):
        self.label.setText(t("OCR-engine|OCR Engine"))
        self.configure.setText(t("AI-instellingen|AI Settings"))
        self.prompt.setText(t("Transcriptieprompt…|Transcription prompt…"))
        self.refresh()

    def refresh(self):
        self.settings.sync()
        code = self.combo.currentData()
        self.settings.setValue("ocr/provider", code)
        if code and hasattr(self.w, "batch") and self.w.batch.proc and not self.w.busy:
            self.w.batch.unload()
        if hasattr(self.w, "batch"):
            self.w.batch.model.setVisible(NATIVE and not code)
            self.w.batch.keep.setVisible(NATIVE and not code)
        self.combo.setItemText(
            0, "Churro OCR" if NATIVE else t("Geen provider|No provider")
        )
        try:
            model = (
                json.loads(self.settings.value(code, "{}")).get("model", "")
                if code
                else ""
            )
        except (ValueError, AttributeError):
            model = ""
        self.combo.setToolTip(model)
        self.status.setToolTip(model)
        if len(model) > 56:
            model = model[:26] + "…" + model[-26:]
        if code:
            self.limit.setValue(
                self.settings.value(
                    "limits/" + code, self.settings.value("ocr/tokens", 4096), type=int
                )
            )
        self.status.setText(
            (PROVIDERS[code] + " · " + (model or t("Geen model|No model")))
            if code
            else (
                "Churro BF16"
                if NATIVE
                else t(
                    "Geen OCR-provider · AI-instellingen|No OCR provider · AI Settings"
                )
            )
        )
        for item in (self.prompt, self.limit, self.limit_label, self.variant):
            item.setVisible(bool(code))
        if hasattr(self.w, "gpu"):
            self.w.gpu.setVisible(NATIVE and not code and self.w.clock.isActive())

    def saved(self):
        self.settings.sync()
        code = self.settings.value("active")
        self.combo.setCurrentIndex(max(0, self.combo.findData(code)))
        self.limit.setValue(json.loads(self.settings.value(code))["tokens"])
        self.refresh()

    def configure_profile(self):
        from .ai_dialog import AISettings

        dlg = AISettings(self.w)
        if self.combo.currentData():
            dlg.provider.setCurrentIndex(
                dlg.provider.findData(self.combo.currentData())
            )
        if dlg.exec():
            self.saved()
        dlg.deleteLater()

    def prompt_key(self):
        name = self.variant.currentText()
        return "ocr/prompt" if name == "Generic Vision OCR" else "prompts/" + name

    def edit(self):
        from .ai_ocr import DEFAULT_PROMPT

        text = QPlainTextEdit()
        text.setMinimumSize(480, 210)
        text.setPlainText(
            self.settings.value(self.prompt_key(), PROMPTS[self.variant.currentText()])
        )
        reset = QPushButton(t("Standaard herstellen|Restore default"))
        reset.clicked.connect(
            lambda: text.setPlainText(PROMPTS[self.variant.currentText()])
        )
        dlg = self.w.dialog(
            "Transcriptieprompt|Transcription prompt", [("", text), ("", reset)]
        )
        if dlg.exec():
            self.settings.setValue(
                self.prompt_key(),
                text.toPlainText().strip() or PROMPTS[self.variant.currentText()],
            )
        dlg.deleteLater()

    def config(self):
        from .ai_ocr import DEFAULT_PROMPT, Profile

        code = self.combo.currentData()
        self.settings.sync()
        try:
            p = Profile(**json.loads(self.settings.value(code, "{}")))
            if p.provider != code or not p.model.strip() or not p.destination:
                raise ValueError
        except (TypeError, ValueError, AttributeError):
            self.w.warn(
                "Sla eerst endpoint en model op in AI-instellingen.|Save endpoint and model in AI Settings first."
            )
            return None
        return dict(
            profile=asdict(replace(p, tokens=self.limit.value())),
            variant=self.variant.currentText(),
            prompt=self.settings.value(
                self.prompt_key(), PROMPTS[self.variant.currentText()]
            ),
        )

    def enable(self, enabled):
        for item in (self.combo, self.variant, self.prompt, self.limit, self.configure):
            item.setEnabled(enabled)


class Request:
    """Only the disposable HTTP client is stopped on cancellation."""

    def __init__(self, batch, path):
        self.batch = batch
        self.proc = QProcess(batch.w)
        self.proc.finished.connect(self.done)
        self.proc.errorOccurred.connect(self.error)
        self.path = str(path)

    def start(self):
        b = self.batch
        b.details.setTabText(0, t("Live transcriptie|Live transcript"))
        b.details.show()
        b.details.setCurrentIndex(0)
        self.result = None
        self.proc.readyReadStandardOutput.connect(self.read)
        self.incomplete = False
        self.deadline = QTimer(self.proc)
        self.deadline.setSingleShot(True)
        self.deadline.timeout.connect(self.timeout)
        self.deadline.start(1000 * b.external["profile"]["timeout"] + 1500)
        if FROZEN:
            self.proc.start(str(Path(sys.executable).with_name("OCRClient.exe")), [])
        else:
            self.proc.start(
                sys.executable, ["-B", "-m", "scriptum_studio.ai_ocr"]
            )
        self.proc.write(
            json.dumps(dict(self.batch.external, path=self.path)).encode() + b"\n"
        )
        self.proc.closeWriteChannel()

    def read(self):
        while self.proc.canReadLine():
            try:
                event = json.loads(bytes(self.proc.readLine()))
            except ValueError:
                self.incomplete = True
                continue
            if "delta" in event:
                live = self.batch.live
                live.moveCursor(QTextCursor.End)
                live.insertPlainText(event["delta"])
            else:
                self.result = event

    def partial(self, reason):
        b = self.batch
        text = b.live.toPlainText()
        if text:
            label = (
                t("ONVOLLEDIG|INCOMPLETE") + " · " + reason + " · " + str(b.job["box"])
            )
            b.drafts.appendPlainText(label + "\n" + text)
            b.details.setCurrentWidget(b.drafts)
            b.w.project.setdefault("ocr_drafts", []).append(
                dict(
                    **b.job,
                    ocr_provider=b.external["profile"]["provider"],
                    ocr_model=b.external["profile"]["model"],
                    text=text,
                    status="incomplete",
                    reason=reason,
                )
            )
            b.w.mark()
            try:
                b.w.backup()
            except OSError:
                b.log.appendPlainText(t("Herstelkopie mislukt|Recovery backup failed"))

    def timeout(self):
        if self.batch.request is self:
            self.batch.interrupt("Time-out|Timeout")

    def error(self, code):
        if code == QProcess.FailedToStart:
            self.done(1)

    def cancel(self):
        self.deadline.stop()
        self.proc.kill()
        self.proc.waitForFinished(2000)
        self.read()
        self.partial(t("Onderbroken|Interrupted"))
        self.proc.deleteLater()

    def done(self, code, *args):
        b = self.batch
        if b.request is not self:
            return
        b.request = None
        self.proc.deleteLater()
        try:
            self.deadline.stop()
            self.read()
            result = (
                self.result
                if not code and self.result and not self.incomplete
                else {"error": "OCR-client gestopt|OCR client stopped"}
            )
            metrics = [str(result.get("finish_reason") or "—")]
            for k, label in [
                ("ttft", "TTFT s"),
                ("first_text", t("Tekst s|Text s")),
                ("completion_tokens", "tokens"),
                ("tokens_per_second", "tok/s"),
            ]:
                if isinstance(result.get(k), (float, int)):
                    metrics.append(f"{label} {result[k]:.2f}")
            b.speed.setText(" · ".join(metrics))
            b.log.appendPlainText(b.speed.text())
            if "error" in result:
                self.partial(t(result["error"]))
                b.finish("Onderbroken|Interrupted")
                b.w.warn(result["error"])
                return
            b.live.setPlainText(result["raw"])
            b.commit(result)
        except Exception:
            b.interrupt()
            b.w.warn(
                "Externe OCR kon niet worden verwerkt.|External OCR could not be processed."
            )
