"""Localized copy for shared IVY and Trinity controls. Keep protocol names intact."""

LOCALIZED = {'de': {'mouth_title': 'Mundtracking',
        'mouth_private_ip': 'Private IP geschützt',
        'mouth_resolution': 'Auflösung',
        'mouth_mirror': 'Horizontal spiegeln',
        'mouth_grayscale': 'Graustufen',
        'mouth_brightness': 'Helligkeit',
        'mouth_contrast': 'Kontrast',
        'mouth_exposure': 'Belichtung',
        'mouth_preprocess_section': 'Bildvorbereitung',
        'mouth_processed_view': 'Verarbeitetes Bild',
        'mouth_auto_enhance': 'Automatisch normalisieren',
        'mouth_denoise': 'Rauschunterdrückung',
        'mouth_sharpen': 'Schärfe',
        'mouth_tracker_section': 'Persönliche Kalibrierung',
        'mouth_tracker_enable': 'Tracking aktivieren',
        'mouth_tracker_overlay': 'KI-Ansicht anzeigen',
        'mouth_debug_title': 'So erkennt Pandora dein Gesicht',
        'mouth_debug_waiting': 'Warte auf ein Bild von Babble 2.0.5 …',
        'mouth_video_source': 'Quelle · Testvideo',
        'mouth_live_source': 'Quelle · Mundkamera',
        'mouth_roi_hint': 'Markiere Nase, Lippen und Kinn im Bild.',
        'mouth_roi_missing': 'Wähle vor der Kalibrierung einen Bildbereich aus.',
        'mouth_save_relaxed': 'Entspannten Mund speichern',
        'mouth_save_open': 'Offenen Mund speichern',
        'mouth_save_smile': 'Lächeln speichern',
        'mouth_clear_roi': 'Bereich neu festlegen',
        'mouth_samples': 'Gespeicherte Aufnahmen',
        'mouth_development_note': 'Babble 2.0.5 verarbeitet arkits[32] direkt. Pandora zeigt die Ausgabe an und passt '
                                  'sie an.',
        'mouth_tracker_input_label': 'OpenSeeFace-Eingabe',
        'mouth_tracker_input_original': 'Gesamtes Originalbild',
        'mouth_tracker_input_processed': 'Gesamtes verarbeitetes Bild',
        'mouth_tracker_input_roi': 'Verarbeiteter Bereich (experimentell)',
        'mouth_tracker_detector_label': 'Gesichtserkennung',
        'mouth_tracker_detector_retinaface': 'RetinaFace · präzise',
        'mouth_tracker_detector_fast': 'Schnelle OSF-Erkennung',
        'mouth_load_test_video': 'Testvideo laden',
        'mouth_stop_test_video': 'Zurück zur Kamera',
        'mouth_headset_label': 'Headset-Typ',
        'mouth_start_adaptive_calibration': 'Profil kalibrieren oder verbessern',
        'mouth_cancel_adaptive_calibration': 'Abbrechen',
        'mouth_recenter_session': 'Jetzt zentrieren',
        'mouth_delete_profile': 'Profil löschen',
        'mouth_calibration_idle': 'Markiere Nase, Lippen und Kinn und starte die Kalibrierung.',
        'mouth_calibration_prepare': 'Mach dich bereit',
        'mouth_calibration_capture': 'Gesichtsausdruck halten',
        'mouth_calibration_done': 'Kalibrierung abgeschlossen. Profil gespeichert.',
        'mouth_profile_missing': 'Kein adaptives Profil',
        'mouth_profile_ready': 'Adaptives Profil bereit',
        'mouth_cal_neutral': 'Entspanne deinen Mund',
        'mouth_cal_jaw_open': 'Öffne den Mund ganz natürlich',
        'mouth_cal_mouth_closed': 'Drücke die Lippen sanft zusammen',
        'mouth_cal_smile': 'Lächle mit beiden Mundwinkeln leicht',
        'mouth_cal_smile_teeth': 'Zeige beim Lächeln leicht die Zähne',
        'mouth_cal_frown': 'Ziehe beide Mundwinkel nach unten',
        'mouth_cal_pucker': 'Spitze die Lippen wie zum Kuss',
        'mouth_cal_funnel': 'Forme mit den Lippen ein offenes O',
        'mouth_cal_mouth_left': 'Bewege den Mund nach links',
        'mouth_cal_mouth_right': 'Bewege den Mund nach rechts',
        'mouth_cal_tongue_out': 'Strecke die Zunge locker heraus',
        'mouth_expression_current': 'Aktueller Gesichtsausdruck',
        'mouth_confidence': 'Zuverlässigkeit',
        'mouth_guided_calibration': 'Geführte Kalibrierung',
        'mouth_calibration_custom': 'Persönliche Kalibrierung',
        'mouth_debug_profile_needed': 'Die Diagnose erscheint nach der Profilkalibrierung.',
        'mouth_automatic_note': 'Tracking und Normalisierung starten automatisch. Empfindliche Einstellungen sind vor '
                                'versehentlichen Änderungen geschützt.',
        'mouth_step': 'Schritt',
        'mouth_samples_word': 'Aufnahmen',
        'mouth_extra_samples': 'Weitere Aufnahmen werden erfasst',
        'mouth_need_stable': 'Bitte halte die Position ruhiger',
        'mouth_hold_longer': 'Halte den Ausdruck noch kurz',
        'mouth_calibration_running': 'Kalibrierung läuft',
        'mouth_blend_open': 'Offen',
        'mouth_blend_closed': 'Geschlossen',
        'mouth_blend_smile': 'Lächeln',
        'mouth_blend_frown': 'Mundwinkel unten',
        'mouth_blend_pucker': 'Lippen spitzen',
        'mouth_blend_funnel': 'O-Form',
        'mouth_blend_left': 'Links',
        'mouth_blend_right': 'Rechts',
        'mouth_blend_tongue': 'Zunge',
        'mouth_blend_smile_closed': 'Lächeln mit geschlossenem Mund',
        'mouth_blend_smile_teeth': 'Lächeln mit Zähnen',
        'mouth_blend_upper_lip': 'Oberlippe',
        'mouth_blend_lower_lip': 'Unterlippe',
        'mouth_blend_press': 'Lippen zusammenpressen',
        'mouth_blend_stretch': 'Lippen dehnen',
        'mouth_blend_dimples': 'Grübchen',
        'mouth_blend_cheeks': 'Wangen',
        'mouth_blend_tongue_motion': 'Zungenbewegung',
        'mouth_cal_smile_left': 'Lächle nur links',
        'mouth_cal_smile_right': 'Lächle nur rechts',
        'mouth_cal_frown_left': 'Senke nur den linken Mundwinkel',
        'mouth_cal_frown_right': 'Senke nur den rechten Mundwinkel',
        'mouth_cal_upper_lip_raise': 'Hebe die Oberlippe',
        'mouth_cal_lower_lip_depress': 'Senke die Unterlippe',
        'mouth': 'Mund',
        'waiting': 'Warten',
        'not_installed': 'Nicht installiert',
        'appearance': 'Darstellung',
        'show_values': 'Technische Werte auf der Maske anzeigen',
        'wifi_title': 'Verbindung und IVY-Module',
        'wifi_description': 'Richte dein 2,4-GHz-WLAN ein, verbinde die Module über USB und prüfe ihren Status.',
        'search_devices': 'USB-Geräte suchen',
        'send_credentials': 'Auf Modul speichern',
        'query_status': 'Status abfragen',
        'reboot_module': 'Modul neu starten',
        'clear_wifi': 'WLAN-Daten löschen',
        'advanced_title': 'Erweiterte Diagnose',
        'quality_pending': 'Kalibrierungsqualität noch nicht verfügbar',
        'status_ready': '✓ Pandora ist verbunden, kalibriert und erfasst deine Augen',
        'status_need_cal': 'Module verbunden · Kalibrierung abschließen oder wiederherstellen',
        'status_waiting': 'Warte auf das linke und rechte Augenmodul',
        'stable': 'Stabil',
        'adjusting': 'Wird angepasst',
        'offline': 'Kein Signal',
        'manual_port': 'Manueller Anschluss',
        'manual_port_placeholder': 'Optionaler Anschluss, z. B. COM8',
        'device_not_detected': 'Gerät nicht erkannt',
        'port_empty': 'Anschluss · —',
        'no_module_detected': 'Kein Modul erkannt',
        'password': 'Passwort',
        'network_name': 'Name des 2,4-GHz-Netzes',
        'wifi_waiting': 'Status · Suche ausstehend',
        'wifi_no_scan': 'Diagnose · Noch keine Suche durchgeführt.',
        'binocular_waiting': 'Binokulare Ausgabe · Warte auf Kalibrierung',
        'discovery_waiting': 'Suche nach Pandora-Modulen …',
        'private_network_waiting': 'Privates Modulnetz\n'
                                   'Linkes Auge · Warten\n'
                                   'Rechtes Auge · Warten\n'
                                   'Nur unter Erweitert sichtbar.',
        'wifi_signal_waiting': 'WLAN-Signal\nLinkes Auge · —\nRechtes Auge · —',
        'state_searching': 'Suche nach gespeicherten Daten …',
        'acceptable': 'Ausreichend',
        'good': 'Gut',
        'excellent': 'Ausgezeichnet',
        'weak': 'Schwach',
        'incomplete': 'Unvollständig',
        'repeat_calibration': '⚠ Kalibriere vor der Verwendung von OSC am besten noch einmal.',
        'calibration_valid': '✓ Kalibrierung gültig. Pandora ist bereit.',
        'searching_modules': '● Suche nach Modulen',
        'initializing_cameras': '● Kameras werden gestartet',
        'syncing_modules': '● Module werden synchronisiert',
        'modules_stable': '● Module stabil',
        'module_adjusting': '● Ein Modul wird noch angepasst',
        'left_eye_ok': '● Linkes Auge OK',
        'right_eye_ok': '● Rechtes Auge OK',
        'left_eye_waiting': '● Linkes Auge · Warten',
        'right_eye_waiting': '● Rechtes Auge · Warten',
        'mouth_not_installed': '● Mund · Nicht installiert',
        'module_not_found': 'nicht gefunden',
        'raw_value': 'Rohwert',
        'blink_left': 'Blinzeln links',
        'blink_right': 'Blinzeln rechts',
        'osc_waiting': 'VRChat OSC · Warten',
        'osc_missing_runtime': 'VRChat OSC · python-osc fehlt',
        'osc_error': 'VRChat OSC · Fehler',
        'osc_active': 'Aktiv',
        'osc_waiting_tracking': 'Warte auf Tracking',
        'osc_eyes': 'Augen',
        'osc_mouth': 'Mund',
        'gaze_guard_active': 'Blickschutz beim Blinzeln aktiv.',
        'gaze_guard_copy': 'Das geschlossene Auge folgt dem offenen oder kehrt zur Mitte zurück.',
        'binocular_prefix': 'Binokulare Ausgabe',
        'coherent': 'Übereinstimmend',
        'moderate_difference': 'Mäßige Abweichung',
        'review_eyes': 'Augen prüfen',
        'left_single': 'Links',
        'right_single': 'Rechts',
        'state_saved': 'Automatisch gespeichert · ',
        'state_save_error': 'Speicherfehler · ',
        'avatar_osc_title': 'OSC-Avatar',
        'avatar_resolving': 'Avatareinstellungen werden ermittelt',
        'avatar_not_detected': 'VRChat hat noch keinen Avatar gemeldet',
        'avatar_profile': 'Profil',
        'avatar_missing': 'Fehlt',
        'avatar_compatible': 'Kompatibel',
        'avatar_incomplete': 'Gesichtstracking unvollständig',
        'avatar_no_config': 'OSC-Konfiguration nicht verfügbar',
        'avatar_none_missing': 'Keine',
        'avatar_unknown_name': 'Name nicht verfügbar',
        'avatar_source': 'Quelle',
        'avatar_metadata': 'Metadaten',
        'avatar_metadata_ok': 'Name ermittelt',
        'avatar_metadata_missing': 'Lokaler Name nicht verfügbar',
        'avatar_query_ok': 'Parameter über OSCQuery erkannt',
        'avatar_query_fallback': 'Lokale OSC-Konfiguration aktiv',
        'avatar_query_missing_dependency': 'OSCQuery benötigt zeroconf',
        'calibration_guide_idle': 'Geführte Kalibrierung\n'
                                  'Verbinde beide Module. Sobald sie stabil sind, starte die vollständige '
                                  'Kalibrierung.',
        'calibration_restored': 'Kalibrierung wiederhergestellt',
        'calibration_recovered_from': 'Profil wiederhergestellt aus',
        'state_pending': 'Änderungen noch nicht gespeichert',
        'discovery_listening': 'Modulsuche über UDP',
        'private_network_title': 'Privates Modulnetz',
        'wifi_signal_title': 'WLAN-Signal',
        'waiting_lower': 'Warten',
        'advanced_only': 'Nur unter Erweitert sichtbar.',
        'stabilizing_error': 'Pandora stabilisiert noch beide Module',
        'pupil_required_error': 'Beide Pupillen müssen erkannt werden',
        'look_at': 'Blickrichtung',
        'hold_gaze': 'Blick halten',
        'capturing': 'Aufnahme läuft',
        'do_not_move_eyes': 'Augen ruhig halten',
        'capture_invalid': 'Ungültige Aufnahme',
        'captured': 'Erfasst',
        'gaze_label': 'Blick',
        'eye_model_ready': 'Augenmodell bereit',
        'samples_waiting': 'Warte auf stabilere Messwerte',
        'quality_result': 'Gesamtqualität',
        'blink_diagnostics_title': 'Liddiagnose',
        'blink_diag_explanation': 'Rohwert = Modellmessung · Erkannt = Ereignis · Ausgabe = Wert für Fox Rig und OSC',
        'blink_eye_left': 'Linkes Auge',
        'blink_eye_right': 'Rechtes Auge',
        'blink_raw': 'Rohwert',
        'blink_interpreted': 'Erkannt',
        'blink_output': 'Ausgabe',
        'blink_velocity': 'Geschwindigkeit',
        'blink_duration': 'Dauer',
        'blink_state': 'Zustand',
        'blink_events': 'Ereignisse',
        'blink_thresholds': 'Empfindlichkeitsgrenzen',
        'blink_state_open': 'Offen',
        'blink_state_closing_fast': 'Schnelles Schließen',
        'blink_state_closing_slow': 'Langsames Schließen',
        'blink_state_blink': 'Blinzeln',
        'blink_state_closed': 'Geschlossen',
        'blink_state_opening': 'Öffnet sich',
        'blink_state_partial': 'Teilweise geschlossen',
        'eye_test_title': 'Augentracking testen',
        'eye_test_needs_calibration': 'Kalibriere deine Augen vor dem Tracking-Test.',
        'gaze_calibration_complete': 'Blick kalibriert',
        'lid_calibration_complete': 'Augenlider kalibriert',
        'lid_range_warning': 'Lidbewegung zu gering',
        'lid_range_advice': 'Prüfe Bildbereich und Beleuchtung des markierten Auges.',
        'step_center': 'Zur Mitte schauen',
        'step_left': 'Nach links schauen',
        'step_right': 'Nach rechts schauen',
        'step_up': 'Nach oben schauen',
        'step_down': 'Nach unten schauen',
        'step_up_left': 'Nach links oben schauen',
        'step_up_right': 'Nach rechts oben schauen',
        'step_down_left': 'Nach links unten schauen',
        'step_down_right': 'Nach rechts unten schauen',
        'step_wide': 'Augen so weit wie möglich öffnen',
        'step_normal': 'Augen normal offen halten',
        'step_squint': 'Beide Augen leicht zusammenkneifen',
        'step_closed': 'Beide Augen schließen',
        'network_name_caption': 'Netzwerkname',
        'eye_control_title': 'Automatische Augensteuerung',
        'eye_control_mode': 'Modus',
        'eye_control_source': 'Gekoppelte Quelle',
        'eye_control_auto': 'Automatisch',
        'eye_control_independent': 'Vollständig · gemeinsamer Blick',
        'eye_control_linked': 'Eine Quelle · experimentell',
        'eye_source_auto': 'Bestes verfügbares Auge',
        'eye_source_left': 'Linkes Auge',
        'eye_source_right': 'Rechtes Auge',
        'eye_control_waiting': 'Warte auf eine gültige Augenkalibrierung',
        'eye_control_blink_only': 'Blinzeln aktiv · Blick noch nicht kalibriert',
        'eye_control_independent_status': 'Gemeinsamer Blick · unabhängiges Blinzeln',
        'eye_control_limited_left': 'Einfache Kalibrierung · IVY L steuert beide Augen',
        'eye_control_limited_right': 'Einfache Kalibrierung · IVY R steuert beide Augen',
        'eye_control_linked_left': 'Experimentell · IVY L steuert beide Augen',
        'eye_control_linked_right': 'Experimentell · IVY R steuert beide Augen',
        'eye_control_independent_unavailable': 'Im vollständigen Modus müssen beide Augen kalibriert sein',
        'eye_control_simulation': 'FT-Simulation · Testsignal aktiv',
        'limited_calibration_ready': '{eye} ist stabil. Das Modul kann nach der einfachen Kalibrierung beide Augen '
                                     'steuern.',
        'both_modules_ready': 'Beide Module sind stabil. Die vollständige Kalibrierung ist verfügbar.',
        'waiting_second_module_button': 'Warte auf das zweite Modul',
        'waiting_second_module': '{stable_eye} ist stabil. Warte noch {seconds} s auf {missing_eye}, dann wird die '
                                 'einfache Kalibrierung verfügbar.',
        'full_calibration_available': '{eye} ist stabil. Du kannst jetzt beide Augen kalibrieren oder im einfachen '
                                      'Modus bleiben.',
        'full_calibration_complete_note': 'Beide Module bestimmen den Blick. Die Augen können wieder getrennt '
                                          'blinzeln.',
        'calibrated_eye_preserved': 'Das stabile Modul steuert vorübergehend beide Augen',
        'yes': 'Ja',
        'no': 'Nein',
        'monocular_prefix': 'Monokulare Ausgabe',
        'eyes_compatible': 'Augen kompatibel',
        'mouth_compatible': 'Mund kompatibel',
        'mouth_pending': 'Mund ausstehend',
        'osc_listener_missing': 'Kein OSC-Server in python-osc verfügbar',
        'osc_listener_failed': 'VRChat OSC kann nicht empfangen werden',
        'osc_listener_listening': 'Warte auf Avatarwechsel',
        'osc_query_only': 'OSCQuery aktiv. Ein anderes Programm belegt den UDP-Port.',
        'osc_listener_stopped': 'OSC-Empfang gestoppt',
        'osc_unavailable_install': 'OSC nicht verfügbar · python-osc installieren',
        'osc_error_prefix': 'OSC VRCFT · Fehler',
        'no_avatar_detected_short': 'Kein Avatar erkannt',
        'device_prefix': 'Gerät',
        'port_prefix': 'Anschluss',
        'configured_prefix': 'Konfiguriert',
        'wifi_prefix': 'WLAN',
        'connected_word': 'Verbunden',
        'disconnected_word': 'Getrennt',
        'modules_available': 'Module verfügbar',
        'wifi_scanning_ports': 'Suche nach Pandora-Modulen an COM-Anschlüssen …',
        'wifi_select_module': 'Bitte zuerst ein Pandora-Modul wählen',
        'wifi_enter_ssid': 'WLAN-Namen eingeben',
        'wifi_enter_password': 'WLAN-Passwort eingeben',
        'wifi_running_operation': '{operation} auf {module} wird ausgeführt',
        'diagnostic_short': 'Diagnose',
        'avatar_adapter': 'Automatischer Adapter',
        'avatar_quantized_groups': 'Bool-Gruppen',
        'avatar_split_axes': 'getrennte Achsen',
        'avatar_live_observed': 'erkannte Live-OSC-Parameter',
        'avatar_cached_profile': 'Gespeichertes Avatarprofil',
        'onboarding_title': 'Willkommen bei Pandora Trinity',
        'onboarding_step': 'Schritt {current} von {total}',
        'onboarding_skip': 'Überspringen',
        'onboarding_back': 'Zurück',
        'onboarding_next': 'Weiter',
        'onboarding_finish': 'Starten',
        'onboarding_welcome_title': 'Gesichtstracking leicht gemacht',
        'onboarding_welcome_body': 'Verbinde deine IVY-Module, kalibriere die Augen und richte OSC ein. Diese kurze '
                                   'Tour zeigt dir die wichtigsten Schritte.',
        'onboarding_connect_title': 'IVY-Module verbinden',
        'onboarding_connect_body': 'Gib die Daten deines 2,4-GHz-WLANs ein und schließe jedes IVY-Modul per USB an. '
                                   'Pandora prüft die Signatur, überträgt die Zugangsdaten und erkennt das Modul '
                                   'automatisch.',
        'onboarding_calibrate_title': 'Auf ein stabiles Signal warten',
        'onboarding_calibrate_body': 'Sobald die Module stabil sind, kannst du die einfache oder die vollständige '
                                     'Kalibrierung starten.',
        'onboarding_mouth_title': 'Automatisches Mundtracking',
        'onboarding_mouth_body': 'IVY M nutzt Babble 2.0.5. Du musst weder ein Modell auswählen noch den Mund '
                                 'kalibrieren.',
        'onboarding_avatar_title': 'Pandora passt sich deinem Avatar an',
        'onboarding_avatar_body': 'Bei einem Avatarwechsel liest Pandora die Parameter über OSCQuery und speichert die '
                                  'passende Zuordnung.',
        'onboarding_finish_title': 'Alles bereit',
        'onboarding_finish_body': 'Öffne VRChat und aktiviere OSC. Du kannst die Anleitung in den Einstellungen erneut '
                                  'öffnen.',
        'guide_welcome_wait': 'Die Anleitung wird vorbereitet.',
        'guide_wifi_pause': 'Drücke auf Bereit, wenn die Zugangsdaten stimmen.',
        'guide_wifi_wait_typing': 'Pandora fährt nach der Eingabe fort.',
        'guide_cal_sequences_left': 'Warte, bis die linke Pupille im festen Bildbereich erkannt wird.',
        'guide_cal_sequences_right': 'Warte, bis die rechte Pupille im festen Bildbereich erkannt wird.',
        'guide_cal_ready': 'Beide Pupillen sind sichtbar. Folge den Anweisungen zur Kalibrierung.',
        'mouth_blend_jaw_forward': 'Kiefer vor',
        'mouth_blend_jaw_side': 'Kiefer seitlich',
        'mouth_blend_cheek_suck': 'Wangen einziehen',
        'mouth_blend_nose_sneer': 'Nase rümpfen',
        'mouth_blend_tongue_up': 'Zunge hoch',
        'mouth_blend_tongue_down': 'Zunge runter',
        'mouth_blend_tongue_left': 'Zunge links',
        'mouth_blend_tongue_right': 'Zunge rechts',
        'diagnostic_tooltip': 'Speichert FPS, Latenz, Erkennung, Kalibrierung, Gesichtstracking und OSC in einer '
                              'ZIP-Datei.',
        'ft_sim_tooltip': 'Prüft Blickrichtung, Blinzeln, Zwinkern, Lidschluss und die Zusammenführung beider Augen '
                          'ohne IVY-Module.',
        'gesture_face_guard_tooltip': 'Erhält Handgesten und Fingerbewegungen und aktiviert den Gesichtsmodus '
                                      'kompatibler Avatare. GestureLeft und GestureRight bleiben unverändert.',
        'gesture_guard_available': 'Gesichtsschutz verfügbar · Kompatible Pfade {count}',
        'gesture_guard_unavailable': 'Dieser Avatar bietet keine passende Steuerung. Eventuell ist Pandora Gesture '
                                     'Face Guard erforderlich.',
        'left_short': 'Links',
        'right_short': 'Rechts',
        'blink_cal_ready_title': 'Bereit zum Blinzeln?',
        'blink_cal_blink_first_detail': 'Schau auf den Punkt und blinzle einmal, wenn er aufleuchtet',
        'blink_cal_signal_missing': 'Keine aktuellen Werte für beide Augen. Prüfe die Blinzelerkennung und versuche es '
                                    'erneut.',
        'blink_cal_blink_now': 'Jetzt blinzeln',
        'blink_cal_blink_remaining': 'Noch {remaining} Mal blinzeln',
        'blink_cal_blink_detected': 'Blinzeln erkannt · Noch {remaining}',
        'blink_cal_blink_retry': 'Kein vollständiges Blinzeln erkannt · Bitte erneut blinzeln',
        'blink_cal_slow_title': 'Beide Augen langsam schließen und wieder öffnen',
        'blink_cal_slow_remaining': 'Noch {remaining} Mal langsam schließen',
        'blink_cal_slow_detected': 'Vollständiger Lidschluss erkannt · Noch {remaining}',
        'blink_cal_slower': 'Langsamer schließen und vollständig öffnen',
        'blink_cal_processing': 'Lidbewegungen werden ausgewertet',
        'blink_cal_processing_detail': 'Pandora erstellt für jedes Auge ein eigenes Profil',
        'blink_cal_progress': 'Blinzeln {blinks}/{blink_total} · Langsamer Lidschluss {slow}/{slow_total}',
        'blink_cal_engine_missing': 'Geführte Lidkalibrierung nicht verfügbar.',
        'blink_cal_failed': 'Lidkalibrierung fehlgeschlagen',
        'blink_cal_retry_lids': 'Unter Augentracking kannst du nur die Lidkalibrierung wiederholen.',
        'blink_cal_complete': 'Lidprofil erstellt',
        'blink_cal_lag': 'Gemessener Zeitversatz zwischen den Augen · {lag:.0f} ms',
        'blink_free_title': 'Natürlich blinzeln',
        'blink_free_detail': 'Blinzle fünf Sekunden lang so oft du möchtest',
        'blink_free_remaining': 'Noch {seconds} s',
        'blink_free_detected': '{eye} · Zyklen {count}',
        'blink_free_summary_eye': '{eye} · Zyklen {count} · Schließen {close:.2f} / Öffnen {open:.2f}',
        'cal_step_starts': 'Beginn in {seconds}',
        'cal_hold_tone': 'Halte die Position bis zum Signalton',
        'cal_closed_flash_detail': 'Halte beide Augen geschlossen. Ein weißer Blitz und ein Ton zeigen das Ende an.',
        'blink_quality_short': '{eye} Blinzeln {quality:.0f} %',
        'free_view_title': 'Blick frei testen',
        'free_view_detail': 'Sieh dich um. Schau zum Beenden auf die Schaltfläche oder warte einige Sekunden.',
        'finish_calibration': 'Kalibrierung schließen',
        'osc_bool_routes': 'Einfaches Bool',
        'osc_binary_axes': 'Binäre Achsen',
        'osc_split_axes': 'Getrennte Achsen',
        'osc_unsupported': 'Nicht unterstützt',
        'osc_waiting_avatar': 'Warte auf Avatar',
        'blink_evidence': 'Messdaten',
        'blink_pending': 'ausstehend',
        'blink_event_pair': 'Ereignis L/R',
        'blink_suppressed_pair': 'Unterdrückt L/R',
        'blink_lock_pair': 'Blinzelsperre L/R',
        'blink_timing_pair': 'Schließen/Öffnen',
        'finish_calibration_gaze': 'Blick halten · {seconds:.1f} s',
        'guide_welcome_title': 'Willkommen bei Pandora Trinity!'},
 'ja': {'mouth_title': '口のトラッキング',
        'mouth_waiting_discovery': 'モジュールを検出しています',
        'mouth_private_ip': 'プライベート IP は保護されています',
        'mouth_resolution': '解像度',
        'mouth_mirror': '左右反転',
        'mouth_grayscale': 'グレースケール',
        'mouth_brightness': '明るさ',
        'mouth_contrast': 'コントラスト',
        'mouth_exposure': '露出',
        'mouth_preprocess_section': 'トラッキングの前処理',
        'mouth_processed_view': '処理後の画像',
        'mouth_auto_enhance': '自動正規化',
        'mouth_gamma': 'ガンマ',
        'mouth_denoise': 'ノイズ低減',
        'mouth_sharpen': '鮮明度',
        'mouth_tracker_section': '個人用キャリブレーション',
        'mouth_tracker_enable': 'トラッキングを有効にする',
        'mouth_tracker_overlay': 'AI ビューを表示',
        'mouth_debug_title': 'Pandora の画像認識結果',
        'mouth_debug_waiting': 'Babble 2.0.5 の画像を待っています…',
        'mouth_video_source': '映像ソース・テスト動画',
        'mouth_live_source': '映像ソース・口カメラ',
        'mouth_roi_hint': '鼻、唇、あごを含む範囲を指定してください。',
        'mouth_roi_missing': '調整前に認識範囲を指定してください。',
        'mouth_save_relaxed': '自然な口元を保存',
        'mouth_save_open': '口を開けた状態を保存',
        'mouth_save_smile': '笑顔を保存',
        'mouth_clear_roi': '範囲を再設定',
        'mouth_samples': '保存済みのサンプル',
        'mouth_development_note': 'Babble 2.0.5 が arkits[32] を直接処理し、Pandora が結果を表示・変換します。',
        'mouth_tracker_input_label': 'OpenSeeFace 入力',
        'mouth_tracker_input_original': '元画像全体',
        'mouth_tracker_input_processed': '処理後の画像全体',
        'mouth_tracker_input_roi': '処理済みの範囲（試験機能）',
        'mouth_tracker_detector_label': '顔検出',
        'mouth_tracker_detector_retinaface': 'RetinaFace・高精度',
        'mouth_tracker_detector_fast': 'OSF 高速検出',
        'mouth_load_test_video': 'テスト動画を読み込む',
        'mouth_stop_test_video': 'カメラに戻る',
        'mouth_headset_label': 'ヘッドセットの種類',
        'mouth_start_adaptive_calibration': 'プロファイルの調整・改善',
        'mouth_cancel_adaptive_calibration': 'キャンセル',
        'mouth_recenter_session': '今すぐ中心を合わせる',
        'mouth_delete_profile': 'プロファイルを削除',
        'mouth_calibration_idle': '鼻、唇、あごを含む範囲を指定してから調整を開始してください。',
        'mouth_calibration_prepare': '準備してください',
        'mouth_calibration_capture': '表情を保ってください',
        'mouth_calibration_done': '調整が完了し、プロファイルを保存しました。',
        'mouth_profile_missing': '適応型プロファイルなし',
        'mouth_profile_ready': '適応型プロファイルの準備完了',
        'mouth_cal_neutral': '口元の力を抜いてください',
        'mouth_cal_jaw_open': '自然に口を開けてください',
        'mouth_cal_mouth_closed': '唇を軽く閉じてください',
        'mouth_cal_smile': '両方の口角を軽く上げてください',
        'mouth_cal_smile_teeth': '歯が少し見えるように笑ってください',
        'mouth_cal_frown': '両方の口角を下げてください',
        'mouth_cal_pucker': 'キスをするように唇を突き出してください',
        'mouth_cal_funnel': '口を「お」の形にしてください',
        'mouth_cal_mouth_left': '口を左に動かしてください',
        'mouth_cal_mouth_right': '口を右に動かしてください',
        'mouth_cal_tongue_out': '自然に舌を出してください',
        'mouth_guided_calibration': 'ガイド付きキャリブレーション',
        'mouth_calibration_custom': '個人用キャリブレーション',
        'mouth_debug_profile_needed': 'プロファイルの調整後に診断画面が表示されます。',
        'mouth_automatic_note': 'トラッキングと正規化は自動的に始まります。重要な設定は誤操作から保護されています。',
        'mouth_advanced_diagnostics': '詳細な診断を表示',
        'mouth_hide_advanced': '詳細な診断を隠す',
        'mouth_step': 'ステップ',
        'mouth_samples_word': 'サンプル',
        'mouth_extra_samples': 'サンプルを追加収集中',
        'mouth_need_stable': 'もう少し安定させてください',
        'mouth_hold_longer': 'もう少し表情を保ってください',
        'mouth_calibration_running': '調整中',
        'mouth_headset_short': 'ヘッドセット',
        'mouth_cal_smile_left': '左の口角だけ上げてください',
        'mouth_cal_smile_right': '右の口角だけ上げてください',
        'mouth_cal_frown_left': '左の口角だけ下げてください',
        'mouth_cal_frown_right': '右の口角だけ下げてください',
        'mouth_cal_upper_lip_raise': '上唇を上げてください',
        'mouth_cal_lower_lip_depress': '下唇を下げてください',
        'not_installed': '未インストール',
        'start_calibration': '全体の調整を開始',
        'appearance': '外観',
        'dark_mode': 'ダークモードを使用',
        'search_devices': 'USB デバイスを検索',
        'send_credentials': 'モジュールに保存',
        'query_status': '状態を確認',
        'reboot_module': 'モジュールを再起動',
        'clear_wifi': 'Wi-Fi 設定を削除',
        'manual_port': 'ポート指定',
        'manual_port_placeholder': '手動でポートを指定（任意、例 COM8）',
        'device_not_detected': 'デバイス未検出',
        'port_empty': 'ポート・—',
        'no_module_detected': 'モジュール未検出',
        'network_name': '2.4 GHz ネットワーク名',
        'wifi_waiting': '状態・検索待ち',
        'wifi_no_scan': '診断・まだ検索していません。',
        'mouth_not_installed': '● 口・未接続',
        'osc_missing_runtime': 'VRChat OSC・python-osc がありません',
        'osc_error': 'VRChat OSC・エラー',
        'osc_active': '有効',
        'osc_eyes': '目',
        'osc_mouth': '口',
        'gaze_guard_active': 'まばたき中は視線の乱れを抑えます。',
        'gaze_guard_copy': '閉じた目は開いた目に合わせるか、中央に戻ります。',
        'binocular_prefix': '両眼出力',
        'coherent': '一致',
        'moderate_difference': 'ややずれあり',
        'review_eyes': '目を確認',
        'left_single': '左',
        'right_single': '右',
        'avatar_resolving': 'アバター設定を確認中',
        'avatar_metadata_ok': '名前を取得しました',
        'avatar_metadata_missing': 'ローカル名を取得できません',
        'avatar_query_ok': 'OSCQuery でパラメーターを検出しました',
        'avatar_query_fallback': 'ローカルの OSC 設定を使用中',
        'avatar_query_missing_dependency': 'OSCQuery には zeroconf が必要です',
        'calibration_restored': 'キャリブレーションを復元しました',
        'calibration_recovered_from': 'プロファイルの復元元',
        'discovery_listening': 'UDP でモジュールを検出中',
        'stabilizing_error': '両モジュールの安定を待っています',
        'pupil_required_error': '両目の瞳孔を検出する必要があります',
        'cancel': 'キャンセル',
        'calibration_cancelled': '調整を中止しました',
        'look_at': '見つめる位置',
        'hold_gaze': '視線を固定してください',
        'capturing': '記録中',
        'do_not_move_eyes': '目を動かさないでください',
        'capture_invalid': '記録に失敗しました',
        'captured': '記録しました',
        'gaze_label': '視線',
        'eye_model_ready': '眼球モデルの準備完了',
        'calibration_incomplete_retry': '調整が未完了です。やり直してください',
        'samples_waiting': '測定値の安定を待っています',
        'quality_result': '最終品質',
        'gaze_calibration_complete': '視線の調整が完了しました',
        'lid_calibration_complete': 'まぶたの調整が完了しました',
        'lid_range_warning': 'まぶたの動きが小さすぎます',
        'lid_range_advice': '指定された目の認識範囲と照明を確認してください。',
        'step_center': '中央を見てください',
        'step_left': '左を見てください',
        'step_right': '右を見てください',
        'step_up': '上を見てください',
        'step_down': '下を見てください',
        'step_up_left': '左上を見てください',
        'step_up_right': '右上を見てください',
        'step_down_left': '左下を見てください',
        'step_down_right': '右下を見てください',
        'step_wide': '目をできるだけ大きく開けてください',
        'step_normal': '自然に目を開けてください',
        'step_squint': '両目を軽く細めてください',
        'step_closed': '両目を閉じてください',
        'eye_control_title': '目の自動制御',
        'eye_control_mode': 'モード',
        'eye_control_source': '連動元',
        'eye_control_auto': '自動',
        'eye_control_independent': '全体・視線を統合',
        'eye_control_linked': '単一ソース・試験機能',
        'eye_source_auto': '状態の良い目',
        'eye_source_left': '左目',
        'eye_source_right': '右目',
        'eye_control_waiting': '有効な目の調整を待っています',
        'eye_control_blink_only': 'まばたき有効・視線は未調整',
        'eye_control_independent_status': '視線を統合・まばたきは左右別',
        'eye_control_limited_left': '簡易調整・IVY L で両目を制御',
        'eye_control_limited_right': '簡易調整・IVY R で両目を制御',
        'eye_control_linked_left': '試験機能・IVY L で両目を制御',
        'eye_control_linked_right': '試験機能・IVY R で両目を制御',
        'eye_control_independent_unavailable': '全体モードには両目の調整が必要です',
        'eye_control_simulation': 'FT シミュレーション・テスト信号出力中',
        'limited_calibration_targets': '調整対象は {eyes} のみです',
        'limited_calibration_complete': '簡易調整が完了しました',
        'full_calibration_available': '{eye} が安定しました。いつでも全体の調整を開始できます。簡易モードのままでも使えます。',
        'full_calibration_complete_note': '両モジュールで視線を統合し、左右別のまばたきを再開します。',
        'pupil_required_one_error': '少なくとも片目で瞳孔が見え、映像が安定している必要があります',
        'stabilizing_one_error': '安定した目のモジュールがまだありません',
        'calibrated_eye_preserved': '安定したモジュールで一時的に両目を制御します',
        'monocular_prefix': '片目出力',
        'osc_listener_missing': 'python-osc で OSC サーバーを利用できません',
        'osc_listener_failed': 'VRChat OSC を受信できません',
        'osc_listener_listening': 'アバターの変更を待っています',
        'osc_listener_stopped': 'OSC 受信を停止しました',
        'osc_unavailable_install': 'OSC を使用するには python-osc をインストールしてください',
        'osc_error_prefix': 'OSC VRCFT・エラー',
        'no_avatar_detected_short': 'アバター未検出',
        'device_prefix': 'デバイス',
        'firmware_prefix': 'ファームウェア',
        'port_prefix': 'ポート',
        'configured_prefix': '設定済み',
        'wifi_prefix': 'Wi-Fi',
        'connected_word': '接続済み',
        'disconnected_word': '未接続',
        'modules_available': '台のモジュールが利用可能',
        'wifi_scanning_ports': 'COM ポートで Pandora モジュールを検索中…',
        'wifi_select_module': '先に Pandora モジュールを選択してください',
        'wifi_running_operation': '{module} で {operation} を実行中',
        'diagnostic_short': '診断',
        'guide_welcome_title': 'Pandora Trinityへようこそ！',
        'onboarding_title': 'Pandora Trinityへようこそ'},
 'zh': {'eye_control_simulation': '面部追踪模拟 · 测试信号已启用',
        'guide_welcome_title': '欢迎使用 Pandora Trinity！',
        'onboarding_title': '欢迎使用 Pandora Trinity'},
 'es': {'mouth_title': 'Seguimiento de boca',
        'mouth_headset_short': 'Visor',
        'mouth_blend_funnel': 'Forma de O',
        'raw_value': 'sin procesar',
        'blink_quality_short': '{eye} Parpadeo {quality:.0f}%',
        'guide_welcome_title': '¡Bienvenido a Pandora Trinity!',
        'onboarding_title': 'Bienvenido a Pandora Trinity'},
 'en': {'mouth_debug_waiting': 'Waiting for a Babble 2.0.5 tracking frame…',
        'guide_welcome_title': 'Welcome to Pandora Trinity!',
        'onboarding_title': 'Welcome to Pandora Trinity'}}

# Shared release controls in UI language order.
_ROWS = """ivy_engine|Motor ocular · Classic/JEO|Eye engine · Classic/JEO|視線エンジン・Classic/JEO|眼动引擎 · Classic/JEO|Augenerkennung · Classic/JEO
ivy_tune|IVY · Ajustes avanzados de Classic/JEO|IVY · Advanced Classic/JEO settings|IVY・Classic/JEO 詳細設定|IVY · Classic/JEO 高级设置|IVY · Erweiterte Classic/JEO-Einstellungen
show_password|Mostrar u ocultar contraseña|Show or hide password|パスワードの表示切替|显示或隐藏密码|Passwort ein- oder ausblenden
opacity_tip|Solo cambia la vista. No afecta a RITNet ni a OSC.|Only changes the preview. RITNet and OSC are unaffected.|表示のみ変更します。RITNet や OSC の出力には影響しません。|仅改变预览，不影响 RITNet 或 OSC。|Ändert nur die Vorschau. RITNet und OSC bleiben unverändert.
trace_missing|El registro de diagnóstico no está disponible.|Diagnostic logging is unavailable.|診断ログを利用できません。|诊断日志不可用。|Diagnoseprotokoll nicht verfügbar.
trace_error|No se pudo exportar el registro.|Could not export the log.|ログを書き出せませんでした。|无法导出日志。|Protokoll konnte nicht exportiert werden.
trace_ok|Registro exportado.|Log exported.|ログを書き出しました。|日志已导出。|Protokoll exportiert.
pep_unavailable|PEP no disponible|PEP unavailable|PEP を利用できません|PEP 不可用|PEP nicht verfügbar
studio_missing|Expression Studio no está disponible en esta versión.|Expression Studio is unavailable in this build.|この版では Expression Studio を利用できません。|此版本不支持 Expression Studio。|Expression Studio ist in dieser Version nicht verfügbar.
pep_saved|Manifiesto PEP guardado|PEP manifest saved|PEP マニフェストを保存しました|已保存 PEP 清单|PEP-Manifest gespeichert
sensor_level|Brillo del sensor|Sensor brightness|センサーの明るさ|传感器亮度|Sensorhelligkeit
roi_small|La región de búsqueda es demasiado pequeña.|The search area is too small.|検出範囲が小さすぎます。|搜索区域过小。|Suchbereich zu klein.
no_detector|Detector de pupila no disponible|Pupil detector unavailable|瞳孔検出を利用できません|瞳孔检测不可用|Pupillenerkennung nicht verfügbar
pupil_jump|Saltos de pupila descartados|Rejected pupil jumps|除外した瞳孔位置の急変|已排除的瞳孔跳变|Verworfene Pupillensprünge
babble_direct|Salida directa de Babble 2.0.5|Direct Babble 2.0.5 output|Babble 2.0.5 の直接出力|Babble 2.0.5 直接输出|Direktausgabe von Babble 2.0.5
mouth_missing|Motor de boca no disponible|Mouth tracking engine unavailable|口の認識エンジンを利用できません|嘴部追踪引擎不可用|Mundtracking nicht verfügbar
dest|Destino|Destination|送信先|目标|Ziel
avatar_label|Avatar|Avatar|アバター|虚拟形象|Avatar
compat|Compatibilidad ojos/boca|Eye/mouth compatibility|目・口の互換性|眼部/嘴部兼容性|Kompatibilität Augen/Mund
blend|Mezcla|Blend|ブレンド|混合|Mischung
reliability|Confianza/fiabilidad|Confidence/reliability|信頼度・安定性|置信度/可靠性|Konfidenz/Zuverlässigkeit
frequency|Frecuencia|Rate|更新頻度|频率|Frequenz
packets|Paquetes OSC|OSC packets|OSC パケット|OSC 数据包|OSC-Pakete
eye_pending|Calibración ocular pendiente|Eye calibration pending|目の調整待ち|等待眼部校准|Augenkalibrierung ausstehend
ssid_empty|Escribe el nombre de la red.|Enter the network name.|ネットワーク名を入力してください。|请输入网络名称。|Gib den Netzwerknamen ein.
ssid_long|El nombre de la red supera 32 bytes.|The network name exceeds 32 bytes.|ネットワーク名が 32 バイトを超えています。|网络名称超过 32 字节。|Der Netzwerkname überschreitet 32 Byte.
password_long|La contraseña supera 63 bytes.|The password exceeds 63 bytes.|パスワードが 63 バイトを超えています。|密码超过 63 字节。|Das Passwort überschreitet 63 Byte.
sim_jaw|Mandíbula|Jaw|あご|下颌|Kiefer
sim_smile|Sonrisa|Smile|笑顔|微笑|Lächeln
sim_puff|Mejillas|Puff|頬|鼓腮|Wangen
sim_blink|Parpadeo|Blink|まばたき|眨眼|Blinzeln
sim_gaze|Mirada|Gaze|視線|视线|Blick
sim_none|Ninguno|None|なし|无|Keine
sim_left|I|L|左|左|L
sim_right|D|R|右|右|R
sim_eyes|Ojos|Eyes|目|眼睛|Augen
blink_threshold|Umbral de parpadeo|Blink threshold|まばたきのしきい値|眨眼阈值|Blinzelschwelle
ota_missing|{role} sin conexión|{role} offline|{role} は未接続です|{role} 离线|{role} offline
ota_busy|Actualización en curso|Update in progress|更新中|正在更新|Aktualisierung läuft
ota_started|Actualizando {role}|Updating {role}|{role} を更新中|正在更新 {role}|{role} wird aktualisiert
ota_done|Actualización completada · {role}|Update complete · {role}|更新完了・{role}|更新完成 · {role}|Aktualisierung abgeschlossen · {role}
osc_init|Preparando salida|Preparing output|出力を準備中|正在准备输出|Ausgabe wird vorbereitet
tracking_tab|Seguimiento|Tracking|トラッキング|追踪|Tracking
public_debug|Exportar diagnóstico|Export diagnostics|診断をエクスポート|导出诊断|Diagnose exportieren
quality_note|La medición no es fiable.|The measurement is unreliable.|測定値が不安定です。|测量结果不可靠。|Die Messung ist unzuverlässig.
vr_entry|Conecta el Quest por PCVR y sal de otras aplicaciones inmersivas. La calibración se abrirá en el visor.|Connect Quest via PCVR and leave other immersive apps. Calibration opens in the headset.|Quest を PCVR で接続し、他の VR アプリを終了してください。調整はヘッドセット内で始まります。|通过 PCVR 连接 Quest 并退出其他沉浸式应用。校准将在头显中打开。|Verbinde die Quest über PCVR und beende andere VR-Apps. Die Kalibrierung öffnet sich im Headset.
first_run|Primera sesión · calibra Pandora para empezar|First session · calibrate Pandora to begin|初回起動・Pandora を調整してください|首次使用 · 请先校准 Pandora|Erster Start · Kalibriere Pandora
wrong_version|El archivo pertenece a otra versión de Pandora.|The file belongs to a different version of Pandora.|別のバージョンの Pandora のファイルです。|此文件属于其他版本的 Pandora。|Die Datei gehört zu einer anderen Pandora-Version.
fixed_region|ROI fijo en coordenadas de cámara|Fixed ROI in camera coordinates|カメラ座標の固定 ROI|相机坐标中的固定 ROI|Fester ROI in Kamerakoordinaten
blink_prob|Probabilidad de parpadeo|Blink probability|まばたきの確率|眨眼概率|Blinzelwahrscheinlichkeit
wink_l|Guiño izquierdo|Left wink|左目のウインク|左眼眨眼|Zwinkern links
wink_r|Guiño derecho|Right wink|右目のウインク|右眼眨眼|Zwinkern rechts
squint_wide|Entrecerrado/apertura amplia|Squint/wide|細める・見開く|眯眼/睁大|Zusammenkneifen/Weiten
weak_signal|Señal débil|Weak signal|信号が弱い|信号弱|Schwaches Signal
video_stopped|Vídeo detenido|Video stopped|映像停止|视频已停止|Video gestoppt
video_check|Verificando imagen|Checking image|画像を確認中|正在检查图像|Bild wird geprüft
threshold_tip|Distingue la pupila oscura del resto del ojo.|Separates the dark pupil from the rest of the eye.|暗い瞳孔と目の他の部分を区別します。|区分深色瞳孔与眼睛的其他部分。|Trennt die dunkle Pupille vom Rest des Auges.
threshold_auto_tip|Prueba valores cercanos sin cambiar el umbral manual.|Tests nearby values without changing your manual threshold.|手動のしきい値を変更せずに近い値を試します。|测试邻近值，不改变手动阈值。|Prüft benachbarte Werte, ohne den manuellen Schwellenwert zu ändern.
threshold_reset|Recalcular|Recalculate|再計算|重新计算|Neu berechnen
threshold_scan|Busca de nuevo alrededor del umbral elegido.|Search again near the selected threshold.|選択したしきい値の周辺を再検索します。|在所选阈值附近重新搜索。|Erneut um den gewählten Schwellenwert suchen.
pupil_label|Pupila|Pupil|瞳孔|瞳孔|Pupille
support|Apoyo|Support|支持数|支持度|Übereinstimmung
search_pupil|Buscando pupila|Looking for pupil|瞳孔を検索中|正在查找瞳孔|Suche nach Pupille
sim_neutral|Neutral|Neutral|自然な表情|自然表情|Neutral
sim_stopped|Detenida|Stopped|停止|已停止|Gestoppt
sim_horizontal_slow|Horizontal lento|Slow horizontal movement|ゆっくり左右に移動|缓慢水平移动|Langsam horizontal
sim_vertical_slow|Vertical lento|Slow vertical movement|ゆっくり上下に移動|缓慢垂直移动|Langsam vertikal
sim_saccades_false_blink_guard|Miradas rápidas|Rapid eye movements|素早い視線移動|快速眼动|Schnelle Blickwechsel
sim_double_blink|Parpadeo doble|Double blink|連続まばたき|连续眨眼|Doppelblinzeln
sim_forced_convergence|Convergencia|Convergence|輻輳|会聚|Konvergenz
sim_forced_divergence|Divergencia|Divergence|開散|发散|Divergenz
sim_sustained_close|Cierre sostenido|Sustained closure|目を閉じた状態|持续闭眼|Lidschluss halten
sim_left_dropout|Pérdida del ojo izquierdo|Left eye signal lost|左目の信号消失|左眼信号丢失|Linkes Auge ohne Signal
sim_right_dropout|Pérdida del ojo derecho|Right eye signal lost|右目の信号消失|右眼信号丢失|Rechtes Auge ohne Signal
sim_recovery_neutral|Vuelta al centro|Return to center|中央に戻る|回到中心|Zurück zur Mitte
sim_complete|Completada|Complete|完了|已完成|Abgeschlossen
sim_look_up|Mirar arriba|Look up|上を見る|向上看|Blick nach oben
sim_look_down|Mirar abajo|Look down|下を見る|向下看|Blick nach unten
sim_look_left|Mirar a la izquierda|Look left|左を見る|向左看|Blick nach links
sim_look_right|Mirar a la derecha|Look right|右を見る|向右看|Blick nach rechts
sim_jaw_open|Abrir la boca|Open mouth|口を開ける|张嘴|Mund öffnen
sim_jaw_left|Mandíbula a la izquierda|Jaw left|あごを左へ|下颌向左|Kiefer nach links
sim_jaw_right|Mandíbula a la derecha|Jaw right|あごを右へ|下颌向右|Kiefer nach rechts
sim_open|Abierto|Open|開いている|睁开|Offen
sim_closed|Cerrado|Closed|閉じている|闭合|Geschlossen
sim_closing|Cerrando|Closing|閉じている途中|正在闭眼|Schließt
sim_opening|Abriendo|Opening|開いている途中|正在睁眼|Öffnet sich
sim_partial|Parcial|Partial|半開き|部分闭合|Teilweise
mem_private|Memoria privada|Private bytes|プライベートメモリ|专用内存|Privater Speicher
sim_wink|Guiño|Wink|ウインク|单眼眨眼|Zwinkern
sim_lost|Sin señal|Signal lost|信号なし|信号丢失|Kein Signal
sim_hold|Cierre sostenido|Holding closed|閉じた状態|持续闭眼|Geschlossen halten
sim_idle|En espera|Standby|待機中|待机|Bereit
sim_nose|Nariz|Nose|鼻|鼻子|Nase
sim_mouth|Boca|Mouth|口|嘴部|Mund
sim_eyelids|Párpados|Eyelids|まぶた|眼睑|Augenlider
sim_cheeks|Mejillas|Cheeks|頬|脸颊|Wangen
diag_camera|Cámara|Camera|カメラ|摄像头|Kamera
diag_threshold|Umbral automático|Auto threshold|自動しきい値|自动阈值|Automatischer Schwellenwert
diag_target|Objetivo|Target|目標|目标|Ziel
diag_seed|ROI inicial|Initial ROI|初期 ROI|初始 ROI|Start-ROI
diag_mask|Máscara|Mask|マスク|遮罩|Maske
diag_reject|Rechazo|Rejection|除外理由|拒绝原因|Ablehnung
diag_lag|Retardo|Lag|遅延|延迟|Verzögerung
diag_cal|Calibración|Calibration|調整|校准|Kalibrierung
diag_quality|Confianza|Confidence|信頼度|置信度|Konfidenz
diag_yes|Sí|Yes|はい|是|Ja
diag_no|No|No|いいえ|否|Nein
state_restored|Configuración restaurada|Settings restored|設定を復元しました|已还原设置|Einstellungen wiederhergestellt
state_restore_error|No se pudo restaurar la configuración|Could not restore settings|設定を復元できませんでした|无法还原设置|Wiederherstellung fehlgeschlagen
debug_frame|Imagen de entrada|Input frame|入力画像|输入图像|Eingangsbild
debug_pupil|Máscara de pupila|Pupil mask|瞳孔マスク|瞳孔遮罩|Pupillenmaske
debug_overlay|Elipse y contorno|Ellipse and outline|楕円と輪郭|椭圆与轮廓|Ellipse und Kontur
debug_final|Detector y salida final|Detector and final output|検出結果と最終出力|检测结果与最终输出|Erkennung und Ausgabe
debug_wait|Esperando la imagen y el ROI|Waiting for image and ROI|画像と ROI を待っています|等待图像和 ROI|Warte auf Bild und ROI
debug_ref|Referencia|Reference|基準|参考|Referenz
debug_glint|Reflejo|Reflection|反射|反光|Reflex
debug_contrast|Contraste|Contrast|コントラスト|对比度|Kontrast
debug_rejects|Rechazos por borde, tamaño y referencia|Rejected by edge, size and reference|端・サイズ・基準による除外|边缘、尺寸和参考拒绝数|Verworfen wegen Rand, Größe und Referenz
debug_recover|Recuperaciones|Recoveries|再検出|重新检测|Wiedererkennungen
debug_closure|Cierre|Closure|閉眼度|闭合度|Lidschluss
debug_match|Coincidencia|Agreement|一致度|匹配度|Übereinstimmung"""
for _row in _ROWS.splitlines():
    _key, *_values = _row.split("|")
    for _lang, _value in zip(("es", "en", "ja", "zh", "de"), _values, strict=True):
        LOCALIZED[_lang][_key] = _value


def label(language, key):
    return LOCALIZED.get(language, LOCALIZED["en"])[key]

_PHASE_KEYS = {
    "left_wink": "wink_l", "right_wink": "wink_r", "bilateral_blink": "sim_blink",
    "cheek_puff": "sim_puff", "closing_fast": "sim_closing", "closing_slow": "sim_closing",
    "closed_hold": "sim_hold", "tracking_lost": "sim_lost",
}


def phase_label(language, phase):
    """Keep machine IDs in traces, use human labels on the simulator and blink panel."""
    value = str(phase).lower().removeprefix("visual_")
    key = _PHASE_KEYS.get(value, "sim_" + value)
    return LOCALIZED.get(language, LOCALIZED["en"]).get(key, "—")
