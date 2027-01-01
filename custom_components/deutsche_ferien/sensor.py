"""Sensor platform for Deutsche Schulferien & Feiertage."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import BUNDESLAENDER, DOMAIN
from .coordinator import FerienCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: FerienCoordinator = hass.data[DOMAIN][entry.entry_id]
    bl = coordinator.bundesland
    bl_name = BUNDESLAENDER.get(bl, bl)

    async_add_entities([
        FerienHeuteSchulfreiSensor(coordinator, bl, bl_name),
        FerienAktuelleSensor(coordinator, bl, bl_name),
        FerienNaechsteSensor(coordinator, bl, bl_name),
        FerienTagebisSensor(coordinator, bl, bl_name),
        FerienNaechsterFeiertagSensor(coordinator, bl, bl_name),
        FerienCountSensor(coordinator, bl, bl_name),
    ])


class _FerienBase(CoordinatorEntity[FerienCoordinator], SensorEntity):
    def __init__(self, coordinator, bl, bl_name, key, suffix):
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{bl}_{key}"
        self._attr_name = f"Ferien {bl_name} {suffix}"
        self._attr_icon = "mdi:school-outline"
        self._attr_has_entity_name = False


class FerienHeuteSchulfreiSensor(_FerienBase):
    def __init__(self, coordinator, bl, bl_name):
        super().__init__(coordinator, bl, bl_name, "heute_schulfrei", "Heute Schulfrei")
        self._attr_icon = "mdi:party-popper"

    @property
    def native_value(self) -> str | None:
        if d := self.coordinator.data:
            return "Ja" if d.get("heute_schulfrei") else "Nein"
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if d := self.coordinator.data:
            if grund := d.get("heute_grund"):
                return {"grund": grund}
        return {}


class FerienAktuelleSensor(_FerienBase):
    def __init__(self, coordinator, bl, bl_name):
        super().__init__(coordinator, bl, bl_name, "aktuelle_ferien", "Aktuelle Ferien")
        self._attr_icon = "mdi:beach"

    @property
    def native_value(self) -> str | None:
        if d := self.coordinator.data:
            return d.get("aktuelle_ferien") or "Keine"
        return None


class FerienNaechsteSensor(_FerienBase):
    def __init__(self, coordinator, bl, bl_name):
        super().__init__(coordinator, bl, bl_name, "naechste_ferien", "Nächste Ferien")
        self._attr_icon = "mdi:calendar-arrow-right"

    @property
    def native_value(self) -> str | None:
        if d := self.coordinator.data:
            return d.get("naechste_ferien") or "Unbekannt"
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if d := self.coordinator.data:
            if s := d.get("naechste_ferien_start"):
                return {"start": s}
        return {}


class FerienTagebisSensor(_FerienBase):
    def __init__(self, coordinator, bl, bl_name):
        super().__init__(coordinator, bl, bl_name, "tage_bis_ferien", "Tage bis Ferien")
        self._attr_icon = "mdi:timer-sand"
        self._attr_native_unit_of_measurement = "Tage"

    @property
    def native_value(self) -> int | None:
        if d := self.coordinator.data:
            return d.get("tage_bis_naechste_ferien")
        return None


class FerienNaechsterFeiertagSensor(_FerienBase):
    def __init__(self, coordinator, bl, bl_name):
        super().__init__(coordinator, bl, bl_name, "naechster_feiertag", "Nächster Feiertag")
        self._attr_icon = "mdi:flag-variant"

    @property
    def native_value(self) -> str | None:
        if d := self.coordinator.data:
            return d.get("naechster_feiertag") or "Unbekannt"
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {}
        if d := self.coordinator.data:
            if datum := d.get("naechster_feiertag_datum"):
                attrs["datum"] = datum
            tage = d.get("tage_bis_naechster_feiertag")
            if tage is not None:
                attrs["tage_bis"] = tage
        return attrs


class FerienCountSensor(_FerienBase):
    def __init__(self, coordinator, bl, bl_name):
        super().__init__(coordinator, bl, bl_name, "uebersicht", "Übersicht")
        self._attr_icon = "mdi:counter"

    @property
    def native_value(self) -> str | None:
        if d := self.coordinator.data:
            fc = d.get("ferien_count", 0)
            ftc = d.get("feiertage_count", 0)
            bis = d.get("ferien_daten_bis", "")
            if bis:
                return f"{fc} Ferien (bis {bis}), {ftc} Feiertage"
            return f"{fc} Ferien, {ftc} Feiertage"
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {}
        if d := self.coordinator.data:
            attrs["ferien_count"] = d.get("ferien_count", 0)
            attrs["feiertage_count"] = d.get("feiertage_count", 0)
            attrs["yaml_pfad"] = d.get("yaml_path", "")
            attrs["zeitraum_von"] = d.get("von", "")
            attrs["zeitraum_bis"] = d.get("bis", "")
            attrs["ferien_daten_bis"] = d.get("ferien_daten_bis")
            # true = letzter Abruf fehlgeschlagen, Listen stammen vom letzten
            # erfolgreichen Abruf (letzter_abruf_ok); neuer Versuch alle 10 Min.
            attrs["daten_veraltet"] = d.get("daten_veraltet", False)
            attrs["letzter_abruf_ok"] = d.get("letzter_abruf_ok")
            # Formatierte Strings fuer die Anzeige (Dashboard, Logbuch).
            #
            # ACHTUNG beim Aendern: diese beiden Listen werden von Automationen
            # per split() wieder zerlegt - im HA-Setup dieses Autors an 17
            # Stellen, in vier verschiedenen Dialekten (": " vs ":" und " – " vs
            # "–", teils zusaetzlich "(" fuer den Wochentag). Ein Formatwechsel
            # bricht das STILL: die Templates liefern dann leere Listen, ohne
            # Fehlermeldung. Der Halbgeviertstrich (U+2013) ist Teil des
            # Vertrags, kein Bindestrich.
            #
            # Fuer neue Auswertungen deshalb die *_daten-Attribute unten nehmen.
            attrs["ferien_liste"] = [
                f"{f['name']}: {f['start']} – {f['end']}"
                for f in d.get("ferien", [])
            ]
            attrs["feiertage_liste"] = [
                f"{ft['name']}: {ft['datum']} ({ft['wochentag']})"
                for ft in d.get("feiertage", [])
            ]

            # Strukturierte Daten - dieselbe Information ohne String-Formatierung.
            #
            # Additiv eingefuehrt (v2.5.0): die *_liste-Attribute oben bleiben
            # unveraendert, damit bestehende Templates weiterlaufen. Verbraucher
            # koennen einzeln umziehen und dabei gegen die alte Variante
            # gegenrechnen, statt alles auf einmal umstellen zu muessen.
            #
            # Felder wie von der API geliefert:
            #   ferien_daten:    {name, start, end}   - end ist INKLUSIV
            #   feiertage_daten: {name, datum, wochentag, typ}
            #
            # Groesse: beide Listen zusammen rund 4,5 KB, der Sensor liegt damit
            # bei ~7 KB - unter der 16-KB-Grenze des Recorders fuer
            # State-Attribute. Bei groesseren Zeitraeumen im Auge behalten.
            attrs["ferien_daten"] = d.get("ferien", [])
            attrs["feiertage_daten"] = d.get("feiertage", [])
        return attrs