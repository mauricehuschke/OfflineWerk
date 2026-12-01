"""Packaged M7 provider declarations; never loaded from writable user data."""
PROVIDERS = {
    'nextcloud': {
        'id':'nextcloud','backend':'webdav','title':{'en':'Nextcloud','de':'Nextcloud'},
        'endpoint_policy':'https','supports_native_exports':False,
        'config_keys':['type','url','vendor','user','pass','bearer_token'],
        'instructions':{
            'en':['Copy the WebDAV address from Nextcloud Files settings.','Create an app password for OfflineWerk.','Use HTTPS and the nextcloud WebDAV vendor.','Select the folders to retain offline and run the first import.','Open representative local files before enabling repeated jobs.'],
            'de':['Kopiere die WebDAV-Adresse aus den Einstellungen von Nextcloud Dateien.','Erstelle ein App-Passwort für OfflineWerk.','Verwende HTTPS und den WebDAV-Anbietertyp nextcloud.','Wähle die offline aufzubewahrenden Ordner und starte den Erstimport.','Öffne beispielhafte lokale Dateien vor dem Aktivieren wiederholter Aufgaben.']},
        'limitations':{'en':['Coverage is limited to the configured account and folders.','Shares and server permissions can change the visible inventory.'],
                       'de':['Die Abdeckung ist auf das eingerichtete Konto und die gewählten Ordner begrenzt.','Freigaben und Serverrechte können den sichtbaren Bestand verändern.']}
    },
    'webdav': {
        'id':'webdav','backend':'webdav','title':{'en':'WebDAV','de':'WebDAV'},
        'endpoint_policy':'https','supports_native_exports':False,
        'config_keys':['type','url','vendor','user','pass','bearer_token'],
        'instructions':{'en':['Enter the exact HTTPS WebDAV endpoint.','Use a dedicated account or app password.','Choose the matching vendor or other for generic WebDAV.','Verify the selected folder and first download.'],
                        'de':['Trage den genauen HTTPS-WebDAV-Endpunkt ein.','Verwende ein eigenes Konto oder App-Passwort.','Wähle den passenden Anbieter oder other für allgemeines WebDAV.','Prüfe den gewählten Ordner und den ersten Download.']},
        'limitations':{'en':['Generic WebDAV may provide neither reliable modification times nor hashes.','A visible listing is not proof that every remote file was downloaded.'],
                       'de':['Allgemeines WebDAV liefert möglicherweise weder verlässliche Änderungszeiten noch Hashes.','Eine sichtbare Liste beweist nicht, dass jede entfernte Datei heruntergeladen wurde.']}
    },
    'dropbox': {
        'id':'dropbox','backend':'dropbox','title':{'en':'Dropbox','de':'Dropbox'},
        'endpoint_policy':'oauth','supports_native_exports':False,
        'config_keys':['type','client_id','client_secret','token','root_namespace'],
        'instructions':{'en':['Authorize the intended Dropbox account in its provider login.','Check whether access covers an app folder or the intended account namespace.','Select the folder scope; team folders may need a distinct namespace.','Run the first import and inspect unresolved native documents separately.'],
                        'de':['Autorisiere das gewünschte Dropbox-Konto bei der Anbieteranmeldung.','Prüfe, ob der Zugriff einen App-Ordner oder den gewünschten Kontonamensraum umfasst.','Wähle den Ordnerumfang; Teamordner können einen anderen Namensraum benötigen.','Starte den Erstimport und prüfe ungeklärte native Dokumente gesondert.']},
        'limitations':{'en':['Team/shared scopes are not inferred from the personal root.','Dropbox Paper or other native documents can require a separate supported export.'],
                       'de':['Team-/Freigabeumfänge werden nicht aus dem persönlichen Hauptverzeichnis abgeleitet.','Dropbox Paper und andere native Dokumente können einen gesonderten unterstützten Export benötigen.']}
    },
    's3': {
        'id':'s3','backend':'s3','title':{'en':'S3-compatible storage','de':'S3-kompatibler Speicher'},
        'endpoint_policy':'s3-https','supports_native_exports':False,
        'config_keys':['type','provider','env_auth','access_key_id','secret_access_key','session_token','endpoint','region','force_path_style'],
        'instructions':{'en':['Specify provider, HTTPS endpoint, region and the exact bucket/prefix.','Create credentials restricted to the required list/read operations.','Avoid granting delete or write access for a download-only connection.','Run and verify an import of the selected prefix.'],
                        'de':['Gib Anbieter, HTTPS-Endpunkt, Region und den genauen Bucket/Präfix an.','Erstelle Zugangsdaten mit den benötigten Listen-/Leserechten.','Vergib für eine reine Downloadverbindung keine Lösch- oder Schreibrechte.','Importiere und prüfe den gewählten Präfix.']},
        'limitations':{'en':['The selected prefix is the coverage boundary; object versions are not all downloaded automatically.','Multipart/encrypted object ETags are not universally content MD5 hashes.'],
                       'de':['Der gewählte Präfix begrenzt die Abdeckung; nicht alle Objektversionen werden automatisch geladen.','ETags mehrteiliger oder verschlüsselter Objekte sind nicht allgemein MD5-Inhaltshashes.']}
    },
    'smb': {
        'id':'smb','backend':'smb','title':{'en':'NAS / SMB','de':'NAS / SMB'},
        'endpoint_policy':'lan-smb','supports_native_exports':False,
        'config_keys':['type','host','user','pass','domain','port'],
        'instructions':{'en':['Enable SMB on the NAS and create a read-only share account.','Enter the NAS host, share and optional domain.','Use the trusted local network or a separately secured connection.','Verify local file access, first import and subsequent changed files.'],
                        'de':['Aktiviere SMB auf dem NAS und erstelle ein Konto mit Leserechten für die Freigabe.','Trage NAS-Host, Freigabe und gegebenenfalls Domäne ein.','Nutze das vertrauenswürdige lokale Netz oder eine gesondert gesicherte Verbindung.','Prüfe den Dateizugriff, Erstimport und anschließend geänderte Dateien.']},
        'limitations':{'en':['The NAS can remain available on the LAN while the public internet is down.','Share permissions and server protocol support determine accessible files.'],
                       'de':['Das NAS kann im LAN erreichbar bleiben, während das öffentliche Internet ausfällt.','Freigaberechte und Protokollunterstützung des Servers bestimmen die zugänglichen Dateien.']}
    },
    'sftp': {
        'id':'sftp','backend':'sftp','title':{'en':'NAS / SFTP','de':'NAS / SFTP'},
        'endpoint_policy':'ssh-host-key','supports_native_exports':False,
        'config_keys':['type','host','user','port','pass','key_pem','key_file_pass','known_hosts_file'],
        'instructions':{'en':['Enable SFTP and create an account restricted to the selected directories.','Verify the server fingerprint through an independent trusted channel.','Store its verified known_hosts file on the managed data drive.','Configure known_hosts_file; missing or changed host keys must block access.','Run the first import, then verify changed-file downloads.'],
                        'de':['Aktiviere SFTP und erstelle ein auf die gewählten Verzeichnisse begrenztes Konto.','Prüfe den Serverfingerabdruck über einen unabhängigen vertrauenswürdigen Kanal.','Speichere die geprüfte known_hosts-Datei auf der verwalteten Datenplatte.','Richte known_hosts_file ein; fehlende oder geänderte Hostschlüssel müssen den Zugriff sperren.','Starte den Erstimport und prüfe danach Downloads geänderter Dateien.']},
        'limitations':{'en':['This integration requires host-key verification; the insecure rclone default is not accepted.','No custom remote shell, hash or arbitrary command is accepted in the configuration.'],
                       'de':['Diese Einbindung verlangt eine Hostschlüsselprüfung; der unsichere rclone-Standard wird nicht akzeptiert.','Eigene entfernte Shell-, Hash- oder beliebige Befehle werden in der Konfiguration nicht akzeptiert.']}
    }
}
