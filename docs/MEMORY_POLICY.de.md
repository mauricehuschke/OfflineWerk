# Private Informationen im Arbeitsspeicher schützen

[English](MEMORY_POLICY.md) | Deutsch

OfflineWerk prüft den laufenden Rechner, bevor Zugangsdaten entsperrt oder verwaltete Prozesse mit privaten Informationen gestartet werden. Schlägt die Prüfung fehl, endet der Vorgang mit `memory_policy_unqualified`. Eine verschlüsselte Datenplatte allein schützt den temporären Arbeitsspeicher nicht: Auslagerung auf Datenträger, Ruhezustand und Speicherabbilder bei Abstürzen können dessen Inhalt auf der Systemplatte speichern.

## Was die Prüfung voraussetzt

Das vorgesehene OfflineWerk-Abbild verwendet komprimierten RAM über **zram**, ohne dahinterliegenden Datenträger. Ein System ganz ohne Swap wird ebenfalls akzeptiert. Eine aktive Swap-Partition, Swap-Datei oder nicht verifizierbare Auslagerung wird gesperrt, auch bei verschlüsseltem Disk-Swap: Diese erste Richtlinie unterstützt bewusst nur die prüfbaren Konfigurationen.

Ruhezustand, hybrider Standby und Suspend-then-hibernate müssen deaktiviert sein. Normaler Standby hält den RAM unter Strom und gehört zu einer gesonderten Hardwareabnahme. Der Kernel darf kein aktives Resume-Ziel haben. Verwaltete Prozesse benötigen weiche und harte Core-Dump-Grenzen von null; die systemweite Speicherung und Verarbeitung von Absturzabbildern muss deaktiviert sein.

Die Prüfung liest den aktuellen Kernel und die wirksame Konfiguration. Ein erfolgreicher Imagebau, ein Konfigurationsnachweis oder eine früher bestandene Prüfung ersetzt das aktuelle Ergebnis nicht.

## Während der Installation

Wähle auf einem PC eine Aufteilung **ohne Swap-Partition oder Swap-Datei auf einem Datenträger**. Das Live-Abbild enthält die vorgesehene Richtlinie, der Installer kann jedoch neue Swap- oder Resume-Einstellungen anlegen. Starte anschließend das installierte System neu und prüfe dort erneut.

Der Pi-Imagebuilder richtet dieselbe Richtlinie im Abbild ein. Weder ein PC- noch ein Pi-Baunachweis belegt, dass sie auf deinem tatsächlichen Rechner aktiv ist.

Die vollständige Einrichtung steht in der [Installationsanleitung](INSTALL.de.md).

## Wenn ein Vorgang gesperrt wird

Die Zentrale zeigt die fehlgeschlagenen Prüfungen an. Du kannst außerdem ein Terminal öffnen und Folgendes ausführen:

```bash
offlinewerk memory-policy
```

Der Bericht enthält `qualified`, `active_swap` und eine Liste von Gründen. Exitcode 0 bedeutet, dass dieser Prozess und der laufende Rechner die unterstützten Prüfungen bestanden haben; Exitcode 1 bedeutet das Gegenteil.

Bitte den Administrator einer bestehenden Debian-Installation, die gemeldeten Swap-, Resume- und Absturzeinstellungen zu prüfen. Sichere den Rechner vor Änderungen an Datenträgern oder Startkonfiguration, führe notwendige Änderungen bewusst durch und starte vor der erneuten Prüfung neu. OfflineWerk führt nicht automatisch `swapoff` aus, entfernt keine Swap-Partition und überschreibt keine Starteinstellungen eines bestehenden Rechners. Das Skript für den Imagebau ist für verwerfbare Bauverzeichnisse bestimmt und weist einen normalen laufenden Rechner zurück.

Ändert sich die Richtlinie nach dem Entsperren der Zugangsdaten, werden private Vorgänge blockiert und der verwaltete Tresor gesperrt. Behebe die Ursache und entsperre erneut; das Umgehen der Prüfung gehört nicht zu den unterstützten Konfigurationen.

## Grenzen

Die Richtlinie verringert die unbeabsichtigte dauerhafte Speicherung unverschlüsselten RAM-Inhalts. Sie verhindert keinen Zugriff durch Administratoren, einen kompromittierten Kernel, feindliche Hardware oder das physische Auslesen des Arbeitsspeichers. Bereits vor ihrer Aktivierung entstandene Swap-Dateien oder Absturzabbilder werden ebenfalls nicht gelöscht.

zram benötigt RAM und Rechenzeit; es ersetzt keinen zusätzlichen physischen Speicher. Starte auf einem Laptop mit 8 GB große Anwendungen gezielt und halte eine unabhängige Sicherung bereit. Tatsächliches Verhalten bei Kaltstart, Standby und Speichermangel bleibt Teil der Geräteabnahme.

Die technische Konfiguration und der ausschließlich für Images vorgesehene Einrichtungsweg stehen unter [Komponentenpakete und Images](maintainers/COMPONENT_PACKAGES.de.md).

## Quellen

- [zram-generator-Konfiguration unter Debian 13](https://manpages.debian.org/trixie/systemd-zram-generator/zram-generator.conf.5.en.html)
- [systemd-Einstellungen für Energiesparzustände](https://www.freedesktop.org/software/systemd/man/257/systemd-sleep.conf.html)
- [systemd-Speicherung und Verarbeitung von Absturzabbildern](https://www.freedesktop.org/software/systemd/man/257/coredump.conf.html)
