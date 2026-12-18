"""On-demand diagnostics, isolated from the OCR worker."""

import json
from dataclasses import asdict

from PySide6.QtCore import QObject, QSettings, Qt, QThreadPool, Signal, Slot
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import ai_credentials as vault
from .ai_provider import PROVIDERS, OpenAIProvider, Profile
from .storage import ROOT
from .translations import tr2 as t

LABELS = {
    "server": "Server",
    "auth": "Toegang (laatste test)|Access (last test)",
    "models": "Modellen|Models",
    "vision": "Vision (metadata)",
    "text": "Tekst|Text",
    "image": "Afbeelding|Image",
}
STATUS = {
    "unknown": "Onbekend|Unknown",
    "unreachable": "Geen verbinding|Connection failed",
    "failed": "Mislukt|Failed",
    "ok": "Geslaagd|Passed",
    "empty": "Geen modellen|No models",
    "invalid": "Ongeldig of leeg antwoord|Invalid or empty response",
    "timeout": "Time-out|Timeout",
    "denied": "Toegang geweigerd|Forbidden",
    "unauthorized": "Sleutel vereist of ongeldig|Key required or invalid",
    "with_key": "Toegang met sleutel|Access with key",
    "anonymous": "Toegang zonder sleutel|Access without key",
    "mismatch": "Antwoord wijkt af • onbevestigd|Unexpected answer • unconfirmed",
}


class Result(QObject):
    ready = Signal(dict)


class AISettings(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("AI-instellingen|AI Settings"))
        self.setMinimumWidth(560)
        self.prefs = QSettings(str(ROOT / "ai.ini"), QSettings.IniFormat)
        layout = QVBoxLayout(self)
        self.controls = QWidget()
        layout.addWidget(self.controls)
        box = QVBoxLayout(self.controls)
        box.setContentsMargins(0, 0, 0, 0)
        group = QGroupBox(t("Lokale API|Local API"))
        box.addWidget(group)
        form = QFormLayout(group)
        self.provider = QComboBox()
        for code, name in PROVIDERS.items():
            self.provider.addItem(name, code)
        self.provider.setCurrentIndex(
            max(0, self.provider.findData(self.prefs.value("active")))
        )
        form.addRow("Provider", self.provider)
        self.url = QLineEdit()
        self.url.setPlaceholderText(
            t(
                "Basis-URL zoals http://127.0.0.1:<poort>/v1|Base URL such as http://127.0.0.1:<port>/v1"
            )
        )
        form.addRow("API endpoint", self.url)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText(
            t(
                "Leeg gebruikt opgeslagen sleutel indien aanwezig|Blank uses saved key if available"
            )
        )
        form.addRow(t("API-sleutel (optioneel)|API key (optional)"), self.key)
        self.forget = QCheckBox(
            t(
                "Zonder sleutel testen en sleutel wissen bij opslaan|Test without key and delete key on save"
            )
        )
        form.addRow("", self.forget)
        self.forget.toggled.connect(self.key.setDisabled)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setInsertPolicy(QComboBox.NoInsert)
        self.model.lineEdit().setPlaceholderText(
            t("Kies of typ een model-ID|Select or enter a model ID")
        )
        form.addRow("Model", self.model)
        params = QHBoxLayout()
        self.temp = QDoubleSpinBox()
        self.temp.setRange(0, 2)
        self.temp.setSingleStep(0.1)
        self.tokens = QSpinBox()
        self.tokens.setRange(1, 1048576)
        self.timeout = QSpinBox()
        self.timeout.setRange(1, 3600)
        self.timeout.setSuffix(" s")
        for label, w in [
            ("Temperatuur|Temperature", self.temp),
            ("Max. output tokens", self.tokens),
            ("Timeout", self.timeout),
        ]:
            params.addWidget(QLabel(t(label)))
            params.addWidget(w)
        form.addRow(params)
        self.reason = QComboBox()
        self.reason.addItems(["", "none", "minimal", "low", "medium", "high"])
        form.addRow(
            t("Redeneren (leeg = server)|Reasoning effort (blank = server)"),
            self.reason,
        )
        self.stream = QCheckBox("Streaming")
        self.usage = QCheckBox(
            t(
                "Tokengebruik opvragen (indien ondersteund)|Request token usage (if supported)"
            )
        )
        form.addRow(self.stream, self.usage)
        row = QHBoxLayout()
        box.addLayout(row)
        for kind, name in [
            ("models", "Verbinding testen • modellen|Test Connection • Models"),
            ("text", "Tekst testen|Test text"),
            ("image", "Afbeelding testen|Test image"),
        ]:
            b = QPushButton(t(name))
            b.setAutoDefault(False)
            b.clicked.connect(lambda _, k=kind: self.run_test(k))
            row.addWidget(b)
        group = QGroupBox(t("Verbindingsstatus|Connection status"))
        layout.addWidget(group)
        form = QFormLayout(group)
        self.labels = {}
        for k, name in LABELS.items():
            self.labels[k] = QLabel()
            form.addRow(t(name), self.labels[k])
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        row = QHBoxLayout()
        box_end = QWidget()
        box_end.setLayout(row)
        layout.addWidget(box_end)
        self.buttons = box_end
        row.addStretch()
        for name, fn in [
            ("Annuleren|Cancel", self.reject),
            ("Opslaan|Save", self.save),
        ]:
            b = QPushButton(t(name))
            b.setAutoDefault(False)
            b.clicked.connect(fn)
            row.addWidget(b)
        self.signal = Result()
        self.signal.ready.connect(self.finished_test, Qt.QueuedConnection)
        self.provider.currentIndexChanged.connect(self.load)
        self.url.textChanged.connect(self.endpoint_changed)
        self.key.textChanged.connect(self.reset_status)
        self.forget.toggled.connect(self.reset_status)
        self.model.currentTextChanged.connect(self.reset_inference)
        for w in (self.temp, self.tokens, self.timeout):
            w.valueChanged.connect(self.reset_inference)
        self.reason.currentTextChanged.connect(self.reset_inference)
        self.load()

    def load(self):
        code = self.provider.currentData()
        try:
            p = Profile(**json.loads(self.prefs.value(code, "{}")))
        except (ValueError, TypeError):
            p = Profile(code)
        self.endpoint_changed()
        self.url.setText(p.endpoint)
        self.model.setEditText(p.model)
        self.temp.setValue(p.temperature)
        self.tokens.setValue(p.tokens)
        self.timeout.setValue(p.timeout)
        self.reason.setCurrentText(p.reasoning)
        self.stream.setChecked(p.streaming)
        self.usage.setChecked(p.usage)
        self.reset_status()

    def endpoint_changed(self):
        self.key.clear()
        self.forget.setChecked(False)
        self.model.clear()
        self.reset_status()

    def reset_status(self):
        self.catalog = {}
        for label in self.labels.values():
            label.setText(t(STATUS["unknown"]))
        self.note.setText(
            t(
                "Alleen loopback. Tests gebruiken een code of kleurvlakken. Sla op vóór een providerwissel.|Loopback only. Tests use digits or color panels. Save before switching providers."
            )
        )

    def reset_inference(self):
        for k in ("text", "image"):
            self.labels[k].setText(t(STATUS["unknown"]))
        hint = getattr(self, "catalog", {}).get(self.model.currentText())
        self.labels["vision"].setText(
            t({True: "Ja|Yes", False: "Nee|No", None: STATUS["unknown"]}[hint])
        )

    def profile(self):
        p = Profile(
            self.provider.currentData(),
            self.url.text().strip().rstrip("/"),
            self.model.currentText().strip(),
            self.temp.value(),
            self.tokens.value(),
            self.timeout.value(),
            self.reason.currentText(),
            self.stream.isChecked(),
            self.usage.isChecked(),
        )
        try:
            p.destination
        except ValueError:
            self.note.setText(
                t(
                    "Vul de lokale API-basis in met localhost, 127.0.0.1 of [::1], zonder query of inloggegevens.|Enter a local API base using localhost, 127.0.0.1 or [::1], without query or credentials."
                )
            )
            return
        if (
            not self.forget.isChecked()
            and self.key.text()
            and not vault.valid_key(self.key.text())
        ):
            self.note.setText(t("Ongeldige API-sleutel|Invalid API key"))
            return
        return p

    def save(self):
        p = self.profile()
        if not p:
            return
        try:
            if self.forget.isChecked():
                vault.remove(p.destination)
            elif self.key.text():
                vault.write(p.destination, self.key.text())
        except vault.CredentialStoreError:
            self.note.setText(t("Sleutelbeheer mislukt|Credential Manager failed"))
            return
        self.prefs.setValue(p.provider, json.dumps(asdict(p)))
        self.prefs.setValue("active", p.provider)
        self.prefs.sync()
        if self.prefs.status() != QSettings.NoError:
            self.note.setText(t("Profiel opslaan mislukt|Profile save failed"))
            return
        self.accept()

    def run_test(self, kind):
        p = self.profile()
        if not p:
            return
        if kind != "models" and not p.model:
            self.note.setText(t("Kies eerst een model.|Select a model first."))
            return
        try:
            key = (
                None
                if self.forget.isChecked()
                else self.key.text() or vault.read(p.destination)
            )
        except vault.CredentialStoreError:
            self.note.setText(t("Sleutel lezen mislukt|Credential read failed"))
            return
        self.controls.setDisabled(True)
        self.buttons.setDisabled(True)
        self.note.setText(t("Test loopt…|Testing…"))
        signal = self.signal

        def work():
            try:
                result = OpenAIProvider(p, key).probe(kind)
            except Exception:
                result = {"server": "unknown", "auth": "unknown", kind: "failed"}
            signal.ready.emit(result)

        QThreadPool.globalInstance().start(work)

    @Slot(dict)
    def finished_test(self, result):
        self.controls.setEnabled(True)
        self.buttons.setEnabled(True)
        self.note.clear()
        if "models" in result:
            self.catalog = result.pop("catalog", {})
            current = self.model.currentText()
            self.model.clear()
            self.model.addItems(list(self.catalog))
            if current:
                self.model.setEditText(current)
            self.reset_inference()
        for k, v in result.items():
            self.labels[k].setText(t(STATUS.get(v, v)))
        if result.get("image") == "ok":
            self.labels["vision"].setText(t("Beeldtest geslaagd|Image test passed"))
        if self.catalog:
            self.labels["models"].setText(str(len(self.catalog)))

    def reject(self):
        if self.controls.isEnabled():
            super().reject()
