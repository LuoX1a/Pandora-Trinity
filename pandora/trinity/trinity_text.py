"""Shared UI strings used by Tracking, Settings, the guide and diagnostics."""
LANGUAGES=("es","en","ja","zh","de")
_ROWS="""to_permission|Permitir el envío de seguimiento a VRChat por OSC local|Allow tracking data to be sent to VRChat via local OSC|ローカル OSC で VRChat にトラッキング情報を送信する|允许通过本机 OSC 向 VRChat 发送追踪数据|Trackingdaten über lokales OSC an VRChat senden
to_scope|Comparte expresiones faciales y datos oculares de IVY con el receptor local. Para los ojos de Trinity activa también la opción del perfil. Desmarca para detener el envío. El simulador y el emisor de expresiones se controlan por separado.|Shares facial expressions and IVY eye data with the local receiver. Trinity eyes also require the profile switch. Clear this box to stop. The simulator and expression publisher have separate switches.|表情と IVY の目のデータをローカル受信先と共有します。Trinity の目にはプロファイルの許可も必要です。チェックを外すと停止します。シミュレーターと表情配信は個別に設定します。|向本机接收端共享面部表情和 IVY 眼部数据。Trinity 眼部追踪还需启用配置选项。取消勾选即可停止。模拟器和表情发布功能单独控制。|Überträgt Mimik und IVY-Augendaten an den lokalen Empfänger. Für Trinity-Augen zusätzlich die Profiloption aktivieren. Zum Stoppen abwählen. Simulator und Ausdruckssender werden separat gesteuert.
to_paused|Envío a VRChat desactivado en Ajustes|Sending to VRChat is off in Settings|設定で VRChat への送信がオフになっています|已在设置中关闭向 VRChat 发送数据|Übertragung an VRChat in den Einstellungen deaktiviert
to_send|Enviar ojos a VRChat por OSC|Send eyes to VRChat via OSC|OSCでVRChatに視線を送信|通过 OSC 向 VRChat 发送眼部数据|Augen per OSC an VRChat senden
to_tip|Activa OSC en VRChat. Los guiños independientes requieren un avatar compatible.|Enable OSC in VRChat. Separate winks require a compatible avatar.|VRChatでOSCを有効にしてください。片目のウインクには対応アバターが必要です。|请在 VRChat 中启用 OSC。单眼眨眼需要兼容的虚拟形象。|OSC in VRChat aktivieren. Einzelnes Zwinkern erfordert einen kompatiblen Avatar.
to_needs_profile|Se necesita un perfil ocular validado.|A validated eye profile is required.|検証済みの視線プロファイルが必要です。|需要已验证的眼部配置。|Validiertes Augenprofil erforderlich.
to_off|OSC ocular desactivado|Eye OSC off|視線OSCはオフです|眼部 OSC 已关闭|Augen-OSC aus
to_error|Error de envío OSC|OSC send error|OSC送信エラー|OSC 发送失败|OSC-Sendefehler
to_waiting|Esperando mediciones actuales|Waiting for fresh measurements|新しい測定を待っています|等待最新测量|Warte auf aktuelle Messwerte
to_both|Enviando mirada y párpados|Sending gaze and eyelids|視線とまぶたを送信中|正在发送视线和眼睑数据|Blick und Lider werden gesendet
to_gaze|Enviando mirada|Sending gaze|視線を送信中|正在发送视线|Blick wird gesendet
to_lids|Enviando párpados|Sending eyelids|まぶたを送信中|正在发送眼睑数据|Lider werden gesendet
to_camera|Sistema de cámaras|Camera system|カメラシステム|摄像头系统|Kamerasystem
to_network|Conexión y cámaras Trinity|Trinity connection and cameras|Trinityの接続とカメラ|Trinity 连接与摄像头|Trinity-Verbindung und Kameras
to_search|Buscando Trinity en la red local…|Looking for Trinity on your network…|ネットワーク上でTrinityを検索中…|正在局域网内查找 Trinity…|Trinity im lokalen Netzwerk suchen…
to_wait|Esperando conexión|Waiting for connection|接続待ち|等待连接|Warte auf Verbindung
to_camera_ok|Cámara disponible|Camera available|カメラ利用可能|摄像头可用|Kamera verfügbar
to_eye1|Ojo 1|Eye 1|目 1|眼睛 1|Auge 1
to_eye2|Ojo 2|Eye 2|目 2|眼睛 2|Auge 2
to_mouth|Boca|Mouth|口|嘴部|Mund
to_note|Los números identifican cámaras. Los guiños identifican cada ojo durante la calibración.|Numbers identify cameras. Winks identify each eye during calibration.|番号はカメラを表します。調整中にウインクで左右の目を判別します。|编号代表摄像头。校准时通过单眼眨眼识别左右眼。|Nummern kennzeichnen Kameras. Beim Kalibrieren wird jedes Auge durch Zwinkern erkannt.
to_loading|Iniciando RITNet|Starting RITNet|RITNetを起動中|正在启动 RITNet|RITNet startet
to_start|Calibrar en el visor VR|Calibrate in VR|VRで調整|在 VR 中校准|In VR kalibrieren
to_check|Comprueba el encuadre y la rotación de las cámaras.|Check camera framing and orientation.|カメラの向きと画角を確認してください。|检查摄像头画面和方向。|Bildausschnitt und Ausrichtung prüfen.
to_rotation|Rotación de cámara|Camera rotation|カメラ回転|摄像头旋转|Kameradrehung
to_opacity|Opacidad de máscara RITNet|RITNet mask opacity|RITNetマスクの不透明度|RITNet 遮罩不透明度|RITNet-Maskendeckkraft
to_original|Original|Original|元の画像|原图|Original
to_refined|Validada · experimental|Validated · experimental|検証済み・試験版|已验证 · 实验性|Validiert · experimentell
to_streams|Cámaras públicas · Trinity|Public cameras · Trinity|公開カメラ · Trinity|公共摄像头 · Trinity|Öffentliche Kameras · Trinity
to_ivy_streams|Cámaras IVY · MJPEG|IVY cameras · MJPEG|IVY カメラ · MJPEG|IVY 摄像头 · MJPEG|IVY-Kameras · MJPEG
to_copy|Copiar URL|Copy URL|URLをコピー|复制链接|URL kopieren
to_assign|Asignación provisional de cámaras|Provisional camera mapping|仮のカメラ割り当て|临时摄像头映射|Vorläufige Kamerazuordnung
to_view|Vista|Preview|プレビュー|预览|Vorschau
to_profile|Perfil ocular local|Local eye profile|ローカル視線プロファイル|本地眼部配置|Lokales Augenprofil
to_uncal|Mirada sin calibrar|Gaze not calibrated|視線未調整|视线未校准|Blick nicht kalibriert
to_active|Seguimiento activo|Tracking active|トラッキング中|追踪中|Tracking aktiv
to_idle|En espera|Standby|待機中|待机|Bereit
to_home|Calibra los ojos en Seguimiento|Calibrate your eyes in Tracking|トラッキングで目を調整してください|请在追踪中校准眼睛|Augen unter Tracking kalibrieren
to_flags|Falta pupila,Pupila fragmentada,Pupila grande,Forma atípica,Pupila recortada,Pupila irregular,Relación iris/pupila,Iris fragmentado,Borde incompleto|Missing pupil,Split pupil,Large pupil,Unusual shape,Clipped pupil,Irregular pupil,Iris/pupil ratio,Split iris,Incomplete rim|瞳孔なし,瞳孔分断,大きな瞳孔,形状不一致,瞳孔の欠け,瞳孔の変形,虹彩と瞳孔の比,虹彩分断,縁の欠け|未检测到瞳孔,瞳孔分裂,瞳孔过大,形状异常,瞳孔截断,瞳孔不规则,虹膜与瞳孔比例,虹膜分裂,边缘不完整|Pupille fehlt,Geteilte Pupille,Große Pupille,Ungewöhnliche Form,Beschnittene Pupille,Unregelmäßige Pupille,Iris-Pupillen-Verhältnis,Geteilte Iris,Unvollständiger Rand
to_latency|latencia|latency|遅延|延迟|Latenz
to_frames|Cámaras|Cameras|カメラ|摄像头|Kameras
to_unsupported|sin soporte|unsupported|未対応|不支持|nicht unterstützt
to_skipped|Descartados|Skipped|スキップ|跳过帧|Übersprungen
to_openness|apertura|openness|開き具合|睁眼程度|Öffnung
to_left|Izquierdo|Left|左目|左眼|Links
to_right|Derecho|Right|右目|右眼|Rechts
to_invalid|Sin mirada|No gaze|視線なし|无视线|Kein Blick
to_binocular|Binocular|Binocular|両眼|双眼|Beidäugig
to_monocular_left|Solo izquierdo|Left only|左目のみ|仅左眼|Nur links
to_monocular_right|Solo derecho|Right only|右目のみ|仅右眼|Nur rechts
to_valid|válida|valid|有効|有效|gültig
to_uncertain|incierta|uncertain|不確実|不确定|unsicher
to_lost|perdida|lost|未検出|丢失|verloren
to_mask|Fondo,Esclerótica,Iris,Pupila|Background,Sclera,Iris,Pupil|背景,強膜,虹彩,瞳孔|背景,巩膜,虹膜,瞳孔|Hintergrund,Sklera,Iris,Pupille
to_geometry|Calidad,Confianza,Circularidad,Borde del iris,Componentes pupila/iris|Quality,Confidence,Circularity,Iris edge,Pupil/iris components|品質,信頼度,円形度,虹彩境界,瞳孔と虹彩の成分|质量,置信度,圆度,虹膜边缘,瞳孔和虹膜分量|Qualität,Konfidenz,Rundheit,Irisrand,Pupillen-/Iriskomponenten
to_orb|orbe|orb|オーブ|光球|Kugel
to_input|Entrada|Input|入力|输入|Eingabe
to_held|anterior|previous|前回|上一帧|vorher
to_frame|fotograma|frame|フレーム|帧|Bild
to_margin|margen|padding|余白|填充|Rand
to_g_start|Bienvenido a Pandora Trinity|Welcome to Pandora Trinity|Pandora Trinity へようこそ|欢迎使用 Pandora Trinity|Willkommen bei Pandora Trinity
to_g_connect|Enciende Trinity y conecta el PC a la misma red. Las cámaras aparecerán aquí.|Turn Trinity on and connect your PC to the same network. Cameras appear here.|Trinityを起動し、PCを同じネットワークに接続します。ここにカメラが表示されます。|开启 Trinity，将电脑连接到同一网络。摄像头会显示在这里。|Schalte Trinity ein und verbinde den PC mit demselben Netzwerk. Hier erscheinen die Kameras.
to_g_eyes|Comprueba los ojos|Check your eyes|目を確認|检查眼睛|Augen prüfen
to_g_cal|Primero calibra los parpadeos en el visor. Después puedes calibrar la mirada por separado.|Calibrate blinks in VR first. You can then calibrate gaze separately.|まずVRでまばたきを調整します。その後、視線を個別に調整できます。|请先在头显中校准眨眼，然后可以单独校准视线。|Kalibriere zuerst das Blinzeln in VR. Danach kannst du den Blick separat kalibrieren.
to_g_face|Seguimiento de boca|Mouth tracking|口のトラッキング|嘴部追踪|Mundtracking
to_g_babble|Revisa la cámara de boca. Aquí puedes pausar o reanudar Babble.|Check the mouth camera. Pause or resume Babble here.|口元の映像を確認します。ここでBabbleを一時停止または再開できます。|检查嘴部摄像头。可在此暂停或恢复 Babble。|Prüfe die Mundkamera. Hier kannst du Babble pausieren oder fortsetzen.
to_g_osc|Conecta VRChat|Connect VRChat|VRChatに接続|连接 VRChat|VRChat verbinden
to_g_enable|Activa OSC en VRChat. Con un perfil validado, marca esta opción para enviar la mirada y los parpadeos.|Enable OSC in VRChat. With a validated profile, check this box to send gaze and blinks.|VRChatでOSCを有効にし、調整後にここをオンにして視線とまばたきを送信します。|在 VRChat 中启用 OSC。校准通过后勾选此项，发送视线和眨眼数据。|Aktiviere OSC in VRChat. Nach der Kalibrierung sendest du hier Blick und Blinzeln."""
TEXT={lang:{} for lang in LANGUAGES}
for row in _ROWS.splitlines():
    key,*values=row.split("|")
    for language,value in zip(LANGUAGES,values,strict=True):
        TEXT[language][key]=value

